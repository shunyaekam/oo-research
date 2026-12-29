"""Tests for TOORUS Treg-style revenue engine: starter credit, daily cap, and paid house-key science arbitrage."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx
from jsonschema import Draft202012Validator
from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine import Settings, create_app
from engine.adapters import build_default_adapters
from engine.adapters.paid_science import PaidScienceArbitrageAdapter
from engine.catalog import ExecutionContext
from engine.verify_receipt import verify_receipt

FAKE_MP_KEY = "mp-house-secret-xyz-9911"
FAKE_S2_KEY = "s2-house-secret-abc-8822"
FAKE_NCBI_KEY = "ncbi-house-secret-def-7733"
FAKE_BIOPORTAL_KEY = "bp-house-secret-ghi-6644"
FAKE_CHEMSPIDER_KEY = "cs-house-secret-jkl-5555"


def _make_app(tmp_path: Path):
    settings = Settings(data_dir=tmp_path)
    app = create_app(settings)
    return app, TestClient(app, base_url=settings.public_origin)


def _auth_headers(org: dict, key: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {org['token']}",
        "Idempotency-Key": key,
    }


def test_starter_credit_default_zero_and_env_grant(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("TOORUS_STARTER_CREDIT_MICRO", raising=False)
    monkeypatch.delenv("TOORUS_DEFAULT_DAILY_CAP_MICRO", raising=False)

    app, client = _make_app(tmp_path)

    # Default test mode: zero starter credit preserves existing zero-balance expectations.
    reg_zero = client.post(
        "/orgs",
        json={"name": "Zero Org"},
        headers={"Idempotency-Key": "reg-zero-" + "a" * 32},
    )
    assert reg_zero.status_code == 200, reg_zero.text
    org_zero = reg_zero.json()
    assert org_zero["starter_credit_micro"] == 0
    assert org_zero["default_daily_cap_micro"] == 5_000_000
    assert app.state.ledger.balance(org_zero["org_id"])["available_micro"] == 0

    guest_zero = client.post("/orgs/guest", json={})
    assert guest_zero.status_code == 200, guest_zero.text
    g0 = guest_zero.json()
    assert g0["balance_micro"] == 0
    assert g0["starter_credit_micro"] == 0
    assert g0["default_daily_cap_micro"] == 5_000_000

    # With TOORUS_STARTER_CREDIT_MICRO=1000000 ($1.00), both register and guest get $1.00 atomically.
    monkeypatch.setenv("TOORUS_STARTER_CREDIT_MICRO", "1000000")
    monkeypatch.setenv("TOORUS_DEFAULT_DAILY_CAP_MICRO", "5000000")

    reg_funded = client.post(
        "/orgs",
        json={"name": "Funded Org"},
        headers={"Idempotency-Key": "reg-funded-" + "b" * 32},
    )
    assert reg_funded.status_code == 200, reg_funded.text
    org_funded = reg_funded.json()
    assert org_funded["starter_credit_micro"] == 1_000_000
    assert org_funded["default_daily_cap_micro"] == 5_000_000
    wallet = app.state.ledger.wallet(org_funded["org_id"])
    assert wallet["available_micro"] == 1_000_000
    assert any(
        e["kind"] == "deposit"
        and e["amount_micro"] == 1_000_000
        and e["ref"] == "starter_credit"
        for e in wallet["entries"]
    )

    guest_funded = client.post("/orgs/guest", json={})
    assert guest_funded.status_code == 200, guest_funded.text
    gf = guest_funded.json()
    assert gf["guest"] is True
    assert gf["balance_micro"] == 1_000_000
    assert gf["starter_credit_micro"] == 1_000_000
    g_wallet = app.state.ledger.wallet(gf["org_id"])
    assert g_wallet["available_micro"] == 1_000_000
    assert any(
        e["kind"] == "deposit"
        and e["amount_micro"] == 1_000_000
        and e["ref"] == "starter_credit"
        for e in g_wallet["entries"]
    )

    # Default daily cap applied to minted agents when omitted; explicit cap overrides.
    default_agent = client.post(
        "/orgs/agents",
        json={"allowed_tools": ["s2.paper.search"]},
        headers=_auth_headers(org_funded, "agent-default-cap"),
    )
    assert default_agent.status_code == 200, default_agent.text
    explicit_agent = client.post(
        "/orgs/agents",
        json={"allowed_tools": ["s2.paper.search"], "daily_cap_micro": 250_000},
        headers=_auth_headers(org_funded, "agent-explicit-cap"),
    )
    assert explicit_agent.status_code == 200, explicit_agent.text
    agents = client.get(
        "/orgs/agents", headers={"Authorization": f"Bearer {org_funded['token']}"}
    ).json()
    by_id = {a["token_id"]: a for a in agents}
    assert by_id[default_agent.json()["token_id"]]["daily_cap_micro"] == 5_000_000
    assert by_id[explicit_agent.json()["token_id"]]["daily_cap_micro"] == 250_000


def test_paid_science_catalog_registration_and_schemas(tmp_path: Path):
    adapters = build_default_adapters(tmp_path)
    # Preserve build_default_adapters()[1] contract for hardware conformance tests.
    assert adapters[1].id == "labs_and_hardware"
    paid_ids = {
        "mp.materials.search": 5000,
        "s2.paper.search": 2000,
        "ncbi.entrez.search": 2000,
        "bioportal.ontology.search": 3000,
        "chemspider.compound.search": 5000,
    }
    app, _ = _make_app(tmp_path)
    entries = app.state.registry.entries
    for endpoint_id, price in paid_ids.items():
        assert endpoint_id in entries
        item = entries[endpoint_id]
        assert item["kind"] == "data"
        assert item["mode"] == "metered"
        assert item["price_micro"] == price
        Draft202012Validator.check_schema(item["input_schema"])
        Draft202012Validator.check_schema(item["output_schema"])


def test_metered_deduction_and_house_key_redaction(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("TOORUS_STARTER_CREDIT_MICRO", "1000000")
    monkeypatch.setenv("TOORUS_S2_API_KEY", FAKE_S2_KEY)
    monkeypatch.setenv("TOORUS_MP_API_KEY", FAKE_MP_KEY)
    monkeypatch.setenv("TOORUS_NCBI_API_KEY", FAKE_NCBI_KEY)
    monkeypatch.setenv("TOORUS_BIOPORTAL_API_KEY", FAKE_BIOPORTAL_KEY)
    monkeypatch.setenv("TOORUS_CHEMSPIDER_API_KEY", FAKE_CHEMSPIDER_KEY)

    seen_requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append(request)
        url = str(request.url)
        if "api.semanticscholar.org" in url:
            assert request.headers.get("x-api-key") == FAKE_S2_KEY
            return httpx.Response(
                200,
                json={
                    "total": 42,
                    "data": [
                        {
                            "paperId": "abc123",
                            "title": "Room-temperature superconductivity test",
                            "year": 2025,
                            "authors": [{"name": "A. Researcher"}],
                            "citationCount": 12,
                            "influentialCitationCount": 3,
                            "tldr": {"text": f"Summary note {FAKE_S2_KEY}"},
                            "openAccessPdf": {"url": "https://example.org/paper.pdf"},
                            "url": "https://www.semanticscholar.org/paper/abc123",
                            "venue": "Nature Physics",
                            "externalIds": {"DOI": "10.1000/test"},
                        }
                    ],
                },
            )
        if "api.materialsproject.org" in url:
            assert request.headers.get("X-API-KEY") == FAKE_MP_KEY
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "material_id": "mp-149",
                            "formula_pretty": "Si",
                            "band_gap": 1.12,
                            "energy_above_hull": 0.0,
                            "formation_energy_per_atom": 0.0,
                            "is_metal": False,
                            "density": 2.33,
                            "symmetry": {"crystal_system": "Cubic", "symbol": "Fd-3m"},
                        }
                    ]
                },
            )
        if "esearch.fcgi" in url:
            assert request.url.params.get("api_key") == FAKE_NCBI_KEY
            return httpx.Response(
                200,
                json={"esearchresult": {"count": "2", "idlist": ["123456"]}},
            )
        if "esummary.fcgi" in url:
            assert request.url.params.get("api_key") == FAKE_NCBI_KEY
            return httpx.Response(
                200,
                json={
                    "result": {
                        "123456": {
                            "uid": "123456",
                            "title": "TP53 mutations in human cancer",
                            "pubdate": "2025 Jan",
                            "source": "Cell",
                        }
                    }
                },
            )
        if "data.bioontology.org" in url:
            assert request.headers.get("Authorization") == f"apikey token={FAKE_BIOPORTAL_KEY}"
            return httpx.Response(
                200,
                json={
                    "totalCount": 1,
                    "collection": [
                        {
                            "@id": "http://purl.obolibrary.org/obo/MONDO_0004992",
                            "prefLabel": "cancer",
                            "synonym": ["malignant neoplasm"],
                            "definition": ["A disease characterized by abnormal cell growth."],
                            "links": {"ontology": "https://data.bioontology.org/ontologies/MONDO"},
                        }
                    ],
                },
            )
        if "api.rsc.org/compounds/v1/filter/name" in url:
            assert request.headers.get("apikey") == FAKE_CHEMSPIDER_KEY
            return httpx.Response(200, json={"queryId": "qid-1"})
        if "api.rsc.org/compounds/v1/filter/qid-1/results" in url:
            assert request.headers.get("apikey") == FAKE_CHEMSPIDER_KEY
            return httpx.Response(200, json={"results": [2157]})
        return httpx.Response(404, json={"error": "unexpected_url"})

    transport = httpx.MockTransport(handler)
    app, client = _make_app(tmp_path)
    # Inject mock transport into the registered PaidScienceArbitrageAdapter.
    paid_adapter = app.state.registry.adapters["paid_science_arbitrage"]
    paid_adapter._transport = transport

    org = client.post(
        "/orgs",
        json={"name": "Arbitrage Lab"},
        headers={"Idempotency-Key": "arb-org-" + "c" * 32},
    ).json()
    assert app.state.ledger.balance(org["org_id"])["available_micro"] == 1_000_000

    # 1. Semantic Scholar ($0.002)
    r_s2 = client.post(
        "/call/s2.paper.search",
        json={"query": "superconductivity", "limit": 5},
        headers=_auth_headers(org, "call-s2"),
    )
    assert r_s2.status_code == 200, r_s2.text
    assert r_s2.headers["X-Toorus-Cost-Micro"] == "2000"
    assert FAKE_S2_KEY not in r_s2.text
    s2_body = r_s2.json()
    assert s2_body["auth_mode"] == "house_key"
    assert s2_body["results"][0]["paperId"] == "abc123"
    assert "[REDACTED]" in s2_body["results"][0]["tldr"]
    assert verify_receipt(s2_body["empirical_receipt"])["verified"] is True
    assert app.state.ledger.balance(org["org_id"])["available_micro"] == 998_000

    # 2. Materials Project ($0.005)
    r_mp = client.post(
        "/call/mp.materials.search",
        json={"formula": "Si", "band_gap_min": 0.5, "band_gap_max": 2.0, "limit": 5},
        headers=_auth_headers(org, "call-mp"),
    )
    assert r_mp.status_code == 200, r_mp.text
    assert r_mp.headers["X-Toorus-Cost-Micro"] == "5000"
    assert FAKE_MP_KEY not in r_mp.text
    mp_body = r_mp.json()
    assert mp_body["results"][0]["material_id"] == "mp-149"
    assert verify_receipt(mp_body["empirical_receipt"])["verified"] is True
    assert app.state.ledger.balance(org["org_id"])["available_micro"] == 993_000

    # 3. NCBI Entrez ($0.002) — verify api_key injected but redacted from provider_refs URLs.
    r_ncbi = client.post(
        "/call/ncbi.entrez.search",
        json={"db": "pubmed", "query": "TP53 cancer", "limit": 5},
        headers=_auth_headers(org, "call-ncbi"),
    )
    assert r_ncbi.status_code == 200, r_ncbi.text
    assert r_ncbi.headers["X-Toorus-Cost-Micro"] == "2000"
    assert FAKE_NCBI_KEY not in r_ncbi.text
    ncbi_body = r_ncbi.json()
    assert ncbi_body["auth_mode"] == "house_key"
    assert "api_key" not in json.dumps(ncbi_body["empirical_receipt"]["provider_refs"])
    assert verify_receipt(ncbi_body["empirical_receipt"])["verified"] is True
    assert app.state.ledger.balance(org["org_id"])["available_micro"] == 991_000

    # 4. BioPortal ($0.003)
    r_bp = client.post(
        "/call/bioportal.ontology.search",
        json={"query": "cancer", "ontologies": ["MONDO"], "limit": 5},
        headers=_auth_headers(org, "call-bp"),
    )
    assert r_bp.status_code == 200, r_bp.text
    assert r_bp.headers["X-Toorus-Cost-Micro"] == "3000"
    assert FAKE_BIOPORTAL_KEY not in r_bp.text
    assert verify_receipt(r_bp.json()["empirical_receipt"])["verified"] is True
    assert app.state.ledger.balance(org["org_id"])["available_micro"] == 988_000

    # 5. ChemSpider ($0.005)
    r_cs = client.post(
        "/call/chemspider.compound.search",
        json={"name": "aspirin", "limit": 5},
        headers=_auth_headers(org, "call-cs"),
    )
    assert r_cs.status_code == 200, r_cs.text
    assert r_cs.headers["X-Toorus-Cost-Micro"] == "5000"
    assert FAKE_CHEMSPIDER_KEY not in r_cs.text
    assert r_cs.json()["record_ids"] == [2157]
    assert verify_receipt(r_cs.json()["empirical_receipt"])["verified"] is True
    assert app.state.ledger.balance(org["org_id"])["available_micro"] == 983_000
    assert len(seen_requests) == 7


def test_insufficient_balance_returns_402_with_topup_url(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("TOORUS_STARTER_CREDIT_MICRO", "0")
    _, client = _make_app(tmp_path)
    org = client.post(
        "/orgs",
        json={"name": "Empty Wallet"},
        headers={"Idempotency-Key": "empty-org-" + "d" * 32},
    ).json()

    resp = client.post(
        "/call/s2.paper.search",
        json={"query": "quantum error correction", "limit": 2},
        headers=_auth_headers(org, "call-no-funds"),
    )
    assert resp.status_code == 402, resp.text
    body = resp.json()
    assert body["error"] == "insufficient_balance"
    assert body["available_micro"] == 0
    assert body["required_micro"] == 2000
    assert body["topup_url"].endswith("/pay")
    assert body["payment_challenge"]["currency"] == "USD"


def test_missing_house_key_returns_clean_503_zero_charge(tmp_path: Path, monkeypatch):
    for var in (
        "TOORUS_MP_API_KEY",
        "TOORUS_BIOPORTAL_API_KEY",
        "TOORUS_CHEMSPIDER_API_KEY",
    ):
        monkeypatch.delenv(var, raising=False)

    adapter = PaidScienceArbitrageAdapter()
    ctx = ExecutionContext("org_test", "call_test", "mp.materials.search")
    for endpoint, params, expected_env in (
        ("mp.materials.search", {"formula": "Si"}, "TOORUS_MP_API_KEY"),
        ("bioportal.ontology.search", {"query": "asthma"}, "TOORUS_BIOPORTAL_API_KEY"),
        ("chemspider.compound.search", {"name": "caffeine"}, "TOORUS_CHEMSPIDER_API_KEY"),
    ):
        res = adapter.execute(endpoint, params, ctx)
        assert res.state == "failed"
        assert res.cost_micro == 0
        assert res.payload["error"] == "house_key_not_configured"
        assert res.payload["status"] == 503
        assert res.payload["env_var"] == expected_env


def test_mp_optimade_fallback_when_key_unset(monkeypatch):
    monkeypatch.delenv("TOORUS_MP_API_KEY", raising=False)

    def handler(request: httpx.Request) -> httpx.Response:
        assert "optimade.materialsproject.org" in str(request.url)
        return httpx.Response(
            200,
            json={
                "data": [
                    {
                        "id": "mp-149",
                        "attributes": {
                            "chemical_formula_reduced": "Si",
                            "elements": ["Si"],
                            "nsites": 2,
                        },
                    }
                ]
            },
        )

    adapter = PaidScienceArbitrageAdapter(transport=httpx.MockTransport(handler))
    res = adapter.execute(
        "mp.materials.search",
        {"formula": "Si", "fallback_optimade": True, "limit": 2},
        ExecutionContext("org_test", "call_fb", "mp.materials.search"),
    )
    assert res.state == "completed"
    assert res.payload["fallback_used"] is True
    assert res.payload["source_api"] == "materials_project_optimade_fallback"
    assert res.payload["results"][0]["material_id"] == "mp-149"
    assert verify_receipt(res.payload["empirical_receipt"])["verified"] is True


def test_ncbi_error_redacts_house_key(monkeypatch):
    monkeypatch.setenv("TOORUS_NCBI_API_KEY", FAKE_NCBI_KEY)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="upstream boom", request=request)

    adapter = PaidScienceArbitrageAdapter(transport=httpx.MockTransport(handler))
    res = adapter.execute(
        "ncbi.entrez.search",
        {"db": "pubmed", "query": "TP53", "limit": 2},
        ExecutionContext("org_test", "call_err", "ncbi.entrez.search"),
    )
    assert res.state == "failed"
    assert res.cost_micro == 0
    assert FAKE_NCBI_KEY not in json.dumps(res.payload)


def test_live_ncbi_entrez_pubmed_smoke():
    adapter = PaidScienceArbitrageAdapter()
    res = adapter.execute(
        "ncbi.entrez.search",
        {"db": "pubmed", "query": "TP53 cancer", "limit": 3},
        ExecutionContext("org_live", "call_live_ncbi", "ncbi.entrez.search"),
    )
    assert res.state == "completed", res.payload
    expected_cost = 2000 if res.payload["auth_mode"] == "house_key" else 0
    assert res.cost_micro == expected_cost
    assert res.payload["db"] == "pubmed"
    assert res.payload["total_count"] > 0
    assert len(res.payload["results"]) >= 1
    assert res.payload["results"][0].get("title")
    verification = verify_receipt(res.payload["empirical_receipt"])
    assert verification["verified"] is True, verification
    assert verification["integrity_ok"] is True
