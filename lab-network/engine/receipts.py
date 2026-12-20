"""Hosted public cryptographic proof receipt store."""

from __future__ import annotations

import hmac
import json
import os
import re
from datetime import datetime, timezone
from typing import Any

from .config import EngineError, integer, string
from .db import now
from .verify_receipt import canonical_json, verify_receipt

MAX_RECEIPT_BYTES = 512 * 1024
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS published_receipts(
        receipt_sha256 TEXT PRIMARY KEY,
        org_id TEXT,
        endpoint_id TEXT NOT NULL,
        evidence_kind TEXT,
        claim_scope TEXT,
        created_at INTEGER NOT NULL,
        published_at INTEGER NOT NULL,
        controls_passed INTEGER NOT NULL,
        receipt_json TEXT NOT NULL,
        raw_payload_json TEXT
    )""",
    "CREATE INDEX IF NOT EXISTS published_receipts_recent ON published_receipts(published_at DESC)",
)


def _unwrap_receipt(
    receipt_or_payload: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Unwrap empirical_receipt from top-level or toorus call --json envelopes."""
    if not isinstance(receipt_or_payload, dict):
        raise EngineError(
            422,
            "invalid_empirical_receipt",
            detail="Receipt payload must be a JSON object.",
        )
    if (
        isinstance(receipt_or_payload.get("empirical_receipt"), dict)
        and "schema_version" not in receipt_or_payload
    ):
        return receipt_or_payload["empirical_receipt"], receipt_or_payload
    if isinstance(receipt_or_payload.get("result"), dict) and isinstance(
        receipt_or_payload["result"].get("empirical_receipt"), dict
    ):
        result_obj = receipt_or_payload["result"]
        return result_obj["empirical_receipt"], result_obj
    return receipt_or_payload, None


def _parse_created_at(value: Any, fallback: int) -> int:
    if isinstance(value, bool):
        return fallback
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str) and value.strip():
        raw = value.strip()
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(raw)
        except ValueError:
            return fallback
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return int(dt.timestamp())
    return fallback


def _controls_passed(receipt: dict[str, Any]) -> bool:
    controls = receipt.get("negative_controls", [])
    if not isinstance(controls, list):
        return False
    return all(
        not (isinstance(c, dict) and c.get("passed") is False) for c in controls
    )


def _serialize_bounded(obj: Any, label: str) -> str:
    try:
        serialized = canonical_json(obj)
    except (TypeError, ValueError) as exc:
        raise EngineError(
            422,
            "invalid_empirical_receipt",
            detail=f"Failed to serialize {label}: {exc}",
        ) from exc
    if len(serialized.encode("utf-8")) > MAX_RECEIPT_BYTES:
        raise EngineError(
            413,
            "receipt_too_large",
            max_bytes=MAX_RECEIPT_BYTES,
        )
    return serialized


def _resolve_public_origin(settings: Any) -> str:
    env_origin = (os.getenv("TOORUS_PUBLIC_ORIGIN") or "").strip().rstrip("/")
    configured = (getattr(settings, "public_origin", "") or "").strip().rstrip("/")
    if configured and configured not in {
        "http://127.0.0.1:8080",
        "http://localhost:8080",
    }:
        return configured
    if env_origin.startswith(("https://", "http://")):
        return env_origin
    return configured or "https://toorus.shunyaekam.com"


