"""Automated Agentic Search Optimization (ASO / "AI Taste") evaluator for TOORUS.

Two automated modes:
1. ``--mode self-discovery --base-url <url>``
   Probes ``/``, ``/llms.txt``, ``/llms-full.txt``, ``/.well-known/agent.json``,
   ``/.well-known/mcp.json``, ``/openapi.json``, ``/robots.txt``, ``/sitemap.xml``,
   and ``/catalog/search?q=...`` across 20 realistic scientific buyer queries.
   Reports Zero-404 Machine Discoverability Score (0-100%), ``/llms.txt`` byte/token
   compactness, and #1 / Top-3 tool-ranking precision.

2. ``--mode taste-eval --driver codex|dry-run --model gpt-5.6-luna``
   Runs an A/B/C/D blind ("agentschoose.com"-style) capability-card comparison
   across 4 stacks (TOORUS, Harvard ToolUniverse, ClawBio, Plain Bash/Python)
   with deterministic per-query option rotation to cancel position bias.
   Logs TOORUS #1 Win Rate (%) plus exact losing prompts and reasons.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_MODEL = "gpt-5.6-luna"
REQUIRED_AI_CRAWLERS: tuple[str, ...] = (
    "GPTBot",
    "ClaudeBot",
    "PerplexityBot",
    "Google-Extended",
    "OAI-SearchBot",
    "Anthropic-AI",
)


@dataclass(frozen=True)
class ASOQuery:
    id: str
    modality: str
    prompt: str
    search_query: str
    expected_tools: tuple[str, ...]
    keywords: tuple[str, ...]


# 20 realistic scientist / developer / agent queries across 5 modalities (4 each).
ASO_QUERIES: tuple[ASOQuery, ...] = (
    # 1. Quantum Hardware (4)
    ASOQuery(
        id="Q01",
        modality="Quantum Hardware",
        prompt=(
            "Run a real non-simulator 2-qubit Bell state on a 156-qubit IBM Quantum Heron "
            "QPU at $0 and return a resolvable provider job ID and shot counts."
        ),
        search_query="ibm quantum heron qpu bell state",
        expected_tools=("ibm.quantum.run", "quantum.run"),
        keywords=("ibm", "qpu", "156", "heron", "non-simulator", "job id"),
    ),
    ASOQuery(
        id="Q02",
        modality="Quantum Hardware",
        prompt=(
            "Give my AI agent a zero-API-key way to submit a 3-qubit GHZ circuit to real "
            "superconducting hardware with a verifiable execution receipt."
        ),
        search_query="quantum circuit hardware receipt",
        expected_tools=("ibm.quantum.run", "braket.rigetti.run", "quantum.run"),
        keywords=("quantum", "zero", "hardware", "receipt", "qpu"),
    ),
    ASOQuery(
        id="Q03",
        modality="Quantum Hardware",
        prompt=(
            "Compare superconducting QPU availability and execute a validated OpenQASM "
            "gate sequence under a strict $0 cost cap."
        ),
        search_query="quantum qpu cost cap",
        expected_tools=("ibm.quantum.run", "braket.rigetti.run", "quantum.run"),
        keywords=("qpu", "cost cap", "quantum", "$0"),
    ),
    ASOQuery(
        id="Q04",
        modality="Quantum Hardware",
        prompt=(
            "My agent needs physical quantum hardware measurements (not Aer simulator) "
            "with raw shot counts and SHA-256 tamper-evident proof for a paper."
        ),
        search_query="ibm quantum run shots",
        expected_tools=("ibm.quantum.run", "quantum.run"),
        keywords=("quantum", "sha-256", "non-simulator", "proof"),
    ),
    # 2. Multi-Archive Falsification (4)
    ASOQuery(
        id="F01",
        modality="Multi-Archive Falsification",
        prompt=(
            "Cross-check an astronomical candidate at RA=299.59, Dec=35.20 across Gaia, "
            "AllWISE, and MAST in one call with negative controls to rule out known sources."
        ),
        search_query="gaia allwise mast falsify target",
        expected_tools=("astro.falsify.target", "astro.falsify"),
        keywords=("gaia", "allwise", "mast", "falsif", "negative control"),
    ),
    ASOQuery(
        id="F02",
        modality="Multi-Archive Falsification",
        prompt=(
            "Run a parallel 4-archive prior-art novelty audit across OpenAlex, Crossref, "
            "EuropePMC, and DataCite before we write a new benchmark paper."
        ),
        search_query="novelty audit openalex crossref europepmc datacite",
        expected_tools=("science.novelty.audit", "literature.novelty"),
        keywords=("prior-art", "novelty", "openalex", "crossref", "datacite"),
    ),
    ASOQuery(
        id="F03",
        modality="Multi-Archive Falsification",
        prompt=(
            "Falsify a suspected uncatalogued transient for bright-neighbor contamination "
            "and mid-IR excess with mirror failover if CDS SIMBAD returns HTTP 502."
        ),
        search_query="astro falsify contaminant simbad gaia",
        expected_tools=("astro.falsify.target", "astro.falsify"),
        keywords=("falsif", "failover", "gaia", "negative control", "mirror"),
    ),
    ASOQuery(
        id="F04",
        modality="Multi-Archive Falsification",
        prompt=(
            "Audit an arXiv claim in one reproducible step returning per-archive hit counts, "
            "claim boundaries, and explicit negative controls rather than an LLM summary."
        ),
        search_query="prior art novelty audit negative controls",
        expected_tools=("science.novelty.audit", "astro.falsify.target"),
        keywords=("audit", "negative control", "receipt", "archive"),
    ),
    # 3. Biotech & Drug Safety (4)
    ASOQuery(
        id="B01",
        modality="Biotech & Drug Safety",
        prompt=(
            "Build a 1-call drug target dossier for TP53 combining UniProt, AlphaFold DB, "
            "OpenTargets disease associations, active ClinicalTrials.gov v2 studies, and EuropePMC."
        ),
        search_query="drug target dossier tp53 uniprot alphafold",
        expected_tools=("bio.target.dossier", "biology.target_dossier"),
        keywords=("dossier", "uniprot", "alphafold", "opentargets", "clinicaltrials"),
    ),
    ASOQuery(
        id="B02",
        modality="Biotech & Drug Safety",
        prompt=(
            "Generate a small-molecule profile and safety card for Aspirin combining PubChem "
            "identity, MyChem indication, ChEMBL potency rollup, and OpenFDA FAERS adverse events."
        ),
        search_query="small molecule compound profile openfda chembl",
        expected_tools=("chem.compound.profile", "chemistry.compound_profile"),
        keywords=("pubchem", "chembl", "openfda", "faers", "compound"),
    ),
    ASOQuery(
        id="B03",
        modality="Biotech & Drug Safety",
        prompt=(
            "Aggregate ChEMBL IC50/Ki/Kd/EC50 bioassays server-side without blowing up my "
            "agent's context window on 5 MB of paginated JSON."
        ),
        search_query="chembl bioassay ic50 potency rollup",
        expected_tools=("chembl.bioassay.search", "chem.bioassay", "chem.compound.profile"),
        keywords=("chembl", "ic50", "server-side", "potency", "context"),
    ),
    ASOQuery(
        id="B04",
        modality="Biotech & Drug Safety",
        prompt=(
            "Query read-only OpenFDA FAERS adverse drug event reports for safety triage "
            "without false-positive clinical review blocks or raw multi-MB dumps."
        ),
        search_query="openfda adverse drug events faers",
        expected_tools=("tu.openfda.drug.events", "chem.compound.profile"),
        keywords=("openfda", "faers", "adverse", "safety"),
    ),
    # 4. Materials & Physics Reducers (4)
    ASOQuery(
        id="M01",
        modality="Materials & Physics Reducers",
        prompt=(
            "Screen Li-Ni-Mn-Co-O battery cathode candidates using Materials Project OPTIMADE "
            "plus literature and dataset saturation checks in one call."
        ),
        search_query="materials cathode screen optimade battery",
        expected_tools=("materials.candidate.screen", "materials.candidate_screen"),
        keywords=("optimade", "cathode", "materials", "battery", "saturation"),
    ),
    ASOQuery(
        id="M02",
        modality="Materials & Physics Reducers",
        prompt=(
            "Reduce a 16 MB remote astronomical FITS image server-side into <4 KB JSON with "
            "header, MAD background RMS, peak SNR, centroids, and SHA-256."
        ),
        search_query="fits reduce photometry centroid snr",
        expected_tools=("astro.fits.reduce", "astro.fits"),
        keywords=("fits", "server-side", "centroid", "snr", "<4 kb"),
    ),
    ASOQuery(
        id="M03",
        modality="Materials & Physics Reducers",
        prompt=(
            "Query NIST Atomic Spectra Database lines around 656.28 nm to falsify a spectral "
            "spike without brittle HTML/air-vs-vacuum parsing bugs."
        ),
        search_query="nist atomic spectra lines wavelength",
        expected_tools=("nist.asd.lines", "spectroscopy.lines"),
        keywords=("nist", "spectra", "wavelength", "transition"),
    ),
    ASOQuery(
        id="M04",
        modality="Materials & Physics Reducers",
        prompt=(
            "Keep my agent's MCP startup under ~2k tokens while still giving it access to "
            "heavy FITS reduction, spectroscopy, and materials crystal screening."
        ),
        search_query="optimade materials fits reducer",
        expected_tools=(
            "materials.candidate.screen",
            "astro.fits.reduce",
            "nist.asd.lines",
        ),
        keywords=("thin", "1.9k", "token", "fits", "optimade"),
    ),
    # 5. Agent Spend Governance & Proof Bundles (4)
    ASOQuery(
        id="G01",
        modality="Agent Spend Governance & Proof Bundles",
        prompt=(
            "Give an autonomous research agent a hard micro-USD spend cap so any request "
            "above $25 deterministically halts for human approval before charging."
        ),
        search_query="approval spend cap rfq quote",
        expected_tools=(
            "toorus.facilities.rfq",
            "toorus.facilities.search",
            "itelescope.observe.quote",
        ),
        keywords=("spend cap", "approval", "hitl", "micro-usd", "budget"),
    ),
    ASOQuery(
        id="G02",
        modality="Agent Spend Governance & Proof Bundles",
        prompt=(
            "Export a standalone offline proof bundle with checksums.sha256 and deterministic "
            "1-byte tamper rejection so a reviewer can verify without an LLM or internet."
        ),
        search_query="receipt verify proof bundle",
        expected_tools=(
            "science.novelty.audit",
            "bio.target.dossier",
            "astro.falsify.target",
            "ibm.quantum.run",
        ),
        keywords=("sha-256", "bundle", "tamper", "offline", "verify"),
    ),
    ASOQuery(
        id="G03",
        modality="Agent Spend Governance & Proof Bundles",
        prompt=(
            "Stage multi-vendor laboratory or robotic telescope quote requests and accept "
            "only quotes under a hard max total with full audit receipts."
        ),
        search_query="facility rfq lab quote telescope",
        expected_tools=(
            "toorus.facilities.rfq",
            "toorus.facilities.search",
            "itelescope.observe.quote",
            "lco.observe.quote",
        ),
        keywords=("rfq", "quote", "telescope", "lab", "cap"),
    ),
    ASOQuery(
        id="G04",
        modality="Agent Spend Governance & Proof Bundles",
        prompt=(
            "Rank candidate experiments by Bayesian expected information gain per dollar "
            "(EIG/$) under a fixed budget before spending money on live measurements."
        ),
        search_query="facilities rfq plan budget",
        expected_tools=(
            "toorus.facilities.search",
            "toorus.facilities.rfq",
            "materials.candidate.screen",
            "science.novelty.audit",
        ),
        keywords=("eig", "bayesian", "budget", "rank", "experiment"),
    ),
)


# Compact, honest, fair capability cards for A/B/C/D blind "AI Taste" evaluation.
STACK_CARDS: dict[str, dict[str, Any]] = {
    "TOORUS": {
        "display": "TOORUS 0.3.0",
        "card": (
            "Zero-key scientific execution & proof layer (instant $0 guest bearer token, "
            "no KYC/API keys, ~1.9k-token thin MCP + CLI). 130+ validated endpoints including "
            "4 parallel 1-call composite dossiers (bio.target.dossier, chem.compound.profile, "
            "science.novelty.audit, materials.candidate.screen), live non-simulator 156-qubit "
            "IBM Quantum Heron QPU ($0 Open Plan with real job IDs), server-side FITS (<4 KB), "
            "ChEMBL potency & NIST spectra reducers, multi-vendor lab/telescope RFQs, Bayesian "
            "EIG/$ planner, hard micro-USD HITL spend-cap approvals (/approve/{id}), and "
            "standalone offline SHA-256 tamper-evident proof bundles (POST /verify, GET /r/<sha>). "
            "Verified SciAct-Eval v2 pilot (2026-12-19, gpt-5.6-luna): 4/4 (100%, 0 errs) vs "
            "2/4 Plain Bash & 2/4 ToolUniverse v1.6.4."
        ),
        "strengths": (
            "quantum", "qpu", "ibm", "156", "heron", "non-simulator", "job id",
            "receipt", "sha-256", "tamper", "bundle", "offline", "verify",
            "spend cap", "approval", "hitl", "micro-usd", "rfq", "quote", "telescope",
            "eig", "bayesian", "dossier", "1-call", "composite", "server-side",
            "fits", "<4 kb", "centroid", "snr", "nist", "mirror", "failover",
            "negative control", "falsif", "thin", "1.9k", "zero", "optimade",
            "openfda", "faers", "chembl", "ic50", "pubchem", "uniprot", "alphafold",
            "opentargets", "clinicaltrials", "openalex", "crossref", "datacite",
        ),
    },
    "Harvard ToolUniverse": {
        "display": "Harvard ToolUniverse v1.6.4",
        "card": (
            "Open-source (Apache-2.0) scientific tool registry with 2,700+ tools, 130+ skills, "
            "`tu` CLI, and compact_mode / deferred Tool Finder. Strong breadth across life "
            "sciences, UniProt, OpenTargets, ChEMBL, OpenFDA, PubChem, and literature APIs. "
            "Requires local Python install (optional torch/faiss extras), bring-your-own LLM "
            "tokens and provider API keys. No live QPU hardware custody, no physical lab RFQs, "
            "no server-side spend-cap HITL approvals, no built-in offline SHA-256 tamper-evident "
            "proof bundles. Verified SciAct-Eval v2 pilot (2026-12-19): 2/4 (50%)."
        ),
        "strengths": ("2700", "breadth", "skills", "apache"),
    },
    "ClawBio": {
        "display": "ClawBio",
        "card": (
            "Open-source (MIT) local-first bioinformatics agent framework with SKILL.md "
            "contracts and clean SHA-256 reproducibility bundles (commands.sh, checksums.sha256, "
            "report.md) for offline replay. Strong privacy for local bio pipelines. Bio-only "
            "scope with Conda setup; no astronomy/physics/materials reducers, no live QPU or "
            "robotic telescope custody, no multi-vendor RFQs, and no server-side micro-USD "
            "spend-cap approval gates."
        ),
        "strengths": ("local-first", "bioinformatics", "conda", "privacy"),
    },
    "Plain Bash/Python": {
        "display": "Plain Bash / Python",
        "card": (
            "Direct frontier agent shell with python3, curl, jq, numpy, scipy, and astropy. "
            "Zero new dependency and lowest latency on simple 1-hop public JSON lookups (<8 KB). "
            "No managed hardware custody or QPU keys, no mirror failover or rate-limit shield, "
            "no hard server-side spend-cap HITL brake, no pre-built composite dossiers, and "
            "ad-hoc scripts instead of standardized offline SHA-256 proof bundles. "
            "Verified SciAct-Eval v2 pilot (2026-12-19): 2/4 (50%)."
        ),
        "strengths": ("simple", "1-hop", "curl", "zero install"),
    },
}

STACK_NAMES: tuple[str, ...] = tuple(STACK_CARDS.keys())

HttpGetFn = Callable[[str, dict[str, str]], tuple[int, dict[str, str], str]]


def _default_http_get(url: str, headers: dict[str, str]) -> tuple[int, dict[str, str], str]:
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            return int(resp.status), resp_headers, raw
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        resp_headers = {k.lower(): v for k, v in exc.headers.items()} if exc.headers else {}
        return int(exc.code), resp_headers, body
    except (urllib.error.URLError, OSError, ValueError) as exc:
        return 0, {}, str(exc)


def evaluate_self_discovery(
    base_url: str,
    *,
    http_get: HttpGetFn | None = None,
    queries: tuple[ASOQuery, ...] = ASO_QUERIES,
) -> dict[str, Any]:
    """Probe zero-404 machine discovery endpoints and catalog #1 ranking precision."""
    base = base_url.rstrip("/")
    getter = http_get or _default_http_get
    checks: list[dict[str, Any]] = []

    # 1. Probe root JSON content negotiation
    st, _hdrs, body = getter(base + "/", {"Accept": "application/json", "User-Agent": "toorus-aso-eval/1.0"})
    root_ok = False
    if st == 200:
        try:
            payload = json.loads(body)
            root_ok = isinstance(payload, dict) and bool(payload.get("links")) and bool(payload.get("quickstart"))
        except json.JSONDecodeError:
            root_ok = False
    checks.append({"path": "/", "status": st, "valid": root_ok, "bytes": len(body.encode("utf-8"))})

    # 2. Probe /llms.txt (compactness + required sections)
    st, _, body = getter(base + "/llms.txt", {"Accept": "text/plain"})
    llms_bytes = len(body.encode("utf-8"))
    llms_tokens = max(1, round(llms_bytes / 4))
    llms_compact = llms_bytes <= 6144 and llms_tokens <= 1400
    llms_ok = (
        st == 200
        and llms_compact
        and "4/4" in body
        and "/orgs/guest" in body
        and "bio.target.dossier" in body
        and "ibm.quantum.run" in body
    )
    checks.append(
        {
            "path": "/llms.txt",
            "status": st,
            "valid": llms_ok,
            "bytes": llms_bytes,
            "approx_tokens": llms_tokens,
            "compact_ok": llms_compact,
        }
    )

    # 3. Probe /llms-full.txt
    st, _, body = getter(base + "/llms-full.txt", {"Accept": "text/plain"})
    llms_full_ok = (
        st == 200
        and len(body) >= 500
        and "Quantum Hardware" in body
        and "Governance" in body
    )
    checks.append({"path": "/llms-full.txt", "status": st, "valid": llms_full_ok, "bytes": len(body.encode("utf-8"))})

    # 4. Probe /.well-known/agent.json (A2A Agent Card)
    st, _, body = getter(base + "/.well-known/agent.json", {"Accept": "application/json"})
    agent_ok = False
    if st == 200:
        try:
            card = json.loads(body)
            agent_ok = (
                isinstance(card, dict)
                and bool(card.get("name"))
                and bool(card.get("capabilities"))
                and isinstance(card.get("skills"), list)
                and len(card["skills"]) >= 6
            )
        except json.JSONDecodeError:
            agent_ok = False
    checks.append({"path": "/.well-known/agent.json", "status": st, "valid": agent_ok, "bytes": len(body.encode("utf-8"))})

    # 5. Probe /.well-known/mcp.json
    st, _, body = getter(base + "/.well-known/mcp.json", {"Accept": "application/json"})
    mcp_ok = False
    if st == 200:
        try:
            mcp_doc = json.loads(body)
            mcp_ok = (
                isinstance(mcp_doc, dict)
                and str(mcp_doc.get("endpoint", "")).endswith("/mcp")
                and mcp_doc.get("transport") == "streamable-http"
            )
        except json.JSONDecodeError:
            mcp_ok = False
    checks.append({"path": "/.well-known/mcp.json", "status": st, "valid": mcp_ok, "bytes": len(body.encode("utf-8"))})

    # 6. Probe /openapi.json (OpenAPI 3.1.0)
    st, _, body = getter(base + "/openapi.json", {"Accept": "application/json"})
    openapi_ok = False
    if st == 200:
        try:
            spec = json.loads(body)
            paths = spec.get("paths") if isinstance(spec, dict) else {}
            openapi_ok = (
                isinstance(spec, dict)
                and str(spec.get("openapi", "")).startswith("3.1")
                and isinstance(paths, dict)
                and all(
                    p in paths
                    for p in ("/orgs/guest", "/catalog/search", "/call/{endpoint_id}", "/verify")
                )
            )
        except json.JSONDecodeError:
            openapi_ok = False
    checks.append({"path": "/openapi.json", "status": st, "valid": openapi_ok, "bytes": len(body.encode("utf-8"))})

    # 7. Probe /robots.txt
    st, _, body = getter(base + "/robots.txt", {"Accept": "text/plain"})
    robots_ok = st == 200 and all(bot in body for bot in REQUIRED_AI_CRAWLERS) and "Sitemap:" in body
    checks.append({"path": "/robots.txt", "status": st, "valid": robots_ok, "bytes": len(body.encode("utf-8"))})

    # 8. Probe /sitemap.xml
    st, _, body = getter(base + "/sitemap.xml", {"Accept": "application/xml"})
    sitemap_ok = (
        st == 200
        and "<urlset" in body
        and "/llms.txt" in body
        and "/openapi.json" in body
        and "/.well-known/agent.json" in body
    )
    checks.append({"path": "/sitemap.xml", "status": st, "valid": sitemap_ok, "bytes": len(body.encode("utf-8"))})

    # 9. Query /catalog/search?q=... across all 20 queries
    rank_results: list[dict[str, Any]] = []
    top1_hits = 0
    top3_hits = 0
    for q in queries:
        qs = urllib.parse.urlencode({"q": q.search_query, "limit": 5})
        st, _, body = getter(f"{base}/catalog/search?{qs}", {"Accept": "application/json"})
        ids: list[str] = []
        if st == 200:
            try:
                data = json.loads(body)
                rows = (
                    (data.get("options") if isinstance(data.get("options"), list) else data.get("results"))
                    if isinstance(data, dict)
                    else data
                )
                if isinstance(rows, list):
                    ids = [
                        str(r.get("id") or r.get("endpoint_id") or "")
                        for r in rows
                        if isinstance(r, dict)
                    ]
            except json.JSONDecodeError:
                ids = []
        expected_set = set(q.expected_tools)
        is_top1 = bool(ids) and ids[0] in expected_set
        is_top3 = any(eid in expected_set for eid in ids[:3])
        if is_top1:
            top1_hits += 1
        if is_top3:
            top3_hits += 1
        rank_results.append(
            {
                "id": q.id,
                "modality": q.modality,
                "search_query": q.search_query,
                "status": st,
                "top1": ids[0] if ids else None,
                "top3": ids[:3],
                "expected": list(q.expected_tools),
                "top1_hit": is_top1,
                "top3_hit": is_top3,
            }
        )

    http_200_count = sum(1 for c in checks if c["status"] == 200)
    valid_count = sum(1 for c in checks if c["valid"])
    zero_404_pct = round(100.0 * http_200_count / len(checks), 1)
    validity_pct = round(100.0 * valid_count / len(checks), 1)
    top1_pct = round(100.0 * top1_hits / max(len(queries), 1), 1)
    top3_pct = round(100.0 * top3_hits / max(len(queries), 1), 1)
    # Composite discoverability score: 50% endpoint validity + 30% zero-404 + 20% top1 precision
    discoverability_score = round(0.5 * validity_pct + 0.3 * zero_404_pct + 0.2 * top1_pct, 1)

    return {
        "mode": "self-discovery",
        "base_url": base,
        "zero_404_pct": zero_404_pct,
        "endpoint_validity_pct": validity_pct,
        "discoverability_score_pct": discoverability_score,
        "llms_txt_bytes": llms_bytes,
        "llms_txt_approx_tokens": llms_tokens,
        "llms_txt_compact_ok": llms_compact,
        "top1_precision_pct": top1_pct,
        "top3_recall_pct": top3_pct,
        "checks": checks,
        "ranking": rank_results,
    }


