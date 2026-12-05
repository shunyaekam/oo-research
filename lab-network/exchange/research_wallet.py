"""Prepaid USD ledger shared by scientific services and quoted Rigetti tasks. SQLite is shared by the operator."""

import hashlib
import json
import math
import os
import re
import sqlite3
import subprocess
import time
import uuid
from collections import Counter
from contextlib import closing, contextmanager
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import tomllib

SCHEMA = """
CREATE TABLE IF NOT EXISTS funding(
 ref TEXT PRIMARY KEY, buyer TEXT NOT NULL, mode TEXT NOT NULL, request TEXT NOT NULL,
 amount INTEGER NOT NULL, session TEXT UNIQUE, credited INTEGER NOT NULL DEFAULT 0,
 verified_paid INTEGER NOT NULL DEFAULT 0, created INTEGER NOT NULL, UNIQUE(buyer,mode,request));
CREATE TABLE IF NOT EXISTS funding_charges(
 mode TEXT NOT NULL, charge TEXT NOT NULL, ref TEXT NOT NULL UNIQUE, PRIMARY KEY(mode,charge));
CREATE TABLE IF NOT EXISTS research_orders(
 ref TEXT PRIMARY KEY, buyer TEXT NOT NULL, mode TEXT NOT NULL, request TEXT NOT NULL,
 service TEXT NOT NULL, params TEXT NOT NULL, terms TEXT NOT NULL, cents INTEGER NOT NULL,
 expires INTEGER NOT NULL, state TEXT NOT NULL, handle TEXT, receipt TEXT, submitted INTEGER,
 UNIQUE(buyer,mode,request));
CREATE INDEX IF NOT EXISTS research_supplier_queue ON research_orders(mode,service,state);
CREATE TABLE IF NOT EXISTS supplier_transfers(
 ref TEXT PRIMARY KEY, started INTEGER NOT NULL, transfer TEXT);
CREATE TABLE IF NOT EXISTS purchases(
 ref TEXT PRIMARY KEY, buyer TEXT NOT NULL, mode TEXT NOT NULL, request TEXT NOT NULL,
 circuit TEXT NOT NULL, packet TEXT NOT NULL, cents INTEGER NOT NULL, expires INTEGER NOT NULL,
 state TEXT NOT NULL DEFAULT 'quoted', approved INTEGER NOT NULL DEFAULT 0, started INTEGER,
 month TEXT, bucket TEXT, job TEXT, receipt TEXT, UNIQUE(buyer,mode,request));
"""


def identifier(value):
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", value):
        raise ValueError(
            "Use an order ID of 1–80 letters, digits, dashes or underscores."
        )
    return value


def month_at(timestamp):
    return datetime.fromtimestamp(timestamp, ZoneInfo("America/Toronto")).strftime(
        "%Y-%m"
    )


@contextmanager
def ledger():
    path = os.environ.get("OO_BILLING_DB")
    if not path:
        from wallet_identity import account

        private_db, _ = account()
        if private_db:
            path = Path(private_db).resolve().parent / ".oo-billing.sqlite"
    if not path or not Path(path).is_absolute():
        raise ValueError("Operator must configure an absolute OO_BILLING_DB path.")
    os.close(os.open(path, os.O_CREAT | os.O_WRONLY, 0o600))
    with closing(sqlite3.connect(path, timeout=10)) as db:
        db.row_factory = sqlite3.Row
        db.executescript(SCHEMA)
        db.execute("BEGIN IMMEDIATE")
        with db:
            yield db


def identity():
    from wallet_identity import account

    path, _ = account()
    mode = os.getenv("OO_BILLING_MODE", "test")
    if not path or mode not in {"test", "live"}:
        raise ValueError("A provisioned buyer and valid billing mode are required.")
    return hashlib.sha256(str(Path(path).resolve()).encode()).hexdigest(), mode


def stripe_request(method, resource, fields=None, retry_key=None, mode="test"):
    key = os.getenv("OO_STRIPE_KEY", "")
    if not key and mode == "test":
        config = Path.home() / ".config/stripe/config.toml"
        if config.is_file():
            key = (
                tomllib.loads(config.read_text())
                .get("default", {})
                .get("test_mode_api_key", "")
            )
    if not key.startswith((f"sk_{mode}_", f"rk_{mode}_")):
        raise ValueError(f"Operator must configure a Stripe {mode} credential.")
    headers = {"Authorization": "Bearer " + key}
    if retry_key:
        headers["Idempotency-Key"] = retry_key
    response = httpx.request(
        method,
        "https://api.stripe.com/v1/checkout/sessions" + resource,
        data=fields,
        headers=headers,
        timeout=15,
    )
    if response.is_error:
        raise RuntimeError(
            f"Stripe returned HTTP {response.status_code}; retry using the same funding ID."
        )
    return response.json()


