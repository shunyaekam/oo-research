"""Fixed-price prepaid research orders. Only a verified delivery spends the reservation."""

import json
import time
import uuid
from datetime import datetime
from pathlib import Path

import lab_partner as partners
import lco_orders as telescope
import research_providers as readings
import research_wallet as wallet


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def list_research_services() -> dict:
    """List fixed-price services on this installation, including free measurements and supplier prerequisites."""
    return {
        "currency": "USD",
        "services": readings.offers() + telescope.offers() + partners.offers(),
        "supplier_direct_checkout": json.loads(
            (
                Path(__file__).resolve().parents[1]
                / "registry"
                / "supplier-direct.json"
            ).read_bytes()
        ),
        "physical_lab_directory": "https://research.shunyaekam.com/toorus/routes/directory.json",
        "quote_based_procurement": [
            "find_labs",
            "compare_specimen_quotes",
            "allocate_lab_budget",
        ],
    }


def paid_configured():
    return any(
        o["configured"] and (o["price_cents"] or 0) > 0
        for o in readings.offers() + telescope.offers() + partners.offers()
    )


def service_terms(service):
    for offer in list_research_services()["services"]:
        if offer["id"] == service:
            if not offer["configured"]:
                raise ValueError(f"{service} is not enabled on this installation")
            return offer
    raise ValueError("Unknown service. Call list_research_services.")


def adapter(service):
    if service.startswith("lab."):
        return partners
    return telescope if service == "lco_photometry" else readings


def owned(db, ref):
    row = db.execute(
        "SELECT * FROM research_orders WHERE ref=? AND buyer=? AND mode=?",
        (ref, *wallet.identity()),
    ).fetchone()
    if row is None:
        raise ValueError("Unknown research quote for this account")
    return row


def view(row):
    answer = {
        "quote_id": row["ref"],
        "order_id": row["request"],
        "service": row["service"],
        "state": row["state"],
        "mode": row["mode"],
        "currency": "USD",
        "price_cents": row["cents"],
        "expires_unix": row["expires"],
        "parameters": json.loads(row["params"]),
    }
    if row["receipt"]:
        answer["result"] = json.loads(row["receipt"])
    return answer


def quote_research_order(service: str, parameters: dict, order_id: str) -> dict:
    """Create a ten-minute fixed USD quote. Repeating a buyer order ID retrieves its existing quote."""
    wallet.identifier(order_id)
    buyer, mode = wallet.identity()
    params = canonical(parameters)
    with wallet.ledger() as db:
        row = db.execute(
            "SELECT * FROM research_orders WHERE buyer=? AND mode=? AND request=?",
            (buyer, mode, order_id),
        ).fetchone()
        if row is None:
            terms = service_terms(service)
            # Validate without making supplier requests. Preserve original parameters for exact retries.
            adapter(service).prepare(service, parameters)
            ref = uuid.uuid4().hex
            db.execute(
                """INSERT INTO research_orders
                (ref,buyer,mode,request,service,params,terms,cents,expires,state)
                VALUES (?,?,?,?,?,?,?,?,?,'quoted')""",
                (
                    ref,
                    buyer,
                    mode,
                    order_id,
                    service,
                    params,
                    canonical(terms),
                    terms["price_cents"],
                    int(time.time()) + 600,
                ),
            )
            row = owned(db, ref)
        if row["service"] != service or row["params"] != params:
            raise ValueError("Order ID already identifies a different request")
        return view(row)


def update(ref, prior, state, receipt=None, handle=None):
    with wallet.ledger() as db:
        db.execute(
            """UPDATE research_orders SET state=?,receipt=?,handle=coalesce(?,handle)
                      WHERE ref=? AND state=? AND buyer=? AND mode=?""",
            (
                state,
                canonical(receipt) if receipt is not None else None,
                canonical(handle) if handle is not None else None,
                ref,
                prior,
                *wallet.identity(),
            ),
        )
        return view(owned(db, ref))