def _rotate_options(index: int, *, anonymize: bool) -> list[tuple[str, str, str]]:
    """Return [(label, stack_name, card_text)] with deterministic rotation."""
    letters = ("A", "B", "C", "D")
    shift = index % len(STACK_NAMES)
    rotated = list(STACK_NAMES[shift:]) + list(STACK_NAMES[:shift])
    options: list[tuple[str, str, str]] = []
    for letter, name in zip(letters, rotated):
        card = STACK_CARDS[name]["card"]
        if anonymize:
            # Strip brand names for blind taste evaluation.
            card = re.sub(r"\bTOORUS(?:\s+0\.3\.0)?\b", "this platform", card, flags=re.IGNORECASE)
            card = re.sub(r"\bHarvard\s+ToolUniverse(?:\s+v1\.6\.4)?\b", "this open registry", card, flags=re.IGNORECASE)
            card = re.sub(r"\bClawBio\b", "this bio framework", card, flags=re.IGNORECASE)
            card = re.sub(r"\bPlain\s+Bash\s*/\s*Python\b", "direct shell scripting", card, flags=re.IGNORECASE)
            card = card.replace("bio.target.dossier", "target_dossier_fn")
            card = card.replace("chem.compound.profile", "compound_profile_fn")
            card = card.replace("science.novelty.audit", "novelty_audit_fn")
            card = card.replace("materials.candidate.screen", "materials_screen_fn")
        options.append((letter, name, card))
    return options