def balance(db, buyer, mode):
    args = (buyer, mode)
    # Return a reservation when a supplier's delivery window ends, even if the buyer
    # next asks for their balance instead of polling this particular order.
    db.execute(
        """UPDATE research_orders SET state='failed'
        WHERE buyer=? AND mode=? AND state='submitted' AND service LIKE 'lab.%'
        AND submitted + 3600*json_extract(terms,'$.delivery_hours') < ?""",
        (*args, int(time.time())),
    )
    db.execute(
        """UPDATE research_orders SET state='failed'
        WHERE buyer=? AND mode=? AND state='dispatching' AND service!='lco_photometry'
        AND submitted < ?""",
        (*args, int(time.time()) - 900),
    )
    deposits = db.execute(
        "SELECT COALESCE(SUM(credited),0) FROM funding WHERE buyer=? AND mode=?", args
    ).fetchone()[0]
    rows = dict(
        db.execute(
            """SELECT state,SUM(cents) FROM purchases WHERE buyer=? AND mode=?
                               GROUP BY state""",
            args,
        ).fetchall()
    )
    held = rows.get("dispatching", 0) + rows.get("submitted", 0)
    other = dict(
        db.execute(
            "SELECT state,SUM(cents) FROM research_orders WHERE buyer=? AND mode=? GROUP BY state",
            args,
        )
    )
    held += sum(
        other.get(state, 0) for state in ("dispatching", "submitted", "reconciliation")
    )
    spent = rows.get("completed", 0) + other.get("completed", 0)
    return {
        "mode": mode,
        "currency": "USD",
        "funded_cents": deposits,
        "held_cents": held,
        "spent_cents": spent,
        "available_cents": deposits - held - spent,
    }


def funding_limits():
    from research_orders import paid_configured

    general = paid_configured()
    legacy = os.getenv("OO_BRAKET_BUCKET", "").startswith("amazon-braket-")
    default = 50000 if general or not legacy else 1000
    maximum = int(os.getenv("OO_MAX_DEPOSIT_CENTS", str(default)))
    if not 50 <= maximum <= 99_999_999:
        raise ValueError("OO_MAX_DEPOSIT_CENTS must be between 50 and 99999999")
    return maximum, general or legacy


def research_balance() -> dict:
    """Show this buyer's prepaid, available, reserved and spent USD cents."""
    with ledger() as db:
        buyer, mode = identity()
        funds = balance(db, buyer, mode)
    maximum, enabled = funding_limits()
    key = os.getenv("OO_STRIPE_KEY", "")
    configured = key.startswith((f"sk_{mode}_", f"rk_{mode}_"))
    return {
        **funds,
        "minimum_deposit_cents": 50,
        "maximum_deposit_cents": maximum,
        "funding_available": configured and (enabled or mode == "test"),
    }


