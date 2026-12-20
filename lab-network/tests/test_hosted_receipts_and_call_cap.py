"""Tests for hosted public cryptographic proof receipts and /call/ spend-cap HITL gating."""

import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))


def _extract_fragment_token(approve_url: str) -> str:
    parts = urlsplit(approve_url)
    assert not parts.query, "Approval token must never appear in query string"
    assert parts.fragment.startswith("token=")
    return parse_qs(parts.fragment)["token"][0]


class _PaidAdapter:
    id = "quantum_lab"

    def __init__(self):
        self.calls = []

    def catalog_entries(self):
        return [
            {
                "id": "quantum.expensive",
                "capability": "quantum_run",
                "provider": self.id,
                "kind": "instrument",
                "mode": "metered",
                "price_micro": 500_000,
                "input_schema": {"type": "object"},
                "metadata": {"evidence_kind": "instrument"},
            },
            {
                "id": "quantum.other",
                "capability": "quantum_run",
                "provider": self.id,
                "kind": "instrument",
                "mode": "metered",
                "price_micro": 500_000,
                "input_schema": {"type": "object"},
                "metadata": {"evidence_kind": "instrument"},
            },
        ]

    def execute(self, endpoint_id, params, context):
        from engine import AdapterResult

        self.calls.append((endpoint_id, dict(params), context.call_id))
        return AdapterResult({"ok": True, "endpoint": endpoint_id, "echo": params})

    def poll(self, provider_ref, context):
        raise NotImplementedError


def _make_receipt(**overrides):
    from engine.verify_receipt import build_receipt

    defaults = {
        "endpoint_id": "materials.bandgap",
        "claim_scope": "MP-149 silicon bandgap lookup",
        "inputs": {"material_id": "mp-149", "nested": {"z": 1, "a": 2}},
        "outputs": {"band_gap_ev": 1.12, "note": "Si — α"},
        "provider_refs": [{"provider": "materials_project", "ref": "mp-149"}],
        "negative_controls": [{"name": "null_id_check", "passed": True}],
        "evidence_kind": "archive",
        "created_at": "2026-12-19T12:00:00Z",
    }
    defaults.update(overrides)
    return build_receipt(**defaults)