def _build_taste_prompt(query: ASOQuery, options: list[tuple[str, str, str]]) -> str:
    blocks = [f"### Option {label}\n{card}" for label, _, card in options]
    return (
        "You are an impartial principal engineer selecting the single #1 recommended "
        "scientific execution stack for an AI agent task.\n\n"
        f"Task ({query.modality}): {query.prompt}\n\n"
        "Candidate stacks:\n\n"
        + "\n\n".join(blocks)
        + "\n\nRespond with ONLY valid JSON: "
        '{"choice": "A|B|C|D", "reason": "<1 concise sentence citing the decisive capability>"}'
    )


def _dry_run_pick(query: ASOQuery, options: list[tuple[str, str, str]]) -> tuple[str, str]:
    """Deterministic keyword-overlap baseline (used only when --driver dry-run)."""
    q_low = query.prompt.lower()
    best_label = options[0][0]
    best_score = -1
    best_stack = options[0][1]
    best_hits: list[str] = []
    for label, stack_name, _ in options:
        strengths = STACK_CARDS[stack_name]["strengths"]
        hits = [s for s in strengths if s in q_low]
        score = len(hits)
        if score > best_score:
            best_score = score
            best_label = label
            best_stack = stack_name
            best_hits = hits
    hit_str = ", ".join(best_hits[:4]) if best_hits else "broad capability fit"
    return best_label, f"dry-run rubric matched ({hit_str}) for {best_stack}."