class PublishedReceipts:
    def __init__(self, db):
        self.db = db
        with self.db.transaction() as c:
            for statement in _SCHEMA:
                c.execute(statement)

    def _urls(self, sha: str) -> tuple[str, str]:
        origin = _resolve_public_origin(self.db.settings)
        return f"{origin}/r/{sha}", f"{origin}/api/receipts/{sha}"

    def publish(
        self,
        receipt_or_payload: dict[str, Any],
        *,
        org_id: str | None = None,
    ) -> dict[str, Any]:
        if org_id is not None:
            string(org_id, "org_id", 200)

        receipt, raw_payload = _unwrap_receipt(receipt_or_payload)
        receipt_json = _serialize_bounded(receipt, "receipt")
        raw_payload_json = (
            _serialize_bounded(raw_payload, "raw_payload")
            if raw_payload is not None
            else None
        )

        verification = verify_receipt(receipt)
        if not verification.get("verified"):
            raise EngineError(
                422,
                "invalid_empirical_receipt",
                detail=verification,
            )

        sha = receipt.get("receipt_sha256")
        if not isinstance(sha, str) or not _SHA256_RE.fullmatch(sha):
            raise EngineError(
                422,
                "invalid_empirical_receipt",
                detail="receipt_sha256 must be a 64-character lowercase hex digest.",
            )

        endpoint_id = receipt.get("endpoint_id")
        if not isinstance(endpoint_id, str) or not endpoint_id.strip():
            raise EngineError(
                422,
                "invalid_empirical_receipt",
                detail="endpoint_id must be a non-empty string.",
            )

        evidence_kind = (
            receipt.get("evidence_kind")
            if isinstance(receipt.get("evidence_kind"), str)
            else None
        )
        claim_scope = (
            receipt.get("claim_scope")
            if isinstance(receipt.get("claim_scope"), str)
            else None
        )
        published_at = now()
        created_at = _parse_created_at(receipt.get("created_at"), published_at)
        controls_ok = _controls_passed(receipt)

        with self.db.transaction() as c:
            c.execute(
                """INSERT OR IGNORE INTO published_receipts(
                    receipt_sha256, org_id, endpoint_id, evidence_kind,
                    claim_scope, created_at, published_at, controls_passed,
                    receipt_json, raw_payload_json
                ) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (
                    sha,
                    org_id,
                    endpoint_id,
                    evidence_kind,
                    claim_scope,
                    created_at,
                    published_at,
                    int(controls_ok),
                    receipt_json,
                    raw_payload_json,
                ),
            )
            row = c.execute(
                """SELECT endpoint_id, controls_passed, published_at
                   FROM published_receipts WHERE receipt_sha256=?""",
                (sha,),
            ).fetchone()

        proof_url, api_url = self._urls(sha)
        return {
            "receipt_sha256": sha,
            "proof_url": proof_url,
            "api_url": api_url,
            "endpoint_id": row["endpoint_id"],
            "verified": True,
            "controls_passed": bool(row["controls_passed"]),
            "published_at": row["published_at"],
        }

    def get(self, receipt_sha256: str) -> dict[str, Any]:
        if not isinstance(receipt_sha256, str) or not _SHA256_RE.fullmatch(
            receipt_sha256
        ):
            raise EngineError(404, "not_found")
        with self.db.read() as c:
            row = c.execute(
                """SELECT receipt_sha256, endpoint_id, evidence_kind, claim_scope,
                          created_at, published_at, controls_passed, receipt_json
                   FROM published_receipts WHERE receipt_sha256=?""",
                (receipt_sha256,),
            ).fetchone()
        if row is None:
            raise EngineError(404, "not_found")

        receipt = json.loads(row["receipt_json"])
        verification = verify_receipt(receipt)
        sha_matches = isinstance(receipt, dict) and hmac.compare_digest(
            str(receipt.get("receipt_sha256", "")), receipt_sha256
        )
        if not sha_matches:
            verification["verified"] = False
            verification["integrity_ok"] = False

        controls_ok = (
            _controls_passed(receipt)
            if isinstance(receipt, dict)
            else bool(row["controls_passed"])
        )
        proof_url, api_url = self._urls(receipt_sha256)
        return {
            "receipt_sha256": row["receipt_sha256"],
            "endpoint_id": row["endpoint_id"],
            "evidence_kind": row["evidence_kind"],
            "claim_scope": row["claim_scope"],
            "created_at": row["created_at"],
            "published_at": row["published_at"],
            "controls_passed": controls_ok,
            "proof_url": proof_url,
            "api_url": api_url,
            "receipt": receipt,
            "verification": verification,
        }

    def list_recent(self, limit: int = 20) -> list[dict[str, Any]]:
        lim = integer(limit, "limit", 1, 200)
        with self.db.read() as c:
            rows = c.execute(
                """SELECT receipt_sha256, endpoint_id, evidence_kind, claim_scope,
                          created_at, published_at, controls_passed
                   FROM published_receipts
                   ORDER BY published_at DESC, rowid DESC
                   LIMIT ?""",
                (lim,),
            ).fetchall()
        items = []
        for row in rows:
            sha = row["receipt_sha256"]
            proof_url, api_url = self._urls(sha)
            items.append(
                {
                    "receipt_sha256": sha,
                    "endpoint_id": row["endpoint_id"],
                    "evidence_kind": row["evidence_kind"],
                    "claim_scope": row["claim_scope"],
                    "created_at": row["created_at"],
                    "published_at": row["published_at"],
                    "controls_passed": bool(row["controls_passed"]),
                    "proof_url": proof_url,
                    "api_url": api_url,
                }
            )
        return items
