"""Tests for PhysicalLabsAdapter: LCO archive/observe, DNA synthesis, and wet-lab CRO quotes."""

from __future__ import annotations

import copy
import json
import random
import sys
from pathlib import Path

import httpx
import pytest
from jsonschema import Draft202012Validator
from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine import Settings, create_app
from engine.adapters.physical_labs import (
    LCO_ARCHIVE_URL,
    LCO_VALIDATE_URL,
    WETLAB_ASSAY_CATALOG,
    PhysicalLabsAdapter,
)
from engine.catalog import ExecutionContext
from engine.verify_receipt import verify_receipt

EXPECTED_ENDPOINTS = {
    "lco.archive.search",
    "lco.observe.quote",
    "dna.synthesis.quote",
    "wetlab.assay.quote",
}


def _ctx(endpoint_id: str, *, secret: str | None = None) -> ExecutionContext:
    return ExecutionContext("org_test", "call_test", endpoint_id, secret=secret)


def _balanced_dna(length_bp: int) -> str:
    """Generate a deterministic ~50% GC DNA sequence with no homopolymers, repeats, or hairpins."""
    rng = random.Random(42)
    chars = [rng.choice("ACGT") for _ in range(length_bp)]
    for i in range(2, len(chars)):
        if chars[i] == chars[i - 1] == chars[i - 2]:
            chars[i] = next(b for b in "ACGT" if b != chars[i])
    return "".join(chars)


def test_catalog_entries_conform_to_draft_2020_12():
    adapter = PhysicalLabsAdapter()
    entries = adapter.catalog_entries()
    ids = {item["id"] for item in entries}
    assert ids == EXPECTED_ENDPOINTS
    by_id = {item["id"]: item for item in entries}

    for endpoint_id, item in by_id.items():
        Draft202012Validator.check_schema(item["input_schema"])
        Draft202012Validator.check_schema(item["output_schema"])
        assert item["input_schema"]["$schema"].endswith("/2020-12/schema")
        assert item["kind"] in {"data", "instrument", "lab_api", "lab_inbox", "routed"}
        if endpoint_id == "lco.archive.search":
            assert item["kind"] == "data"
            assert item["mode"] == "free"
            assert item["price_micro"] == 0
        else:
            assert item["mode"] == "quote"
            assert item["metadata"]["instant_quote"] is True
            assert item["metadata"]["dry_run_estimator"] is True
            assert item["metadata"]["evidence_kind"] == "model"


def test_lco_archive_search_mock_and_receipt():
    seen_requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append(request)
        assert str(request.url).startswith(LCO_ARCHIVE_URL)
        payload = {
            "count": 1,
            "count_estimated": False,
            "results": [
                {
                    "id": 100279747,
                    "filename": "ogg2m001-en06-20261129-0008-w91.fits.fz",
                    "target_name": "M31",
                    "observation_date": "2026-11-30T06:32:09.235000Z",
                    "site_id": "ogg",
                    "telescope_id": "2m0a",
                    "instrument_id": "en06",
                    "primary_optical_element": "rp",
                    "configuration_type": "EXPOSE",
                    "reduction_level": 91,
                    "exposure_time": 50.18,
                    "public_date": "2026-11-30T06:32:09.235000Z",
                    "proposal_id": "TSO2026B-001",
                    "url": "https://archive-lco-global.s3.us-west-2.amazonaws.com/sample.fits.fz",
                }
            ],
        }
        return httpx.Response(200, json=payload)

    adapter = PhysicalLabsAdapter(transport=httpx.MockTransport(handler))
    res = adapter.execute(
        "lco.archive.search",
        {
            "ra": 10.6847,
            "dec": 41.269,
            "radius_arcsec": 30,
            "target_name": "M31",
            "instrument_type": "2m0-scicam-muscat",
            "limit": 5,
        },
        _ctx("lco.archive.search"),
    )
    assert res.state == "completed"
    assert res.cost_micro == 0
    assert len(seen_requests) == 1
    req_url = str(seen_requests[0].url)
    assert "covers=POINT" in req_url
    assert "target_name=M31" in req_url
    assert "instrument_id=mc" in req_url

    assert res.payload["returned"] == 1
    frame = res.payload["frames"][0]
    assert frame["id"] == 100279747
    assert frame["filter"] == "rp"
    assert frame["fits_url"].startswith("https://")
    assert frame["fits_url_expires"] is True

    verified = verify_receipt(res.payload["empirical_receipt"])
    assert verified["verified"] is True
    assert verified["integrity_ok"] is True

    tampered = copy.deepcopy(res.payload["empirical_receipt"])
    tampered["outputs"]["returned"] = 999
    assert verify_receipt(tampered)["verified"] is False


