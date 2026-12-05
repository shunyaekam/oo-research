"""Lab-owned stock, standing USD offers, authenticated delivery and Stripe Connect settlement."""

import csv
import hashlib
import io
import json
import math
import os
import re
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from research_wallet import identifier, ledger
from starlette.requests import Request
from starlette.responses import JSONResponse

UNITS = {
    "water_conductivity": "uS/cm",
    "water_hardness": "mg/L as CaCO3",
    "water_ph": "pH",
    "optical_transmission": "%",
    "mass": "g",
    "thickness": "mm",
    "surface_roughness_ra": "um",
}


def settings():
    path = os.environ.get("TOORUS_LAB_CONTRACTS")
    if not path:
        return {}, {}
    if not Path(path).is_absolute():
        raise ValueError("Use an absolute TOORUS_LAB_CONTRACTS path")
    entries = json.loads(Path(path).read_bytes())
    services, tokens = {}, {}
    mode = os.environ.get("OO_BILLING_MODE", "test")
    for lab in entries:
        if lab["mode"] != mode:
            continue
        partner = identifier(lab["id"])
        token = lab["token_sha256"]
        if (
            not re.fullmatch(r"[0-9a-f]{64}", token)
            or token in tokens
            or partner in tokens.values()
        ):
            raise ValueError("Invalid or repeated supplier identity")
        tokens[token] = partner
        dest = lab["stripe_account"]
        if not re.fullmatch(r"acct_[A-Za-z0-9]+", dest):
            raise ValueError("A connected Stripe account is required")
        for item in lab["services"]:
            method = item["method"]
            if (
                method not in UNITS
                or not item["sample_name"]
                or not item["method_description"]
            ):
                raise ValueError(
                    "Supply a named stock sample and supported measurement method"
                )
            key = "lab." + partner + "." + identifier(item["id"])
            price, payout, hours = (
                item["price_cents"],
                item["payout_cents"],
                item["delivery_hours"],
            )
            if (
                key in services
                or any(type(i) is not int for i in (price, payout, hours))
                or not 1 <= payout <= price <= 99_999_999
                or not 1 <= hours <= 24 * 365
                or urlsplit(item["source"]).scheme != "https"
                or not urlsplit(item["source"]).hostname
            ):
                raise ValueError("Invalid standing offer")
            # The destination and supplier payout are fixed for the life of this order.
            private = {"supplier": partner, "destination": dest, "payout_cents": payout}
            revision = hashlib.sha256(
                json.dumps([private, item], sort_keys=True).encode()
            ).hexdigest()
            services[key] = {
                "id": key,
                "configured": True,
                "price_cents": price,
                "supplier": partner,
                "description": item["method_description"],
                "method": method,
                "unit": UNITS[method],
                "sample": identifier(item["sample_id"]),
                "sample_name": item["sample_name"],
                "source": item["source"],
                "example": {"sample": item["sample_id"]},
                "delivery_hours": hours,
                "contract_revision": revision,
                "private": private,
            }
    return services, tokens


def offers():
    return [
        {k: v for k, v in item.items() if k != "private"}
        for item in settings()[0].values()
    ]


def prepare(service, parameters):
    offer = settings()[0][service]
    if parameters != offer["example"]:
        raise ValueError("Supply the exact contracted stock sample ID in the offer")
    return dict(parameters)


def settlement(service, revision):
    offer = settings()[0][service]
    if offer["contract_revision"] != revision:
        raise ValueError("Supplier contract changed")
    return offer["private"]


def check_receipt(row, raw_csv):
    if not isinstance(raw_csv, str) or not 1 <= len(raw_csv.encode()) <= 100_000:
        raise ValueError("Supply at most 100 KB of original instrument CSV")
    terms = json.loads(row["terms"])
    reader = csv.DictReader(io.StringIO(raw_csv))
    if reader.fieldnames != ["sample", "observed_utc", "instrument", "value", "unit"]:
        raise ValueError(
            "Expected CSV header sample,observed_utc,instrument,value,unit"
        )
    rows = []
    for record in reader:
        if (
            None in record
            or any(v is None for v in record.values())
            or len(rows) >= 1000
        ):
            raise ValueError("Malformed or oversized measurement series")
        measured = datetime.fromisoformat(record["observed_utc"].replace("Z", "+00:00"))
        if (
            measured.tzinfo is None
            or not row["submitted"] <= measured.timestamp() <= time.time()
            or record["sample"] != terms["sample"]
            or record["unit"] != terms["unit"]
            or not 1 <= len(record["instrument"].strip()) <= 150
            or not math.isfinite(float(record["value"]))
        ):
            raise ValueError(
                "Sample, unit, instrument, timestamp or reading does not match the order"
            )
        rows.append(record)
    if not rows:
        raise ValueError("No measured rows")
    return {
        "supplier": terms["supplier"],
        "method": terms["method"],
        "method_description": terms["description"],
        "source": terms["source"],
        "origin": "authenticated_supplier_delivery",
        "rows": len(rows),
        "first_measurement": rows[0],
        "raw_csv": raw_csv,
        "sha256": hashlib.sha256(raw_csv.encode()).hexdigest(),
    }


def overdue(row):
    return (
        time.time()
        > row["submitted"] + json.loads(row["terms"])["delivery_hours"] * 3600
    )


