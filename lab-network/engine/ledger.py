"""Wallet journal and the Stripe boundaries. Amounts are integer millionths of USD."""

import hashlib
import hmac
import json
import re
from contextlib import nullcontext

import httpx

from .auth import authorize
from .config import EngineError, integer, string
from .db import now, one, uid


class Ledger:
    def __init__(self, db):
        self.db = db

    def balance(self, org_id):
        with self.db.read() as c:
            return self._balance(c, org_id)

    def wallet(self, org_id):
        with self.db.read() as c:
            return {
                **self._balance(c, org_id),
                "entries": [
                    dict(row)
                    for row in c.execute(
                        """SELECT entry_id,kind,amount_micro,ref,created_at FROM ledger_entries
                           WHERE org_id=? ORDER BY entry_id DESC LIMIT 50""",
                        (org_id,),
                    )
                ],
            }

    def _balance(self, c, org_id):
        amounts = dict(
            c.execute(
                "SELECT kind,sum(amount_micro) FROM ledger_entries WHERE org_id=? GROUP BY kind",
                (org_id,),
            )
        )
        deposit, hold, release, debit, refund = (
            amounts.get(k, 0) for k in ("deposit", "hold", "release", "debit", "refund")
        )
        held = hold - release - debit
        return {
            "currency": "USD",
            "mode": self.db.settings.billing_mode,
            "deposited_micro": deposit,
            "held_micro": held,
            "spent_micro": debit,
            "refunded_micro": refund,
            "available_micro": deposit - held - debit + refund,
        }

    @staticmethod
    def _entry(c, org, kind, amount, ref, token=None):
        integer(amount, "amount_micro")
        string(ref, "reference", 256)
        key = kind + ":" + ref
        old = c.execute(
            "SELECT * FROM ledger_entries WHERE org_id=? AND idempotency_key=?",
            (org, key),
        ).fetchone()
        if old:
            if (amount, token) != (old["amount_micro"], old["token_id"]):
                raise EngineError(409, "ledger_conflict")
            return old["entry_id"]
        return c.execute(
            "INSERT INTO ledger_entries(org_id,kind,amount_micro,ref,token_id,idempotency_key,created_at) VALUES(?,?,?,?,?,?,?)",
            (org, kind, amount, ref, token, key, now()),
        ).lastrowid

    def credit_deposit(self, org_id, amount_micro, ref):
        with self.db.transaction() as c:
            return self._entry(c, org_id, "deposit", amount_micro, ref)

    def payment_error(self, code, **details):
        origin = self.db.settings.public_origin
        challenge = {
            "currency": "USD",
            "unit": "micro_usd",
            "checkout": origin + "/topup",
            "next_action": "raise_route_max_cost"
            if code == "route_max_cost"
            else "fund_wallet",
        }
        for protocol, url, header, proof in (
            (
                "x402",
                self.db.settings.x402_topup_url,
                "PAYMENT-REQUIRED",
                "PAYMENT-SIGNATURE",
            ),
            (
                "mpp",
                self.db.settings.mpp_topup_url,
                "WWW-Authenticate",
                "Authorization",
            ),
        ):
            challenge[protocol] = {
                "available": bool(url),
                "challenge_header": header,
                "credential_header": proof,
            }
            if url:
                challenge[protocol]["challenge_url"] = url
        return EngineError(
            402, code, topup_url=origin + "/pay", payment_challenge=challenge, **details
        )

    def reserve_hold(self, org_id, amount_micro, ref, token_id=None, tool=None):
        integer(amount_micro, "amount_micro")
        with self.db.transaction() as c:
            if c.execute(
                "SELECT 1 FROM ledger_entries WHERE org_id=? AND ref=? AND kind='hold'",
                (org_id, ref),
            ).fetchone():
                return self._entry(c, org_id, "hold", amount_micro, ref, token_id)
            if token_id:
                authorize(c, org_id, token_id, tool, amount_micro)
            available = self.balance(org_id)["available_micro"]
            if amount_micro > available:
                raise self.payment_error(
                    "insufficient_balance",
                    available_micro=available,
                    required_micro=amount_micro,
                )
            return self._entry(c, org_id, "hold", amount_micro, ref, token_id)

    def settle_hold(self, org_id, ref, actual_micro):
        integer(actual_micro, "actual_micro")
        with self.db.transaction() as c:
            hold = one(
                c,
                "SELECT * FROM ledger_entries WHERE org_id=? AND ref=? AND kind='hold'",
                (org_id, ref),
            )
            debit = c.execute(
                "SELECT * FROM ledger_entries WHERE org_id=? AND ref=? AND kind='debit'",
                (org_id, ref),
            ).fetchone()
            if debit:
                return self._entry(
                    c, org_id, "debit", actual_micro, ref, hold["token_id"]
                )
            if (
                actual_micro > hold["amount_micro"]
                or c.execute(
                    "SELECT 1 FROM ledger_entries WHERE org_id=? AND ref=? AND kind='release'",
                    (org_id, ref),
                ).fetchone()
            ):
                raise EngineError(409, "invalid_settlement")
            self._entry(
                c,
                org_id,
                "release",
                hold["amount_micro"] - actual_micro,
                ref,
                hold["token_id"],
            )
            return self._entry(c, org_id, "debit", actual_micro, ref, hold["token_id"])

    def release_hold(self, org_id, ref):
        with self.db.transaction() as c:
            hold = one(
                c,
                "SELECT * FROM ledger_entries WHERE org_id=? AND ref=? AND kind='hold'",
                (org_id, ref),
            )
            return self._entry(
                c, org_id, "release", hold["amount_micro"], ref, hold["token_id"]
            )

    def refund(self, org_id, ref, amount_micro):
        with self.db.transaction() as c:
            debit = one(
                c,
                "SELECT * FROM ledger_entries WHERE org_id=? AND ref=? AND kind='debit'",
                (org_id, ref),
            )
            if integer(amount_micro, "amount_micro") > debit["amount_micro"]:
                raise EngineError(409, "refund_exceeds_charge")
            return self._entry(
                c, org_id, "refund", amount_micro, ref, debit["token_id"]
            )

    def record_supplier_payout(
        self, org_id, supplier_id, ref, amount_micro, charged_micro, charge_ref=None
    ):
        with self.db.transaction() as c:
            origin = charge_ref or ref
            debit = one(
                c,
                "SELECT entry_id,amount_micro FROM ledger_entries WHERE org_id=? AND ref=? AND kind='debit'",
                (org_id, origin),
            )
            refunded = c.execute(
                "SELECT coalesce(sum(amount_micro),0) FROM ledger_entries WHERE org_id=? AND ref=? AND kind='refund'",
                (org_id, origin),
            ).fetchone()[0]
            if debit["amount_micro"] - refunded != charged_micro:
                raise EngineError(409, "payout_charge_mismatch")
            if integer(amount_micro, "payout_micro") > integer(
                charged_micro, "charge_micro"
            ):
                raise EngineError(409, "invalid_payout")
            self._entry(c, org_id, "payout", amount_micro, ref)
            self._entry(c, org_id, "platform_fee", charged_micro - amount_micro, ref)
            c.execute(
                "INSERT INTO payouts(ref,supplier_id,amount_micro,debit_id) VALUES(?,?,?,?) ON CONFLICT(ref) DO NOTHING",
                (ref, supplier_id, amount_micro, debit["entry_id"]),
            )
            row = one(c, "SELECT * FROM payouts WHERE ref=?", (ref,))
            if (
                row["supplier_id"] != supplier_id
                or row["amount_micro"] != amount_micro
                or row["debit_id"] != debit["entry_id"]
            ):
                raise EngineError(409, "payout_conflict")
            return row