def test_lco_archive_search_http_error():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="Upstream busy")

    adapter = PhysicalLabsAdapter(transport=httpx.MockTransport(handler))
    res = adapter.execute(
        "lco.archive.search", {"target_name": "M31"}, _ctx("lco.archive.search")
    )
    assert res.state == "failed"
    assert res.payload["error"] == "lco_archive_http_error"
    assert res.payload["status_code"] == 503


def test_lco_observe_quote_and_live_byok_validation():
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        assert str(request.url) == LCO_VALIDATE_URL
        assert request.headers["Authorization"] == "Token secret-lco-tok-123"
        body = json.loads(request.content.decode())
        assert body["requests"][0]["location"]["telescope_class"] == "1m0"
        assert body["requests"][0]["configurations"][0]["instrument_type"] == "1M0-SCICAM-SINISTRO"
        return httpx.Response(
            200,
            json={"errors": {}, "request_durations": {"duration": 560}},
        )

    adapter = PhysicalLabsAdapter(transport=httpx.MockTransport(handler))
    res = adapter.execute(
        "lco.observe.quote",
        {
            "ra": 83.6331,
            "dec": 22.0145,
            "exposure_s": 120,
            "exposure_count": 3,
            "filter": "gp",
            "instrument_class": "1m0",
            "target_name": "M1",
            "lco_api_token": "secret-lco-tok-123",
        },
        _ctx("lco.observe.quote"),
    )
    assert res.state == "completed"
    assert res.cost_micro == 0
    payload = res.payload
    assert payload["observable"] is True
    assert payload["timing"]["exposure_total_s"] == 360.0
    assert payload["timing"]["overhead_s"] == 240.0 + 3 * 28.0
    assert abs(
        payload["estimated_cost_micro"] - round(payload["estimated_usd"] * 1_000_000)
    ) <= 100
    assert payload["live_validation"]["attempted"] is True
    assert payload["live_validation"]["valid"] is True
    assert len(captured) == 1
    # Token must never leak into payload or receipt!
    assert "secret-lco-tok-123" not in json.dumps(payload)
    assert payload["empirical_receipt"]["inputs"]["lco_api_token_supplied"] is True
    assert verify_receipt(payload["empirical_receipt"])["verified"] is True