def fund_research(funding_id: str, amount_cents: int) -> dict:
    """Create or recover a hosted Stripe Checkout link for a USD deposit. Card details stay with Stripe."""
    buyer, mode = identity()
    identifier(funding_id)
    maximum, enabled = funding_limits()
    if mode == "live" and not enabled:
        raise ValueError(
            "Enable a contracted paid service before accepting live deposits."
        )
    if type(amount_cents) is not int or not 50 <= amount_cents <= maximum:
        raise ValueError(f"Deposit must be between 50 and {maximum} USD cents.")
    with ledger() as db:
        db.execute(
            """INSERT OR IGNORE INTO funding(ref,buyer,mode,request,amount,created)
                      VALUES(?,?,?,?,?,?)""",
            (uuid.uuid4().hex, buyer, mode, funding_id, amount_cents, int(time.time())),
        )
        row = db.execute(
            "SELECT * FROM funding WHERE buyer=? AND mode=? AND request=?",
            (buyer, mode, funding_id),
        ).fetchone()
    if row["amount"] != amount_cents:
        raise ValueError("Funding ID has a different amount.")
    if row["session"]:
        session = stripe_request("GET", "/" + row["session"], mode=mode)
    else:
        if time.time() - row["created"] > 23 * 3600:
            raise ValueError(
                "Old unresolved Checkout intent requires operator reconciliation."
            )
        origin = os.environ.get("OO_RESEARCH_PUBLIC_ORIGIN")
        default_return = (
            origin.rstrip("/") + "/pay"
            if origin
            else "https://research.shunyaekam.com/toorus/pricing.html"
        )
        url = os.environ.get("OO_CHECKOUT_RETURN_URL", default_return)
        if not url.startswith("https://"):
            raise ValueError("Operator must configure an HTTPS Checkout return URL.")
        fields = {
            "mode": "payment",
            "success_url": url,
            "cancel_url": url,
            "payment_method_types[0]": "card",
            "client_reference_id": row["ref"],
            "line_items[0][quantity]": "1",
            "line_items[0][price_data][currency]": "usd",
            "line_items[0][price_data][unit_amount]": str(amount_cents),
            "line_items[0][price_data][product_data][name]": "toorus research credit",
        }
        session = stripe_request("POST", "", fields, row["ref"], mode)
        if not re.fullmatch(r"cs_[A-Za-z0-9_]+", session["id"]) or session[
            "livemode"
        ] != (mode == "live"):
            raise ValueError("Unexpected Stripe session")
        with ledger() as db:
            db.execute(
                "UPDATE funding SET session=? WHERE ref=?", (session["id"], row["ref"])
            )
    return {
        "funding_id": funding_id,
        "mode": mode,
        "checkout_url": session.get("url"),
        "status": session["status"],
        "amount_cents": amount_cents,
    }


def confirm_research_funding(funding_id: str) -> dict:
    """Verify the named deposit with Stripe and credit the buyer once. Safe to retry."""
    buyer, mode = identity()
    with ledger() as db:
        row = db.execute(
            "SELECT * FROM funding WHERE buyer=? AND mode=? AND request=?",
            (buyer, mode, funding_id),
        ).fetchone()
    if not row or not row["session"]:
        raise ValueError("Unknown Checkout session for this buyer.")
    return {"payment_status": refresh_deposit(row), "wallet": research_balance()}


def refresh_deposit(row):
    """Recheck the original Stripe object. Both the portal and signed webhooks use this path."""
    mode = row["mode"]
    s = stripe_request(
        "GET",
        "/" + row["session"] + "?expand[]=payment_intent.latest_charge",
        mode=mode,
    )
    if (
        s["id"] != row["session"]
        or s["client_reference_id"] != row["ref"]
        or s["currency"] != "usd"
        or s["amount_total"] != row["amount"]
        or s["livemode"] != (mode == "live")
        or s["mode"] != "payment"
    ):
        raise ValueError("Stripe evidence does not match the recorded deposit.")
    verified = s["payment_status"] == "paid" and s["status"] == "complete"
    if verified:
        charge = s["payment_intent"]["latest_charge"]
        if charge["amount"] != row["amount"] or not charge["paid"]:
            raise ValueError("Charge mismatch")
        credit = (
            0
            if charge["disputed"]
            else max(0, row["amount"] - charge["amount_refunded"])
        )
        with ledger() as db:
            if charge.get("id"):
                db.execute(
                    "INSERT OR IGNORE INTO funding_charges(mode,charge,ref) VALUES(?,?,?)",
                    (mode, charge["id"], row["ref"]),
                )
            db.execute(
                """UPDATE funding SET credited=CASE WHEN verified_paid=1 THEN min(credited,?)
                          ELSE ? END, verified_paid=1 WHERE ref=?""",
                (credit, credit, row["ref"]),
            )
    return s["payment_status"]