def place_research_order(quote_id: str, maximum_cents: int) -> dict:
    """Accept a quote within your cap and available prepaid balance. Send the same quote ID on retry."""
    with wallet.ledger() as db:
        row = owned(db, quote_id)
        if type(maximum_cents) is not int or maximum_cents < row["cents"]:
            raise ValueError("Price exceeds buyer cap")
        if row["state"] != "quoted":
            return view(row)
        buyer, mode = wallet.identity()
        deposits = (
            [
                r[0]
                for r in db.execute(
                    "SELECT request FROM funding WHERE buyer=? AND mode=? AND credited>0",
                    (buyer, mode),
                )
            ]
            if row["cents"]
            else []
        )
    for dep in deposits:
        wallet.confirm_research_funding(dep)
    with wallet.ledger() as db:
        row = owned(db, quote_id)
        if row["state"] != "quoted":
            return view(row)
        service = row["service"]
        api = adapter(service)
        terms = service_terms(service)
        if canonical(terms) != row["terms"] or time.time() >= row["expires"]:
            raise ValueError("Terms changed or quote expired. Request a new quote.")
        if (
            mode != "live"
            and (service == "lco_photometry" or row["cents"])
            and api is not partners
        ):
            raise ValueError(
                "A test balance cannot dispatch a live commercial or telescope request"
            )
        if wallet.balance(db, buyer, mode)["available_cents"] < row["cents"]:
            raise ValueError("Insufficient research balance")
        params = api.prepare(service, json.loads(row["params"]))
        state = "submitted" if api is partners else "dispatching"
        db.execute(
            "UPDATE research_orders SET state=?,submitted=? WHERE ref=?",
            (state, int(time.time()), quote_id),
        )
        if api is partners:
            details = partners.settlement(service, terms["contract_revision"])
            db.execute(
                "UPDATE research_orders SET handle=? WHERE ref=?",
                (canonical(details), quote_id),
            )
            return view(owned(db, quote_id))
    try:
        if api is telescope:
            handle = telescope.submit(params, quote_id)
            return update(quote_id, "dispatching", "submitted", handle=handle)
        result = readings.deliver(service, params)
        if result.get("status") != "delivered":
            raise ValueError("Supplier has not returned a verified observation")
        return update(quote_id, "dispatching", "completed", receipt=result)
    except Exception as exc:
        # An upstream may have received a request before the connection failed.
        definitive = (
            isinstance(exc, getattr(telescope, "SubmissionRejected", ()))
            or api is readings
        )
        return update(
            quote_id,
            "dispatching",
            "failed" if definitive else "reconciliation",
            {"reason": "No verified delivery. No buyer debit."},
        )


def research_order_result(quote_id: str) -> dict:
    """Read an order; poll a submitted telescope request without repeating its submission."""
    with wallet.ledger() as db:
        row = owned(db, quote_id)
    if (
        row["service"].startswith("lab.")
        and row["state"] == "submitted"
        and partners.overdue(row)
    ):
        return update(
            quote_id,
            "submitted",
            "failed",
            {"reason": "Lab delivery deadline passed. Funds released."},
        )
    if row["service"] == "lco_photometry" and row["state"] == "completed":
        receipt = json.loads(row["receipt"])
        download = receipt.get("download", {})
        expires = download.get("expires_at")
        if (
            expires
            and datetime.fromisoformat(expires.replace("Z", "+00:00")).timestamp()
            <= time.time() + 30
        ):
            refreshed = telescope.poll(
                json.loads(row["params"]), quote_id, json.loads(row["handle"])
            )
            latest = refreshed.get("result") or {}
            if (
                refreshed["state"] != "completed"
                or latest.get("frame_id") != receipt.get("frame_id")
                or latest.get("download", {}).get("sha256") != download.get("sha256")
            ):
                raise ValueError("Archive file no longer matches the delivered result")
            return update(quote_id, "completed", "completed", receipt=latest)
    if row["service"] != "lco_photometry" or row["state"] not in (
        "submitted",
        "dispatching",
        "reconciliation",
    ):
        return view(row)
    params = json.loads(row["params"])
    if not row["handle"]:
        handle = telescope.reconcile(params, quote_id)
        if not handle:
            end = datetime.fromisoformat(params["window_end"].replace("Z", "+00:00"))
            if time.time() > end.timestamp() + 3 * 86400:
                return update(
                    quote_id,
                    row["state"],
                    "failed",
                    {"reason": "No matching observation was delivered."},
                )
            return view(row)
        return update(quote_id, row["state"], "submitted", handle=handle)
    result = telescope.poll(params, quote_id, json.loads(row["handle"]))
    if result["state"] == "submitted":
        return view(row)
    if result["state"] not in ("completed", "failed"):
        raise ValueError("Unexpected observatory status")
    return update(quote_id, "submitted", result["state"], receipt=result.get("result"))


def read_free_research(service: str, parameters: dict) -> dict:
    """Read free public measurements directly, without a buyer account, deposit or supplier key."""
    if service not in {
        o["id"] for o in readings.offers() if o["price_cents"] == 0 and o["configured"]
    }:
        raise ValueError("Choose a free public reading from list_research_services")
    return readings.deliver(service, readings.prepare(service, parameters))


RESEARCH_ORDER_TOOLS = (
    list_research_services,
    quote_research_order,
    place_research_order,
    research_order_result,
    read_free_research,
)