def test_dna_synthesis_quote_verdicts_and_biosecurity():
    adapter = PhysicalLabsAdapter()

    # 1. Standard gene fragment (>= 200 bp triggers biosecurity screening, > $49 floor at 1000 bp).
    std_seq = _balanced_dna(1000)
    res_std = adapter.execute(
        "dna.synthesis.quote",
        {"sequence": std_seq, "product_type": "gene_fragment", "scale": "micro"},
        _ctx("dna.synthesis.quote"),
    )
    assert res_std.state == "completed"
    p = res_std.payload
    assert p["length_bp"] == 1000
    assert 35.0 <= p["gc_pct"] <= 65.0
    assert p["synthesizability_verdict"] == "standard"
    assert p["requires_biosecurity_screening"] is True
    assert p["estimated_cost_micro"] == 70_000_000
    assert p["vendor_rfq_payload"]["format"] == "toorus.dna_synthesis_rfq.v1"
    assert verify_receipt(p["empirical_receipt"])["verified"] is True

    # 2. Oligo pool < 200 bp -> no >=200 bp baseline biosecurity flag.
    oligo_seq = _balanced_dna(90)
    res_oligo = adapter.execute(
        "dna.synthesis.quote",
        {"sequence": oligo_seq, "product_type": "oligo_pool", "scale": "micro"},
        _ctx("dna.synthesis.quote"),
    )
    assert res_oligo.payload["requires_biosecurity_screening"] is False
    assert res_oligo.payload["synthesizability_verdict"] == "standard"

    # 3. Long homopolymer (9 A's) -> complex_surcharge with higher cost than standard.
    complex_seq = _balanced_dna(500) + "A" * 9 + _balanced_dna(491)
    res_cx = adapter.execute(
        "dna.synthesis.quote",
        {"sequence": complex_seq, "product_type": "gene_fragment", "scale": "micro"},
        _ctx("dna.synthesis.quote"),
    )
    assert res_cx.payload["max_homopolymer_run"] >= 9
    assert res_cx.payload["synthesizability_verdict"] == "complex_surcharge"
    assert res_cx.payload["price_breakdown_usd"]["complexity_surcharge_usd"] > 0
    assert res_cx.payload["estimated_cost_micro"] > res_std.payload["estimated_cost_micro"]

    # 4. Severe homopolymer (14 G's) -> rejected_homopolymer_or_gc.
    bad_seq = _balanced_dna(150) + "G" * 14 + _balanced_dna(150)
    res_bad = adapter.execute(
        "dna.synthesis.quote",
        {"sequence": bad_seq, "product_type": "clonal_gene", "scale": "midi"},
        _ctx("dna.synthesis.quote"),
    )
    assert res_bad.payload["synthesizability_verdict"] == "rejected_homopolymer_or_gc"
    assert "severe_homopolymer" in res_bad.payload["complexity_flags"]

    # 5. Hairpin detection (12bp stem + 6bp loop).
    stem = "ATGCGTACGCTA"
    revcomp = "TAGCGTACGCAT"
    hairpin_seq = _balanced_dna(80) + stem + "AAAAAA" + revcomp + _balanced_dna(80)
    res_hp = adapter.execute(
        "dna.synthesis.quote",
        {"sequence": hairpin_seq, "product_type": "gene_fragment"},
        _ctx("dna.synthesis.quote"),
    )
    assert res_hp.payload["hairpin_risk"] is True
    assert res_hp.payload["synthesizability_verdict"] == "complex_surcharge"

    # 6. Invalid characters rejected cleanly.
    res_inv = adapter.execute(
        "dna.synthesis.quote",
        {"sequence": "ACGTACGT123XYZACGT", "product_type": "oligo_pool"},
        _ctx("dna.synthesis.quote"),
    )
    assert res_inv.state == "failed"
    assert res_inv.payload["error"] == "invalid_dna_sequence"


@pytest.mark.parametrize("assay_type", list(WETLAB_ASSAY_CATALOG.keys()))
def test_wetlab_assay_quote_all_types(assay_type: str):
    adapter = PhysicalLabsAdapter()
    res = adapter.execute(
        "wetlab.assay.quote",
        {
            "assay_type": assay_type,
            "sample_count": 6,
            "replicates": 3,
            "biosafety_level": "BSL-1",
            "target_description": "Validate TP53 pathway perturbation hypothesis",
        },
        _ctx("wetlab.assay.quote"),
    )
    assert res.state == "completed"
    p = res.payload
    assert p["total_reactions"] == 18
    assert p["estimated_cost_micro"] > 0
    assert p["low_replicate_warning"] is False
    assert len(p["mandatory_negative_controls"]) >= 2
    assert p["grant_budget_fit"]["anthropic_conjectures_120k"]["fits_grant"] is True
    assert verify_receipt(p["empirical_receipt"])["verified"] is True


