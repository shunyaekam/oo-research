"""Binding offers, supplier inbox, custody events and tenant-scoped raw artifacts."""

import csv
import hashlib
import hmac
import io
import json
import math
import os
import re
import smtplib
import ssl
import tempfile
from email.message import EmailMessage
from functools import partial
from pathlib import Path
from urllib.parse import urlencode

import httpx
import jsonschema

from .campaigns import Campaigns
from .config import (
    EngineError,
    canonical,
    digest,
    integer,
    mailbox,
    string,
    validate_schema,
)
from .db import now, one, uid, unpack
from .ledger import Ledger
from .safety import SafetyGate

_TRANSITIONS = {
    "reserved": {"dispatching"},
    "dispatching": {"accepted"},
    "accepted": {"sourcing_sample", "awaiting_sample", "running"},
    "sourcing_sample": {"in_transit", "received"},
    "awaiting_sample": {"in_transit"},
    "in_transit": {"received"},
    "received": {"running"},
}


def _event(c, order_id, state, details):
    c.execute("UPDATE orders SET state=? WHERE order_id=?", (state, order_id))
    c.execute(
        "INSERT INTO order_events(order_id,state,details_json,created_at) VALUES(?,?,?,?)",
        (order_id, state, canonical(details), now()),
    )


def _deliverables(spec):
    if not isinstance(spec, dict) or spec.get("format") not in {"csv", "json"}:
        raise EngineError(422, "invalid_deliverables")
    if spec["format"] == "csv":
        for key in ("columns", "numeric_columns"):
            cols = spec.get(key, [])
            if (
                not isinstance(cols, list)
                or not all(isinstance(x, str) and x for x in cols)
                or len(set(cols)) != len(cols)
            ):
                raise EngineError(422, "invalid_columns", field=key)
        integer(spec.get("min_rows", 1), "min_rows", 1)
        if "schema" in spec:
            raise EngineError(422, "json_schema_requires_json_format")
    elif "schema" in spec:
        validate_schema(spec["schema"])


