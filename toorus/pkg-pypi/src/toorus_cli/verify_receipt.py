"""Empirical Verification Contract engine for deterministic, tamper-evident receipts."""

from __future__ import annotations

import hashlib
import hmac
import inspect
import json
from collections.abc import Callable
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any

SCHEMA_VERSION = "toorus.empirical_receipt.v1"

REQUIRED_FIELDS = (
    "schema_version",
    "endpoint_id",
    "claim_scope",
    "claim_boundary",
    "evidence_kind",
    "created_at",
    "inputs",
    "outputs",
    "input_sha256",
    "output_sha256",
    "provider_refs",
    "negative_controls",
    "receipt_sha256",
)


def canonical_json(obj: Any) -> str:
    """Serialize any JSON-compatible value into deterministic canonical JSON."""
    return json.dumps(
        obj,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
        ensure_ascii=False,
    )


def sha256_canonical(obj: Any) -> str:
    """Compute SHA-256 hex digest of the canonical JSON representation of obj."""
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _default_claim_boundary(
    endpoint_id: str, claim_scope: str, evidence_kind: str
) -> dict[str, Any]:
    return {
        "verified": (
            f"Recorded inputs and outputs from {endpoint_id} within scope: "
            f"{claim_scope}."
        ),
        "unestablished": (
            "Does not by itself constitute physical confirmation, causal proof, "
            "or independent fresh instrument acquisition outside the recorded query scope."
        ),
        "evidence_kind": evidence_kind,
    }


def _normalize_boundary(
    claim_boundary: dict[str, Any] | str | None,
    endpoint_id: str,
    claim_scope: str,
    evidence_kind: str,
) -> dict[str, Any]:
    if claim_boundary is None:
        return _default_claim_boundary(endpoint_id, claim_scope, evidence_kind)
    if isinstance(claim_boundary, str):
        default = _default_claim_boundary(endpoint_id, claim_scope, evidence_kind)
        return {**default, "verified": claim_boundary}
    if isinstance(claim_boundary, dict):
        default = _default_claim_boundary(endpoint_id, claim_scope, evidence_kind)
        return {**default, **deepcopy(claim_boundary)}
    raise TypeError("claim_boundary must be a dict, str, or None")