def test_wetlab_bsl2_and_low_replicate_warning():
    adapter = PhysicalLabsAdapter()
    bsl1 = adapter.execute(
        "wetlab.assay.quote",
        {
            "assay_type": "qpcr_panel",
            "sample_count": 8,
            "replicates": 3,
            "biosafety_level": "BSL-1",
            "target_description": "Baseline cytokine panel",
        },
        _ctx("wetlab.assay.quote"),
    ).payload
    bsl2 = adapter.execute(
        "wetlab.assay.quote",
        {
            "assay_type": "qpcr_panel",
            "sample_count": 8,
            "replicates": 2,
            "biosafety_level": "BSL-2",
            "target_description": "Viral vector cytokine panel",
        },
        _ctx("wetlab.assay.quote"),
    ).payload
    assert bsl2["low_replicate_warning"] is True
    assert "at least 3 replicates" in bsl2["replicate_warning"]
    assert bsl2["itemized_cost_usd"]["bsl2_multiplier_applied"] > 1.0
    assert bsl2["estimated_turnaround_days"] == bsl1["estimated_turnaround_days"] + 2


def test_rest_402_spend_cap_and_hitl_approval_on_physical_quotes(tmp_path: Path):
    settings = Settings(tmp_path, signup_credit_micro=1_000_000)
    app = create_app(settings)
    with TestClient(app, base_url=settings.public_origin) as client:
        org = client.post(
            "/orgs",
            json={"name": "Physical Labs Test"},
            headers={"Idempotency-Key": "p" * 32},
        ).json()
        auth = {"Authorization": "Bearer " + org["token"]}

        cases = [
            (
                "lco.observe.quote",
                {
                    "ra": 83.6331,
                    "dec": 22.0145,
                    "exposure_s": 120,
                    "exposure_count": 4,
                    "instrument_class": "1m0",
                },
            ),
            (
                "dna.synthesis.quote",
                {
                    "sequence": _balanced_dna(600),
                    "product_type": "gene_fragment",
                    "scale": "micro",
                },
            ),
            (
                "wetlab.assay.quote",
                {
                    "assay_type": "rna_seq_bulk",
                    "sample_count": 6,
                    "replicates": 3,
                    "biosafety_level": "BSL-1",
                    "target_description": "Differential expression after inhibitor treatment",
                },
            ),
        ]

        for idx, (endpoint, params) in enumerate(cases):
            # Cap at $0.01 (10_000 micro-USD) -> MUST halt with HTTP 402 route_max_cost + HITL approval!
            blocked = client.post(
                f"/call/{endpoint}",
                json=params,
                headers={
                    **auth,
                    "Idempotency-Key": f"blocked-{idx}",
                    "X-Toorus-Route-Max-Cost": "10000",
                },
            )
            assert blocked.status_code == 402, blocked.text
            b = blocked.json()
            assert b["error"] == "route_max_cost"
            assert b["charge_micro"] == 0
            assert b["dry_run"] is True
            assert b["required_micro"] > 10_000
            assert b["approval_id"].startswith("apr_") or len(b["approval_id"]) > 6
            assert "/approve/" in b["approve_url"]

            # Raise cap above quote -> succeeds with within_budget=True and $0 actual charge.
            allowed = client.post(
                f"/call/{endpoint}",
                json=params,
                headers={
                    **auth,
                    "Idempotency-Key": f"allowed-{idx}",
                    "X-Toorus-Route-Max-Cost": str(b["required_micro"] + 1_000),
                },
            )
            assert allowed.status_code == 200, allowed.text
            body = allowed.json()
            assert body["within_budget"] is True
            assert body["estimated_cost_micro"] == b["required_micro"]
            assert allowed.headers["X-Toorus-Cost-Micro"] == "0"
            assert verify_receipt(body["empirical_receipt"])["verified"] is True
