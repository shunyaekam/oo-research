"""Regression tests for FTS5 semantic catalog ranking and ASO 20-query precision."""

from __future__ import annotations

import sys
from pathlib import Path

from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from benchmarks.sciact_bench.v2.aso_eval import evaluate_self_discovery
from engine.config import Settings
from engine.server import create_app


def _make_client(tmp_path: Path):
    settings = Settings(
        data_dir=tmp_path,
        public_origin="https://api.research.shunyaekam.com",
        master_key="0123456789abcdef0123456789abcdef",
    )
    app = create_app(settings)
    return app, TestClient(app)


def test_aso_eval_20_query_fts5_precision_and_a2a_v1(tmp_path: Path):
    _, client = _make_client(tmp_path)

    def http_get(url: str, headers: dict[str, str]):
        path = url.replace("https://api.research.shunyaekam.com", "")
        r = client.get(path, headers=headers)
        return r.status_code, dict(r.headers), r.text

    report = evaluate_self_discovery(
        "https://api.research.shunyaekam.com", http_get=http_get
    )
    assert report["zero_404_pct"] == 100.0
    assert report["endpoint_validity_pct"] == 100.0
    assert report["top1_precision_pct"] >= 85.0, (
        f"Expected Top-1 >= 85%, got {report['top1_precision_pct']}%: "
        + str([r for r in report["ranking"] if not r["top1_hit"]])
    )
    assert report["top3_recall_pct"] >= 95.0, (
        f"Expected Top-3 >= 95%, got {report['top3_recall_pct']}%: "
        + str([r for r in report["ranking"] if not r["top3_hit"]])
    )


def test_fts5_vendor_separation_and_metadata_safety_exclusion(tmp_path: Path):
    app, _ = _make_client(tmp_path)
    reg = app.state.registry

    # IBM queries must rank ibm.quantum.run #1 ahead of other vendors and reference replays.
    q_ibm = reg.search("ibm quantum run shots", limit=3)
    assert q_ibm["options"][0]["id"] == "ibm.quantum.run"

    # Classical breadboard circuit must not beat quantum QPU on quantum queries.
    q_q = reg.search("quantum circuit hardware receipt", limit=3)
    assert q_q["options"][0]["id"] == "ibm.quantum.run"

    # Governance/approval queries must not treat metadata.safety=require_approval as a match.
    q_gov = reg.search("approval spend cap rfq quote", limit=3)
    assert q_gov["options"][0]["id"] == "toorus.facilities.rfq"
    assert all(o["id"] != "ecl.protocol.compile" for o in q_gov["options"])
