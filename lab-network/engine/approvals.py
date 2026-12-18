"""Signed, expiring single-use HITL spend approval sheets."""

import hashlib
import hmac
import math
import re
import secrets

from .config import EngineError, canonical, integer, string
from .db import now, one, uid, unpack

VALID_REASONS = frozenset(
    {"price_exceeds_cap", "safety_require_approval", "manual_review"}
)
VALID_DECISIONS = frozenset({"approve", "deny"})
_TOKEN_RE = re.compile(r"^apr1\.([1-9][0-9]{0,11})\.([0-9a-f]{32})\.([0-9a-f]{64})$")
_APPROVAL_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")

MAX_REQUEST_SUMMARY_BYTES = 16 * 1024
MAX_REQUEST_SUMMARY_DEPTH = 8

_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS spend_approvals(
        approval_id TEXT PRIMARY KEY,
        org_id TEXT NOT NULL REFERENCES orgs,
        agent_token_id TEXT,
        endpoint_id TEXT NOT NULL,
        supplier TEXT NOT NULL,
        amount_micro INTEGER NOT NULL CHECK(typeof(amount_micro)='integer' AND amount_micro>=0),
        cap_micro INTEGER CHECK(cap_micro IS NULL OR (typeof(cap_micro)='integer' AND cap_micro>=0)),
        reason TEXT NOT NULL CHECK(reason IN ('price_exceeds_cap','safety_require_approval','manual_review')),
        request_summary_json TEXT NOT NULL,
        eig_bits_per_usd REAL,
        status TEXT NOT NULL CHECK(status IN ('pending','approved','denied','expired')),
        created_at INTEGER NOT NULL,
        expires_at INTEGER NOT NULL,
        decided_at INTEGER,
        decided_by TEXT,
        token_hash TEXT NOT NULL,
        consumed_at INTEGER,
        consumed_ref TEXT
    )""",
    "CREATE INDEX IF NOT EXISTS spend_approvals_org ON spend_approvals(org_id, created_at DESC)",
)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _check_depth(obj, max_depth: int = MAX_REQUEST_SUMMARY_DEPTH) -> None:
    if max_depth < 0:
        raise EngineError(422, "request_summary_too_deep")
    if isinstance(obj, dict):
        for v in obj.values():
            _check_depth(v, max_depth - 1)
    elif isinstance(obj, list):
        for v in obj:
            _check_depth(v, max_depth - 1)


def _validate_eig(value):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise EngineError(422, "invalid_eig_bits_per_usd")
    result = float(value)
    if not math.isfinite(result) or result < 0:
        raise EngineError(422, "invalid_eig_bits_per_usd")
    return result


class Approvals:
    def __init__(self, db):
        self.db = db
        self._key = db.settings.key("spend-approval-v1")
        with self.db.transaction() as c:
            for statement in _SCHEMA:
                c.execute(statement)
            cols = {
                r["name"]
                for r in c.execute("PRAGMA table_info(spend_approvals)").fetchall()
            }
            if "consumed_at" not in cols:
                c.execute("ALTER TABLE spend_approvals ADD COLUMN consumed_at INTEGER")
            if "consumed_ref" not in cols:
                c.execute("ALTER TABLE spend_approvals ADD COLUMN consumed_ref TEXT")

    def _sign(
        self,
        approval_id: str,
        org_id: str,
        endpoint_id: str,
        supplier: str,
        amount_micro: int,
        cap_micro: int | None,
        reason: str,
        summary_sha256: str,
        expires_at: int,
        nonce: str,
    ) -> str:
        payload = canonical(
            [
                approval_id,
                org_id,
                endpoint_id,
                supplier,
                amount_micro,
                cap_micro,
                reason,
                summary_sha256,
                expires_at,
                nonce,
            ]
        ).encode()
        return hmac.digest(self._key, payload, "sha256").hex()

    def _issue_token(
        self,
        approval_id: str,
        org_id: str,
        endpoint_id: str,
        supplier: str,
        amount_micro: int,
        cap_micro: int | None,
        reason: str,
        summary_json: str,
        expires_at: int,
    ) -> str:
        nonce = secrets.token_hex(16)
        summary_sha = hashlib.sha256(summary_json.encode()).hexdigest()
        sig = self._sign(
            approval_id,
            org_id,
            endpoint_id,
            supplier,
            amount_micro,
            cap_micro,
            reason,
            summary_sha,
            expires_at,
            nonce,
        )
        return f"apr1.{expires_at}.{nonce}.{sig}"

    def _verify_token(self, row: dict, token: str) -> None:
        if not isinstance(token, str) or not token:
            raise EngineError(403, "missing_approval_token")
        match = _TOKEN_RE.fullmatch(token)
        if not match:
            raise EngineError(403, "invalid_approval_token")
        expires_from_token = int(match[1])
        nonce = match[2]
        provided_sig = match[3]
        summary_sha = hashlib.sha256(row["request_summary_json"].encode()).hexdigest()
        expected_sig = self._sign(
            row["approval_id"],
            row["org_id"],
            row["endpoint_id"],
            row["supplier"],
            row["amount_micro"],
            row["cap_micro"],
            row["reason"],
            summary_sha,
            expires_from_token,
            nonce,
        )
        sig_ok = hmac.compare_digest(expected_sig, provided_sig)
        exp_ok = expires_from_token == row["expires_at"]
        hash_ok = hmac.compare_digest(_hash_token(token), row["token_hash"])
        if not (sig_ok and exp_ok and hash_ok):
            raise EngineError(403, "invalid_approval_token")

    @staticmethod
    def _public(row: dict, current_time: int | None = None) -> dict:
        ts = now() if current_time is None else current_time
        status = row["status"]
        if status == "pending" and row["expires_at"] <= ts:
            status = "expired"
        data = unpack(row)
        return {
            "approval_id": data["approval_id"],
            "org_id": data["org_id"],
            "agent_token_id": data["agent_token_id"],
            "endpoint_id": data["endpoint_id"],
            "supplier": data["supplier"],
            "amount_micro": data["amount_micro"],
            "cap_micro": data["cap_micro"],
            "reason": data["reason"],
            "request_summary": data["request_summary"],
            "eig_bits_per_usd": data["eig_bits_per_usd"],
            "status": status,
            "created_at": data["created_at"],
            "expires_at": data["expires_at"],
            "decided_at": data["decided_at"],
            "decided_by": data["decided_by"],
            "consumed_at": data.get("consumed_at"),
            "consumed_ref": data.get("consumed_ref"),
        }

    def create_approval(
        self,
        org_id: str,
        endpoint_id: str,
        supplier: str,
        amount_micro: int,
        cap_micro: int | None = None,
        reason: str = "price_exceeds_cap",
        request_summary: dict | None = None,
        eig_bits_per_usd: float | None = None,
        agent_token_id: str | None = None,
        ttl_seconds: int = 900,
    ) -> dict:
        string(org_id, "org_id", 200)
        string(endpoint_id, "endpoint_id", 200)
        string(supplier, "supplier", 200)
        integer(amount_micro, "amount_micro", 0)
        if cap_micro is not None:
            integer(cap_micro, "cap_micro", 0)
        if reason not in VALID_REASONS:
            raise EngineError(422, "invalid_approval_reason", allowed=sorted(VALID_REASONS))
        if request_summary is None:
            summary = {}
        elif isinstance(request_summary, dict):
            _check_depth(request_summary)
            summary = request_summary
        else:
            raise EngineError(422, "invalid_request_summary")
        eig = _validate_eig(eig_bits_per_usd)
        if agent_token_id is not None:
            string(agent_token_id, "agent_token_id", 200)
        integer(ttl_seconds, "ttl_seconds", 1, 7 * 86400)

        summary_json = canonical(summary)
        if len(summary_json.encode("utf-8")) > MAX_REQUEST_SUMMARY_BYTES:
            raise EngineError(
                422,
                "request_summary_too_large",
                max_bytes=MAX_REQUEST_SUMMARY_BYTES,
            )

        approval_id = uid("apr")
        created_at = now()
        expires_at = created_at + ttl_seconds
        token = self._issue_token(
            approval_id,
            org_id,
            endpoint_id,
            supplier,
            amount_micro,
            cap_micro,
            reason,
            summary_json,
            expires_at,
        )
        token_hash = _hash_token(token)

        with self.db.transaction() as c:
            c.execute(
                """INSERT INTO spend_approvals(
                    approval_id, org_id, agent_token_id, endpoint_id, supplier,
                    amount_micro, cap_micro, reason, request_summary_json,
                    eig_bits_per_usd, status, created_at, expires_at,
                    decided_at, decided_by, token_hash, consumed_at, consumed_ref
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,NULL,?,NULL,NULL)""",
                (
                    approval_id,
                    org_id,
                    agent_token_id,
                    endpoint_id,
                    supplier,
                    amount_micro,
                    cap_micro,
                    reason,
                    summary_json,
                    eig,
                    "pending",
                    created_at,
                    expires_at,
                    token_hash,
                ),
            )
        approve_url = (
            f"{self.db.settings.public_origin}/approve/{approval_id}#token={token}"
        )
        return {
            "approval_id": approval_id,
            "approve_url": approve_url,
            "status": "pending",
            "expires_at": expires_at,
        }

    def inspect_approval(self, approval_id: str, token: str) -> dict:
        if not isinstance(token, str) or not token:
            raise EngineError(403, "missing_approval_token")
        if not isinstance(approval_id, str) or not _APPROVAL_ID_RE.fullmatch(
            approval_id
        ):
            raise EngineError(404, "not_found")
        ts = now()
        with self.db.read() as c:
            row = one(
                c,
                "SELECT * FROM spend_approvals WHERE approval_id=?",
                (approval_id,),
            )
        self._verify_token(row, token)
        if row["status"] == "pending" and row["expires_at"] <= ts:
            with self.db.transaction() as c:
                c.execute(
                    "UPDATE spend_approvals SET status='expired' WHERE approval_id=? AND status='pending'",
                    (approval_id,),
                )
            row["status"] = "expired"
        return self._public(row, ts)

    def decide_approval(
        self,
        approval_id: str,
        token: str,
        decision: str,
        actor: str = "human_owner",
        *,
        expected_org_id: str | None = None,
    ) -> dict:
        if not isinstance(token, str) or not token:
            raise EngineError(403, "missing_approval_token")
        if not isinstance(approval_id, str) or not _APPROVAL_ID_RE.fullmatch(
            approval_id
        ):
            raise EngineError(404, "not_found")
        if decision not in VALID_DECISIONS:
            raise EngineError(422, "invalid_decision", allowed=sorted(VALID_DECISIONS))
        string(actor, "actor", 200)
        new_status = "approved" if decision == "approve" else "denied"
        ts = now()
        expired_row = None

        with self.db.transaction() as c:
            row = one(
                c,
                "SELECT * FROM spend_approvals WHERE approval_id=?",
                (approval_id,),
            )
            if expected_org_id is not None and row["org_id"] != expected_org_id:
                raise EngineError(403, "org_mismatch")
            self._verify_token(row, token)
            if row["status"] in {"approved", "denied"}:
                raise EngineError(
                    409,
                    "approval_already_decided",
                    approval_id=approval_id,
                    approval_status=row["status"],
                    decided_at=row["decided_at"],
                )
            if row["status"] == "expired" or row["expires_at"] <= ts:
                if row["status"] == "pending":
                    c.execute(
                        "UPDATE spend_approvals SET status='expired' WHERE approval_id=? AND status='pending'",
                        (approval_id,),
                    )
                expired_row = row
            else:
                updated = c.execute(
                    """UPDATE spend_approvals
                       SET status=?, decided_at=?, decided_by=?
                       WHERE approval_id=? AND status='pending' AND expires_at>?""",
                    (new_status, ts, actor, approval_id, ts),
                )
                if updated.rowcount != 1:
                    latest = one(
                        c,
                        "SELECT * FROM spend_approvals WHERE approval_id=?",
                        (approval_id,),
                    )
                    if latest["status"] in {"approved", "denied"}:
                        raise EngineError(
                            409,
                            "approval_already_decided",
                            approval_id=approval_id,
                            approval_status=latest["status"],
                            decided_at=latest["decided_at"],
                        )
                    expired_row = latest
                else:
                    row = one(
                        c,
                        "SELECT * FROM spend_approvals WHERE approval_id=?",
                        (approval_id,),
                    )
        if expired_row is not None:
            raise EngineError(
                410,
                "approval_expired",
                approval_id=approval_id,
                approval_status="expired",
                expires_at=expired_row["expires_at"],
            )
        return self._public(row, ts)

    def consume_approved_for_order(
        self,
        conn,
        org_id: str,
        approval_id: str,
        quote_id: str,
        supplier_id: str,
        amount_micro: int,
        order_id: str,
    ) -> None:
        """Atomically verify and consume a human-approved spend sheet for a quote order."""
        if not isinstance(approval_id, str) or not _APPROVAL_ID_RE.fullmatch(
            approval_id
        ):
            raise EngineError(409, "invalid_approval")
        row = conn.execute(
            "SELECT * FROM spend_approvals WHERE approval_id=? AND org_id=?",
            (approval_id, org_id),
        ).fetchone()
        if not row:
            raise EngineError(409, "approval_not_found", approval_id=approval_id)
        data = unpack(row)
        if data["status"] != "approved":
            raise EngineError(
                409,
                "approval_not_approved",
                approval_id=approval_id,
                approval_status=data["status"],
            )
        if data.get("consumed_at") is not None:
            raise EngineError(409, "approval_already_consumed", approval_id=approval_id)
        summary = data.get("request_summary") or {}
        if (
            data["supplier"] != supplier_id
            or data["amount_micro"] < amount_micro
            or summary.get("quote_id") != quote_id
        ):
            raise EngineError(409, "approval_scope_mismatch", approval_id=approval_id)
        updated = conn.execute(
            """UPDATE spend_approvals
               SET consumed_at=?, consumed_ref=?
               WHERE approval_id=? AND org_id=? AND status='approved' AND consumed_at IS NULL""",
            (now(), order_id, approval_id, org_id),
        )
        if updated.rowcount != 1:
            raise EngineError(409, "approval_already_consumed", approval_id=approval_id)

    def list_approvals(
        self, org_id: str, limit: int = 50, offset: int = 0
    ) -> list[dict]:
        lim = integer(limit, "limit", 1, 200)
        off = integer(offset, "offset", 0)
        ts = now()
        with self.db.read() as c:
            items = c.execute(
                """SELECT * FROM spend_approvals
                   WHERE org_id=?
                   ORDER BY created_at DESC, rowid DESC
                   LIMIT ? OFFSET ?""",
                (org_id, lim, off),
            ).fetchall()
        return [self._public(dict(row), ts) for row in items]