def quote_rigetti(order_id: str, qubits: int, gates: list[str], shots: int) -> dict:
    """Get a 10-minute fixed buyer price in USD cents for one circuit. Reuse the order ID on retries."""
    from quantum_agent import prepare_rigetti_order

    identifier(order_id)
    buyer, mode = identity()
    circuit = json.dumps([qubits, gates, shots], separators=(",", ":"))
    args = (buyer, mode, order_id)
    with ledger() as db:
        row = db.execute(
            "SELECT * FROM purchases WHERE buyer=? AND mode=? AND request=?", args
        ).fetchone()
    if not row:
        prepared = prepare_rigetti_order(qubits, gates, shots)
        price = math.ceil(Decimal(str(prepared["qpu_usd"])) * 100)
        with ledger() as db:
            db.execute(
                """INSERT OR IGNORE INTO purchases(ref,buyer,mode,request,circuit,packet,cents,expires)
                          VALUES(?,?,?,?,?,?,?,?)""",
                (
                    uuid.uuid4().hex,
                    *args,
                    circuit,
                    json.dumps(prepared["packet"]),
                    price,
                    int(time.time()) + 600,
                ),
            )
            row = db.execute(
                "SELECT * FROM purchases WHERE buyer=? AND mode=? AND request=?", args
            ).fetchone()
    if row["circuit"] != circuit:
        raise ValueError("Order ID already refers to a different circuit.")
    return {
        "quote_id": row["ref"],
        "mode": mode,
        "price_cents": row["cents"],
        "currency": "USD",
        "expires_unix": row["expires"],
        "state": row["state"],
        "device": json.loads(row["packet"])["deviceArn"],
    }


def approve_quote(ref, cents):
    """Operator-only CLI entry. Approval binds the exact immutable purchase and price."""
    with ledger() as db:
        changed = db.execute(
            """UPDATE purchases SET approved=1 WHERE ref=? AND cents=? AND state='quoted'
                             AND mode='live' AND expires>=?""",
            (ref, cents, int(time.time())),
        )
        if changed.rowcount != 1:
            raise ValueError("No matching unexpired live quote at that price.")


def aws_json(service, operation, *args):
    result = subprocess.run(
        [
            "aws",
            service,
            operation,
            *args,
            "--region",
            "us-west-1",
            "--no-cli-pager",
            "--output",
            "json",
        ],
        capture_output=True,
        check=False,
        timeout=30,
    )
    if result.returncode:
        raise RuntimeError("AWS request failed. Retry with the same quote ID.")
    return json.loads(result.stdout)


def send_task(row):
    packet = json.loads(row["packet"])
    packet.update(
        clientToken=row["ref"],
        outputS3Bucket=row["bucket"],
        outputS3KeyPrefix="oo-research/" + row["ref"],
    )
    return aws_json(
        "braket", "create-quantum-task", "--cli-input-json", json.dumps(packet)
    )["quantumTaskArn"]


def purchase(db, quote_id):
    buyer, mode = identity()
    row = db.execute(
        "SELECT * FROM purchases WHERE ref=? AND buyer=? AND mode=?",
        (quote_id, buyer, mode),
    ).fetchone()
    if not row:
        raise ValueError("Unknown buyer quote")
    return row


def book_rigetti(quote_id: str, max_cents: int) -> dict:
    """Reserve prepaid live credits and book an operator-approved fixed quote. A retry reuses the provider token."""
    with ledger() as db:
        initial = purchase(db, quote_id)
        deposits = []
        if (
            initial["state"] == "quoted"
            and initial["approved"]
            and initial["mode"] == "live"
        ):
            deposits = [
                r[0]
                for r in db.execute(
                    "SELECT request FROM funding WHERE buyer=? AND mode='live' AND credited>0",
                    (initial["buyer"],),
                )
            ]
    for deposit in deposits:
        confirm_research_funding(deposit)
    now = int(time.time())
    with ledger() as db:
        row = purchase(db, quote_id)
        if max_cents < row["cents"]:
            raise ValueError("Price exceeds buyer cap")
        if row["mode"] != "live" or not row["approved"]:
            raise ValueError(
                "Hardware requires live funds and operator approval for this exact quote."
            )
        if row["state"] not in ("quoted", "dispatching"):
            return {
                "state": row["state"],
                "provider_job_id": row["job"],
                "quote_id": quote_id,
            }
        if row["state"] == "quoted":
            if (
                row["expires"] < now
                or balance(db, row["buyer"], "live")["available_cents"] < row["cents"]
            ):
                raise ValueError("Quote expired or balance insufficient.")
            bucket = os.environ.get("OO_BRAKET_BUCKET", "")
            if not bucket.startswith("amazon-braket-"):
                raise ValueError(
                    "Set an operator-owned us-west-1 Braket output bucket."
                )
            month = month_at(now)
            used = db.execute(
                """SELECT COALESCE(SUM(cents),0) FROM purchases
                               WHERE mode='live' AND month=? AND state!='quoted'""",
                (month,),
            ).fetchone()[0]
            if used + row["cents"] > 1000:
                raise ValueError("Operator pilot monthly QPU budget exhausted.")
            db.execute(
                "UPDATE purchases SET state='dispatching',bucket=?,month=?,started=? WHERE ref=?",
                (bucket, month, now, quote_id),
            )
            row = purchase(db, quote_id)
        elif now - row["started"] > 600 or month_at(now) != row["month"]:
            raise ValueError(
                "Unacknowledged submission needs operator reconciliation; funds remain held."
            )
    arn = send_task(row)
    with ledger() as db:
        db.execute(
            "UPDATE purchases SET state='submitted',job=? WHERE ref=? AND state='dispatching'",
            (arn, quote_id),
        )
        row = purchase(db, quote_id)
        if row["job"] != arn:
            raise ValueError("Provider job identity conflict")
        return {"state": row["state"], "provider_job_id": arn, "quote_id": quote_id}