class Orders:
    def __init__(self, db, stripe_client=None, approvals=None):
        self.db = db
        self.ledger = Ledger(db)
        self.safety = SafetyGate(db)
        self.stripe = stripe_client
        self.approvals = approvals
        self.root = db.settings.data_dir / "artifacts"
        self.root.mkdir(mode=0o700, exist_ok=True)
        self._key = db.settings.key("artifact-v1")
        self._supplier_key = db.settings.key("supplier-rfq-v1")

    def _supplier_signature(self, rfq_id, expires):
        return hmac.digest(
            self._supplier_key, canonical([rfq_id, expires]).encode(), "sha256"
        ).hex()

    def supplier_magic_link(self, rfq_id):
        expires = now() + 7 * 86400
        token = f"rfq1.{expires}.{self._supplier_signature(rfq_id, expires)}"
        return (
            self.db.settings.public_origin
            + "/supplier?"
            + urlencode({"rfq": rfq_id, "token": token})
        )

    def verify_supplier_token(self, rfq_id, token):
        match = re.fullmatch(r"rfq1\.([1-9][0-9]{0,11})\.([0-9a-f]{64})", token)
        if match:
            expires = int(match[1])
            if (
                hmac.compare_digest(self._supplier_signature(rfq_id, expires), match[2])
                and expires > now()
            ):
                return
        raise EngineError(401, "invalid_supplier_link")

    def _queue_email(self, c, rfq, recipient):
        rid = rfq["rfq_id"]
        request = rfq["request"]
        link = self.supplier_magic_link(rid)
        protocol = request.get("protocol") or request.get("description") or request
        target = (
            request.get("target_deliverable")
            or request.get("deliverables")
            or request.get("deliverable")
        )

        def display(value):
            return (
                value
                if isinstance(value, str)
                else json.dumps(value, indent=2, ensure_ascii=False)
            )

        email = {
            "from": self.db.settings.mail_from,
            "to": [recipient],
            "subject": f"Lab quote requested for {rid}",
            "text": (
                f"Please review this lab request and submit a binding quote.\n\n"
                f"Protocol\n{display(protocol)}\n\n"
                f"Target deliverable\n{display(target or 'Please specify the deliverable in your quote.')}\n\n"
                f"Specification SHA-256\n{rfq['request_hash']}\n\n"
                f"Review the complete request and quote here:\n{link}\n\n"
                "This private link grants access to this request and its order for seven days."
            ),
        }
        c.execute(
            """INSERT INTO outbound_emails(rfq_id,email_json,magic_link,delivery_status,created_at)
               VALUES(?,?,?,'queued_outbox',?)""",
            (rid, canonical(email), link, now()),
        )
        self.db.after_commit(partial(self.dispatch_email, rid))

    def dispatch_email(self, rfq_id):
        settings = self.db.settings
        with self.db.transaction() as c:
            row = unpack(
                one(c, "SELECT * FROM outbound_emails WHERE rfq_id=?", (rfq_id,))
            )
            started = now()
            interrupted = (
                row["delivery_status"] == "sending"
                and row["attempted_at"] < started - 600
            )
            if (
                (row["delivery_status"] != "queued_outbox" and not interrupted)
                or settings.billing_mode != "live"
                or not (settings.resend_api_key or settings.smtp_host)
            ):
                return {"delivery_status": row["delivery_status"]}
            c.execute(
                "UPDATE outbound_emails SET delivery_status='sending',attempted_at=? WHERE rfq_id=?",
                (started, rfq_id),
            )
        email = row["email"]
        error = None
        try:
            if settings.resend_api_key:
                response = httpx.post(
                    "https://api.resend.com/emails",
                    json=email,
                    timeout=15,
                    headers={
                        "Authorization": f"Bearer {settings.resend_api_key}",
                        "Idempotency-Key": rfq_id,
                    },
                )
                response.raise_for_status()
            else:
                message = EmailMessage()
                message["From"], message["To"], message["Subject"] = (
                    email["from"],
                    email["to"][0],
                    email["subject"],
                )
                message.set_content(email["text"])
                with smtplib.SMTP(
                    settings.smtp_host, settings.smtp_port, timeout=15
                ) as smtp:
                    smtp.starttls(context=ssl.create_default_context())
                    if settings.smtp_user:
                        smtp.login(settings.smtp_user, settings.smtp_pass)
                    smtp.send_message(message)
            status = "sent"
        except (httpx.HTTPError, OSError, smtplib.SMTPException) as exc:
            status, error = "queued_outbox", type(exc).__name__
        with self.db.transaction() as c:
            c.execute(
                "UPDATE outbound_emails SET delivery_status=?,last_error=? WHERE rfq_id=? AND attempted_at=?",
                (status, error, rfq_id, started),
            )
        return {"delivery_status": status}

    def create_rfq(self, org_id, supplier_id, request, lab_email=None):
        if not isinstance(request, dict) or not request:
            raise EngineError(422, "invalid_request")
        if lab_email is not None:
            if "lab_email" in request and request["lab_email"] != lab_email:
                raise EngineError(422, "ambiguous_lab_email")
            request = {**request, "lab_email": lab_email}
        recipient = request.get("lab_email")
        if recipient is not None:
            mailbox(recipient, "lab_email")
            if isinstance(supplier_id, list) and len(supplier_id) != 1:
                raise EngineError(422, "ambiguous_lab_email")
            if supplier_id is None:
                with self.db.read() as c:
                    matches = c.execute(
                        "SELECT supplier_id FROM suppliers WHERE email=? AND supplier_id NOT GLOB 'mail_*' LIMIT 2",
                        (recipient,),
                    ).fetchall()
                if len(matches) > 1:
                    raise EngineError(422, "specify_supplier_id")
                if matches:
                    supplier_id = matches[0]["supplier_id"]
        # A buyer can invite a mailbox, but cannot designate its owner as a
        # representative of an unrelated registered supplier.
        invitation = supplier_id is None and recipient is not None
        if invitation:
            supplier_id = "mail_" + digest(recipient)
        targets = supplier_id if isinstance(supplier_id, list) else [supplier_id]
        if (
            not targets
            or len(targets) > 100
            or not all(isinstance(t, str) and t for t in targets)
            or len(targets) != len(set(targets))
        ):
            raise EngineError(422, "invalid_rfq_recipients")
        scopes = [{"supplier_id": target, "request": request} for target in targets]
        reviews = [self.safety.require(org_id, scope) for scope in scopes]
        group = uid("req")
        responses = []
        with self.db.transaction() as c:
            if invitation:
                # A mailbox invitation has no account-wide login or payout destination.
                c.execute(
                    """INSERT INTO suppliers(supplier_id,name,email,token_sha256,capabilities_json)
                             VALUES(?,?,?,?,'[]') ON CONFLICT(supplier_id) DO NOTHING""",
                    (supplier_id, recipient, recipient, "disabled:" + supplier_id),
                )
            for scope, review in zip(scopes, reviews):
                target = scope["supplier_id"]
                supplier = unpack(
                    one(
                        c,
                        "SELECT capabilities_json,email FROM suppliers WHERE supplier_id=? AND active=1",
                        (target,),
                    )
                )
                if (
                    not target.startswith("mail_")
                    and request.get("capability")
                    and request["capability"] not in supplier["capabilities"]
                ):
                    raise EngineError(422, "incompatible_supplier")
                rid = uid("rfq")
                c.execute(
                    "INSERT INTO rfqs VALUES(?,?,?,?,?,?,?)",
                    (
                        rid,
                        org_id,
                        target,
                        canonical(request),
                        digest(scope),
                        group,
                        review["review_id"],
                    ),
                )
                responses.append(
                    unpack(one(c, "SELECT * FROM rfqs WHERE rfq_id=?", (rid,)))
                )
                if recipient and supplier["email"] != recipient:
                    raise EngineError(422, "supplier_email_mismatch")
                if supplier["email"] or recipient:
                    self._queue_email(c, responses[-1], supplier["email"] or recipient)
        return (
            {"request_id": group, "rfqs": responses}
            if isinstance(supplier_id, list)
            else responses[0]
        )

    def submit_quote(
        self,
        supplier_id,
        rfq_id,
        request_hash,
        price_micro,
        payout_micro,
        expires_at,
        deliverables,
        sample_policy,
        **terms,
    ):
        integer(price_micro, "price_micro")
        integer(payout_micro, "payout_micro", 0, price_micro)
        integer(expires_at, "expires_at", now() + 1)
        if (
            sample_policy
            not in {"stocked", "supplier_sourced", "buyer_supplied", "digital"}
            or not isinstance(deliverables, dict)
            or deliverables.get("format") not in {"json", "csv"}
        ):
            raise EngineError(422, "invalid_quote_terms")
        _deliverables(deliverables)
        integer(terms.get("cancel_fee_micro", 0), "cancel_fee_micro", 0, price_micro)
        terms.update(deliverables=deliverables, sample_policy=sample_policy)
        with self.db.transaction() as c:
            rfq = one(
                c,
                "SELECT * FROM rfqs WHERE rfq_id=? AND supplier_id=?",
                (rfq_id, supplier_id),
            )
            if rfq["request_hash"] != request_hash:
                raise EngineError(409, "request_version_mismatch")
            qid = uid("quote")
            c.execute(
                "INSERT INTO quotes VALUES(?,?,?,?,?,?,?)",
                (
                    qid,
                    rfq_id,
                    request_hash,
                    price_micro,
                    payout_micro,
                    expires_at,
                    canonical(terms),
                ),
            )
            return unpack(one(c, "SELECT * FROM quotes WHERE quote_id=?", (qid,)))

    def place_order(
        self,
        org_id,
        quote_id,
        max_total_micro,
        token_id=None,
        campaign_id=None,
        approval_id=None,
    ):
        integer(max_total_micro, "max_total_micro")
        with self.db.read() as c:
            q = unpack(
                one(
                    c,
                    """SELECT q.*,r.org_id,r.supplier_id,r.request_id,r.request_json FROM quotes q JOIN rfqs r USING(rfq_id)
                            WHERE q.quote_id=? AND org_id=?""",
                    (quote_id, org_id),
                )
            )
        self.safety.require(
            org_id,
            {
                "request": q["request"],
                "terms": q["terms"],
                "supplier_id": q["supplier_id"],
            },
        )
        needs_approval = False
        with self.db.transaction() as c:
            previous = c.execute(
                "SELECT orders.* FROM orders JOIN rfqs USING(rfq_id) WHERE request_id=?",
                (q["request_id"],),
            ).fetchone()
            if previous:
                if (
                    previous["quote_id"] != quote_id
                    or (previous["price_micro"] > max_total_micro and not approval_id)
                ):
                    raise EngineError(409, "rfq_already_booked")
                return self.get_order(org_id, previous["order_id"])
            if q["expires_at"] <= now():
                raise EngineError(409, "quote_expired")
            oid = uid("ord")
            if q["price_micro"] > max_total_micro:
                if approval_id and self.approvals is not None:
                    self.approvals.consume_approved_for_order(
                        c,
                        org_id,
                        approval_id,
                        quote_id,
                        q["supplier_id"],
                        q["price_micro"],
                        oid,
                    )
                else:
                    needs_approval = True
            if not needs_approval:
                Campaigns(self.db).reserve(org_id, campaign_id, oid, q["price_micro"])
                self.ledger.reserve_hold(
                    org_id, q["price_micro"], oid, token_id, "place_order"
                )
                c.execute(
                    """INSERT INTO orders VALUES(?,?,?,?,?,NULL,?,?,?,?,?,NULL,?)""",
                    (
                        oid,
                        org_id,
                        q["supplier_id"],
                        q["rfq_id"],
                        quote_id,
                        oid,
                        q["price_micro"],
                        q["payout_micro"],
                        canonical(q["terms"]),
                        "quoted",
                        now(),
                    ),
                )
                for state in ("quoted", "reserved", "dispatching"):
                    _event(c, oid, state, {"quote_id": quote_id})
                return self.get_order(org_id, oid)
        if self.approvals is not None:
            sheet = self.approvals.create_approval(
                org_id=org_id,
                endpoint_id="place_order",
                supplier=q["supplier_id"],
                amount_micro=q["price_micro"],
                cap_micro=max_total_micro,
                reason="price_exceeds_cap",
                request_summary={
                    "quote_id": quote_id,
                    "rfq_id": q["rfq_id"],
                    "price_micro": q["price_micro"],
                    "max_total_micro": max_total_micro,
                },
                agent_token_id=token_id,
            )
            raise EngineError(
                409,
                "price_exceeds_cap",
                approval_id=sheet["approval_id"],
                approve_url=sheet["approve_url"],
                expires_at=sheet["expires_at"],
            )
        raise EngineError(409, "price_exceeds_cap")

    def get_order(self, org_id, order_id):
        with self.db.read() as c:
            row = unpack(
                one(
                    c,
                    "SELECT * FROM orders WHERE org_id=? AND order_id=?",
                    (org_id, order_id),
                )
            )
            row["acquisition_id"] = row["slot_id"] or order_id
            row["events"] = [
                unpack(r)
                for r in c.execute(
                    "SELECT * FROM order_events WHERE order_id=? ORDER BY event_id",
                    (order_id,),
                )
            ]
            return row

    def advance_order_state(self, supplier_id, order_id, state, details=None):
        details = details or {}
        if not isinstance(details, dict):
            raise EngineError(422, "invalid_custody_details")
        with self.db.transaction() as c:
            row = unpack(
                one(
                    c,
                    "SELECT * FROM orders WHERE supplier_id=? AND order_id=?",
                    (supplier_id, order_id),
                )
            )
            if state not in _TRANSITIONS.get(row["state"], set()):
                raise EngineError(409, "invalid_transition", current=row["state"])
            policy = row["terms"]["sample_policy"]
            if (
                row["state"] == "accepted"
                and state
                != {
                    "digital": "running",
                    "buyer_supplied": "awaiting_sample",
                    "stocked": "sourcing_sample",
                    "supplier_sourced": "sourcing_sample",
                }[policy]
            ):
                raise EngineError(409, "sample_policy_mismatch")
            if state == "in_transit":
                string(details.get("tracking_number"), "tracking_number")
            if state == "received":
                string(details.get("lot_id"), "lot_id")
            for participant in self._participants(c, row):
                _event(c, participant["order_id"], state, details)
            return self.get_order(row["org_id"], order_id)

    @staticmethod
    def _participants(c, row):
        if not row["slot_id"]:
            return [row]
        return [
            unpack(r)
            for r in c.execute(
                "SELECT * FROM orders WHERE slot_id=? AND state=? ORDER BY order_id",
                (row["slot_id"], row["state"]),
            )
        ]

    @staticmethod
    def _qc(raw, expected):
        try:
            content = raw.decode("utf-8-sig")
            if expected["format"] == "json":
                value = json.loads(
                    content,
                    parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)),
                )
                if "schema" in expected:
                    jsonschema.Draft202012Validator(expected["schema"]).validate(value)
            else:
                rows = csv.reader(io.StringIO(content, newline=""), strict=True)
                header = next(rows)
                if (
                    not header
                    or len(header) != len(set(header))
                    or any(not x for x in header)
                    or not set(expected.get("columns", [])) <= set(header)
                ):
                    raise ValueError("CSV header")
                numeric = [
                    header.index(name) for name in expected.get("numeric_columns", [])
                ]
                count = 0
                for row in rows:
                    if len(row) != len(header):
                        raise ValueError("CSV shape")
                    if any(not math.isfinite(float(row[i])) for i in numeric):
                        raise ValueError("CSV numeric value")
                    count += 1
                if count < integer(expected.get("min_rows", 1), "min_rows", 1):
                    raise ValueError("CSV row count")
        except (
            ValueError,
            csv.Error,
            StopIteration,
            jsonschema.ValidationError,
        ) as exc:
            raise EngineError(422, "artifact_qc_failed") from exc

    def deliver_order(self, supplier_id, order_id, raw, filename, metadata=None):
        string(filename, "filename", 255)
        if (
            Path(filename).name != filename
            or not isinstance(raw, bytes)
            or not 0 < len(raw) <= 32 * 1024 * 1024
        ):
            raise EngineError(422, "invalid_artifact")
        with self.db.read() as c:
            row = unpack(
                one(
                    c,
                    "SELECT * FROM orders WHERE supplier_id=? AND order_id=?",
                    (supplier_id, order_id),
                )
            )
        sha = hashlib.sha256(raw).hexdigest()
        if row["state"] == "settled" and row["artifact_sha256"] == sha:
            previous = self.get_result(row["org_id"], order_id)
            delivered = next(
                e for e in previous["order"]["events"] if e["state"] == "delivered"
            )
            if previous["artifact"]["filename"] != filename or delivered["details"][
                "metadata"
            ] != (metadata or {}):
                raise EngineError(409, "delivery_conflict")
            return previous
        if row["state"] != "running":
            raise EngineError(409, "order_not_running")
        expected = row["terms"]["deliverables"]
        self._qc(raw, expected)
        with tempfile.NamedTemporaryFile(dir=self.root, delete=False) as f:
            tmp = Path(f.name)
            try:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
                try:
                    os.link(tmp, self.root / sha)
                except FileExistsError:
                    if (
                        hashlib.sha256((self.root / sha).read_bytes()).hexdigest()
                        != sha
                    ):
                        raise EngineError(500, "artifact_integrity_failure")
            finally:
                tmp.unlink(missing_ok=True)
        with self.db.transaction() as c:
            current = one(
                c,
                "SELECT state,artifact_sha256 FROM orders WHERE order_id=?",
                (order_id,),
            )
            if current["state"] == "settled" and current["artifact_sha256"] == sha:
                return self.get_result(row["org_id"], order_id)
            if current["state"] != "running":
                raise EngineError(409, "order_not_running")
            mime = {"csv": "text/csv", "json": "application/json"}[expected["format"]]
            participants = self._participants(c, row)
            for purchase in participants:
                oid = purchase["order_id"]
                c.execute(
                    "INSERT INTO artifacts VALUES(?,?,?,?,?)",
                    (oid, sha, filename, mime, len(raw)),
                )
                c.execute(
                    "UPDATE orders SET artifact_sha256=? WHERE order_id=?", (sha, oid)
                )
                _event(c, oid, "delivered", {"sha256": sha, "metadata": metadata or {}})
                _event(c, oid, "qc_passed", {"deliverables": expected})
                self.ledger.settle_hold(
                    purchase["org_id"], purchase["hold_ref"], purchase["price_micro"]
                )
                self.ledger.record_supplier_payout(
                    purchase["org_id"],
                    supplier_id,
                    oid,
                    purchase["payout_micro"],
                    purchase["price_micro"],
                    charge_ref=purchase["hold_ref"],
                )
                _event(c, oid, "settled", {"charged_micro": purchase["price_micro"]})
        if self.stripe and self.db.settings.stripe_key:
            for purchase in participants:
                if purchase["payout_micro"]:
                    try:
                        self.stripe.transfer(purchase["order_id"])
                    except EngineError:
                        # The durable payable stays visible to operator reconciliation.
                        continue
        return self.get_result(row["org_id"], order_id)

    def cancel_order(self, org_id, order_id, reason):
        string(reason, "reason")
        with self.db.transaction() as c:
            row = unpack(
                one(
                    c,
                    "SELECT * FROM orders WHERE org_id=? AND order_id=?",
                    (org_id, order_id),
                )
            )
            if row["state"] not in {"dispatching", "reserved"}:
                raise EngineError(409, "cancellation_unavailable")
            fee = row["terms"].get("cancel_fee_micro", 0)
            if row["slot_id"]:
                self.ledger.refund(org_id, row["hold_ref"], row["price_micro"] - fee)
            else:
                self.ledger.settle_hold(org_id, row["hold_ref"], fee)
            if fee:
                self.ledger.record_supplier_payout(
                    org_id,
                    row["supplier_id"],
                    order_id,
                    fee,
                    fee,
                    charge_ref=row["hold_ref"],
                )
                c.execute(
                    "UPDATE campaign_commitments SET amount_micro=? WHERE ref=?",
                    (fee, order_id),
                )
            else:
                c.execute("DELETE FROM campaign_commitments WHERE ref=?", (order_id,))
            _event(c, order_id, "cancelled", {"reason": reason, "fee_micro": fee})
            return self.get_order(org_id, order_id)

    def decline(self, supplier_id, order_id, reason):
        string(reason, "reason")
        with self.db.transaction() as c:
            row = one(
                c,
                "SELECT * FROM orders WHERE order_id=? AND supplier_id=?",
                (order_id, supplier_id),
            )
            if row["state"] not in _TRANSITIONS and row["state"] != "running":
                raise EngineError(409, "order_closed")
            for participant in self._participants(c, row):
                if participant["slot_id"]:
                    self.ledger.refund(
                        participant["org_id"],
                        participant["hold_ref"],
                        participant["price_micro"],
                    )
                else:
                    self.ledger.release_hold(
                        participant["org_id"], participant["hold_ref"]
                    )
                c.execute(
                    "DELETE FROM campaign_commitments WHERE ref=?",
                    (participant["order_id"],),
                )
                _event(c, participant["order_id"], "failed", {"reason": reason})
            return {"state": "failed", "order_id": order_id}

    def dispute_order(self, org_id, order_id, reason):
        with self.db.transaction() as c:
            row = one(
                c,
                "SELECT state FROM orders WHERE order_id=? AND org_id=?",
                (order_id, org_id),
            )
            if row["state"] != "settled":
                raise EngineError(409, "order_not_settled")
            _event(c, order_id, "disputed", {"reason": string(reason, "reason")})
            return self.get_order(org_id, order_id)

    def refund_order(self, order_id, amount_micro, reason):
        with self.db.transaction() as c:
            row = one(
                c,
                "SELECT * FROM orders WHERE order_id=? AND state='disputed'",
                (order_id,),
            )
            self.ledger.refund(row["org_id"], row["hold_ref"], amount_micro)
            _event(
                c,
                order_id,
                "refunded",
                {"amount_micro": amount_micro, "reason": string(reason, "reason")},
            )
            return self.get_order(row["org_id"], order_id)

    def _signature(self, org, order, sha, expires):
        return hmac.digest(
            self._key, canonical([org, order, sha, expires]).encode(), "sha256"
        ).hex()

    def get_result(self, org_id, order_id):
        with self.db.read() as c:
            order = self.get_order(org_id, order_id)
            a = one(c, "SELECT * FROM artifacts WHERE order_id=?", (order_id,))
            acquisition = (
                unpack(one(c, "SELECT * FROM rfqs WHERE rfq_id=?", (order["rfq_id"],)))
                if order["rfq_id"]
                else {"slot_id": order["slot_id"], "terms": order["terms"]}
            )
            quote = (
                unpack(
                    one(
                        c, "SELECT * FROM quotes WHERE quote_id=?", (order["quote_id"],)
                    )
                )
                if order["quote_id"]
                else None
            )
            payout = one(
                c,
                "SELECT amount_micro,paid_micro,amount_micro-paid_micro AS pending_micro,transfer FROM payouts WHERE ref=?",
                (order_id,),
            )
        exp = now() + 300
        query = urlencode(
            {
                "org": org_id,
                "order": order_id,
                "expires": exp,
                "signature": self._signature(org_id, order_id, a["sha256"], exp),
            }
        )
        return {
            "order": order,
            "acquisition": acquisition,
            "quote": quote,
            "payout": payout,
            "artifact": {
                **a,
                "url": self.db.settings.public_origin
                + "/artifacts/"
                + a["sha256"]
                + "?"
                + query,
            },
        }

    def download(self, sha, org, order, expires, signature):
        if not now() < expires <= now() + 300 or not hmac.compare_digest(
            signature.encode(), self._signature(org, order, sha, expires).encode()
        ):
            raise EngineError(403, "invalid_artifact_signature")
        with self.db.read() as c:
            row = one(
                c,
                "SELECT a.* FROM artifacts a JOIN orders o USING(order_id) WHERE sha256=? AND org_id=? AND order_id=?",
                (sha, org, order),
            )
        return self.root / row["sha256"], row["media_type"], row["filename"]
