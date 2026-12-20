"""Comprehensive test suite for Strike 1 (Iron Dome Hardening)."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
import time
from pathlib import Path
from uuid import uuid4

import pytest
from starlette.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
LAB_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(REPO_ROOT), str(LAB_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from engine.adapters.frontier_science import FrontierScienceAdapter
from engine.catalog import AdapterResult, ExecutionContext
from engine.config import EngineError, Settings
from engine.db import Database
from engine.rate_limits import (
    CACHEABLE_ARCHIVE_ENDPOINTS,
    ArchiveResponseCache,
    QPUQuotaGuard,
    RateLimiter,
)
from engine.receipts import PublishedReceipts
from engine.safety import SafetyGate
from engine.server import create_app
from engine.verify_receipt import build_receipt

from scripts.backup_toorus_receipts import create_backup
from scripts.backup_toorus_receipts import main as backup_main


def _guest(client: TestClient, *, ip: str = "203.0.113.10") -> dict:
    resp = client.post(
        "/orgs/guest",
        json={"name": "Iron Dome Guest"},
        headers={"X-Forwarded-For": ip},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _auth(token: str, *, key: str | None = None, extra: dict | None = None) -> dict:
    headers = {
        "Authorization": f"Bearer {token}",
        "Idempotency-Key": key or f"idem-{uuid4().hex}",
    }
    if extra:
        headers.update(extra)
    return headers


def _make_receipt(claim_scope: str = "iron dome backup test") -> dict:
    return build_receipt(
        endpoint_id="science.novelty.audit",
        claim_scope=claim_scope,
        inputs={"query": claim_scope},
        outputs={"novelty_verdict": "sparse_prior_art", "total_hits": 2},
        provider_refs=[{"provider": "openalex", "url": "https://api.openalex.org/works"}],
        negative_controls=[{"name": "query_nonempty", "passed": True}],
        evidence_kind="archive",
        created_at="2026-12-20T00:00:00Z",
    )


# ---------------------------------------------------------------------------
# (a) Per-org & global daily free QPU quota + BYOK bypass + refund + replay
# ---------------------------------------------------------------------------


def test_qpu_quota_per_org_global_byok_and_user_version(tmp_path):
    settings = Settings(data_dir=tmp_path, public_origin="https://toorus.shunyaekam.com")
    db = Database(settings)
    with db.read() as c:
        initial_version = c.execute("PRAGMA user_version").fetchone()[0]

    guard = QPUQuotaGuard(db, per_org_limit=2, global_limit=3)
    # Idempotent re-init must never bump PRAGMA user_version.
    QPUQuotaGuard(db, per_org_limit=2, global_limit=3)
    with db.read() as c:
        after_version = c.execute("PRAGMA user_version").fetchone()[0]
    assert after_version == initial_version

    fixed_ts = 1_766_200_000  # fixed UTC day

    r1 = guard.reserve("org_a", ts=fixed_ts)
    r2 = guard.reserve("org_a", ts=fixed_ts)
    assert r1 is not None and r2 is not None
    assert r2.org_used == 2
    assert r2.global_used == 2

    # 3rd house-key run for org_a hits per-org cap -> 429 qpu_free_quota_exceeded.
    with pytest.raises(EngineError) as exc_org:
        guard.reserve("org_a", ts=fixed_ts)
    assert exc_org.value.status == 429
    assert exc_org.value.body["error"] == "qpu_free_quota_exceeded"
    assert exc_org.value.body["scope"] == "org"
    assert exc_org.value.body["daily_limit"] == 2
    assert exc_org.value.body["retry_after_s"] >= 1
    assert "ibm_token" in exc_org.value.body["byok_instructions"]
    assert "braket.rigetti.run" in exc_org.value.body["paid_alternatives"]

    # BYOK caller (ibm_token param or is_byok=True) is NEVER blocked or counted.
    assert guard.reserve("org_a", params={"ibm_token": "ibm-user-secret"}, ts=fixed_ts) is None
    assert guard.reserve("org_a", is_byok=True, ts=fixed_ts) is None

    # org_b takes the 3rd and final global free slot.
    r3 = guard.reserve("org_b", ts=fixed_ts)
    assert r3 is not None and r3.global_used == 3

    # org_c hits global daily cap -> 429.
    with pytest.raises(EngineError) as exc_global:
        guard.reserve("org_c", ts=fixed_ts)
    assert exc_global.value.status == 429
    assert exc_global.value.body["error"] == "qpu_free_quota_exceeded"
    assert exc_global.value.body["scope"] == "global"
    assert exc_global.value.body["daily_limit"] == 3

    # Refunding r3 frees 1 global slot for org_c.
    guard.refund(r3)
    r4 = guard.reserve("org_c", ts=fixed_ts)
    assert r4 is not None and r4.global_used == 3

    # Next UTC day resets counters cleanly.
    r_next_day = guard.reserve("org_a", ts=fixed_ts + 86_400)
    assert r_next_day is not None
    assert r_next_day.org_used == 1
    assert r_next_day.global_used == 1


def test_qpu_quota_http_enforcement_replay_and_byok_vault(tmp_path, monkeypatch):
    monkeypatch.setenv("TOORUS_FREE_QPU_DAILY_PER_ORG", "1")
    monkeypatch.setenv("TOORUS_FREE_QPU_DAILY_GLOBAL", "2")

    app = create_app(Settings(data_dir=tmp_path, billing_mode="test"))
    bell = {
        "qubits": 2,
        "shots": 64,
        "gates": ["H 0", "CX 0 1"],
        "execute_live": True,
    }
    with TestClient(app) as client:
        g1 = _guest(client, ip="198.51.100.1")
        g2 = _guest(client, ip="198.51.100.2")
        g3 = _guest(client, ip="198.51.100.3")

        # 1st house-key live run succeeds (202 pending fixture).
        idem_1 = "qpu-run-1"
        resp1 = client.post("/call/ibm.quantum.run", json=bell, headers=_auth(g1["token"], key=idem_1))
        assert resp1.status_code == 202, resp1.text

        # Idempotency replay does NOT consume quota or return 429.
        replay = client.post("/call/ibm.quantum.run", json=bell, headers=_auth(g1["token"], key=idem_1))
        assert replay.status_code == 202, replay.text

        # 2nd distinct live run from same org hits per-org cap -> 429 + Retry-After.
        blocked_org = client.post("/call/ibm.quantum.run", json=bell, headers=_auth(g1["token"], key="qpu-run-2"))
        assert blocked_org.status_code == 429, blocked_org.text
        assert blocked_org.json()["error"] == "qpu_free_quota_exceeded"
        assert blocked_org.json()["daily_limit"] == 1
        assert int(blocked_org.headers["Retry-After"]) >= 1
        assert "ibm_token" in blocked_org.json()["message"]

        # Dry-run (execute_live omitted/false) is ALWAYS allowed even when quota exhausted.
        dry = client.post(
            "/call/ibm.quantum.run",
            json={"qubits": 2, "shots": 64, "gates": ["H 0", "CX 0 1"]},
            headers=_auth(g1["token"], key="qpu-dry-1"),
        )
        assert dry.status_code == 200, dry.text
        assert dry.json()["execution_mode"] == "dry_run"

        # BYOK caller with bound vault secret on g1 bypasses quota cleanly!
        sec = client.post(
            "/secrets",
            json={"name": "my-ibm-key", "value": json.dumps({"token": "user-tok", "instance": "crn:v1:user"})},
            headers=_auth(g1["token"]),
        )
        assert sec.status_code == 200, sec.text
        bind = client.post(
            "/tools",
            json={"endpoint_id": "ibm.quantum.run", "secret_id": sec.json()["secret_id"]},
            headers=_auth(g1["token"]),
        )
        assert bind.status_code == 200, bind.text
        byok_run = client.post("/call/ibm.quantum.run", json=bell, headers=_auth(g1["token"], key="qpu-byok-1"))
        assert byok_run.status_code == 202, byok_run.text

        # g2 takes the 2nd global free slot.
        resp2 = client.post("/call/ibm.quantum.run", json=bell, headers=_auth(g2["token"], key="qpu-g2-1"))
        assert resp2.status_code == 202, resp2.text

        # g3 hits the global daily cap -> 429.
        blocked_global = client.post("/call/ibm.quantum.run", json=bell, headers=_auth(g3["token"], key="qpu-g3-1"))
        assert blocked_global.status_code == 429, blocked_global.text
        assert blocked_global.json()["scope"] == "global"
        assert blocked_global.json()["daily_limit"] == 2
        assert int(blocked_global.headers["Retry-After"]) >= 1


# ---------------------------------------------------------------------------
# (b) Per-IP & Per-Org Rate Limiter + test-mode non-interference
# ---------------------------------------------------------------------------


def test_rate_limiter_unit_and_test_mode_non_interference(tmp_path, monkeypatch):
    clock = [100.0]
    limiter = RateLimiter(enabled=True, guest_rpm=2, call_rpm=3, time_fn=lambda: clock[0])

    limiter.check("ip:1.2.3.4", 2)
    limiter.check("ip:1.2.3.4", 2)
    with pytest.raises(EngineError) as exc:
        limiter.check("ip:1.2.3.4", 2)
    assert exc.value.status == 429
    assert exc.value.body["error"] == "rate_limited"
    assert exc.value.body["retry_after_s"] >= 1

    # Different IP has its own bucket.
    limiter.check("ip:5.6.7.8", 2)

    # After 30 seconds at 2 rpm (1 token/30s), 1 token refills.
    clock[0] += 30.0
    limiter.check("ip:1.2.3.4", 2)

    # Default under billing_mode="test" without TOORUS_RATE_LIMIT_ENABLED is DISABLED.
    monkeypatch.delenv("TOORUS_RATE_LIMIT_ENABLED", raising=False)
    app_default_test = create_app(Settings(data_dir=tmp_path / "test_off", billing_mode="test"))
    assert app_default_test.state.rate_limiter.enabled is False
    with TestClient(app_default_test) as client:
        for i in range(25):
            r = client.post(
                "/orgs/guest",
                json={"name": f"g-{i}"},
                headers={"X-Forwarded-For": "192.0.2.55"},
            )
            assert r.status_code == 200


def test_rate_limiter_http_guest_ip_and_call_org(tmp_path, monkeypatch):
    monkeypatch.setenv("TOORUS_RATE_LIMIT_ENABLED", "1")
    monkeypatch.setenv("TOORUS_GUEST_RPM", "2")
    monkeypatch.setenv("TOORUS_CALL_RPM", "2")

    app = create_app(Settings(data_dir=tmp_path, billing_mode="test"))
    assert app.state.rate_limiter.enabled is True
    with TestClient(app) as client:
        # POST /orgs/guest limited per IP.
        g1 = _guest(client, ip="198.51.100.77")
        _guest(client, ip="198.51.100.77")
        over_guest = client.post(
            "/orgs/guest",
            json={"name": "Too Fast"},
            headers={"X-Forwarded-For": "198.51.100.77"},
        )
        assert over_guest.status_code == 429
        assert over_guest.json()["error"] == "rate_limited"
        assert int(over_guest.headers["Retry-After"]) >= 1

        # Distinct IP is unaffected.
        g2 = _guest(client, ip="198.51.100.88")

        # POST /call/* limited per org.
        payload = {"qubits": 2, "shots": 64, "gates": ["H 0", "CX 0 1"]}
        assert client.post("/call/ibm.quantum.run", json=payload, headers=_auth(g1["token"])).status_code == 200
        assert client.post("/call/ibm.quantum.run", json=payload, headers=_auth(g1["token"])).status_code == 200
        over_call = client.post("/call/ibm.quantum.run", json=payload, headers=_auth(g1["token"]))
        assert over_call.status_code == 429
        assert over_call.json()["error"] == "rate_limited"
        assert int(over_call.headers["Retry-After"]) >= 1

        # Distinct org is unaffected.
        assert client.post("/call/ibm.quantum.run", json=payload, headers=_auth(g2["token"])).status_code == 200


# ---------------------------------------------------------------------------
# (c) L2 archive response cache hit + fresh_independent / fresh=True bypass
# ---------------------------------------------------------------------------


def test_archive_cache_unit_ttl_lru_and_bypass():
    assert {
        "science.novelty.audit",
        "bio.target.dossier",
        "chem.compound.profile",
        "materials.candidate.screen",
        "nist.asd.lines",
        "simbad.object.resolve",
        "gaia.tap.query",
        "vizier.catalog.query",
    } == CACHEABLE_ARCHIVE_ENDPOINTS

    clock = [1000.0]
    cache = ArchiveResponseCache(max_entries=2, ttl_seconds=60.0, time_fn=lambda: clock[0])

    cache.set("bio.target.dossier", {"gene_symbol": "TP53"}, {"symbol": "TP53", "nested": [1, 2]})
    hit = cache.get("bio.target.dossier", {"gene_symbol": "TP53"})
    assert hit == {"symbol": "TP53", "nested": [1, 2]}
    # Mutation isolation: mutating returned dict must not corrupt cached copy.
    hit["nested"].append(999)
    assert cache.get("bio.target.dossier", {"gene_symbol": "TP53"})["nested"] == [1, 2]

    # Bypass flags.
    assert cache.get("bio.target.dossier", {"gene_symbol": "TP53", "evidence_policy": "fresh_independent"}) is None
    assert cache.get("bio.target.dossier", {"gene_symbol": "TP53", "fresh": True}) is None
    assert cache.get("bio.target.dossier", {"gene_symbol": "TP53"}, headers={"Cache-Control": "no-cache"}) is None
    assert cache.get("bio.target.dossier", {"gene_symbol": "TP53"}, no_cache=True) is None

    # LRU eviction at max_entries=2.
    cache.set("chem.compound.profile", {"compound": "aspirin"}, {"name": "aspirin"})
    cache.set("materials.candidate.screen", {"elements": ["Li", "Fe"]}, {"ok": True})
    assert cache.get("bio.target.dossier", {"gene_symbol": "TP53"}) is None

    # TTL expiration.
    clock[0] += 61.0
    assert cache.get("chem.compound.profile", {"compound": "aspirin"}) is None


def test_frontier_science_l2_cache_hit_and_fresh_bypass():
    calls = {"count": 0}

    def fake_fetcher(_method, _url, **_kwargs):
        calls["count"] += 1
        return (
            "obs_wl_air(nm)\tritz_wl_air(nm)\tintens\taki(s^-1)\telement\tsp_num\n"
            f"656.28\t656.28\t{calls['count'] * 100}\t4.4e7\tH\t1\n"
        )

    cache = ArchiveResponseCache(max_entries=16, ttl_seconds=600.0)
    adapter = FrontierScienceAdapter(fetcher=fake_fetcher, archive_cache=cache)
    params = {"wavelength_nm": 656.3, "tolerance_nm": 0.5, "element": "H I"}
    ctx = ExecutionContext("org_1", "call_1", "nist.asd.lines", billing_mode="live")

    res1 = adapter.execute("nist.asd.lines", params, ctx)
    res2 = adapter.execute("nist.asd.lines", params, ctx)
    assert res1.state == "completed"
    assert res2.state == "completed"
    assert calls["count"] == 1
    assert res2.payload["lines"][0]["rel_intensity"] == "100"

    # fresh=True bypasses L2 cache and re-queries upstream.
    res3 = adapter.execute("nist.asd.lines", {**params, "fresh": True}, ctx)
    assert res3.state == "completed"
    assert calls["count"] == 2
    assert res3.payload["lines"][0]["rel_intensity"] == "200"

    # evidence_policy="fresh_independent" bypasses L2 cache.
    res4 = adapter.execute("nist.asd.lines", {**params, "evidence_policy": "fresh_independent"}, ctx)
    assert res4.state == "completed"
    assert calls["count"] == 3
    assert res4.payload["lines"][0]["rel_intensity"] == "300"

    # context.no_cache=True bypasses L2 cache.
    ctx_nc = ExecutionContext("org_1", "call_2", "nist.asd.lines", billing_mode="live", no_cache=True)
    res5 = adapter.execute("nist.asd.lines", params, ctx_nc)
    assert res5.state == "completed"
    assert calls["count"] == 4


def test_composite_science_shared_l2_cache_across_orgs(tmp_path):
    app = create_app(Settings(data_dir=tmp_path, billing_mode="test"))
    hits = {"count": 0}

    class _FakeComposite:
        id = "composite_science"

        def catalog_entries(self):
            return []

        def execute(self, endpoint_id, params, context):
            hits["count"] += 1
            return AdapterResult(
                payload={
                    "endpoint_id": endpoint_id,
                    "query": params.get("query"),
                    "run_number": hits["count"],
                },
                cost_micro=0,
            )

        def poll(self, _ref, _ctx):
            return AdapterResult(state="failed")

        def cancel(self, _ref, _ctx):
            return AdapterResult(state="failed")

    # Replace inner composite adapter inside the server-installed cache wrapper.
    wrapper = app.state.registry.adapters["composite_science"]
    wrapper._inner = _FakeComposite()

    with TestClient(app) as client:
        g1 = _guest(client, ip="198.51.100.11")
        g2 = _guest(client, ip="198.51.100.12")

        r1 = client.post(
            "/call/science.novelty.audit",
            json={"query": "perovskite solar stability"},
            headers=_auth(g1["token"]),
        )
        assert r1.status_code == 200, r1.text
        assert r1.json()["run_number"] == 1

        # Second DIFFERENT org hits the shared L2 archive cache -> upstream NOT called again!
        r2 = client.post(
            "/call/science.novelty.audit",
            json={"query": "perovskite solar stability"},
            headers=_auth(g2["token"]),
        )
        assert r2.status_code == 200, r2.text
        assert r2.json()["run_number"] == 1
        assert hits["count"] == 1

        # Cache-Control: no-cache bypasses L2 cache.
        r3 = client.post(
            "/call/science.novelty.audit",
            json={"query": "perovskite solar stability"},
            headers=_auth(g2["token"], extra={"Cache-Control": "no-cache"}),
        )
        assert r3.status_code == 200, r3.text
        assert r3.json()["run_number"] == 2
        assert hits["count"] == 2


# ---------------------------------------------------------------------------
# (d) SafetyGate: read-only literature allowed; physical wet-lab still 202
# ---------------------------------------------------------------------------


def test_safety_gate_readonly_literature_vs_physical_wetlab(tmp_path):
    db = Database(Settings(data_dir=tmp_path, billing_mode="test"))
    with db.transaction() as c:
        c.execute("INSERT INTO orgs VALUES('org_1', 'Test Org', 0)")
    gate = SafetyGate(db)

    # Read-only composite literature/archive search mentioning viral/virus -> ALLOW (no 202).
    for req in (
        {
            "endpoint_id": "science.novelty.audit",
            "capability": "literature.novelty",
            "kind": "data",
            "evidence_kind": "archive",
            "params": {"query": "viral RNA-guided nuclease"},
        },
        {
            "endpoint_id": "science.novelty.audit",
            "params": {"query": "virus capsid self-assembly"},
        },
        {
            "endpoint_id": "bio.target.dossier",
            "kind": "data",
            "evidence_kind": "archive",
            "params": {"gene_symbol": "ACE2 viral clinical"},
        },
        {
            "endpoint_id": "chem.compound.profile",
            "params": {"compound": "antiviral pathogen screen"},
        },
        {
            "endpoint_id": "materials.candidate.screen",
            "params": {"elements": ["Ti", "O"], "formula": "TiO2 antiviral"},
        },
        {
            "endpoint_id": "openalex.works.search",
            "kind": "data",
            "evidence_kind": "archive",
            "params": {"query": "viral RNA-guided nuclease"},
        },
    ):
        res = gate.screen("org_1", req)
        assert res["decision"] == "allow", f"Expected allow for {req}, got {res}"
        assert res["reasons"] == []

    # Physical wet-lab synthesis order / quote / instrument with pathogen keyword -> STILL 202 biological_review!
    for req in (
        {
            "endpoint_id": "dna.synthesis.order",
            "kind": "instrument",
            "mode": "quote",
            "params": {"protocol": "DNA synthesis of viral pathogen capsid"},
        },
        {
            "endpoint_id": "science.novelty.audit",
            "kind": "facility",
            "params": {"query": "viral RNA-guided nuclease"},
        },
        {
            "endpoint_id": "custom.wetlab.rfq",
            "mode": "quote",
            "params": {"sample": "pathogen assay"},
        },
        {
            "sample": "bacterial culture for viral titration",
            "method": "plaque assay",
        },
    ):
        with pytest.raises(EngineError) as exc:
            gate.require("org_1", req)
        assert exc.value.status == 202
        assert exc.value.body["error"] == "safety_require_approval"
        assert "biological_review" in exc.value.body["reasons"]

    # Hard block on restricted pathogens (e.g., variola) MUST still trigger 403 everywhere.
    with pytest.raises(EngineError) as exc_block:
        gate.require(
            "org_1",
            {
                "endpoint_id": "science.novelty.audit",
                "kind": "data",
                "evidence_kind": "archive",
                "params": {"query": "variola synthesis"},
            },
        )
    assert exc_block.value.status == 403
    assert exc_block.value.body["error"] == "safety_block"


def test_safety_gate_http_science_novelty_audit_no_202(tmp_path):
    app = create_app(Settings(data_dir=tmp_path, billing_mode="test"))

    class _MockNovelty:
        id = "composite_science"

        def catalog_entries(self):
            return []

        def execute(self, endpoint_id, params, _ctx):
            return AdapterResult(payload={"ok": True, "endpoint": endpoint_id, "query": params["query"]})

        def poll(self, _ref, _ctx):
            return AdapterResult(state="failed")

        def cancel(self, _ref, _ctx):
            return AdapterResult(state="failed")

    app.state.registry.adapters["composite_science"]._inner = _MockNovelty()

    with TestClient(app) as client:
        g = _guest(client)
        resp = client.post(
            "/call/science.novelty.audit",
            json={"query": "viral RNA-guided nuclease"},
            headers=_auth(g["token"]),
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["query"] == "viral RNA-guided nuclease"


# ---------------------------------------------------------------------------
# (e) backup_toorus_receipts.py + receipts.py TOORUS_PUBLIC_ORIGIN
# ---------------------------------------------------------------------------


def test_backup_toorus_receipts_and_public_origin(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    backup_dir = tmp_path / "backups"

    monkeypatch.setenv("TOORUS_PUBLIC_ORIGIN", "https://toorus.shunyaekam.com")
    # Default Settings public_origin should pick up TOORUS_PUBLIC_ORIGIN cleanly in receipts.py.
    settings = Settings(data_dir=data_dir)
    db = Database(settings)
    store = PublishedReceipts(db)

    receipt_1 = _make_receipt("conjecture-1")
    receipt_2 = _make_receipt("conjecture-2")
    pub1 = store.publish(receipt_1, org_id="org_1")
    pub2 = store.publish(receipt_2, org_id="org_2")
    assert pub1["proof_url"] == f"https://toorus.shunyaekam.com/r/{receipt_1['receipt_sha256']}"
    assert pub1["api_url"] == f"https://toorus.shunyaekam.com/api/receipts/{receipt_1['receipt_sha256']}"
    assert pub2["proof_url"].startswith("https://toorus.shunyaekam.com/r/")

    # Create backup directly and verify SHA-256 + row count + integrity check.
    manifest = create_backup(db.path, backup_dir, keep=3)
    backup_file = Path(manifest["backup_path"])
    assert backup_file.is_file()
    assert manifest["integrity_check"] == "ok"
    assert manifest["source_receipts_count"] == 2
    assert manifest["published_receipts_count"] == 2
    assert manifest["sha256"] == hashlib.sha256(backup_file.read_bytes()).hexdigest()

    latest = json.loads((backup_dir / "latest.json").read_text(encoding="utf-8"))
    assert latest["sha256"] == manifest["sha256"]
    assert latest["published_receipts_count"] == 2

    # Confirm both receipts are genuinely readable inside the snapshot SQLite DB.
    with sqlite3.connect(backup_file) as conn:
        rows = conn.execute("SELECT receipt_sha256 FROM published_receipts").fetchall()
    assert {r[0] for r in rows} == {receipt_1["receipt_sha256"], receipt_2["receipt_sha256"]}

    # Run CLI rotation check (create 4 more backups with keep=3 -> only 3 remain).
    for _ in range(4):
        time.sleep(0.002)
        rc = backup_main(["--db", str(db.path), "--backup-dir", str(backup_dir), "--keep", "3"])
        assert rc == 0

    retained_dbs = sorted(backup_dir.glob("toorus-receipts-*.sqlite"))
    retained_manifests = sorted(backup_dir.glob("toorus-receipts-*.json"))
    assert len(retained_dbs) == 3
    assert len(retained_manifests) == 3