def transfer(ref, mode):
    with ledger() as db:
        row = db.execute(
            "SELECT * FROM research_orders WHERE ref=? AND mode=? AND state='completed'",
            (ref, mode),
        ).fetchone()
        if not row:
            raise ValueError("No delivered lab order")
        terms = json.loads(row["handle"])
        db.execute(
            "INSERT OR IGNORE INTO supplier_transfers(ref,started) VALUES(?,?)",
            (ref, int(time.time())),
        )
        prior = db.execute(
            "SELECT * FROM supplier_transfers WHERE ref=?", (ref,)
        ).fetchone()
    if prior["transfer"]:
        return prior["transfer"]
    key = os.getenv("OO_STRIPE_KEY", "")
    if not key.startswith((f"sk_{mode}_", f"rk_{mode}_")):
        raise ValueError("Stripe settlement credential unavailable")
    group = "toorus_" + ref
    args = {
        "amount": terms["payout_cents"],
        "currency": "usd",
        "destination": terms["destination"],
        "transfer_group": group,
    }
    url = "https://api.stripe.com/v1/transfers"
    headers = {"Authorization": "Bearer " + key}
    if time.time() - prior["started"] < 23 * 3600:
        response = httpx.post(
            url, headers={**headers, "Idempotency-Key": group}, data=args, timeout=12
        )
        response.raise_for_status()
        event = response.json()
    else:
        response = httpx.get(
            url,
            headers=headers,
            params={"transfer_group": group, "limit": 2},
            timeout=12,
        )
        response.raise_for_status()
        events = response.json()["data"]
        if len(events) != 1:
            raise ValueError("Transfer requires operator reconciliation")
        event = events[0]
    if (
        not re.fullmatch(r"tr_[A-Za-z0-9]+", event["id"])
        or event.get("livemode") != (mode == "live")
        or any(event.get(k) != v for k, v in args.items())
        or event.get("reversed") is not False
    ):
        raise ValueError("Stripe transfer does not match delivered order")
    with ledger() as db:
        db.execute(
            "UPDATE supplier_transfers SET transfer=? WHERE ref=?", (event["id"], ref)
        )
    return event["id"]


def supplier_request(partner, method, path, body, query):
    mode = os.getenv("OO_BILLING_MODE", "test")
    if method == "GET" and path == "/supplier/orders":
        after = query.get("after", "")
        with ledger() as db:
            rows = db.execute(
                """SELECT * FROM research_orders WHERE mode=? AND state='submitted'
                AND json_extract(terms,'$.supplier')=? AND ref>? ORDER BY ref LIMIT 51""",
                (mode, partner, after),
            ).fetchall()
            data = [
                {
                    "order": r["ref"],
                    "service": r["service"],
                    "parameters": json.loads(r["params"]),
                    "deadline_unix": r["submitted"]
                    + 3600 * json.loads(r["terms"])["delivery_hours"],
                }
                for r in rows[:50]
                if not overdue(r)
            ]
        return {
            "orders": data,
            "next_after": rows[49]["ref"] if len(rows) > 50 else None,
        }
    match = re.fullmatch(
        r"/supplier/orders/([a-f0-9]{32})/(deliver|decline|settle)", path
    )
    if method != "POST" or not match:
        raise ValueError("Unknown supplier operation")
    ref, action = match.groups()
    with ledger() as db:
        row = db.execute(
            "SELECT * FROM research_orders WHERE ref=? AND mode=? AND json_extract(terms,'$.supplier')=?",
            (ref, mode, partner),
        ).fetchone()
        if not row:
            raise ValueError("Unknown supplier order")
        if row["state"] == "submitted" and (action == "decline" or overdue(row)):
            db.execute("UPDATE research_orders SET state='failed' WHERE ref=?", (ref,))
            return {"state": "failed", "buyer_charge_cents": 0}
        if action == "decline" and row["state"] == "failed":
            return {"state": "failed", "buyer_charge_cents": 0}
        if action == "deliver" and row["state"] in ("submitted", "completed"):
            receipt = check_receipt(row, body.get("raw_csv"))
            if (
                row["receipt"]
                and json.loads(row["receipt"])["sha256"] != receipt["sha256"]
            ):
                raise ValueError("A different delivery already exists")
            db.execute(
                "UPDATE research_orders SET receipt=?,state='completed' WHERE ref=?",
                (json.dumps(receipt), ref),
            )
        elif action != "settle" or row["state"] != "completed":
            raise ValueError("Order is not eligible for that operation")
    try:
        return {"state": "completed", "transfer": transfer(ref, mode)}
    except (ValueError, KeyError, httpx.HTTPError):
        return {
            "state": "completed",
            "settlement": "pending",
            "retry": "/supplier/orders/" + ref + "/settle",
        }


async def supplier_app(scope, receive, send):
    from starlette.concurrency import run_in_threadpool

    request = Request(scope, receive=receive)
    token = request.headers.get("authorization", "").split()
    digest = (
        hashlib.sha256(token[1].encode()).hexdigest()
        if len(token) == 2 and token[0].lower() == "bearer"
        else None
    )
    partner = settings()[1].get(digest)
    if not partner:
        return await JSONResponse({"error": "Supplier credential required"}, 401)(
            scope, receive, send
        )
    try:
        content = bytearray()
        async for chunk in request.stream():
            if len(content) + len(chunk) > 125_000:
                raise ValueError("Request too large")
            content.extend(chunk)
        body = json.loads(content) if content else {}
        if not isinstance(body, dict):
            raise ValueError("Use a JSON object")
        result = await run_in_threadpool(
            supplier_request,
            partner,
            request.method,
            request.url.path,
            body,
            request.query_params,
        )
        response = JSONResponse(result, headers={"Cache-Control": "no-store"})
    except (ValueError, TypeError, KeyError, OverflowError):
        response = JSONResponse(
            {
                "error": "Invalid order, state or delivery. Check the quoted sample, date and unit."
            },
            400,
        )
    await response(scope, receive, send)