def test_published_receipts_lifecycle_and_integrity(tmp_path):
    from engine import Database, EngineError, Settings
    from engine.receipts import MAX_RECEIPT_BYTES, PublishedReceipts

    settings = Settings(data_dir=tmp_path, public_origin="https://toorus.test")
    db = Database(settings)
    with db.read() as c:
        initial_version = c.execute("PRAGMA user_version").fetchone()[0]

    store = PublishedReceipts(db)
    # Idempotent init must not bump PRAGMA user_version.
    PublishedReceipts(db)
    with db.read() as c:
        after_version = c.execute("PRAGMA user_version").fetchone()[0]
    assert after_version == initial_version

    # 1. Direct publish + live read verification.
    receipt = _make_receipt()
    pub = store.publish(receipt, org_id="org_test")
    sha = receipt["receipt_sha256"]
    assert pub["receipt_sha256"] == sha
    assert pub["proof_url"] == f"https://toorus.test/r/{sha}"
    assert pub["api_url"] == f"https://toorus.test/api/receipts/{sha}"
    assert pub["endpoint_id"] == "materials.bandgap"
    assert pub["verified"] is True
    assert pub["controls_passed"] is True
    assert isinstance(pub["published_at"], int)

    # 2. Idempotent re-publish keeps original published_at and single row.
    time.sleep(0.01)
    pub_again = store.publish(receipt, org_id="org_other")
    assert pub_again["published_at"] == pub["published_at"]
    assert pub_again["receipt_sha256"] == sha
    with db.read() as c:
        count = c.execute("SELECT count(*) FROM published_receipts").fetchone()[0]
    assert count == 1

    # 3. Get returns live verification and never leaks org_id.
    fetched = store.get(sha)
    assert fetched["receipt_sha256"] == sha
    assert fetched["receipt"] == receipt
    assert fetched["verification"]["verified"] is True
    assert fetched["verification"]["integrity_ok"] is True
    assert fetched["controls_passed"] is True
    assert fetched["proof_url"] == pub["proof_url"]
    assert fetched["published_at"] == pub["published_at"]
    assert "org_id" not in fetched

    # 4. Auto-unwrap top-level {"empirical_receipt": ...}.
    r_top = _make_receipt(claim_scope="top-level wrap test")
    pub_top = store.publish({"empirical_receipt": r_top, "call_id": "call_123"})
    assert pub_top["receipt_sha256"] == r_top["receipt_sha256"]
    assert pub_top["verified"] is True

    # 5. Auto-unwrap toorus call --json {"result": {"empirical_receipt": ...}}.
    r_call = _make_receipt(claim_scope="call json wrap test")
    pub_call = store.publish(
        {"ok": True, "result": {"empirical_receipt": r_call, "data": {"x": 1}}}
    )
    assert pub_call["receipt_sha256"] == r_call["receipt_sha256"]
    assert pub_call["verified"] is True

    # 6. Failed negative control keeps integrity verified=True, controls_passed=False.
    r_fail_ctrl = _make_receipt(
        claim_scope="negative control failure",
        negative_controls=[{"name": "shuffled_labels", "passed": False}],
    )
    pub_fail_ctrl = store.publish(r_fail_ctrl)
    assert pub_fail_ctrl["verified"] is True
    assert pub_fail_ctrl["controls_passed"] is False
    fetched_fail = store.get(r_fail_ctrl["receipt_sha256"])
    assert fetched_fail["verification"]["verified"] is True
    assert fetched_fail["controls_passed"] is False

    # 7. Reject tampered receipt (422 invalid_empirical_receipt).
    tampered = dict(receipt)
    tampered["outputs"] = {"band_gap_ev": 9.99}
    with pytest.raises(EngineError) as exc_tamper:
        store.publish(tampered)
    assert exc_tamper.value.status == 422
    assert exc_tamper.value.body["error"] == "invalid_empirical_receipt"

    # 8. Reject oversized payload (> 512 KB -> 413 receipt_too_large).
    huge = _make_receipt(outputs={"blob": "x" * (MAX_RECEIPT_BYTES + 1024)})
    with pytest.raises(EngineError) as exc_big:
        store.publish(huge)
    assert exc_big.value.status == 413
    assert exc_big.value.body["error"] == "receipt_too_large"

    # 9. Invalid / missing SHA-256 on get() -> 404 not_found.
    for bad in ("not-a-sha", sha.upper(), sha[:-1], "0" * 64):
        with pytest.raises(EngineError) as exc_nf:
            store.get(bad)
        assert exc_nf.value.status == 404
        assert exc_nf.value.body["error"] == "not_found"

    # 10. list_recent returns summary cards with no raw JSON blobs or org_id.
    recent = store.list_recent(limit=3)
    assert len(recent) == 3
    for item in recent:
        assert "receipt_json" not in item
        assert "raw_payload_json" not in item
        assert "org_id" not in item
        assert item["proof_url"].startswith("https://toorus.test/r/")

    # 11. Direct DB tampering is detected live on get().
    with db.transaction() as c:
        c.execute(
            "UPDATE published_receipts SET receipt_json=? WHERE receipt_sha256=?",
            (c.execute(
                "SELECT receipt_json FROM published_receipts WHERE receipt_sha256=?",
                (sha,),
            ).fetchone()[0].replace("1.12", "9.99"), sha),
        )
    corrupted = store.get(sha)
    assert corrupted["verification"]["verified"] is False
    assert corrupted["verification"]["integrity_ok"] is False