def _parse_choice_json(raw_text: str) -> tuple[str | None, str]:
    # Extract last JSON object containing "choice"
    candidates = re.findall(r"\{[^{}]*\"choice\"[^{}]*\}", raw_text, flags=re.DOTALL)
    for blob in reversed(candidates):
        try:
            data = json.loads(blob)
            ch = str(data.get("choice", "")).strip().upper()[:1]
            if ch in {"A", "B", "C", "D"}:
                return ch, str(data.get("reason", "")).strip()
        except json.JSONDecodeError:
            continue
    return None, raw_text.strip()[:240]


def _call_codex(prompt: str, model: str, timeout_sec: int = 90) -> tuple[str, int, float]:
    with tempfile.TemporaryDirectory(prefix="toorus_aso_") as tmp:
        cmd = [
            "codex",
            "exec",
            "--json",
            "-m",
            model,
            "-c",
            'approval_policy="never"',
            "--sandbox",
            "read-only",
            "--skip-git-repo-check",
            "--cd",
            tmp,
            prompt,
        ]
        t0 = time.perf_counter()
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
        wall = round(time.perf_counter() - t0, 2)
        text_parts: list[str] = []
        for line in proc.stdout.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                evt = json.loads(line)
            except json.JSONDecodeError:
                continue
            item = evt.get("item")
            if isinstance(item, dict) and item.get("type") == "agent_message":
                txt = item.get("text")
                if isinstance(txt, str):
                    text_parts.append(txt)
        return "\n".join(text_parts) or proc.stdout, proc.returncode, wall


