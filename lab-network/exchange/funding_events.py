"""Credit verified Checkout payments even when the buyer has closed the browser."""

import hashlib
import hmac
import json
import os
import time

from research_wallet import ledger, refresh_deposit
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import Response


def verified_event(raw, signature, secret):
    fields = [part.strip().partition("=") for part in signature.split(",")]
    stamps = [v for k, _, v in fields if k == "t"]
    if (
        len(stamps) != 1
        or not stamps[0].isdigit()
        or abs(time.time() - int(stamps[0])) > 300
    ):
        raise ValueError("Invalid signature time")
    expected = hmac.new(
        secret.encode(), stamps[0].encode() + b"." + raw, hashlib.sha256
    ).hexdigest()
    if not any(k == "v1" and hmac.compare_digest(v, expected) for k, _, v in fields):
        raise ValueError("Invalid signature")
    return json.loads(raw)


def process_event(event):
    mode = os.getenv("OO_BILLING_MODE", "test")
    if event["livemode"] != (mode == "live"):
        raise ValueError("Unexpected merchant mode")
    kind = event["type"]
    source = event["data"]["object"]
    with ledger() as db:
        if kind in (
            "checkout.session.completed",
            "checkout.session.async_payment_succeeded",
        ):
            row = db.execute(
                "SELECT * FROM funding WHERE mode=? AND ref=?",
                (mode, source.get("client_reference_id")),
            ).fetchone()
            if row and not row["session"]:
                raise RuntimeError("Checkout creation still pending")
            if row and row["session"] != source["id"]:
                raise ValueError("Session mismatch")
        elif kind in (
            "charge.refunded",
            "charge.dispute.created",
            "charge.dispute.closed",
        ):
            charge = source["id"] if kind == "charge.refunded" else source["charge"]
            row = db.execute(
                """SELECT funding.* FROM funding JOIN funding_charges USING(ref)
                WHERE funding_charges.mode=? AND charge=?""",
                (mode, charge),
            ).fetchone()
        else:
            return
    if row:
        refresh_deposit(row)


async def webhook(scope, receive, send):
    req = Request(scope, receive)
    secret = os.getenv("OO_STRIPE_WEBHOOK_SECRET", "")
    if req.method != "POST" or not secret:
        return await Response(status_code=404)(scope, receive, send)
    try:
        raw = bytearray()
        async for block in req.stream():
            if len(raw) + len(block) > 256000:
                raise ValueError("Oversized webhook")
            raw.extend(block)
        event = verified_event(
            bytes(raw), req.headers.get("stripe-signature", ""), secret
        )
    except (ValueError, TypeError, UnicodeError):
        return await Response(status_code=400)(scope, receive, send)
    try:
        await run_in_threadpool(process_event, event)
    except (KeyError, ValueError):
        return await Response(status_code=400)(scope, receive, send)
    # Transport or merchant errors should cause Stripe to redeliver.
    return await Response(status_code=204)(scope, receive, send)
