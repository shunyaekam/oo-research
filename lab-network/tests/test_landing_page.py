"""Tests for TOORUS Treg-grade human landing page, strict CSP, and JSON negotiation."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from starlette.applications import Starlette
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles
from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
LAB_NETWORK = ROOT / "lab-network"
WEB_DIR = LAB_NETWORK / "engine" / "web"
HERON_SHA = "1500719dc981dbd1bdf7e04321747e5989890a82bcbbc145c1dfbde7279e7938"


def _load_module(name: str, mod_path: Path):
    spec = importlib.util.spec_from_file_location(name, mod_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


aso = _load_module("toorus_aso_landing", LAB_NETWORK / "engine" / "aso.py")
verify_pub = _load_module("verify_publication_mod", ROOT / "scripts" / "verify_publication.py")


class _FakeRegistry:
    def __init__(self):
        self.entries = {
            "bio.target.dossier": {
                "id": "bio.target.dossier",
                "provider": "Toorus Composite",
                "capability": "biology.target_dossier",
                "kind": "data",
                "mode": "free",
                "price_micro": 0,
                "description": "1-call drug target dossier.",
                "input_schema": {"type": "object", "required": ["gene_symbol"]},
                "metadata": {"composite": True},
            },
            "ibm.quantum.run": {
                "id": "ibm.quantum.run",
                "provider": "IBM Quantum",
                "capability": "quantum.run",
                "kind": "instrument",
                "mode": "metered",
                "price_micro": 0,
                "description": "Live 156q IBM Heron execution.",
                "input_schema": {"type": "object", "required": ["qubits", "shots", "gates"]},
            },
        }


def _make_client() -> TestClient:
    routes = aso.make_starlette_routes(
        _FakeRegistry(),
        base_url_fn=lambda req: "https://toorus.shunyaekam.com",
        receipts_fn=lambda: [{"sha256": HERON_SHA, "endpoint_id": "ibm.quantum.run"}],
    )
    routes.append(Mount("/web", app=StaticFiles(directory=WEB_DIR)))
    return TestClient(Starlette(routes=routes))


def test_landing_page_html_strict_csp_and_content():
    client = _make_client()
    resp = client.get(
        "/",
        headers={"Accept": "text/html,application/xhtml+xml", "User-Agent": "Mozilla/5.0"},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/html")

    csp = resp.headers.get("content-security-policy", "")
    assert "default-src 'none'" in csp
    assert "style-src 'self'" in csp
    assert "'unsafe-" not in csp

    body = resp.text
    low = body.lower()
    assert "<script" not in low
    assert "<style" not in low
    assert " style=" not in low
    assert "data:image" not in low

    # Parse with repository strict HTML/CSP checker.
    page = verify_pub.parse(body, strict=True)
    assert page.errors == [], f"Strict HTML/CSP errors: {page.errors}"

    # Verify required external CSS asset loads cleanly.
    css_resp = client.get("/web/landing.css")
    assert css_resp.status_code == 200
    assert "text/css" in css_resp.headers.get("content-type", "")
    css_text = css_resp.text
    assert css_text.count("{") == css_text.count("}")
    assert "@import" not in css_text
    assert "url(http" not in css_text.lower()

    # Verify key Treg-grade landing elements and links.
    expected_snippets = [
        "OpenRouter for Science &amp; Physical Reality.",
        "1,646+ scientific tools",
        "npx -y @toorus/mcp",
        "https://toorus.shunyaekam.com/mcp",
        "pip install toorus &amp;&amp; toorus login --guest",
        "$1 free / $5/day cap",
        "11/12 (91.7%)",
        "ibm_kingston",
        "dcjgrhsf4m3s73cerbeg",
        "0.96875",
        "Verify SHA-256 in your browser",
        "$0.002–$0.01/call",
        "$0.25–$2.50",
        "/approve/&lt;id&gt;",
        'href="/web/landing.css"',
        'href="/llms.txt"',
        'href="/.well-known/agent-card.json"',
        'href="/.well-known/oauth-authorization-server"',
        'href="/openapi.json"',
        'href="/receipts"',
        f'href="/r/{HERON_SHA}"',
    ]
    for snippet in expected_snippets:
        assert snippet in body, f"Missing expected landing snippet: {snippet}"


def test_root_json_negotiation_preserved():
    client = _make_client()

    for headers in (
        {"Accept": "application/json", "User-Agent": "Mozilla/5.0"},
        {"Accept": "*/*", "User-Agent": "curl/8.6.0"},
    ):
        resp = client.get("/", headers=headers)
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("application/json")
        data = resp.json()
        assert data["name"] == "TOORUS"
        assert data["version"] == aso.VERSION
        assert data["links"]["llms_txt"] == "https://toorus.shunyaekam.com/llms.txt"
        assert data["catalog_summary"]["total"] == 2
        assert "benchmark_pilot" in data


def test_landing_html_escapes_untrusted_base_url():
    rendered = aso.render_root_html(
        "https://api.example.com/<bad>",
        _FakeRegistry(),
        recent_receipts=[{"sha256": HERON_SHA, "endpoint_id": "ibm.quantum.run"}],
    )
    assert "<bad>" not in rendered
    assert "&lt;bad&gt;" in rendered
    assert "<script" not in rendered.lower()
    assert " style=" not in rendered.lower()