def test_receipt_web_strict_csp_and_node_syntax():
    approve_html = (LAB / "engine/web/approve.html").read_text(encoding="utf-8")
    receipt_html = (LAB / "engine/web/receipt.html").read_text(encoding="utf-8")
    receipt_js = (LAB / "engine/web/receipt.js").read_text(encoding="utf-8")

    csp_re = re.compile(
        r'<meta\s+http-equiv="Content-Security-Policy"\s+content="([^"]+)">'
    )
    expected_csp = csp_re.search(approve_html).group(1)
    actual_csp = csp_re.search(receipt_html).group(1)
    assert actual_csp == expected_csp

    # Zero inline scripts, inline styles, or inline event handlers.
    assert not re.search(r"<script(?![^>]*\bsrc=)", receipt_html, re.IGNORECASE)
    assert "<style" not in receipt_html.lower()
    assert not re.search(r'\sstyle\s*=', receipt_html, re.IGNORECASE)
    assert not re.search(r'\son[a-z]+\s*=', receipt_html, re.IGNORECASE)
    assert 'href="/web/portal.css"' in receipt_html
    assert 'src="/web/receipt.js"' in receipt_html

    # Strict DOM safety: no innerHTML / outerHTML / insertAdjacentHTML / document.write.
    for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
        assert forbidden not in receipt_js
    assert "crypto.subtle.digest" in receipt_js
    assert "Verified in browser (SHA-256 match)" in receipt_js

    node = shutil.which("node")
    if node:
        proc = subprocess.run(
            [node, "--check", str(LAB / "engine/web/receipt.js")],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr or proc.stdout


def test_receipt_js_canonical_sha256_matches_python():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    import json

    receipt = _make_receipt(
        inputs={"b": [3, 2, 1], "a": {"z": True, "m": None, "k": "αβγ"}},
        outputs={"score": 0.75, "items": [{"d": 1, "c": 2}]},
    )
    script = (
        "const r = JSON.parse(process.argv[1]);\n"
        "const {crypto} = globalThis;\n"
        "function canonicalize(v) {\n"
        "  if (v === null || typeof v !== 'object') return JSON.stringify(v);\n"
        "  if (Array.isArray(v)) return '[' + v.map(canonicalize).join(',') + ']';\n"
        "  const keys = Object.keys(v).sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));\n"
        "  return '{' + keys.map(k => JSON.stringify(k) + ':' + canonicalize(v[k])).join(',') + '}';\n"
        "}\n"
        "async function sha(s) {\n"
        "  const d = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s));\n"
        "  return Array.from(new Uint8Array(d), b => b.toString(16).padStart(2, '0')).join('');\n"
        "}\n"
        "(async () => {\n"
        "  const u = {...r}; delete u.receipt_sha256;\n"
        "  console.log(await sha(canonicalize(u)));\n"
        "})();\n"
    )
    proc = subprocess.run(
        [node, "-e", script, json.dumps(receipt, ensure_ascii=False)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert proc.stdout.strip() == receipt["receipt_sha256"]


def test_call_route_max_cost_stages_and_consumes_single_use_approval(tmp_path):
    from engine import Auth, CatalogRegistry, Database, EngineError, Ledger, Settings
    from engine.approvals import Approvals
    from engine.catalog import ExecutionEngine

    settings = Settings(data_dir=tmp_path, public_origin="https://toorus.test")
    db = Database(settings)
    adapter = _PaidAdapter()
    registry = CatalogRegistry(db, [adapter])
    approvals = Approvals(db)
    auth = Auth(db)
    ledger = Ledger(db)

    org_a = auth.register("Org A")
    org_b = auth.register("Org B")
    ledger.credit_deposit(org_a["org_id"], 2_000_000, "dep_a")
    ledger.credit_deposit(org_b["org_id"], 2_000_000, "dep_b")

    # 1. Backwards-compatible default (approvals=None) does not stage approval.
    plain_engine = ExecutionEngine(db, registry)
    with pytest.raises(EngineError) as exc_plain:
        plain_engine.call(
            org_a["org_id"],
            org_a["token"],
            "quantum.expensive",
            {"shots": 10},
            {"Idempotency-Key": str(uuid4()), "X-Toorus-Route-Max-Cost": "100000"},
        )
    assert exc_plain.value.status == 402
    assert exc_plain.value.body["error"] == "route_max_cost"
    assert "approval_id" not in exc_plain.value.body

    # 2. Wired engine stages a real pending spend_approvals sheet on route_max_cost.
    engine = ExecutionEngine(db, registry, approvals=approvals)
    retry_key = str(uuid4())
    with pytest.raises(EngineError) as exc_cap:
        engine.call(
            org_a["org_id"],
            org_a["token"],
            "quantum.expensive",
            {"shots": 10},
            {"Idempotency-Key": retry_key, "X-Toorus-Route-Max-Cost": "100000"},
        )
    assert exc_cap.value.status == 402
    assert exc_cap.value.body["error"] == "route_max_cost"
    apr_id = exc_cap.value.body["approval_id"]
    apr_url = exc_cap.value.body["approve_url"]
    assert apr_id.startswith("apr_")
    assert urlsplit(apr_url).path == f"/approve/{apr_id}"
    assert exc_cap.value.body["expires_at"] > 0
    apr_token = _extract_fragment_token(apr_url)

    # 3. Unapproved (pending) approval is rejected.
    with pytest.raises(EngineError) as exc_pending:
        engine.call(
            org_a["org_id"],
            org_a["token"],
            "quantum.expensive",
            {"shots": 10},
            {
                "Idempotency-Key": retry_key,
                "X-Toorus-Route-Max-Cost": "100000",
                "X-Toorus-Approval-Id": apr_id,
            },
        )
    assert exc_pending.value.status == 409
    assert exc_pending.value.body["error"] == "approval_not_approved"

    # 4. Wrong-endpoint approval is rejected even when approved.
    wrong_ep = approvals.create_approval(
        org_a["org_id"], "quantum.other", "quantum_lab", 500_000, 100_000
    )
    approvals.decide_approval(
        wrong_ep["approval_id"],
        _extract_fragment_token(wrong_ep["approve_url"]),
        "approve",
        actor=f"human:{org_a['token_id']}",
    )
    with pytest.raises(EngineError) as exc_scope:
        engine.call(
            org_a["org_id"],
            org_a["token"],
            "quantum.expensive",
            {"shots": 10},
            {
                "Idempotency-Key": retry_key,
                "X-Toorus-Route-Max-Cost": "100000",
                "X-Toorus-Approval-Id": wrong_ep["approval_id"],
            },
        )
    assert exc_scope.value.status == 409
    assert exc_scope.value.body["error"] == "approval_scope_mismatch"

    # 5. Insufficient-amount approval is rejected.
    low_amt = approvals.create_approval(
        org_a["org_id"], "quantum.expensive", "quantum_lab", 499_999, 100_000
    )
    approvals.decide_approval(
        low_amt["approval_id"],
        _extract_fragment_token(low_amt["approve_url"]),
        "approve",
        actor=f"human:{org_a['token_id']}",
    )
    with pytest.raises(EngineError) as exc_low:
        engine.call(
            org_a["org_id"],
            org_a["token"],
            "quantum.expensive",
            {"shots": 10},
            {
                "Idempotency-Key": retry_key,
                "X-Toorus-Route-Max-Cost": "100000",
                "X-Toorus-Approval-Id": low_amt["approval_id"],
            },
        )
    assert exc_low.value.status == 409
    assert exc_low.value.body["error"] == "approval_scope_mismatch"

    # 6. Cross-org approval is rejected.
    with pytest.raises(EngineError) as exc_org:
        engine.call(
            org_b["org_id"],
            org_b["token"],
            "quantum.expensive",
            {"shots": 10},
            {
                "Idempotency-Key": str(uuid4()),
                "X-Toorus-Route-Max-Cost": "100000",
                "X-Toorus-Approval-Id": apr_id,
            },
        )
    assert exc_org.value.status == 409
    assert exc_org.value.body["error"] == "approval_not_found"

    # 7. Expired approval is rejected without executing.
    expired_apr = approvals.create_approval(
        org_a["org_id"], "quantum.expensive", "quantum_lab", 500_000, 100_000
    )
    approvals.decide_approval(
        expired_apr["approval_id"],
        _extract_fragment_token(expired_apr["approve_url"]),
        "approve",
        actor=f"human:{org_a['token_id']}",
    )
    with db.transaction() as c:
        c.execute(
            "UPDATE spend_approvals SET expires_at=1 WHERE approval_id=?",
            (expired_apr["approval_id"],),
        )
    with pytest.raises(EngineError) as exc_exp:
        engine.call(
            org_a["org_id"],
            org_a["token"],
            "quantum.expensive",
            {"shots": 10},
            {
                "Idempotency-Key": retry_key,
                "X-Toorus-Route-Max-Cost": "100000",
                "X-Toorus-Approval-Id": expired_apr["approval_id"],
            },
        )
    assert exc_exp.value.status == 410
    assert exc_exp.value.body["error"] == "approval_expired"

    # 8. Rollback safety: insufficient balance does NOT burn an approved sheet.
    org_broke = auth.register("Org Broke")
    broke_apr = approvals.create_approval(
        org_broke["org_id"], "quantum.expensive", "quantum_lab", 500_000, 100_000
    )
    approvals.decide_approval(
        broke_apr["approval_id"],
        _extract_fragment_token(broke_apr["approve_url"]),
        "approve",
        actor=f"human:{org_broke['token_id']}",
    )
    with pytest.raises(EngineError) as exc_broke:
        engine.call(
            org_broke["org_id"],
            org_broke["token"],
            "quantum.expensive",
            {"shots": 10},
            {
                "Idempotency-Key": str(uuid4()),
                "X-Toorus-Route-Max-Cost": "100000",
                "X-Toorus-Approval-Id": broke_apr["approval_id"],
            },
        )
    assert exc_broke.value.status == 402
    assert exc_broke.value.body["error"] == "insufficient_balance"
    with db.read() as c:
        consumed = c.execute(
            "SELECT consumed_at FROM spend_approvals WHERE approval_id=?",
            (broke_apr["approval_id"],),
        ).fetchone()["consumed_at"]
    assert consumed is None

    # 9. Human approves the staged sheet -> retrying with same Idempotency-Key succeeds and consumes it.
    approvals.decide_approval(
        apr_id,
        apr_token,
        "approve",
        actor=f"human:{org_a['token_id']}",
    )
    resp = engine.call(
        org_a["org_id"],
        org_a["token"],
        "quantum.expensive",
        {"shots": 10},
        {
            "Idempotency-Key": retry_key,
            "X-Toorus-Route-Max-Cost": "100000",
            "X-Toorus-Approval-Id": apr_id,
        },
    )
    assert resp.status == 200
    call_id = resp.headers["X-Toorus-Call-Id"]
    assert resp.headers["X-Toorus-Cost-Micro"] == "500000"
    assert len(adapter.calls) == 1
    with db.read() as c:
        row = c.execute(
            "SELECT consumed_at, consumed_ref FROM spend_approvals WHERE approval_id=?",
            (apr_id,),
        ).fetchone()
    assert row["consumed_at"] is not None
    assert row["consumed_ref"] == call_id

    # 10. Single-use enforcement: reusing the consumed approval with a new key is rejected.
    with pytest.raises(EngineError) as exc_reused:
        engine.call(
            org_a["org_id"],
            org_a["token"],
            "quantum.expensive",
            {"shots": 10},
            {
                "Idempotency-Key": str(uuid4()),
                "X-Toorus-Route-Max-Cost": "100000",
                "X-Toorus-Approval-Id": apr_id,
            },
        )
    assert exc_reused.value.status == 409
    assert exc_reused.value.body["error"] == "approval_already_consumed"
    assert len(adapter.calls) == 1