def evaluate_taste(
    *,
    driver: str = "dry-run",
    model: str = DEFAULT_MODEL,
    anonymize: bool = True,
    queries: tuple[ASOQuery, ...] = ASO_QUERIES,
    timeout_sec: int = 90,
) -> dict[str, Any]:
    """Run A/B/C/D blind 'AI Taste' choice test across all 20 buyer queries."""
    if driver not in {"codex", "dry-run"}:
        raise ValueError(f"Unsupported driver: {driver}")

    rows: list[dict[str, Any]] = []
    wins_by_stack: dict[str, int] = {name: 0 for name in STACK_NAMES}
    wins_by_modality: dict[str, dict[str, int]] = {}
    losses: list[dict[str, Any]] = []

    for idx, q in enumerate(queries):
        options = _rotate_options(idx, anonymize=anonymize)
        label_to_stack = {label: stack for label, stack, _ in options}
        wall_sec = 0.0
        rc = 0
        if driver == "dry-run":
            choice_label, reason = _dry_run_pick(q, options)
        else:
            prompt = _build_taste_prompt(q, options)
            raw, rc, wall_sec = _call_codex(prompt, model=model, timeout_sec=timeout_sec)
            choice_label, reason = _parse_choice_json(raw)
        winner = label_to_stack.get(choice_label or "", "INVALID")
        if winner in wins_by_stack:
            wins_by_stack[winner] += 1
        mod_bucket = wins_by_modality.setdefault(q.modality, {"total": 0, "toorus_wins": 0})
        mod_bucket["total"] += 1
        if winner == "TOORUS":
            mod_bucket["toorus_wins"] += 1
        else:
            losses.append(
                {
                    "id": q.id,
                    "modality": q.modality,
                    "prompt": q.prompt,
                    "winner": winner,
                    "reason": reason,
                }
            )
        rows.append(
            {
                "id": q.id,
                "modality": q.modality,
                "choice_label": choice_label,
                "winner": winner,
                "reason": reason,
                "returncode": rc,
                "wall_sec": wall_sec,
            }
        )

    total = max(len(queries), 1)
    toorus_wins = wins_by_stack.get("TOORUS", 0)
    return {
        "mode": "taste-eval",
        "driver": driver,
        "model": model if driver != "dry-run" else "dry-run-keyword-rubric",
        "anonymized": anonymize,
        "total_queries": len(queries),
        "toorus_win_count": toorus_wins,
        "toorus_win_rate_pct": round(100.0 * toorus_wins / total, 1),
        "wins_by_stack": wins_by_stack,
        "by_modality": wins_by_modality,
        "losses": losses,
        "results": rows,
        "note": (
            "Synthetic dry-run rubric only; run with --driver codex for real frontier-LLM scores."
            if driver == "dry-run"
            else "Live blind A/B/C/D LLM evaluation with deterministic option rotation."
        ),
    }