class StripeClient:
    def __init__(self, db, transport=None, client=None):
        self.db = db
        self.settings = db.settings
        self.transport = transport
        self.client = client

    def _post(self, path, data, key):
        mode = self.settings.billing_mode
        if not self.settings.stripe_key.startswith((f"sk_{mode}_", f"rk_{mode}_")):
            raise EngineError(503, "stripe_unconfigured")
        headers = {
            "Authorization": "Bearer " + self.settings.stripe_key,
            "Idempotency-Key": key,
        }
        session = (
            nullcontext(self.client)
            if self.client is not None
            else httpx.Client(transport=self.transport, timeout=15)
        )
        with session as client:
            try:
                response = client.post(
                    "https://api.stripe.com/v1/" + path, data=data, headers=headers
                )
                response.raise_for_status()
                return response.json()
            except (httpx.HTTPError, ValueError) as exc:
                raise EngineError(502, "stripe_unavailable") from exc

    def checkout(self, org_id, amount_micro, key, return_to="/pay"):
        integer(amount_micro, "amount_micro", 500000, 99999999 * 10000)
        if amount_micro % 10000:
            raise EngineError(422, "whole_cents_required")
        if return_to not in ("/pay", "/console"):
            raise EngineError(422, "invalid_checkout_return")
        string(key, "idempotency_key", 200)
        with self.db.transaction() as c:
            c.execute(
                "INSERT INTO checkout(ref,org_id,amount_micro,key,created_at) VALUES(?,?,?,?,?) ON CONFLICT(org_id,key) DO NOTHING",
                (uid("fund"), org_id, amount_micro, key, now()),
            )
            row = one(
                c, "SELECT * FROM checkout WHERE org_id=? AND key=?", (org_id, key)
            )
        if row["amount_micro"] != amount_micro:
            raise EngineError(409, "idempotency_conflict")
        if not row["session"]:
            if now() - row["created_at"] > 23 * 3600:
                raise EngineError(409, "reconciliation_required")
            url = self.settings.public_origin + return_to
            session = self._post(
                "checkout/sessions",
                {
                    "mode": "payment",
                    "success_url": url,
                    "cancel_url": url,
                    "client_reference_id": row["ref"],
                    "line_items[0][quantity]": "1",
                    "line_items[0][price_data][currency]": "usd",
                    "line_items[0][price_data][unit_amount]": str(
                        amount_micro // 10000
                    ),
                    "line_items[0][price_data][product_data][name]": "Toorus research credit",
                },
                row["ref"],
            )
            if (
                not re.fullmatch(r"cs_[A-Za-z0-9_]+", session.get("id", ""))
                or session.get("livemode") is not (self.settings.billing_mode == "live")
                or not session.get("url")
            ):
                raise EngineError(502, "invalid_stripe_session")
            with self.db.transaction() as c:
                c.execute(
                    "UPDATE checkout SET session=?,url=? WHERE ref=?",
                    (session["id"], session["url"], row["ref"]),
                )
                row = one(c, "SELECT * FROM checkout WHERE ref=?", (row["ref"],))
        return {
            "funding_id": row["ref"],
            "session_id": row["session"],
            "checkout_url": row["url"],
            "amount_micro": amount_micro,
        }

    def webhook(self, payload, signature):
        parts = [x.strip().partition("=") for x in signature.split(",")]
        ts = next((v for k, _, v in parts if k == "t"), "")
        secret = self.settings.stripe_webhook_secret
        if (
            not secret
            or not re.fullmatch("[0-9]{1,12}", ts)
            or abs(now() - int(ts)) > 300
        ):
            raise EngineError(400, "invalid_signature")
        expected = hmac.new(
            secret.encode(), ts.encode() + b"." + payload, hashlib.sha256
        ).hexdigest()
        if not any(
            k == "v1" and hmac.compare_digest(v.encode(), expected.encode())
            for k, _, v in parts
        ):
            raise EngineError(400, "invalid_signature")
        event = json.loads(payload)
        if event["type"] not in {
            "checkout.session.completed",
            "checkout.session.async_payment_succeeded",
        }:
            return {"received": True}
        s = event["data"]["object"]
        with self.db.transaction() as c:
            row = one(
                c,
                "SELECT * FROM checkout WHERE ref=? AND session=?",
                (s["client_reference_id"], s["id"]),
            )
            if (
                s["mode"] != "payment"
                or s["currency"] != "usd"
                or integer(s["amount_total"], "amount_total") * 10000
                != row["amount_micro"]
                or s["livemode"] is not (self.settings.billing_mode == "live")
            ):
                raise EngineError(400, "stripe_terms_mismatch")
            if s["payment_status"] == "paid" and s["status"] == "complete":
                c.execute(
                    "INSERT INTO stripe_events VALUES(?,?) ON CONFLICT(event_id) DO NOTHING",
                    (event["id"], s["id"]),
                )
                if (
                    one(
                        c,
                        "SELECT session FROM stripe_events WHERE event_id=?",
                        (event["id"],),
                    )["session"]
                    != s["id"]
                ):
                    raise EngineError(409, "stripe_event_conflict")
                Ledger(self.db).credit_deposit(
                    row["org_id"], row["amount_micro"], row["ref"]
                )
        return {"received": True}

    def transfer(self, ref):
        """Pay whole cents across this supplier's accrued micro-USD payables, FIFO.

        Fractional cents remain payable. One durable in-flight batch per supplier
        keeps retries on the original Stripe key, including after process death.
        """
        with self.db.transaction() as c:
            row = one(
                c,
                "SELECT p.*,s.stripe_account FROM payouts p JOIN suppliers s USING(supplier_id) WHERE ref=?",
                (ref,),
            )
            if row["paid_micro"] == row["amount_micro"]:
                return {"transfer_id": row["transfer"]}
            if not row["stripe_account"]:
                raise EngineError(409, "supplier_account_required")
            supplier = row["supplier_id"]
            batch = c.execute(
                "SELECT * FROM payout_batches WHERE supplier_id=? AND transfer IS NULL",
                (supplier,),
            ).fetchone()
            if batch is None:
                due = list(
                    c.execute(
                        """SELECT ref,amount_micro-paid_micro AS due FROM payouts
                    WHERE supplier_id=? AND paid_micro<amount_micro AND NOT EXISTS
                    (SELECT 1 FROM orders WHERE order_id=payouts.ref AND state IN ('disputed','refunded'))
                    ORDER BY rowid""",
                        (supplier,),
                    )
                )
                amount = sum(item["due"] for item in due) // 10000 * 10000
                if not amount:
                    return {
                        "transfer_id": None,
                        "state": "accruing",
                        "pending_micro": row["amount_micro"] - row["paid_micro"],
                    }
                bid = uid("payout")
                c.execute(
                    "INSERT INTO payout_batches VALUES(?,?,?,?,?,NULL)",
                    (bid, supplier, row["stripe_account"], amount, now()),
                )
                remaining = amount
                for item in due:
                    allocated = min(item["due"], remaining)
                    c.execute(
                        "INSERT INTO payout_parts VALUES(?,?,?)",
                        (bid, item["ref"], allocated),
                    )
                    remaining -= allocated
                    if not remaining:
                        break
                batch = one(c, "SELECT * FROM payout_batches WHERE batch_id=?", (bid,))
            if now() - batch["started_at"] > 23 * 3600:
                raise EngineError(
                    409, "reconciliation_required", batch_id=batch["batch_id"]
                )
        obj = self._post(
            "transfers",
            {
                "amount": str(batch["amount_micro"] // 10000),
                "currency": "usd",
                "destination": batch["destination"],
                "transfer_group": batch["batch_id"],
            },
            batch["batch_id"],
        )
        if (
            not re.fullmatch("tr_[a-zA-Z0-9]+", obj.get("id", ""))
            or obj.get("amount") != batch["amount_micro"] // 10000
            or obj.get("currency") != "usd"
            or obj.get("destination") != batch["destination"]
        ):
            raise EngineError(502, "invalid_transfer")
        with self.db.transaction() as c:
            if c.execute(
                "UPDATE payout_batches SET transfer=? WHERE batch_id=? AND transfer IS NULL",
                (obj["id"], batch["batch_id"]),
            ).rowcount:
                for part in c.execute(
                    "SELECT * FROM payout_parts WHERE batch_id=?", (batch["batch_id"],)
                ):
                    c.execute(
                        "UPDATE payouts SET transfer=?,paid_micro=paid_micro+? WHERE ref=?",
                        (obj["id"], part["amount_micro"], part["ref"]),
                    )
            elif (
                one(
                    c,
                    "SELECT transfer FROM payout_batches WHERE batch_id=?",
                    (batch["batch_id"],),
                )["transfer"]
                != obj["id"]
            ):
                raise EngineError(409, "transfer_identity_conflict")
        return {"transfer_id": obj["id"]}