def build_receipt(
    endpoint_id: str,
    claim_scope: str,
    inputs: Any,
    outputs: Any,
    *,
    provider_refs: list[dict[str, Any]] | None = None,
    negative_controls: list[dict[str, Any]] | None = None,
    evidence_kind: str = "archive",
    replay_command: str | None = None,
    claim_boundary: dict[str, Any] | str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build a self-contained, tamper-evident empirical verification receipt."""
    if not isinstance(endpoint_id, str) or not endpoint_id.strip():
        raise ValueError("endpoint_id must be a non-empty string")
    if not isinstance(claim_scope, str) or not claim_scope.strip():
        raise ValueError("claim_scope must be a non-empty string")

    inputs_copy = deepcopy(inputs)
    outputs_copy = deepcopy(outputs)
    input_digest = sha256_canonical(inputs_copy)
    output_digest = sha256_canonical(outputs_copy)

    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "endpoint_id": endpoint_id,
        "claim_scope": claim_scope,
        "claim_boundary": _normalize_boundary(
            claim_boundary, endpoint_id, claim_scope, evidence_kind
        ),
        "evidence_kind": evidence_kind,
        "created_at": created_at or _utc_now_iso(),
        "inputs": inputs_copy,
        "outputs": outputs_copy,
        "input_sha256": input_digest,
        "output_sha256": output_digest,
        "provider_refs": deepcopy(list(provider_refs or [])),
        "negative_controls": deepcopy(list(negative_controls or [])),
        "replay_command": (
            replay_command
            if replay_command is not None
            else f"toorus call {endpoint_id}"
        ),
    }
    body["receipt_sha256"] = sha256_canonical(body)
    return body


def _summarize_negative_controls(controls: Any) -> dict[str, Any]:
    if not isinstance(controls, list):
        return {"valid": False, "total": 0, "passed": 0, "failed": 0, "unknown": 1}
    passed = 0
    failed = 0
    unknown = 0
    for item in controls:
        if isinstance(item, dict) and isinstance(item.get("passed"), bool):
            if item["passed"]:
                passed += 1
            else:
                failed += 1
        else:
            unknown += 1
    return {
        "valid": unknown == 0,
        "total": len(controls),
        "passed": passed,
        "failed": failed,
        "unknown": unknown,
    }


def _invoke_live_replay(
    live_replay: Callable[..., Any], receipt: dict[str, Any]
) -> Any:
    sig = inspect.signature(live_replay)
    positional = [
        p
        for p in sig.parameters.values()
        if p.kind
        in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
        )
    ]
    has_varargs = any(
        p.kind == inspect.Parameter.VAR_POSITIONAL for p in sig.parameters.values()
    )
    if len(positional) == 0 and not has_varargs:
        return live_replay()
    if len(positional) == 1 and not has_varargs:
        return live_replay(receipt)
    return live_replay(receipt["endpoint_id"], receipt["inputs"])


def _extract_replayed_output(result: Any) -> Any:
    if hasattr(result, "state") and hasattr(result, "payload"):
        if result.state != "completed":
            raise RuntimeError(f"Replay execution returned state={result.state!r}")
        payload = result.payload
    else:
        payload = result
    if (
        isinstance(payload, dict)
        and payload.get("schema_version") == SCHEMA_VERSION
        and "outputs" in payload
    ):
        return payload["outputs"]
    if (
        isinstance(payload, dict)
        and isinstance(payload.get("empirical_receipt"), dict)
        and payload["empirical_receipt"].get("schema_version") == SCHEMA_VERSION
        and "outputs" in payload["empirical_receipt"]
    ):
        return payload["empirical_receipt"]["outputs"]
    return payload


def _diff_top_level(expected: Any, actual: Any) -> dict[str, Any]:
    if not isinstance(expected, dict) or not isinstance(actual, dict):
        return {"expected_type": type(expected).__name__, "actual_type": type(actual).__name__}
    expected_keys = set(expected)
    actual_keys = set(actual)
    changed = sorted(
        key
        for key in expected_keys & actual_keys
        if canonical_json(expected[key]) != canonical_json(actual[key])
    )
    return {
        "added_keys": sorted(actual_keys - expected_keys),
        "removed_keys": sorted(expected_keys - actual_keys),
        "changed_keys": changed,
    }


def verify_receipt(
    receipt: dict[str, Any],
    *,
    live_replay: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Verify schema, cryptographic integrity, negative controls, and optional live replay."""
    checks: list[dict[str, Any]] = []

    if not isinstance(receipt, dict):
        checks.append(
            {
                "name": "receipt_type",
                "passed": False,
                "detail": "Receipt must be a JSON object.",
            }
        )
        return {
            "verified": False,
            "integrity_ok": False,
            "replay_status": "not_run",
            "checks": checks,
            "negative_controls": {"total": 0, "passed": 0, "failed": 0},
            "claim_scope": None,
            "claim_boundary": None,
            "receipt_sha256": None,
        }

    schema_ok = receipt.get("schema_version") == SCHEMA_VERSION
    checks.append(
        {
            "name": "schema_version",
            "passed": schema_ok,
            "expected": SCHEMA_VERSION,
            "actual": receipt.get("schema_version"),
        }
    )

    missing = [field for field in REQUIRED_FIELDS if field not in receipt]
    fields_ok = len(missing) == 0
    checks.append(
        {
            "name": "required_fields",
            "passed": fields_ok,
            "missing": missing,
        }
    )

    input_hash_ok = False
    output_hash_ok = False
    receipt_hash_ok = False

    if fields_ok:
        try:
            computed_input = sha256_canonical(receipt["inputs"])
            recorded_input = str(receipt["input_sha256"])
            input_hash_ok = hmac.compare_digest(computed_input, recorded_input)
            checks.append(
                {
                    "name": "input_sha256",
                    "passed": input_hash_ok,
                    "expected": recorded_input,
                    "actual": computed_input,
                }
            )
        except (TypeError, ValueError) as exc:
            checks.append(
                {"name": "input_sha256", "passed": False, "error": str(exc)}
            )

        try:
            computed_output = sha256_canonical(receipt["outputs"])
            recorded_output = str(receipt["output_sha256"])
            output_hash_ok = hmac.compare_digest(computed_output, recorded_output)
            checks.append(
                {
                    "name": "output_sha256",
                    "passed": output_hash_ok,
                    "expected": recorded_output,
                    "actual": computed_output,
                }
            )
        except (TypeError, ValueError) as exc:
            checks.append(
                {"name": "output_sha256", "passed": False, "error": str(exc)}
            )

        try:
            unsigned = {
                key: value
                for key, value in receipt.items()
                if key != "receipt_sha256"
            }
            computed_receipt = sha256_canonical(unsigned)
            recorded_receipt = str(receipt["receipt_sha256"])
            receipt_hash_ok = hmac.compare_digest(
                computed_receipt, recorded_receipt
            )
            checks.append(
                {
                    "name": "receipt_sha256",
                    "passed": receipt_hash_ok,
                    "expected": recorded_receipt,
                    "actual": computed_receipt,
                }
            )
        except (TypeError, ValueError) as exc:
            checks.append(
                {"name": "receipt_sha256", "passed": False, "error": str(exc)}
            )

    controls_summary = _summarize_negative_controls(receipt.get("negative_controls"))
    checks.append(
        {
            "name": "negative_controls",
            "passed": controls_summary["valid"] and controls_summary["failed"] == 0,
            "total": controls_summary["total"],
            "passed_count": controls_summary["passed"],
            "failed_count": controls_summary["failed"],
        }
    )

    integrity_ok = (
        schema_ok
        and fields_ok
        and input_hash_ok
        and output_hash_ok
        and receipt_hash_ok
    )

    replay_status = "not_run"
    if live_replay is not None:
        if not fields_ok:
            replay_status = "error"
            checks.append(
                {
                    "name": "live_replay",
                    "passed": False,
                    "detail": "Cannot replay receipt with missing required fields.",
                }
            )
        else:
            try:
                raw_replay = _invoke_live_replay(live_replay, receipt)
                replayed_output = _extract_replayed_output(raw_replay)
                replayed_sha = sha256_canonical(replayed_output)
                recorded_output = str(receipt["output_sha256"])
                if hmac.compare_digest(replayed_sha, recorded_output):
                    replay_status = "matched"
                    checks.append(
                        {
                            "name": "live_replay",
                            "passed": True,
                            "replayed_output_sha256": replayed_sha,
                        }
                    )
                else:
                    replay_status = "drifted"
                    checks.append(
                        {
                            "name": "live_replay",
                            "passed": False,
                            "expected_output_sha256": recorded_output,
                            "replayed_output_sha256": replayed_sha,
                            "diff": _diff_top_level(
                                receipt["outputs"], replayed_output
                            ),
                        }
                    )
            except Exception as exc:  # noqa: BLE001
                replay_status = "error"
                checks.append(
                    {
                        "name": "live_replay",
                        "passed": False,
                        "error": f"{type(exc).__name__}: {exc}",
                    }
                )

    verified = integrity_ok and replay_status in {"not_run", "matched"}

    return {
        "verified": verified,
        "integrity_ok": integrity_ok,
        "replay_status": replay_status,
        "checks": checks,
        "negative_controls": {
            "total": controls_summary["total"],
            "passed": controls_summary["passed"],
            "failed": controls_summary["failed"],
        },
        "claim_scope": receipt.get("claim_scope"),
        "claim_boundary": receipt.get("claim_boundary"),
        "receipt_sha256": receipt.get("receipt_sha256"),
    }
