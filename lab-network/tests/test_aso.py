"""Unit tests for TOORUS ASO discovery engine, MCP manifest, llms.txt, and evaluator."""

from __future__ import annotations

import importlib.util
import json
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LAB_NETWORK = ROOT / "lab-network"


def _load_module(name: str, mod_path: Path):
    spec = importlib.util.spec_from_file_location(name, mod_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


aso = _load_module("toorus_aso", LAB_NETWORK / "engine" / "aso.py")


def _load_aso_eval():
    return _load_module(
        "aso_eval",
        LAB_NETWORK / "benchmarks" / "sciact_bench" / "v2" / "aso_eval.py",
    )


class _FakeRegistry:
    def __init__(self):
        self.entries = {
            "science.novelty.audit": {
                "id": "science.novelty.audit",
                "provider": "Toorus Composite",
                "capability": "literature.novelty",
                "kind": "data",
                "mode": "free",
                "price_micro": 0,
                "description": "1-call parallel prior art novelty audit across 4 archives.",
                "input_schema": {"type": "object", "required": ["query"]},
                "metadata": {"composite": True},
            },
            "bio.target.dossier": {
                "id": "bio.target.dossier",
                "provider": "Toorus Composite",
                "capability": "biology.target_dossier",
                "kind": "data",
                "mode": "free",
                "price_micro": 0,
                "description": "1-call drug target dossier (UniProt, AlphaFold, OpenTargets, ClinicalTrials, EuropePMC).",
                "input_schema": {"type": "object", "required": ["gene_symbol"]},
                "metadata": {"composite": True},
            },
            "chem.compound.profile": {
                "id": "chem.compound.profile",
                "provider": "Toorus Composite",
                "capability": "chemistry.compound_profile",
                "kind": "data",
                "mode": "free",
                "price_micro": 0,
                "description": "1-call small-molecule profile and OpenFDA adverse events card.",
                "input_schema": {"type": "object", "required": ["compound"]},
                "metadata": {"composite": True},
            },
            "materials.candidate.screen": {
                "id": "materials.candidate.screen",
                "provider": "Toorus Composite",
                "capability": "materials.candidate_screen",
                "kind": "data",
                "mode": "free",
                "price_micro": 0,
                "description": "1-call battery cathode screen via OPTIMADE, OpenAlex, and DataCite.",
                "input_schema": {"type": "object", "required": ["elements"]},
                "metadata": {"composite": True},
            },
            "ibm.quantum.backends": {
                "id": "ibm.quantum.backends",
                "provider": "IBM Quantum",
                "capability": "quantum.inventory",
                "kind": "instrument",
                "mode": "free",
                "price_micro": 0,
                "description": "Inspect live 156q IBM Heron QPUs, queue depth & calibration.",
                "input_schema": {"type": "object"},
                "metadata": {"live_hardware": True},
            },
            "ibm.quantum.run": {
                "id": "ibm.quantum.run",
                "provider": "IBM Quantum",
                "capability": "quantum.run",
                "kind": "instrument",
                "mode": "metered",
                "price_micro": 0,
                "description": "Submit a live 156q IBM Quantum Heron OpenQASM 3 circuit.",
                "input_schema": {"type": "object", "required": ["shots"]},
                "metadata": {"operator_plan": "Open", "live_hardware": True},
            },
            "kiwisdr.spectrum.capture": {
                "id": "kiwisdr.spectrum.capture",
                "provider": "KiwiSDR",
                "capability": "radio.observe",
                "kind": "instrument",
                "mode": "free",
                "price_micro": 0,
                "description": "Live HF radio spectrum capture from global KiwiSDR antennas.",
                "input_schema": {"type": "object", "required": ["station", "freq_khz", "bandwidth_khz"]},
                "metadata": {"live_hardware": True},
            },
            "satnogs.observations.list": {
                "id": "satnogs.observations.list",
                "provider": "SatNOGS",
                "capability": "radio.observe",
                "kind": "data",
                "mode": "free",
                "price_micro": 0,
                "description": "Live satellite RF ground-station observations.",
                "input_schema": {"type": "object"},
            },
            "lco.archive.search": {
                "id": "lco.archive.search",
                "provider": "Las Cumbres Observatory",
                "capability": "astro.archive",
                "kind": "data",
                "mode": "free",
                "price_micro": 0,
                "description": "Search live LCO robotic telescope reduced FITS frames.",
                "input_schema": {"type": "object"},
            },
            "astro.falsify.target": {
                "id": "astro.falsify.target",
                "provider": "Toorus Frontier Astronomy",
                "capability": "astro.falsify",
                "kind": "data",
                "mode": "free",
                "price_micro": 0,
                "description": "1-call Gaia + AllWISE + MAST + NIST falsification battery.",
                "input_schema": {"type": "object", "required": ["ra", "dec"]},
            },
            "astro.fits.reduce": {
                "id": "astro.fits.reduce",
                "provider": "Toorus FITS Reducer",
                "capability": "astro.fits",
                "kind": "data",
                "mode": "free",
                "price_micro": 0,
                "description": "Reduce a public FITS frame server-side into compact JSON.",
                "input_schema": {"type": "object", "required": ["url"]},
            },
            "chembl.bioassay.search": {
                "id": "chembl.bioassay.search",
                "provider": "EBI ChEMBL",
                "capability": "chem.bioassay",
                "kind": "data",
                "mode": "free",
                "price_micro": 0,
                "description": "Server-side ChEMBL IC50/Ki/Kd/EC50 potency rollup.",
                "input_schema": {
                    "anyOf": [
                        {"type": "object", "required": ["target_chembl_id"]},
                        {"type": "object", "required": ["molecule_chembl_id"]},
                    ]
                },
            },
            "nist.asd.lines": {
                "id": "nist.asd.lines",
                "provider": "NIST Atomic Spectra Database",
                "capability": "spectroscopy.lines",
                "kind": "data",
                "mode": "free",
                "price_micro": 0,
                "description": "Query NIST atomic spectral lines around target wavelength.",
                "input_schema": {"type": "object", "required": ["wavelength_nm"]},
            },
            "tu.openfda.drug.events": {
                "id": "tu.openfda.drug.events",
                "provider": "OpenFDA",
                "capability": "pharmacology.adverse_events",
                "kind": "data",
                "mode": "free",
                "price_micro": 0,
                "description": "OpenFDA FAERS adverse drug event reports.",
                "input_schema": {"type": "object", "required": ["search"]},
            },
            "toorus.facilities.rfq": {
                "id": "toorus.facilities.rfq",
                "provider": "Toorus Facilities",
                "capability": "lab.rfq",
                "kind": "lab_inbox",
                "mode": "quote",
                "price_micro": 0,
                "description": "Stage multi-vendor lab or telescope RFQ under budget cap.",
                "input_schema": {"type": "object", "required": ["request"]},
            },
            "tu.optimade.mp.structures": {
                "id": "tu.optimade.mp.structures",
                "provider": "Materials Project",
                "capability": "materials.structures",
                "kind": "data",
                "mode": "free",
                "price_micro": 0,
                "description": "Query Materials Project OPTIMADE v1 crystal structures.",
                "input_schema": {"type": "object", "required": ["filter"]},
            },
        }


SAMPLE_RECEIPT = {"sha256": "a" * 64, "endpoint_id": "ibm.quantum.run"}


def test_llms_txt_compact_and_high_signal():
    reg = _FakeRegistry()
    text = aso.render_llms_txt("https://api.example.com/", reg, recent_receipts=[SAMPLE_RECEIPT])
    raw_bytes = len(text.encode("utf-8"))
    assert raw_bytes < 6144, f"llms.txt exceeded 6 KB: {raw_bytes}"
    assert raw_bytes < 8192
    assert "OpenQASM 3.0" in text
    assert "ibm.quantum.backends" in text
    assert "kiwisdr.spectrum.capture" in text
    assert "https://api.example.com/orgs/guest" in text
    assert "https://api.example.com/.well-known/agent.json" in text
    assert "https://api.example.com/.well-known/agent-card.json" in text
    assert "https://api.example.com/.well-known/mcp.json" in text
    assert "https://api.example.com/openapi.json" in text
    assert "https://api.example.com/llms-full.txt" in text
    assert "https://api.example.com/r/" + "a" * 64 in text
    for item in aso.FLAGSHIP_TOOLS:
        assert item["id"] in text


def test_llms_full_txt_grouped_by_domain():
    reg = _FakeRegistry()
    text = aso.render_llms_full_txt("https://api.example.com", reg, recent_receipts=[SAMPLE_RECEIPT])
    for heading in (
        "Composite Workflows",
        "Quantum Hardware",
        "Astronomy & Physics",
        "Biotech & Chemistry",
        "Materials & Earth",
        "Governance & Proof",
    ):
        assert heading in text
    for eid in reg.entries:
        assert eid in text
    assert "Recent Verified Receipts" in text


def test_agent_card_and_mcp_well_known():
    reg = _FakeRegistry()
    card = aso.render_agent_card("https://api.example.com", reg, recent_receipts=[SAMPLE_RECEIPT])
    assert card["name"] == "TOORUS"
    assert card["version"] == "0.3.0"
    assert card["capabilities"]["receipts"] is True
    assert card["capabilities"]["spend_governance"] is True
    assert card["capabilities"]["streaming"] is True
    assert card["capabilities"]["stateTransitionHistory"] is True
    assert "guest_instant_bearer" in card["authentication"]["schemes"]
    assert len(card["skills"]) >= 8
    assert card["benchmarks"]["scores"]["toorus_cli"]["passed"] == 4

    card_v1 = aso.render_agent_card_v1(
        "https://api.example.com", reg, recent_receipts=[SAMPLE_RECEIPT]
    )
    assert card_v1["protocolVersion"] == "1.0"
    assert isinstance(card_v1["supportedInterfaces"], list)
    assert len(card_v1["supportedInterfaces"]) >= 2
    assert any(i["protocolBinding"] == "HTTP+JSON" for i in card_v1["supportedInterfaces"])
    assert any(i["protocolBinding"] == "MCP" for i in card_v1["supportedInterfaces"])
    exts = card_v1["capabilities"].get("extensions", [])
    assert any("ap2-protocol.org" in e["uri"] for e in exts)
    assert card_v1["discovery"]["agent_card_v1"] == "https://api.example.com/.well-known/agent-card.json"

    mcp = aso.render_mcp_well_known("https://api.example.com", reg)
    assert mcp["endpoint"] == "https://api.example.com/mcp"
    assert mcp["transport"] == "streamable-http"
    assert mcp["token_budget"]["thin_schema_tokens_approx"] == 1900
    assert mcp["auth"]["guest_bootstrap"]["url"] == "https://api.example.com/orgs/guest"
    assert "catalog_search" in mcp["core_tools"]


def test_openapi_31_spec_complete():
    reg = _FakeRegistry()
    spec = aso.render_openapi_spec("https://api.example.com", reg)
    assert spec["openapi"] == "3.1.0"
    assert spec["servers"][0]["url"] == "https://api.example.com"
    required_paths = {
        "/orgs/guest",
        "/catalog/search",
        "/catalog/{endpoint_id}",
        "/call/{endpoint_id}",
        "/verify",
        "/receipts",
        "/r/{sha256}",
        "/approvals",
        "/approve/{approval_id}",
        "/quotes/{quote_id}/accept",
        "/rfqs",
        "/plan",
    }
    assert required_paths.issubset(set(spec["paths"]))
    search_params = {p["name"] for p in spec["paths"]["/catalog/search"]["get"]["parameters"]}
    assert {"q", "query"}.issubset(search_params)


def test_root_negotiation_robots_and_sitemap():
    reg = _FakeRegistry()
    assert aso.wants_json("application/json", "Mozilla/5.0") is True
    assert aso.wants_json("*/*", "curl/8.6.0") is True
    assert aso.wants_json("text/html,application/xhtml+xml", "Mozilla/5.0") is False

    root_json = aso.render_root_json("https://api.example.com", reg, recent_receipts=[SAMPLE_RECEIPT])
    assert root_json["links"]["llms_txt"] == "https://api.example.com/llms.txt"
    assert root_json["catalog_summary"]["total"] == len(reg.entries)

    # Ensure HTML is strict-CSP safe (no <script> tag) and escapes URLs safely.
    root_html = aso.render_root_html(
        'https://api.example.com/<bad>', reg, recent_receipts=[SAMPLE_RECEIPT]
    )
    assert "<script" not in root_html.lower()
    assert "<bad>" not in root_html
    assert "&lt;bad&gt;" in root_html
    assert "/console" in root_html and "/pay" in root_html

    robots = aso.render_robots_txt("https://api.example.com")
    for bot in ("GPTBot", "ClaudeBot", "PerplexityBot", "Google-Extended", "OAI-SearchBot", "Anthropic-AI"):
        assert f"User-agent: {bot}" in robots
    assert "Sitemap: https://api.example.com/sitemap.xml" in robots

    sitemap = aso.render_sitemap_xml("https://api.example.com", reg, recent_receipts=[SAMPLE_RECEIPT])
    parsed = ET.fromstring(sitemap)
    locs = {el.text for el in parsed.iter() if el.tag.endswith("loc")}
    assert "https://api.example.com/" in locs
    assert "https://api.example.com/llms.txt" in locs
    assert "https://api.example.com/openapi.json" in locs
    assert "https://api.example.com/.well-known/agent.json" in locs
    assert "https://api.example.com/.well-known/agent-card.json" in locs
    assert "https://api.example.com/catalog/bio.target.dossier" in locs
    assert "https://api.example.com/r/" + "a" * 64 in locs


def test_static_server_json_and_llms_txt():
    server_json_path = ROOT / "toorus" / "server.json"
    manifest = json.loads(server_json_path.read_text(encoding="utf-8"))
    assert manifest["version"] == "0.3.0"
    assert manifest["packages"][0]["identifier"] == "toorus"
    assert manifest["packages"][0]["registryType"] == "pypi"
    assert manifest["remotes"][0]["type"] == "streamable-http"
    assert manifest["remotes"][0]["url"].endswith("/mcp")
    assert len(manifest["keywords"]) >= 8

    static_llms = (ROOT / "toorus" / "llms.txt").read_text(encoding="utf-8")
    assert len(static_llms.encode("utf-8")) < 6144
    assert "https://toorus.shunyaekam.com/orgs/guest" in static_llms
    assert "api.research.shunyaekam.com" not in static_llms
    assert "ibm.quantum.backends" in static_llms
    assert "ibm.quantum.run" in static_llms
    assert "kiwisdr.spectrum.capture" in static_llms
    assert "bio.target.dossier" in static_llms
    assert "science.novelty.audit" in static_llms


def test_aso_eval_dry_run_and_offline_self_discovery():
    aso_eval = _load_aso_eval()
    assert len(aso_eval.ASO_QUERIES) == 20
    modalities = {q.modality for q in aso_eval.ASO_QUERIES}
    assert len(modalities) == 5

    taste = aso_eval.evaluate_taste(driver="dry-run", anonymize=True)
    assert taste["mode"] == "taste-eval"
    assert taste["driver"] == "dry-run"
    assert taste["total_queries"] == 20
    assert 0.0 <= taste["toorus_win_rate_pct"] <= 100.0
    assert sum(taste["wins_by_stack"].values()) == 20

    reg = _FakeRegistry()
    base = "https://api.example.com"

    def _mock_get(url: str, headers: dict[str, str]):
        parsed = urllib.parse.urlsplit(url)
        path = parsed.path
        if path == "/":
            return 200, {"content-type": "application/json"}, json.dumps(aso.render_root_json(base, reg))
        if path == "/llms.txt":
            return 200, {"content-type": "text/plain"}, aso.render_llms_txt(base, reg)
        if path == "/llms-full.txt":
            return 200, {"content-type": "text/plain"}, aso.render_llms_full_txt(base, reg)
        if path == "/.well-known/agent.json":
            return 200, {"content-type": "application/json"}, json.dumps(aso.render_agent_card(base, reg))
        if path == "/.well-known/mcp.json":
            return 200, {"content-type": "application/json"}, json.dumps(aso.render_mcp_well_known(base, reg))
        if path == "/openapi.json":
            return 200, {"content-type": "application/json"}, json.dumps(aso.render_openapi_spec(base, reg))
        if path == "/robots.txt":
            return 200, {"content-type": "text/plain"}, aso.render_robots_txt(base, reg)
        if path == "/sitemap.xml":
            return 200, {"content-type": "application/xml"}, aso.render_sitemap_xml(base, reg)
        if path == "/catalog/search":
            qs = urllib.parse.parse_qs(parsed.query)
            q_terms = set((qs.get("q", [""])[0]).lower().split())
            scored = []
            for eid, entry in reg.entries.items():
                hay = f"{eid} {entry['capability']} {entry['description']}".lower()
                hits = sum(1 for t in q_terms if t in hay)
                if hits:
                    scored.append((hits, eid))
            scored.sort(key=lambda x: (-x[0], x[1]))
            results = [{"id": eid} for _, eid in scored[:5]]
            return 200, {"content-type": "application/json"}, json.dumps({"results": results})
        return 404, {}, '{"error":"not_found"}'

    disc = aso_eval.evaluate_self_discovery(base, http_get=_mock_get)
    assert disc["zero_404_pct"] == 100.0
    assert disc["endpoint_validity_pct"] == 100.0
    assert disc["llms_txt_compact_ok"] is True
    assert disc["top1_precision_pct"] >= 60.0
    assert disc["discoverability_score_pct"] >= 90.0