def read_result(row, task):
    prefix = "oo-research/" + row["ref"] + "/"
    key = task["outputS3Directory"].rstrip("/") + "/results.json"
    if task["outputS3Bucket"] != row["bucket"] or not key.startswith(prefix):
        raise ValueError("Unexpected provider output location")
    raw = subprocess.run(
        [
            "aws",
            "s3",
            "cp",
            "s3://" + row["bucket"] + "/" + key,
            "-",
            "--region",
            "us-west-1",
            "--only-show-errors",
        ],
        capture_output=True,
        check=True,
        timeout=30,
    ).stdout
    data = json.loads(raw)
    packet = json.loads(row["packet"])
    qubits, _, shots = json.loads(row["circuit"])
    bits = data["measurements"]
    measured = data["measuredQubits"]
    metadata = data["taskMetadata"]
    if (
        metadata["id"] != row["job"]
        or metadata["deviceId"] != packet["deviceArn"]
        or len(measured) != qubits
        or any(type(index) is not int or index < 0 for index in measured)
        or len(set(measured)) != qubits
        or len(bits) != shots
        or any(
            len(sample) != qubits
            or any(type(b) is not int or b not in (0, 1) for b in sample)
            for sample in bits
        )
    ):
        raise ValueError("Returned data does not match the purchased circuit")
    return {
        "provider_job_id": row["job"],
        "device": packet["deviceArn"],
        "measurements": bits,
        "measured_qubits": data["measuredQubits"],
        "counts": dict(Counter("".join(map(str, b)) for b in bits)),
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "s3_key": key,
        "quote_id": row["ref"],
        "price_cents": row["cents"],
        "currency": "USD",
    }


def paid_rigetti_result(quote_id: str) -> dict:
    """Retrieve the physical job; settle the fixed price once on delivery or release the hold on terminal failure."""
    with ledger() as db:
        row = purchase(db, quote_id)
    if row["state"] == "completed":
        return json.loads(row["receipt"])
    if row["state"] != "submitted":
        return {"state": row["state"], "quote_id": quote_id}
    task = aws_json("braket", "get-quantum-task", "--quantum-task-arn", row["job"])
    if (
        task["quantumTaskArn"] != row["job"]
        or task["deviceArn"] != json.loads(row["packet"])["deviceArn"]
    ):
        raise ValueError("Provider task identity mismatch.")
    state = task["status"]
    if state in ("FAILED", "CANCELLED"):
        with ledger() as db:
            db.execute(
                "UPDATE purchases SET state=? WHERE ref=? AND state='submitted'",
                (state.lower(), quote_id),
            )
        return {"state": state.lower(), "quote_id": quote_id, "charged_cents": 0}
    if state != "COMPLETED":
        return {"state": state, "quote_id": quote_id, "provider_job_id": row["job"]}
    result = dict(state="completed", **read_result(row, task))
    with ledger() as db:
        db.execute(
            "UPDATE purchases SET receipt=?,state='completed' WHERE ref=? AND state='submitted'",
            (json.dumps(result), quote_id),
        )
        return json.loads(purchase(db, quote_id)["receipt"])


WALLET_TOOLS = (
    research_balance,
    fund_research,
    confirm_research_funding,
    quote_rigetti,
    book_rigetti,
    paid_rigetti_result,
)

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Approve one live research charge at the exact quoted price."
    )
    parser.add_argument("quote_id")
    parser.add_argument("price_cents", type=int)
    args = parser.parse_args()
    approve_quote(args.quote_id, args.price_cents)
    print("Approved one quote.")
