"""Offline deterministic tests for Track A2 consumer-UX, SIMBAD, NIST, and A2A v1.0 fixes."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx
import pytest
from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine import cli
from engine.adapters.frontier_science import (
    SIMBAD_TIMEOUT,
    FrontierScienceAdapter,
    _parse_nist_lines,
)
from engine.catalog import ExecutionContext
from engine.config import Settings
from engine.server import create_app


def _make_app_and_client(tmp_path: Path):
    settings = Settings(
        data_dir=tmp_path,
        billing_mode="test",
        public_origin="https://api.research.shunyaekam.com",
        master_key="0123456789abcdef0123456789abcdef",
    )
    app = create_app(settings)
    return app, TestClient(app)


def _guest_token(client: TestClient) -> str:
    r = client.post("/orgs/guest")
    assert r.status_code == 200
    return r.json()["token"]


def _cli_invoke(client: TestClient, monkeypatch, capsys, tmp_path: Path, *argv: str):
    cfg_dir = tmp_path / "xdg"
    cfg_dir.mkdir(exist_ok=True)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(cfg_dir))
    monkeypatch.setenv("TOORUS_URL", "https://api.research.shunyaekam.com")
    seen: list[httpx.Request] = []

    def _forward(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        resp = client.request(
            request.method,
            request.url.raw_path.decode("ascii"),
            headers=dict(request.headers),
            content=request.read(),
        )
        return httpx.Response(
            status_code=resp.status_code,
            headers=dict(resp.headers),
            content=resp.content,
            request=request,
        )

    transport = httpx.MockTransport(_forward)

    def asgi_factory(**kwargs):
        return httpx.Client(
            transport=transport,
            base_url="https://api.research.shunyaekam.com",
        )

    code = cli.main(list(argv), client_factory=asgi_factory)
    captured = capsys.readouterr()
    return code, captured.out, captured.err, seen


def test_cli_max_cost_unit_flags_and_suffixes(tmp_path: Path, monkeypatch, capsys):
    _app, client = _make_app_and_client(tmp_path)
    token = _guest_token(client)
    monkeypatch.setenv("TOORUS_TOKEN", token)

    body = json.dumps({"ra": 180.0, "dec": 35.0, "vmag": 18.0, "exposure_sec": 120})

    # --max-cost-usd 25 sends 25000000 micro-USD
    code, _out, _err, seen = _cli_invoke(
        client,
        monkeypatch,
        capsys,
        tmp_path,
        "--json",
        "call",
        "itelescope.observe.quote",
        "--data",
        body,
        "--max-cost-usd",
        "25",
    )
    assert seen[-1].headers["X-Toorus-Route-Max-Cost"] == "25000000"
    assert code in {0, 4}

    # --max-cost-micro 25 sends 25 micro-USD
    code2, _, _, seen2 = _cli_invoke(
        client,
        monkeypatch,
        capsys,
        tmp_path,
        "--json",
        "call",
        "itelescope.observe.quote",
        "--data",
        body,
        "--max-cost-micro",
        "25",
    )
    assert code2 == 4
    assert seen2[-1].headers["X-Toorus-Route-Max-Cost"] == "25"

    # Suffix parsing on legacy --max-cost
    for raw, expected in [
        ("25usd", "25000000"),
        ("$25", "25000000"),
        ("25.50", "25500000"),
        ("25000000micro", "25000000"),
        ("1234micro-usd", "1234"),
    ]:
        assert str(cli._money(raw)) == expected

    # Bare integer on legacy --max-cost stays micro-USD and prints explicit unit warning on 402
    code3, _, err3, seen3 = _cli_invoke(
        client,
        monkeypatch,
        capsys,
        tmp_path,
        "call",
        "itelescope.observe.quote",
        "--data",
        body,
        "--max-cost",
        "25",
    )
    assert code3 == 4
    assert seen3[-1].headers["X-Toorus-Route-Max-Cost"] == "25"
    assert "--max-cost-usd 25" in err3


def test_itelescope_instant_quote_and_spend_cap_halt(tmp_path: Path):
    _app, client = _make_app_and_client(tmp_path)
    token = _guest_token(client)
    headers = {
        "Authorization": f"Bearer {token}",
        "Idempotency-Key": "qt-ok-1",
    }
    params = {"ra": 180.0, "dec": 35.0, "vmag": 18.0, "exposure_sec": 120}

    # Uncapped instant dry-run quote succeeds (200) with $0 wallet charge
    r_ok = client.post("/call/itelescope.observe.quote", json=params, headers=headers)
    assert r_ok.status_code == 200
    data = r_ok.json()
    assert data["quote_status"] == "instant_estimate"
    assert data["dry_run"] is True
    assert data["within_budget"] is True
    assert 15_000_000 <= data["estimated_cost_micro"] <= 45_000_000
    assert r_ok.headers["X-Toorus-Cost-Micro"] == "0"

    # Cap below estimated cost halts deterministically with 402 route_max_cost + approval sheet
    r_cap = client.post(
        "/call/itelescope.observe.quote",
        json=params,
        headers={
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": "qt-cap-1",
            "X-Toorus-Route-Max-Cost": "1000000",  # $1.00 < $15-$45 estimate
        },
    )
    assert r_cap.status_code == 402
    cap_body = r_cap.json()
    assert cap_body["error"] == "route_max_cost"
    assert cap_body["required_micro"] == data["estimated_cost_micro"]
    assert cap_body["max_cost_micro"] == 1_000_000
    assert cap_body["charge_micro"] == 0
    assert cap_body["dry_run"] is True
    assert cap_body["quote"]["estimated_usd"] == data["estimated_usd"]
    assert "approval_id" in cap_body
    assert "approve_url" in cap_body


def test_suppliers_discovery_quote_required_and_actionable_422_409(
    tmp_path: Path, monkeypatch, capsys
):
    app, client = _make_app_and_client(tmp_path)
    sup = app.state.auth.add_supplier(
        "Demo Telescope Lab", ["astro.observe"], email="secret@lab.example"
    )
    sup_id = sup["supplier_id"]

    # GET /suppliers exposes safe fields only (no email/token)
    r_sup = client.get("/suppliers")
    assert r_sup.status_code == 200
    rows = r_sup.json()
    assert any(row["supplier_id"] == sup_id for row in rows)
    for row in rows:
        assert "email" not in row
        assert "token_sha256" not in row

    token = _guest_token(client)
    monkeypatch.setenv("TOORUS_TOKEN", token)
    code, out, _, _ = _cli_invoke(
        client, monkeypatch, capsys, tmp_path, "--json", "rfq", "suppliers"
    )
    assert code == 0
    assert any(row["supplier_id"] == sup_id for row in json.loads(out))

    # 409 quote_required includes supplier_ids, hint, and instant_quote_endpoint
    r_q = client.post(
        "/call/telescopelive.observation.request",
        json={"target_name": "M31", "exposure_minutes": 10},
        headers={"Authorization": f"Bearer {token}", "Idempotency-Key": "tl-1"},
    )
    assert r_q.status_code == 409
    q_body = r_q.json()
    assert q_body["error"] == "quote_required"
    assert sup_id in q_body["supplier_ids"]
    assert q_body["suppliers_url"] == "/suppliers"
    assert "toorus rfq suppliers" in q_body["hint"]
    assert q_body["instant_quote_endpoint"] == "itelescope.observe.quote"

    # 422 invalid_params on anyOf schema returns structured details
    r_bad = client.post(
        "/call/simbad.object.resolve",
        json={"bogus": 1},
        headers={"Authorization": f"Bearer {token}", "Idempotency-Key": "sb-bad-1"},
    )
    assert r_bad.status_code == 422
    bad_body = r_bad.json()
    assert bad_body["error"] == "invalid_params"
    assert isinstance(bad_body.get("details"), list) and len(bad_body["details"]) >= 2

    # 409 no_eligible_route includes concrete reasons
    r_nr = client.post(
        "/call/toorus.astro.observe",
        json={"target_name": "M31", "exposure_minutes": 10},
        headers={"Authorization": f"Bearer {token}", "Idempotency-Key": "obs-nr-1"},
    )
    assert r_nr.status_code == 409
    nr_body = r_nr.json()
    assert nr_body["error"] == "no_eligible_route"
    assert isinstance(nr_body.get("reasons"), list) and nr_body["reasons"]


def test_simbad_tight_timeout_fallback_and_503(tmp_path: Path):
    assert SIMBAD_TIMEOUT.connect <= 4.0
    assert SIMBAD_TIMEOUT.read <= 8.0

    # 1. Cone search falls back transparently to VizieR B/simbad when SIMBAD fails
    def vizier_fallback_fetcher(method, url, **_kwargs):
        if "simbad.cfa.harvard.edu" in url:
            raise httpx.ReadTimeout("simulated SIMBAD outage")
        if "vizier.cfa.harvard.edu" in url:
            return (
                "#VizieR TSV\n"
                "Main_id\tRAJ2000\tDEJ2000\tOtype\tSpType\t_r\n"
                "-------\t-------\t-------\t-----\t------\t--\n"
                "V* V1357 Cyg\t299.5903\t35.2016\tHXB\tO9.7Iab\t0.1\n"
            )
        raise AssertionError(f"Unexpected URL: {url}")

    adapter_fb = FrontierScienceAdapter(fetcher=vizier_fallback_fetcher)
    res_fb = adapter_fb.execute(
        "simbad.object.resolve",
        {"ra": 299.59, "dec": 35.20, "radius_arcsec": 15.0},
        ExecutionContext("org", "c1", "simbad.object.resolve"),
    )
    assert res_fb.state == "completed"
    assert res_fb.payload["fallback_used"] is True
    assert res_fb.payload["fallback_source"] == "vizier:B/simbad"
    assert res_fb.payload["empirical_receipt"]["provider_refs"][0]["status"] == "fallback"

    # 2. When both fail (or identifier-only fails), ExecutionEngine returns clean 503 with fallback metadata
    def dead_fetcher(method, url, **_kwargs):
        raise httpx.ReadTimeout("upstream down")

    dead_adapter = FrontierScienceAdapter(fetcher=dead_fetcher)
    settings = Settings(
        data_dir=tmp_path,
        billing_mode="test",
        public_origin="https://api.research.shunyaekam.com",
        master_key="0123456789abcdef0123456789abcdef",
    )
    app = create_app(settings, adapters=[dead_adapter])
    client = TestClient(app)
    token = _guest_token(client)
    r_503 = client.post(
        "/call/simbad.object.resolve",
        json={"identifier": "Cygnus X-1"},
        headers={"Authorization": f"Bearer {token}", "Idempotency-Key": "sb-503-1"},
    )
    assert r_503.status_code == 503
    body = r_503.json()
    assert body["error"] == "upstream_unavailable"
    assert body["fallback_tool"] == "vizier.catalog.query"
    assert body["fallback_params"] == {"catalog": "B/simbad"}
    assert "B/simbad" in body["hint"]


def test_nist_asd_query_params_default_species_and_html_error_guard():
    seen_params: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_params.append(dict(request.url.params))
        return httpx.Response(
            200,
            text=(
                "obs_wl_air(nm)\tritz_wl_air(nm)\tintens\tAki(s^-1)\tAcc\tType\n"
                '"656.270970"\t"656.270970"\t""\t"5.3877e+07"\tAAA\t\n'
            ),
        )

    adapter = FrontierScienceAdapter(transport=httpx.MockTransport(handler))
    res = adapter.execute(
        "nist.asd.lines",
        {"wavelength_nm": 656.28, "tolerance_nm": 0.5, "element": "H I", "limit": 10},
        ExecutionContext("org", "c1", "nist.asd.lines"),
    )
    assert res.state == "completed"
    assert res.payload["lines"][0]["species"] == "H I"
    assert res.payload["lines"][0]["observed_wavelength_nm"] == pytest.approx(656.27097)

    p = seen_params[0]
    assert p["de"] == "0"
    assert p["allowed_out"] == "1"
    assert p["forbid_out"] == "1"
    assert p["show_av"] == "2"
    assert p["remove_js"] == "on"
    assert p["intens_out"] == "on"

    # HTML/Perl error page raises ValueError in parser and returns 503 upstream_unavailable in adapter
    with pytest.raises(ValueError):
        _parse_nist_lines("<h1>Software error:</h1><pre>line 701</pre>", 656.28, 0.5, 10)

    err_adapter = FrontierScienceAdapter(
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(500, text="<h1>Software error:</h1>")
        )
    )
    res_err = err_adapter.execute(
        "nist.asd.lines",
        {"wavelength_nm": 656.28, "tolerance_nm": 0.5, "element": "H I"},
        ExecutionContext("org", "c2", "nist.asd.lines"),
    )
    assert res_err.state == "failed"
    assert res_err.payload["error"] == "upstream_unavailable"
    assert res_err.payload["status"] == 503


def test_a2a_v1_agent_card_endpoint_and_discovery(tmp_path: Path):
    _, client = _make_app_and_client(tmp_path)

    r_v1 = client.get("/.well-known/agent-card.json")
    assert r_v1.status_code == 200
    card_v1 = r_v1.json()
    assert card_v1["name"] == "TOORUS"
    assert card_v1["protocolVersion"] == "1.0"
    assert card_v1["supportedInterfaces"][0]["protocolBinding"] == "HTTP+JSON"
    assert card_v1["supportedInterfaces"][1]["protocolBinding"] == "MCP"
    assert card_v1["capabilities"]["spend_governance"] is True
    assert any(
        "ap2-protocol.org" in ext["uri"]
        for ext in card_v1["capabilities"]["extensions"]
    )
    assert len(card_v1["skills"]) >= 8

    # Legacy /.well-known/agent.json stays live
    r_legacy = client.get("/.well-known/agent.json")
    assert r_legacy.status_code == 200
    assert r_legacy.json()["name"] == "TOORUS"

    # Root JSON and sitemap reference agent-card.json
    r_root = client.get("/", headers={"Accept": "application/json"})
    assert r_root.status_code == 200
    assert r_root.json()["links"]["agent_card_v1"].endswith("/.well-known/agent-card.json")

    r_map = client.get("/sitemap.xml")
    assert r_map.status_code == 200
    assert "/.well-known/agent-card.json" in r_map.text