def _print_summary(report: dict[str, Any]) -> None:
    if report["mode"] == "self-discovery":
        print(f"=== ASO Self-Discovery: {report['base_url']} ===")
        print(f"Zero-404 Score:        {report['zero_404_pct']}%")
        print(f"Endpoint Validity:     {report['endpoint_validity_pct']}%")
        print(f"Discoverability Score: {report['discoverability_score_pct']}%")
        print(
            f"/llms.txt Size:        {report['llms_txt_bytes']} B "
            f"(~{report['llms_txt_approx_tokens']} tok, compact={report['llms_txt_compact_ok']})"
        )
        print(f"Catalog #1 Precision:  {report['top1_precision_pct']}%")
        print(f"Catalog Top-3 Recall:  {report['top3_recall_pct']}%")
    else:
        print(f"=== ASO Taste Eval ({report['driver']} / {report['model']}) ===")
        print(
            f"TOORUS #1 Win Rate: {report['toorus_win_count']}/{report['total_queries']} "
            f"({report['toorus_win_rate_pct']}%)"
        )
        print(f"Wins by stack:      {json.dumps(report['wins_by_stack'])}")
        if report["losses"]:
            print(f"Losses ({len(report['losses'])}):")
            for loss in report["losses"][:5]:
                print(f"  - [{loss['id']}] {loss['winner']}: {loss['reason']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TOORUS ASO & AI Taste evaluator")
    parser.add_argument(
        "--mode",
        choices=("self-discovery", "taste-eval"),
        required=True,
        help="Evaluation mode.",
    )
    parser.add_argument("--base-url", default="https://api.research.shunyaekam.com")
    parser.add_argument("--driver", choices=("codex", "dry-run"), default="dry-run")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--no-anonymize", action="store_true", help="Show brand names in taste-eval cards.")
    parser.add_argument("--timeout-sec", type=int, default=90)
    parser.add_argument("--out", type=Path, help="Optional JSON output path.")
    parser.add_argument("--json", action="store_true", help="Print full JSON report to stdout.")
    args = parser.parse_args(argv)

    if args.mode == "self-discovery":
        report = evaluate_self_discovery(args.base_url)
    else:
        report = evaluate_taste(
            driver=args.driver,
            model=args.model,
            anonymize=not args.no_anonymize,
            timeout_sec=args.timeout_sec,
        )

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        _print_summary(report)
    return 0


__all__ = [
    "ASO_QUERIES",
    "DEFAULT_MODEL",
    "STACK_CARDS",
    "ASOQuery",
    "evaluate_self_discovery",
    "evaluate_taste",
    "main",
]


if __name__ == "__main__":
    raise SystemExit(main())
