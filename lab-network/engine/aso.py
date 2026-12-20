"""Zero-404 machine-first discovery engine for TOORUS (ASO / AI Taste layer).

Pure, fast, deterministic generators with zero mandatory runtime dependencies.
All generators accept ``(base_url, registry, *, recent_receipts=None)`` so
they can be mounted directly into Starlette/FastAPI or tested in isolation.
"""

from __future__ import annotations

import html
import json
import re
from collections.abc import Callable
from typing import Any
from urllib.parse import quote
from xml.sax.saxutils import escape as xml_escape

VERSION = "0.3.0"
DEFAULT_BASE_URL = "https://api.research.shunyaekam.com"
DEFAULT_PUBLIC_SITE = "https://research.shunyaekam.com"
REPO_URL = "https://github.com/shunyaekam/oo-research"
PYPI_PACKAGE = "toorus"

# Verified verbatim numbers from lab-network/benchmarks/sciact_bench/v2/PILOT_REPORT_2026-12-19.md
PILOT_BENCHMARK: dict[str, Any] = {
    "suite": "SciAct-Eval v2",
    "date": "2026-12-19",
    "driver": "codex",
    "model": "gpt-5.6-luna",
    "tasks_total": 4,
    "external_spend_usd": 0.0,
    "scores": {
        "toorus_cli": {"passed": 4, "total": 4, "pct": 100.0, "errors": 0},
        "bash_python": {"passed": 2, "total": 4, "pct": 50.0, "errors": 1},
        "tooluniverse_v1_6_4": {"passed": 2, "total": 4, "pct": 50.0, "errors": 2},
    },
    "qpu_proof": {
        "backend": "ibm_kingston",
        "num_qubits": 156,
        "is_simulator": False,
        "job_id": "dcjgrhsf4m3s73cerbeg",
        "shots": 256,
        "counts": {"00": 121, "01": 3, "10": 5, "11": 127},
        "bell_fidelity": 0.96875,
        "cost_usd": 0.0,
    },
    "composite_speedup": {
        "task": "T1.2",
        "target": "TP53",
        "toorus_wall_sec": 36.7,
        "toorus_cmds": 4,
        "bash_wall_sec": 98.1,
        "bash_cmds": 13,
        "tooluniverse_wall_sec": 84.0,
        "tooluniverse_cmds": 6,
    },
    "report_path": "lab-network/benchmarks/sciact_bench/v2/PILOT_REPORT_2026-12-19.md",
}

AI_CRAWLERS: tuple[str, ...] = (
    "GPTBot",
    "ClaudeBot",
    "PerplexityBot",
    "Google-Extended",
    "OAI-SearchBot",
    "Anthropic-AI",
)

FLAGSHIP_TOOLS: tuple[dict[str, str], ...] = (
    {
        "id": "science.novelty.audit",
        "required": "query",
        "price": "$0",
        "summary": "1-call 4-archive prior-art audit (OpenAlex, Crossref, EuropePMC, DataCite)",
    },
    {
        "id": "bio.target.dossier",
        "required": "gene_symbol",
        "price": "$0",
        "summary": "1-call drug target dossier (UniProt, AlphaFold, OpenTargets, ClinicalTrials, EuropePMC)",
    },
    {
        "id": "chem.compound.profile",
        "required": "compound",
        "price": "$0",
        "summary": "1-call small-molecule profile + safety card (PubChem, MyChem, ChEMBL, OpenFDA)",
    },
    {
        "id": "materials.candidate.screen",
        "required": "elements",
        "price": "$0",
        "summary": "1-call cathode/crystal screen (OPTIMADE, OpenAlex, DataCite)",
    },
    {
        "id": "ibm.quantum.run",
        "required": "qubits, shots, gates",
        "price": "$0 free / PAYG",
        "summary": "156-qubit IBM Quantum Heron QPU execution (non-simulator receipt)",
    },
    {
        "id": "astro.falsify.target",
        "required": "ra, dec",
        "price": "$0",
        "summary": "1-call astronomy falsification (Gaia, AllWISE, MAST, optional NIST)",
    },
    {
        "id": "astro.fits.reduce",
        "required": "url",
        "price": "$0",
        "summary": "Server-side FITS photometry reducer (<4 KB JSON + SHA-256 receipt)",
    },
    {
        "id": "chembl.bioassay.search",
        "required": "target_chembl_id | molecule_chembl_id",
        "price": "$0",
        "summary": "Server-side ChEMBL IC50/Ki/Kd/EC50 potency rollup + receipt",
    },
    {
        "id": "nist.asd.lines",
        "required": "wavelength_nm",
        "price": "$0",
        "summary": "NIST Atomic Spectra transition lookup & spike falsification",
    },
    {
        "id": "tu.openfda.drug.events",
        "required": "search",
        "price": "$0",
        "summary": "OpenFDA FAERS adverse drug event search (read-only)",
    },
)

DOMAIN_ORDER: tuple[str, ...] = (
    "Composite Workflows",
    "Quantum Hardware",
    "Astronomy & Physics",
    "Biotech & Chemistry",
    "Materials & Earth",
    "Governance & Proof",
)

SKILL_SLUGS: tuple[tuple[str, str], ...] = (
    ("audit-paper", "Audit any arXiv/DOI paper against raw primary datasets with null checks"),
    ("hunt-empirical", "Sweep live $0 empirical frontiers with mandatory falsification"),
    ("measure-live", "Escalate to live QPUs, KiwiSDR, robotic telescopes, and lab RFQs"),
)

_BROWSER_ACCEPT_RE = re.compile(r"\btext/html\b", re.IGNORECASE)
_JSON_ACCEPT_RE = re.compile(r"\bapplication/json\b", re.IGNORECASE)
_AGENT_UA_RE = re.compile(
    r"(curl|wget|httpie|python-requests|httpx|aiohttp|undici|node-fetch|go-http-client|"
    r"codex|claude|openai|anthropic|gptbot|claudebot|perplexitybot|oai-searchbot|"
    r"cursor|mcp|toorus|agent|bot|crawler|spider|scraper)",
    re.IGNORECASE,
)


def _normalize_base_url(base_url: str | None) -> str:
    cleaned = (base_url or DEFAULT_BASE_URL).strip().rstrip("/")
    if not cleaned:
        return DEFAULT_BASE_URL
    if not cleaned.startswith(("https://", "http://")):
        return "https://" + cleaned
    return cleaned


def _entries_map(registry: Any) -> dict[str, dict[str, Any]]:
    if registry is None:
        return {}
    entries = getattr(registry, "entries", None)
    if isinstance(entries, dict):
        return entries
    if isinstance(registry, dict):
        return registry
    return {}


def _extract_required_params(entry: dict[str, Any]) -> str:
    schema = entry.get("input_schema")
    if not isinstance(schema, dict):
        return "none"
    req = schema.get("required")
    if isinstance(req, list) and req:
        return ", ".join(str(k) for k in req)
    any_of = schema.get("anyOf")
    if isinstance(any_of, list) and any_of:
        alts: list[str] = []
        for branch in any_of:
            if isinstance(branch, dict):
                b_req = branch.get("required")
                if isinstance(b_req, list) and b_req:
                    alts.append(" + ".join(str(k) for k in b_req))
        if alts:
            return " | ".join(dict.fromkeys(alts))
    return "none"


def _format_price(entry: dict[str, Any]) -> str:
    mode = str(entry.get("mode", "free"))
    price_micro = int(entry.get("price_micro") or 0)
    if mode == "free" or (mode == "metered" and price_micro == 0):
        return "$0"
    if mode == "byok":
        return "BYOK ($0 wallet)"
    if mode == "quote":
        return "quote"
    if price_micro >= 10_000:
        return f"${price_micro / 1_000_000:.2f}"
    return f"${price_micro / 1_000_000:.4f}"


def _classify_domain(eid: str, entry: dict[str, Any]) -> str:
    meta = entry.get("metadata") if isinstance(entry.get("metadata"), dict) else {}
    cap = str(entry.get("capability", "")).lower()
    desc = str(entry.get("description", "")).lower()
    eid_l = eid.lower()
    if meta.get("composite") or eid_l in {
        "science.novelty.audit",
        "bio.target.dossier",
        "chem.compound.profile",
        "materials.candidate.screen",
    }:
        return "Composite Workflows"
    if any(
        k in eid_l or k in cap
        for k in ("quantum", "ibm.quantum", "braket.", "iqm.", "ionq.", "rigetti", "quera", "dwave")
    ):
        return "Quantum Hardware"
    if any(
        k in eid_l or k in cap
        for k in (
            "astro",
            "gaia",
            "simbad",
            "vizier",
            "mast",
            "wise",
            "mpc",
            "neocp",
            "horizons",
            "telescope",
            "lco",
            "itelescope",
            "nist",
            "spectro",
            "kiwisdr",
            "cern",
            "fits",
            "physics",
        )
    ):
        return "Astronomy & Physics"
    if any(
        k in eid_l or k in cap
        for k in (
            "bio",
            "chem",
            "drug",
            "fda",
            "openfda",
            "pubchem",
            "pdbe",
            "uniprot",
            "alphafold",
            "geo",
            "ncbi",
            "gtdb",
            "clinical",
            "target",
            "mychem",
            "metabol",
            "protein",
            "dna",
            "opentargets",
        )
    ):
        return "Biotech & Chemistry"
    if any(
        k in eid_l or k in cap
        for k in (
            "material",
            "optimade",
            "starrydata",
            "battery",
            "crystal",
            "earth",
            "usgs",
            "lidar",
            "noaa",
            "osm",
            "satellite",
            "skyfi",
            "weather",
            "tide",
            "climate",
        )
    ):
        return "Materials & Earth"
    if any(
        k in eid_l or k in cap or k in desc
        for k in (
            "receipt",
            "verify",
            "bundle",
            "approval",
            "rfq",
            "facility",
            "facilities",
            "quote",
            "order",
            "governance",
            "plan",
            "audit",
            "ecl.",
            "lab_inbox",
            "toorus.facilities",
        )
    ) or entry.get("kind") in {"lab_inbox", "lab_api"}:
        return "Governance & Proof"
    return "Astronomy & Physics" if "tap" in eid_l or "sky" in eid_l else "Biotech & Chemistry"


def _summarize_counts(entries: dict[str, dict[str, Any]]) -> dict[str, int]:
    total = len(entries)
    free = sum(
        1
        for e in entries.values()
        if e.get("mode") == "free" or int(e.get("price_micro") or 0) == 0
    )
    composites = sum(
        1
        for eid, e in entries.items()
        if (isinstance(e.get("metadata"), dict) and e["metadata"].get("composite"))
        or eid
        in {
            "science.novelty.audit",
            "bio.target.dossier",
            "chem.compound.profile",
            "materials.candidate.screen",
        }
    )
    return {"total": total, "free": free, "composites": composites}


def wants_json(accept: str = "", user_agent: str = "") -> bool:
    """Return True when a GET / caller prefers JSON (agents, curl, API clients)."""
    acc = (accept or "").strip()
    ua = (user_agent or "").strip()
    if _JSON_ACCEPT_RE.search(acc):
        return True
    if _AGENT_UA_RE.search(ua) and not _BROWSER_ACCEPT_RE.search(acc):
        return True
    if not _BROWSER_ACCEPT_RE.search(acc) and acc in {"", "*/*"} and ua:
        return bool(_AGENT_UA_RE.search(ua))
    return False


def _short_desc(entry: dict[str, Any], max_len: int = 120) -> str:
    text = " ".join(str(entry.get("description") or "").split())
    if not text:
        return f"{entry.get('provider', 'TOORUS')} {entry.get('capability', 'endpoint')}"
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + "…"


def render_llms_txt(
    base_url: str,
    registry: Any,
    *,
    recent_receipts: list[dict[str, Any]] | None = None,
) -> str:
    """Render ultra-compact (<1,400 tok / <6 KB) standard llms.txt index."""
    base = _normalize_base_url(base_url)
    entries = _entries_map(registry)
    counts = _summarize_counts(entries)
    catalog_label = f"{counts['total']} live endpoints ({counts['free']} at $0)" if counts["total"] else "130+ validated endpoints"
    flagship_rows: list[str] = []
    for item in FLAGSHIP_TOOLS:
        eid = item["id"]
        live = entries.get(eid)
        req = _extract_required_params(live) if live else item["required"]
        price = _format_price(live) if live else item["price"]
        flagship_rows.append(
            f"| `{eid}` | `{req}` | {price} | {item['summary']} |"
        )
    receipt_line = ""
    if recent_receipts:
        first_sha = str(recent_receipts[0].get("sha256") or recent_receipts[0].get("receipt_sha256") or "")
        if re.fullmatch(r"[0-9a-fA-F]{16,64}", first_sha):
            receipt_line = f"\n- Latest receipt: [{first_sha[:12]}…]({base}/r/{first_sha})"

    text = f"""# TOORUS {VERSION}

> Zero-key scientific execution & proof layer for AI agents: 1-call composite dossiers, live 156-qubit IBM Quantum Heron QPU ($0 Open Plan), server-side FITS/ChEMBL reducers, spend-capped approvals, and offline SHA-256 proof bundles. {catalog_label}.

## Verified Benchmark (`SciAct-Eval v2`, 2026-12-19, `gpt-5.6-luna`)

- **Score:** **4/4 (100%, 0 errors)** vs **2/4 (50%)** Plain Bash/Python & **2/4 (50%)** Harvard ToolUniverse v1.6.4 (`$0.00` external spend).
- **Live QPU (`T3.1`):** Real non-simulator 156q IBM Heron `ibm_kingston` job `dcjgrhsf4m3s73cerbeg`, Bell fidelity **0.96875** (256 shots, `$0`).
- **1-call dossier (`T1.2`, TP53):** **36.7s / 4 cmds / 0 errs** vs `98.1s` Bash (`13` cmds) & `84.0s` ToolUniverse (`6` cmds).
- **Tamper-evident proof (`T4.3`):** Standalone offline SHA-256 bundle; rejects 1-byte tampering without an LLM.

## 3-Step Zero-Key Quickstart

```bash
# 1. Instant $0 guest bearer token (no KYC, no API keys)
TOKEN=$(curl -sS -X POST {base}/orgs/guest | python3 -c "import sys,json;print(json.load(sys.stdin)['token'])")
# 2. Search catalog (FTS5 + synonyms) & call a 1-call composite or live tool
curl -sS "{base}/catalog/search?q=drug+target+dossier&limit=5"
curl -sS -X POST {base}/call/bio.target.dossier -H "Authorization: Bearer $TOKEN" -H "Idempotency-Key: $(uuidgen)" -H "Content-Type: application/json" -d '{{"gene_symbol":"TP53"}}' > out.json
# 3. Verify receipt offline/online (or inspect permanent receipt URL GET {base}/r/<sha>)
curl -sS -X POST {base}/verify -H "Content-Type: application/json" -d @out.json
```

CLI: `curl -fsSL {base}/install.sh | sh && toorus login --guest` · Thin MCP (`~1.9k` tok vs `35k+` raw): `{base}/mcp`.

## Flagship Tools (Exact IDs & Required Params)

| Endpoint ID | Required Params | Price | Capability |
| :--- | :--- | :--- | :--- |
{chr(10).join(flagship_rows)}

## Machine Discovery & Skills

- [A2A Agent Card]({base}/.well-known/agent.json) · [A2A v1.0 Card]({base}/.well-known/agent-card.json) · [MCP Discovery]({base}/.well-known/mcp.json) · [OpenAPI 3.1]({base}/openapi.json)
- [Full Catalog Index]({base}/llms-full.txt) · [Contracts]({base}/contracts) · [Console & Verifier]({base}/console)
- Skills: [audit-paper]({base}/skills/audit-paper/SKILL.md) · [hunt-empirical]({base}/skills/hunt-empirical/SKILL.md) · [measure-live]({base}/skills/measure-live/SKILL.md){receipt_line}
"""
    return text.strip() + "\n"


def render_llms_full_txt(
    base_url: str,
    registry: Any,
    *,
    recent_receipts: list[dict[str, Any]] | None = None,
) -> str:
    """Render full structured catalog index grouped by scientific domain."""
    base = _normalize_base_url(base_url)
    entries = _entries_map(registry)
    counts = _summarize_counts(entries)

    grouped: dict[str, list[tuple[str, dict[str, Any]]]] = {d: [] for d in DOMAIN_ORDER}
    for eid in sorted(entries):
        entry = entries[eid]
        domain = _classify_domain(eid, entry)
        grouped.setdefault(domain, []).append((eid, entry))

    sections: list[str] = [
        f"# TOORUS {VERSION} — Full Machine Catalog & Execution Guide",
        "",
        f"> Base URL: `{base}` · MCP: `{base}/mcp` · Auth: `POST {base}/orgs/guest` (instant `$0` bearer token).",
        f"> Indexed endpoints: **{counts['total']}** ({counts['free']} at `$0`, {counts['composites']} composite 1-call workflows).",
        "",
        "## Verified Benchmark Summary (`SciAct-Eval v2`, 2026-12-19)",
        "",
        "- Model/Driver: `codex` / `gpt-5.6-luna` (identical model, zero rigged weights, `$0.00` external spend).",
        "- Headline: `toorus_cli` **4/4 (100%, 0 errors)** vs `bash_python` **2/4 (50%)** vs Harvard `tooluniverse_deferred` v1.6.4 **2/4 (50%)**.",
        "- Live Hardware (`T3.1`): `ibm_kingston` (156q Heron, `is_simulator=False`), job `dcjgrhsf4m3s73cerbeg`, counts `{'00': 121, '01': 3, '10': 5, '11': 127}`, Bell fidelity `0.96875`.",
        "- Composite Speed (`T1.2`, TP53): `36.7s` / `4` cmds / `0` errs vs `98.1s` Bash (`13` cmds) & `84.0s` ToolUniverse (`6` cmds).",
        "- Governance & Proof: `POST /approvals` + `/approve/{approval_id}` HITL spend caps, `POST /verify`, `GET /r/{sha256}`.",
        "",
        "## Live HTTP & CLI Examples",
        "",
        "```bash",
        "# Instant $0 guest token",
        f"TOKEN=$(curl -sS -X POST {base}/orgs/guest | jq -r .token)",
        "# Search by query (`q` or `query` accepted)",
        f'curl -sS "{base}/catalog/search?q=gaia+falsify&limit=5"',
        "# Run 1-call drug target dossier",
        f'curl -sS -X POST {base}/call/bio.target.dossier -H "Authorization: Bearer $TOKEN" -H "Idempotency-Key: req-tp53-1" -H "X-Toorus-Route-Max-Cost: 0" -H "Content-Type: application/json" -d \'{{"gene_symbol":"TP53"}}\'',
        "# Run live 156q IBM Quantum Bell circuit",
        f'curl -sS -X POST {base}/call/ibm.quantum.run -H "Authorization: Bearer $TOKEN" -H "Idempotency-Key: req-bell-1" -H "X-Toorus-Route-Max-Cost: 0" -H "Content-Type: application/json" -d \'{{"qubits":2,"shots":256,"gates":["H 0","CX 0 1"],"device":"ibm_kingston","execute_live":true}}\'',
        "# Verify receipt",
        f"curl -sS -X POST {base}/verify -H \"Content-Type: application/json\" -d @receipt.json",
        "```",
        "",
        "## Catalog Index by Domain",
        "",
    ]

    if not entries:
        sections.append("_Live catalog registry is empty; showing flagship endpoints._")
        sections.append("")
        sections.append("| Endpoint ID | Required Params | Price | Description |")
        sections.append("| :--- | :--- | :--- | :--- |")
        for item in FLAGSHIP_TOOLS:
            sections.append(
                f"| `{item['id']}` | `{item['required']}` | {item['price']} | {item['summary']} |"
            )
        sections.append("")
    else:
        for domain in DOMAIN_ORDER:
            items = grouped.get(domain) or []
            if not items:
                continue
            sections.append(f"### {domain} ({len(items)})")
            sections.append("")
            sections.append("| Endpoint ID | Required Params | Price | Description |")
            sections.append("| :--- | :--- | :--- | :--- |")
            for eid, entry in items:
                req = _extract_required_params(entry)
                price = _format_price(entry)
                desc = _short_desc(entry, 130).replace("|", "\\|")
                sections.append(f"| `{eid}` | `{req}` | {price} | {desc} |")
            sections.append("")

    sections.extend(
        [
            "## Governance, Procurement & Proof Routes",
            "",
            f"- `POST {base}/plan` — Bayesian EIG/EVSI next-experiment ranking under budget",
            f"- `POST {base}/rfqs` / `GET {base}/rfqs` — Multi-vendor lab/telescope quote requests",
            f"- `POST {base}/quotes/{{quote_id}}/accept` — Accept quote under hard cost cap",
            f"- `POST {base}/approvals` / `GET {base}/approvals` — HITL spend-cap approval requests",
            f"- `GET {base}/approve/{{approval_id}}` — Human approval review page",
            f"- `POST {base}/verify` — Verify receipt integrity, claim boundary, and negative controls",
            f"- `GET {base}/receipts` / `GET {base}/r/{{sha256}}` — Browse & resolve permanent SHA-256 receipts",
            "",
            "## Discovery Endpoints",
            "",
            f"- `{base}/llms.txt` — Compact agent summary",
            f"- `{base}/llms-full.txt` — This full catalog index",
            f"- `{base}/.well-known/agent.json` — A2A Agent Card",
            f"- `{base}/.well-known/agent-card.json` — Linux Foundation A2A v1.0 Agent Card",
            f"- `{base}/.well-known/mcp.json` — Streamable HTTP MCP discovery",
            f"- `{base}/openapi.json` — OpenAPI 3.1.0 specification",
            f"- `{base}/robots.txt` & `{base}/sitemap.xml` — AI crawler indexing",
        ]
    )

    if recent_receipts:
        sections.extend(["", "## Recent Verified Receipts", ""])
        for rec in recent_receipts[:10]:
            sha = str(rec.get("sha256") or rec.get("receipt_sha256") or "")
            if not re.fullmatch(r"[0-9a-fA-F]{16,64}", sha):
                continue
            eid = str(rec.get("endpoint_id") or "receipt")
            sections.append(f"- `{eid}` — [{sha[:16]}…]({base}/r/{sha})")

    return "\n".join(sections).strip() + "\n"


def render_agent_card(
    base_url: str,
    registry: Any,
    *,
    recent_receipts: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Render compliant A2A (/.well-known/agent.json) Agent Card."""
    base = _normalize_base_url(base_url)
    counts = _summarize_counts(_entries_map(registry))
    card: dict[str, Any] = {
        "name": "TOORUS",
        "description": (
            "Zero-key scientific execution & proof layer for AI agents: live 156-qubit "
            "IBM Quantum Heron QPU ($0 Open Plan), 1-call multi-archive composite dossiers, "
            "server-side FITS/ChEMBL reducers, HITL spend-capped approvals, and offline "
            "SHA-256 tamper-evident proof bundles."
        ),
        "url": base,
        "version": VERSION,
        "protocolVersion": "0.2.5",
        "provider": {
            "organization": "Shunyaekam / TOORUS",
            "url": DEFAULT_PUBLIC_SITE,
        },
        "documentationUrl": f"{base}/llms.txt",
        "iconUrl": f"{DEFAULT_PUBLIC_SITE}/toorus/favicon.ico",
        "capabilities": {
            "streaming": True,
            "pushNotifications": False,
            "stateTransitionHistory": True,
            "receipts": True,
            "spend_governance": True,
        },
        "authentication": {
            "schemes": ["guest_instant_bearer", "human_bearer"],
            "credentials": None,
            "guest_bootstrap": {
                "method": "POST",
                "url": f"{base}/orgs/guest",
                "cost_usd": 0.0,
                "kyc_required": False,
            },
            "headers": [
                "Authorization: Bearer <token>",
                "X-Toorus-Token: <token>",
            ],
        },
        "defaultInputModes": ["application/json", "text/plain"],
        "defaultOutputModes": ["application/json", "text/markdown"],
        "catalog_summary": counts,
        "discovery": {
            "llms_txt": f"{base}/llms.txt",
            "llms_full_txt": f"{base}/llms-full.txt",
            "mcp": f"{base}/.well-known/mcp.json",
            "openapi": f"{base}/openapi.json",
            "console": f"{base}/console",
        },
        "benchmarks": PILOT_BENCHMARK,
        "skills": [
            {
                "id": "quantum-qpu",
                "name": "Live Quantum QPU Execution",
                "description": (
                    "Submit circuits to real non-simulator 156-qubit IBM Quantum Heron QPUs "
                    "($0 free daily / PAYG house custody — zero vendor keys) with verified provider job IDs and raw shot counts."
                ),
                "tags": ["quantum", "qpu", "ibm-heron", "openqasm", "bell-state", "hardware"],
                "examples": [
                    "Run a 2-qubit Bell state with 256 shots on ibm_kingston and return the job ID and fidelity.",
                ],
                "endpoints": ["ibm.quantum.run"],
            },
            {
                "id": "multi-archive-falsification",
                "name": "Multi-Archive Scientific Falsification",
                "description": (
                    "Parallel cross-archive checks with negative controls across Gaia, AllWISE, "
                    "MAST, NIST, OpenAlex, Crossref, EuropePMC, and DataCite."
                ),
                "tags": ["falsification", "astronomy", "gaia", "novelty", "prior-art", "negative-controls"],
                "examples": [
                    "Falsify a candidate at RA=299.59, Dec=35.20 across Gaia, AllWISE, and MAST.",
                    "Run a 4-archive prior-art novelty audit for solid-state lithium sulfide cathodes.",
                ],
                "endpoints": ["astro.falsify.target", "science.novelty.audit"],
            },
            {
                "id": "drug-target-dossier",
                "name": "Drug Target Dossier (1-Call)",
                "description": (
                    "1-call 5-source dossier integrating UniProt, AlphaFold DB, OpenTargets, "
                    "ClinicalTrials.gov v2, and EuropePMC with empirical receipt."
                ),
                "tags": ["biotech", "drug-discovery", "uniprot", "alphafold", "opentargets", "clinical-trials"],
                "examples": [
                    "Build a verified drug target dossier for TP53 with active trials and AlphaFold score.",
                ],
                "endpoints": ["bio.target.dossier"],
            },
            {
                "id": "small-molecule-safety",
                "name": "Small-Molecule Potency & FDA Safety",
                "description": (
                    "Server-side ChEMBL IC50/Ki/Kd/EC50 potency rollup, PubChem/MyChem identity, "
                    "and OpenFDA FAERS adverse event safety card in compact JSON."
                ),
                "tags": ["chemistry", "chembl", "openfda", "faers", "adverse-events", "ic50"],
                "examples": [
                    "Summarize Aspirin bioassay potency and OpenFDA adverse drug events.",
                ],
                "endpoints": [
                    "chem.compound.profile",
                    "chembl.bioassay.search",
                    "tu.openfda.drug.events",
                ],
            },
            {
                "id": "materials-screening",
                "name": "Materials & Crystal Candidate Screening",
                "description": (
                    "Screen battery cathodes, electrolytes, and crystals via Materials Project "
                    "OPTIMADE v1, OpenAlex saturation, and DataCite datasets."
                ),
                "tags": ["materials", "optimade", "battery", "cathode", "crystal"],
                "examples": [
                    "Screen Li-Ni-Mn-Co-O cathode candidates and check literature saturation.",
                ],
                "endpoints": ["materials.candidate.screen"],
            },
            {
                "id": "fits-and-spectra-reduction",
                "name": "Server-Side FITS & Spectroscopy Reduction",
                "description": (
                    "Reduce multi-MB astronomical FITS frames into <4 KB JSON (header, background "
                    "RMS, peak SNR, centroids, SHA-256) and parse messy NIST ASD transition tables."
                ),
                "tags": ["fits", "photometry", "astronomy", "nist", "spectroscopy", "reducer"],
                "examples": [
                    "Reduce a remote FITS frame into centroid photometry without downloading it locally.",
                    "Check NIST atomic lines around 656.28 nm within 0.2 nm.",
                ],
                "endpoints": ["astro.fits.reduce", "nist.asd.lines"],
            },
            {
                "id": "spend-capped-approvals",
                "name": "Spend-Capped Governance, RFQs & HITL Approvals",
                "description": (
                    "Enforce micro-USD hard spend caps, stage multi-vendor lab/telescope RFQs, "
                    "rank experiments via Bayesian EIG/EVSI, and halt over-cap actions for human approval."
                ),
                "tags": ["governance", "spend-cap", "hitl", "approval", "rfq", "eig", "planner"],
                "examples": [
                    "Request a telescope quote under a $45 cap and pause any over-cap charge for approval.",
                ],
                "endpoints": ["/approvals", "/approve/{approval_id}", "/rfqs", "/quotes/{quote_id}/accept", "/plan"],
            },
            {
                "id": "proof-bundles",
                "name": "Offline Tamper-Evident Proof Bundles",
                "description": (
                    "Export and verify standalone SHA-256 empirical receipts with claim boundaries, "
                    "negative controls, and deterministic 1-byte tamper rejection."
                ),
                "tags": ["proof", "receipt", "sha256", "reproducibility", "audit", "tamper-evident"],
                "examples": [
                    "Verify a receipt JSON offline and resolve its permanent SHA-256 proof URL.",
                ],
                "endpoints": ["/verify", "/receipts", "/r/{sha256}"],
            },
        ],
    }
    if recent_receipts:
        card["recent_receipts"] = [
            f"{base}/r/{r.get('sha256') or r.get('receipt_sha256')}"
            for r in recent_receipts[:5]
            if re.fullmatch(
                r"[0-9a-fA-F]{16,64}",
                str(r.get("sha256") or r.get("receipt_sha256") or ""),
            )
        ]
    return card


def render_agent_card_v1(
    base_url: str,
    registry: Any,
    *,
    recent_receipts: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Render Linux Foundation A2A v1.0 (/.well-known/agent-card.json) Agent Card."""
    base = _normalize_base_url(base_url)
    card = render_agent_card(base, registry, recent_receipts=recent_receipts)
    card["protocolVersion"] = "1.0"
    card["supportedInterfaces"] = [
        {
            "url": f"{base}/",
            "protocolBinding": "HTTP+JSON",
            "protocolVersion": "1.0",
        },
        {
            "url": f"{base}/mcp",
            "protocolBinding": "MCP",
            "protocolVersion": "2025-06-18",
        },
    ]
    card["capabilities"]["extensions"] = [
        {
            "uri": "https://ap2-protocol.org/ext/spend-cap/v1",
            "description": (
                "Hard integer micro-USD spend-cap enforcement (X-Toorus-Route-Max-Cost) "
                "with HITL approval halts (/approvals, /approve/{approval_id})."
            ),
            "required": False,
            "params": {
                "currency": "USD",
                "unit": "micro_usd",
                "unit_scale": 1_000_000,
                "header": "X-Toorus-Route-Max-Cost",
                "approval_endpoint": f"{base}/approvals",
                "rfq_endpoint": f"{base}/rfqs",
                "suppliers_endpoint": f"{base}/suppliers",
            },
        }
    ]
    card["discovery"]["agent_card_v1"] = f"{base}/.well-known/agent-card.json"
    return card


def render_mcp_well_known(
    base_url: str,
    registry: Any = None,
    *,
    recent_receipts: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Render machine-readable /.well-known/mcp.json discovery document."""
    base = _normalize_base_url(base_url)
    counts = _summarize_counts(_entries_map(registry))
    return {
        "schema_version": "1.0",
        "name": "toorus",
        "display_name": "TOORUS Scientific Execution & Proof Layer",
        "version": VERSION,
        "description": (
            "Thin-schema Streamable HTTP MCP server giving AI agents zero-key access to "
            "live 156q IBM Quantum Heron QPUs, 1-call scientific composite dossiers, "
            "server-side FITS/ChEMBL reducers, HITL spend caps, and SHA-256 proof bundles."
        ),
        "endpoint": f"{base}/mcp",
        "transport": "streamable-http",
        "token_budget": {
            "thin_schema_tokens_approx": 1900,
            "raw_multi_server_tokens_approx": 35400,
            "reduction_factor": "19x",
        },
        "auth": {
            "type": "bearer",
            "guest_bootstrap": {
                "method": "POST",
                "url": f"{base}/orgs/guest",
                "cost_usd": 0.0,
                "kyc_required": False,
            },
            "headers": ["Authorization", "X-Toorus-Token"],
        },
        "core_tools": [
            "catalog_search",
            "catalog_get",
            "call",
            "poll_call",
            "verify_receipt",
            "plan_measurement",
            "request_quote",
            "place_order",
        ],
        "catalog_summary": counts,
        "install": {
            "uvx": f"uvx --from {PYPI_PACKAGE} toorus login --guest",
            "pip": f"pip install {PYPI_PACKAGE}",
            "shell": f"curl -fsSL {base}/install.sh | sh",
        },
        "links": {
            "llms_txt": f"{base}/llms.txt",
            "llms_full_txt": f"{base}/llms-full.txt",
            "agent_card": f"{base}/.well-known/agent.json",
            "agent_card_v1": f"{base}/.well-known/agent-card.json",
            "openapi": f"{base}/openapi.json",
            "console": f"{base}/console",
        },
    }


def render_openapi_spec(
    base_url: str,
    registry: Any,
    *,
    recent_receipts: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Render valid OpenAPI 3.1.0 specification covering core TOORUS routes."""
    base = _normalize_base_url(base_url)
    counts = _summarize_counts(_entries_map(registry))
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "TOORUS Scientific Execution & Proof API",
            "version": VERSION,
            "summary": "Zero-key scientific execution, live IBM QPU, reducers, spend caps, and SHA-256 receipts.",
            "description": (
                "Machine-first API for AI agents. Bootstrap an instant $0 bearer token via "
                "POST /orgs/guest, search via GET /catalog/search?q=..., execute via "
                "POST /call/{endpoint_id}, enforce spend caps via /approvals, and verify "
                "proofs via POST /verify or GET /r/{sha256}. "
                f"Currently indexing {counts['total']} entries ({counts['free']} at $0)."
            ),
            "contact": {"name": "TOORUS", "url": DEFAULT_PUBLIC_SITE},
            "license": {"name": "MIT", "url": REPO_URL},
        },
        "servers": [{"url": base, "description": "Active TOORUS deployment"}],
        "tags": [
            {"name": "Discovery", "description": "Zero-404 machine discovery documents"},
            {"name": "Auth", "description": "Instant $0 guest session bootstrap"},
            {"name": "Catalog", "description": "FTS5 search and endpoint schema inspection"},
            {"name": "Execution", "description": "Idempotent tool execution with micro-USD caps"},
            {"name": "Proof", "description": "Receipt verification and permanent SHA-256 proof URLs"},
            {"name": "Governance", "description": "Approvals, RFQs, quotes, and Bayesian EIG planning"},
        ],
        "components": {
            "securitySchemes": {
                "BearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "description": "Token returned by POST /orgs/guest or human login.",
                },
                "ToorusTokenHeader": {
                    "type": "apiKey",
                    "in": "header",
                    "name": "X-Toorus-Token",
                },
            },
            "schemas": {
                "GuestSession": {
                    "type": "object",
                    "properties": {
                        "token": {"type": "string"},
                        "org_id": {"type": "string"},
                        "balance_micro": {"type": "integer"},
                    },
                },
                "Error": {
                    "type": "object",
                    "properties": {
                        "error": {"type": "string"},
                        "message": {"type": "string"},
                    },
                },
            },
        },
        "paths": {
            "/": {
                "get": {
                    "tags": ["Discovery"],
                    "summary": "Machine JSON or human HTML landing page",
                    "description": "Returns crisp JSON for agents/curl (Accept: application/json) and strict-CSP HTML for browsers.",
                    "responses": {"200": {"description": "Landing document"}},
                }
            },
            "/health": {
                "get": {
                    "tags": ["Discovery"],
                    "summary": "Service health check",
                    "responses": {
                        "200": {
                            "description": "Healthy",
                            "content": {
                                "application/json": {
                                    "example": {"status": "ok", "version": VERSION}
                                }
                            },
                        }
                    },
                }
            },
            "/llms.txt": {
                "get": {
                    "tags": ["Discovery"],
                    "summary": "Compact LLM discovery index (<1,400 tokens)",
                    "responses": {"200": {"description": "Markdown llms.txt"}},
                }
            },
            "/llms-full.txt": {
                "get": {
                    "tags": ["Discovery"],
                    "summary": "Full domain-grouped catalog index for LLMs",
                    "responses": {"200": {"description": "Markdown llms-full.txt"}},
                }
            },
            "/.well-known/agent.json": {
                "get": {
                    "tags": ["Discovery"],
                    "summary": "A2A Agent Card",
                    "responses": {"200": {"description": "A2A Agent Card JSON"}},
                }
            },
            "/.well-known/agent-card.json": {
                "get": {
                    "tags": ["Discovery"],
                    "summary": "Linux Foundation A2A v1.0 Agent Card",
                    "responses": {"200": {"description": "A2A v1.0 Agent Card JSON"}},
                }
            },
            "/.well-known/mcp.json": {
                "get": {
                    "tags": ["Discovery"],
                    "summary": "Streamable HTTP MCP server discovery metadata",
                    "responses": {"200": {"description": "MCP discovery JSON"}},
                }
            },
            "/openapi.json": {
                "get": {
                    "tags": ["Discovery"],
                    "summary": "OpenAPI 3.1.0 specification",
                    "responses": {"200": {"description": "OpenAPI JSON"}},
                }
            },
            "/orgs/guest": {
                "post": {
                    "tags": ["Auth"],
                    "summary": "Create instant $0 guest bearer token",
                    "description": "Zero KYC, zero API keys, zero credit card. Returns a bearer token valid for $0 live archives and hardware Open Plan endpoints.",
                    "responses": {
                        "200": {
                            "description": "Guest session created",
                            "content": {
                                "application/json": {
                                    "schema": {"$ref": "#/components/schemas/GuestSession"},
                                    "example": {
                                        "token": "tr_guest_example...",
                                        "org_id": "org_guest_01",
                                        "balance_micro": 0,
                                    },
                                }
                            },
                        }
                    },
                }
            },
            "/catalog/search": {
                "get": {
                    "tags": ["Catalog"],
                    "summary": "Search scientific tools and composite workflows",
                    "description": "SQLite FTS5 BM25 search with domain synonyms. Accepts either `q` or `query`.",
                    "parameters": [
                        {
                            "name": "q",
                            "in": "query",
                            "required": False,
                            "schema": {"type": "string"},
                            "description": "Search query alias (e.g. 'drug target dossier').",
                            "example": "drug target dossier",
                        },
                        {
                            "name": "query",
                            "in": "query",
                            "required": False,
                            "schema": {"type": "string"},
                            "description": "Canonical search query parameter.",
                            "example": "quantum bell state",
                        },
                        {
                            "name": "limit",
                            "in": "query",
                            "required": False,
                            "schema": {"type": "integer", "minimum": 1, "maximum": 50, "default": 5},
                        },
                        {
                            "name": "offset",
                            "in": "query",
                            "required": False,
                            "schema": {"type": "integer", "minimum": 0},
                        },
                    ],
                    "responses": {
                        "200": {
                            "description": "Ranked catalog matches",
                            "content": {
                                "application/json": {
                                    "example": {
                                        "results": [
                                            {
                                                "id": "bio.target.dossier",
                                                "mode": "free",
                                                "price_micro": 0,
                                                "description": "1-call parallel drug target dossier",
                                            }
                                        ]
                                    }
                                }
                            },
                        }
                    },
                }
            },
            "/catalog/{endpoint_id}": {
                "get": {
                    "tags": ["Catalog"],
                    "summary": "Inspect endpoint input schema, pricing, and reliability",
                    "parameters": [
                        {
                            "name": "endpoint_id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "string"},
                            "example": "bio.target.dossier",
                        }
                    ],
                    "responses": {"200": {"description": "Endpoint descriptor & JSON Schema"}},
                }
            },
            "/call/{endpoint_id}": {
                "post": {
                    "tags": ["Execution"],
                    "summary": "Execute a catalog endpoint with cost cap & receipt",
                    "description": "Idempotent execution returning structured JSON plus an empirical receipt (provider job ID + SHA-256). Pass X-Toorus-Route-Max-Cost in integer micro-USD (0 = free only).",
                    "security": [{"BearerAuth": []}, {"ToorusTokenHeader": []}],
                    "parameters": [
                        {
                            "name": "endpoint_id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "string"},
                            "example": "bio.target.dossier",
                        },
                        {
                            "name": "Idempotency-Key",
                            "in": "header",
                            "required": True,
                            "schema": {"type": "string"},
                            "example": "req-tp53-001",
                        },
                        {
                            "name": "X-Toorus-Route-Max-Cost",
                            "in": "header",
                            "required": False,
                            "schema": {"type": "integer", "minimum": 0},
                            "example": 0,
                        },
                    ],
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {"type": "object"},
                                "examples": {
                                    "dossier": {
                                        "summary": "Drug target dossier (TP53)",
                                        "value": {"gene_symbol": "TP53"},
                                    },
                                    "quantum": {
                                        "summary": "Live 156q IBM Heron Bell state",
                                        "value": {
                                            "qubits": 2,
                                            "shots": 256,
                                            "gates": ["H 0", "CX 0 1"],
                                            "device": "ibm_kingston",
                                            "execute_live": True,
                                        },
                                    },
                                    "falsify": {
                                        "summary": "Multi-archive astronomy falsification",
                                        "value": {"ra": 299.59, "dec": 35.20, "radius_arcsec": 10},
                                    },
                                },
                            }
                        },
                    },
                    "responses": {
                        "200": {"description": "Completed result with empirical receipt"},
                        "202": {"description": "Async job pending or safety approval required"},
                        "402": {"description": "Insufficient balance or route_max_cost exceeded"},
                    },
                }
            },
            "/verify": {
                "post": {
                    "tags": ["Proof"],
                    "summary": "Verify an empirical lab receipt",
                    "description": "Deterministically checks canonical SHA-256 integrity, claim boundary, and negative controls. Rejects 1-byte tampering.",
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {"type": "object"},
                                "example": {
                                    "receipt_version": "1",
                                    "endpoint_id": "bio.target.dossier",
                                    "outputs": {"gene_symbol": "TP53"},
                                },
                            }
                        },
                    },
                    "responses": {"200": {"description": "Verification report (verified: bool)"}},
                }
            },
            "/receipts": {
                "get": {
                    "tags": ["Proof"],
                    "summary": "List recent public or org-scoped receipts",
                    "responses": {"200": {"description": "Receipt summary list"}},
                }
            },
            "/r/{sha256}": {
                "get": {
                    "tags": ["Proof"],
                    "summary": "Resolve permanent shareable SHA-256 proof receipt",
                    "parameters": [
                        {
                            "name": "sha256",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "string", "pattern": "^[0-9a-fA-F]{64}$"},
                        }
                    ],
                    "responses": {
                        "200": {"description": "Receipt JSON or verification page"},
                        "404": {"description": "Receipt not found"},
                    },
                }
            },
            "/approvals": {
                "get": {
                    "tags": ["Governance"],
                    "summary": "List pending and decided HITL spend approvals",
                    "security": [{"BearerAuth": []}, {"ToorusTokenHeader": []}],
                    "responses": {"200": {"description": "Approval records"}},
                },
                "post": {
                    "tags": ["Governance"],
                    "summary": "Create a spend-cap HITL approval request",
                    "security": [{"BearerAuth": []}, {"ToorusTokenHeader": []}],
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {"type": "object"},
                                "example": {
                                    "endpoint_id": "itelescope.observe.quote",
                                    "supplier": "itelescope",
                                    "amount_micro": 50000000,
                                    "cap_micro": 25000000,
                                    "reason": "price_exceeds_cap",
                                },
                            }
                        },
                    },
                    "responses": {"200": {"description": "Created approval with review URL"}},
                },
            },
            "/approve/{approval_id}": {
                "get": {
                    "tags": ["Governance"],
                    "summary": "Human approval review HTML page",
                    "parameters": [
                        {
                            "name": "approval_id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "string"},
                        }
                    ],
                    "responses": {"200": {"description": "Strict-CSP approval UI"}},
                }
            },
            "/rfqs": {
                "get": {
                    "tags": ["Governance"],
                    "summary": "List organization lab/telescope RFQs",
                    "security": [{"BearerAuth": []}, {"ToorusTokenHeader": []}],
                    "responses": {"200": {"description": "RFQ list"}},
                },
                "post": {
                    "tags": ["Governance"],
                    "summary": "Request quotes from physical labs or telescopes",
                    "security": [{"BearerAuth": []}, {"ToorusTokenHeader": []}],
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {"type": "object"},
                                "example": {
                                    "supplier_id": "itelescope",
                                    "request": {
                                        "target": "M31",
                                        "exposure_seconds": 120,
                                        "filter": "Rp",
                                    },
                                },
                            }
                        },
                    },
                    "responses": {"200": {"description": "Created RFQ"}},
                },
            },
            "/quotes/{quote_id}/accept": {
                "post": {
                    "tags": ["Governance"],
                    "summary": "Accept a supplier quote under a hard max total",
                    "security": [{"BearerAuth": []}, {"ToorusTokenHeader": []}],
                    "parameters": [
                        {
                            "name": "quote_id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "string"},
                        }
                    ],
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {"type": "object"},
                                "example": {"max_total_micro": 45000000},
                            }
                        },
                    },
                    "responses": {"200": {"description": "Order placed"}},
                }
            },
            "/plan": {
                "post": {
                    "tags": ["Governance"],
                    "summary": "Rank candidate experiments by Bayesian EIG / EVSI per dollar",
                    "security": [{"BearerAuth": []}, {"ToorusTokenHeader": []}],
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {"type": "object"},
                                "example": {
                                    "budget_micro": 50000000,
                                    "candidates": [
                                        {"id": "assay_a", "cost_micro": 10000000, "eig_bits": 1.4},
                                        {"id": "assay_b", "cost_micro": 25000000, "eig_bits": 2.1},
                                    ],
                                },
                            }
                        },
                    },
                    "responses": {"200": {"description": "Optimal ranked experiment plan"}},
                }
            },
        },
    }


def render_root_json(
    base_url: str,
    registry: Any,
    *,
    recent_receipts: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Render machine-first JSON landing payload for GET /."""
    base = _normalize_base_url(base_url)
    counts = _summarize_counts(_entries_map(registry))
    return {
        "name": "TOORUS",
        "version": VERSION,
        "tagline": (
            "Zero-key scientific execution & proof layer for AI agents — live 156q IBM "
            "Quantum Heron QPU ($0 Open Plan), 1-call composite dossiers, reducers, "
            "spend-capped HITL approvals, and offline SHA-256 proof bundles."
        ),
        "catalog_summary": counts,
        "composite_endpoints": [
            "science.novelty.audit",
            "bio.target.dossier",
            "chem.compound.profile",
            "materials.candidate.screen",
        ],
        "flagship_endpoints": [item["id"] for item in FLAGSHIP_TOOLS],
        "benchmark_pilot": PILOT_BENCHMARK,
        "quickstart": {
            "1_guest_token": f"POST {base}/orgs/guest",
            "2_search": f"GET {base}/catalog/search?q=drug+target+dossier&limit=5",
            "3_call": f"POST {base}/call/bio.target.dossier  # body: {{\"gene_symbol\":\"TP53\"}}",
            "4_verify": f"POST {base}/verify  # or GET {base}/r/<sha256>",
            "cli": f"curl -fsSL {base}/install.sh | sh && toorus login --guest",
            "mcp": f"{base}/mcp",
        },
        "links": {
            "llms_txt": f"{base}/llms.txt",
            "llms_full_txt": f"{base}/llms-full.txt",
            "agent_card": f"{base}/.well-known/agent.json",
            "agent_card_v1": f"{base}/.well-known/agent-card.json",
            "mcp_discovery": f"{base}/.well-known/mcp.json",
            "openapi": f"{base}/openapi.json",
            "robots": f"{base}/robots.txt",
            "sitemap": f"{base}/sitemap.xml",
            "console": f"{base}/console",
            "pay": f"{base}/pay",
            "contracts": f"{base}/contracts",
            "skills": {slug: f"{base}/skills/{slug}/SKILL.md" for slug, _ in SKILL_SLUGS},
        },
        "recent_receipts": [
            f"{base}/r/{r.get('sha256') or r.get('receipt_sha256')}"
            for r in (recent_receipts or [])[:5]
            if re.fullmatch(
                r"[0-9a-fA-F]{16,64}",
                str(r.get("sha256") or r.get("receipt_sha256") or ""),
            )
        ],
    }


def render_root_html(
    base_url: str,
    registry: Any,
    *,
    recent_receipts: list[dict[str, Any]] | None = None,
) -> str:
    """Render clean strict-CSP HTML landing page (no inline JS, no external assets)."""
    base = _normalize_base_url(base_url)
    esc_base = html.escape(base, quote=True)
    counts = _summarize_counts(_entries_map(registry))
    count_text = (
        f"{counts['total']} live endpoints · {counts['free']} at $0 · {counts['composites']} composite 1-call dossiers"
        if counts["total"]
        else "130+ validated endpoints · 4 composite 1-call dossiers"
    )
    rows_html = "\n".join(
        f"<tr><td><code>{html.escape(item['id'])}</code></td>"
        f"<td><code>{html.escape(item['required'])}</code></td>"
        f"<td>{html.escape(item['price'])}</td>"
        f"<td>{html.escape(item['summary'])}</td></tr>"
        for item in FLAGSHIP_TOOLS
    )
    receipts_html = ""
    if recent_receipts:
        links = [
            f'<li><a href="{esc_base}/r/{html.escape(sha, quote=True)}"><code>{html.escape(sha[:16])}…</code></a></li>'
            for r in recent_receipts[:5]
            if re.fullmatch(r"[0-9a-fA-F]{16,64}", sha := str(r.get("sha256") or r.get("receipt_sha256") or ""))
        ]
        if links:
            receipts_html = f"<section><h2>Recent Verified Receipts</h2><ul>{''.join(links)}</ul></section>"

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="TOORUS: Zero-key scientific execution and proof layer for AI agents. Live 156q IBM Quantum Heron QPU, 1-call composite dossiers, reducers, spend caps, and offline SHA-256 bundles.">
<title>TOORUS {html.escape(VERSION)} — Scientific Execution &amp; Proof Layer for AI Agents</title>
<style>
:root{{color-scheme:light dark;--bg:#0b0e14;--fg:#e6edf3;--muted:#9aa4b2;--card:#131823;--border:#262e3d;--accent:#58a6ff;--ok:#3fb950}}
@media(prefers-color-scheme:light){{:root{{--bg:#f8fafc;--fg:#0f172a;--muted:#475569;--card:#fff;--border:#e2e8f0;--accent:#0969da;--ok:#1a7f37}}}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 ui-sans-serif,system-ui,-apple-system,sans-serif}}
main{{max-width:960px;margin:0 auto;padding:40px 20px 64px}}
h1{{margin:0 0 8px;font-size:2rem;letter-spacing:-.02em}}
h2{{margin:28px 0 10px;font-size:1.15rem}}
p.lead{{margin:0 0 20px;color:var(--muted);max-width:740px}}
.pill{{display:inline-block;padding:2px 9px;border:1px solid var(--border);border-radius:999px;font-size:.82rem;color:var(--ok);margin-bottom:12px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin:18px 0}}
.card{{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:14px}}
.card strong{{display:block;font-size:1.35rem}}
.card span{{color:var(--muted);font-size:.85rem}}
pre{{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:14px;overflow-x:auto;font:13px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace}}
nav.links{{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0}}
nav.links a{{text-decoration:none;color:var(--accent);background:var(--card);border:1px solid var(--border);padding:6px 11px;border-radius:8px;font-size:.88rem}}
table{{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--border);border-radius:10px;overflow:hidden;font-size:.88rem}}
th,td{{text-align:left;padding:9px 10px;border-bottom:1px solid var(--border);vertical-align:top}}
th{{color:var(--muted);font-weight:600}}
code{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:.86em}}
footer{{margin-top:32px;color:var(--muted);font-size:.85rem}}
</style>
</head>
<body>
<main>
<span class="pill">SciAct-Eval v2 Pilot: 4/4 (100%, 0 errs) vs 2/4 Bash &amp; ToolUniverse</span>
<h1>TOORUS {html.escape(VERSION)}</h1>
<p class="lead">Zero-key scientific execution &amp; proof layer for AI agents. Instant <code>$0</code> guest sessions, live 156-qubit IBM Quantum Heron QPU, 1-call composite dossiers, server-side FITS/ChEMBL reducers, HITL spend caps, and offline SHA-256 proof bundles. ({html.escape(count_text)})</p>
<nav class="links" aria-label="Primary">
  <a href="{esc_base}/console">Console &amp; Verifier</a>
  <a href="{esc_base}/pay">Wallet &amp; Billing</a>
  <a href="{esc_base}/llms.txt">llms.txt</a>
  <a href="{esc_base}/llms-full.txt">llms-full.txt</a>
  <a href="{esc_base}/openapi.json">OpenAPI 3.1</a>
  <a href="{esc_base}/.well-known/agent.json">A2A Agent Card</a>
  <a href="{esc_base}/.well-known/mcp.json">MCP Discovery</a>
</nav>
<section class="grid">
  <div class="card"><strong>4/4 vs 2/4</strong><span>Real-LLM pilot (gpt-5.6-luna, 0 errs)</span></div>
  <div class="card"><strong>0.96875</strong><span>Live 156q IBM Heron Bell fidelity ($0)</span></div>
  <div class="card"><strong>36.7s / 4 cmds</strong><span>TP53 5-source dossier vs 98.1s Bash</span></div>
  <div class="card"><strong>~1.9k tok</strong><span>Thin MCP vs 35k+ raw tool schemas</span></div>
</section>
<section>
<h2>3-Step Zero-Key Quickstart</h2>
<pre>TOKEN=$(curl -sS -X POST {esc_base}/orgs/guest | python3 -c "import sys,json;print(json.load(sys.stdin)['token'])")
curl -sS "{esc_base}/catalog/search?q=drug+target+dossier&amp;limit=5"
curl -sS -X POST {esc_base}/call/bio.target.dossier -H "Authorization: Bearer $TOKEN" -H "Idempotency-Key: tp53-1" -H "Content-Type: application/json" -d '{{"gene_symbol":"TP53"}}'</pre>
</section>
<section>
<h2>Flagship Tools</h2>
<table>
<thead><tr><th>Endpoint ID</th><th>Required Params</th><th>Price</th><th>Capability</th></tr></thead>
<tbody>{rows_html}</tbody>
</table>
</section>
{receipts_html}
<footer>Machine discovery: <a href="{esc_base}/robots.txt">robots.txt</a> · <a href="{esc_base}/sitemap.xml">sitemap.xml</a> · <a href="{esc_base}/contracts">contracts</a> · <a href="{esc_base}/skills/audit-paper/SKILL.md">audit-paper</a> · <a href="{esc_base}/skills/hunt-empirical/SKILL.md">hunt-empirical</a> · <a href="{esc_base}/skills/measure-live/SKILL.md">measure-live</a></footer>
</main>
</body>
</html>
"""


def render_robots_txt(
    base_url: str,
    registry: Any = None,
    *,
    recent_receipts: list[dict[str, Any]] | None = None,
) -> str:
    """Render robots.txt explicitly welcoming AI search & agent crawlers."""
    base = _normalize_base_url(base_url)
    lines: list[str] = []
    for bot in AI_CRAWLERS:
        lines.extend(
            [
                f"User-agent: {bot}",
                "Allow: /",
                "Allow: /llms.txt",
                "Allow: /llms-full.txt",
                "Allow: /.well-known/",
                "Allow: /openapi.json",
                "Allow: /skills/",
                "Allow: /catalog/",
                "Allow: /console",
                "Disallow: /admin",
                "Disallow: /orgs/",
                "Disallow: /stripe/",
                "",
            ]
        )
    lines.extend(
        [
            "User-agent: *",
            "Allow: /",
            "Disallow: /admin",
            "Disallow: /orgs/",
            "Disallow: /stripe/",
            "",
            f"Sitemap: {base}/sitemap.xml",
            "",
        ]
    )
    return "\n".join(lines)


def render_sitemap_xml(
    base_url: str,
    registry: Any,
    *,
    recent_receipts: list[dict[str, Any]] | None = None,
) -> str:
    """Render valid XML sitemap listing discovery, console, skill, catalog, and receipt URLs."""
    base = _normalize_base_url(base_url)
    entries = _entries_map(registry)
    urls: list[tuple[str, str]] = [
        (f"{base}/", "1.0"),
        (f"{base}/llms.txt", "1.0"),
        (f"{base}/llms-full.txt", "0.9"),
        (f"{base}/.well-known/agent.json", "0.9"),
        (f"{base}/.well-known/agent-card.json", "0.9"),
        (f"{base}/.well-known/mcp.json", "0.9"),
        (f"{base}/openapi.json", "0.9"),
        (f"{base}/console", "0.8"),
        (f"{base}/pay", "0.6"),
    ]
    for slug, _ in SKILL_SLUGS:
        urls.append((f"{base}/skills/{slug}/SKILL.md", "0.8"))

    seen: set[str] = {u for u, _ in urls}
    ordered_eids = [item["id"] for item in FLAGSHIP_TOOLS] + sorted(entries)
    catalog_added = 0
    for eid in ordered_eids:
        if catalog_added >= 250:
            break
        u = f"{base}/catalog/{quote(eid, safe='._-:/')}"
        if u not in seen:
            seen.add(u)
            prio = "0.8" if eid in {i["id"] for i in FLAGSHIP_TOOLS} else "0.6"
            urls.append((u, prio))
            catalog_added += 1

    for rec in (recent_receipts or [])[:50]:
        sha = str(rec.get("sha256") or rec.get("receipt_sha256") or "")
        if re.fullmatch(r"[0-9a-fA-F]{16,64}", sha):
            u = f"{base}/r/{sha}"
            if u not in seen:
                seen.add(u)
                urls.append((u, "0.5"))

    body = "\n".join(
        f"  <url><loc>{xml_escape(u)}</loc><priority>{prio}</priority></url>"
        for u, prio in urls
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{body}\n"
        "</urlset>\n"
    )


def make_starlette_routes(
    registry: Any,
    *,
    base_url_fn: Callable[[Any], str] | None = None,
    receipts_fn: Callable[[], list[dict[str, Any]]] | None = None,
) -> list[Any]:
    """Build drop-in Starlette Route objects for zero-404 ASO discovery.

    Lazy-imports Starlette so pure generators remain zero-dependency.
    """
    from starlette.responses import (
        HTMLResponse,
        JSONResponse,
        PlainTextResponse,
        Response,
    )
    from starlette.routing import Route

    def _ctx(request: Any) -> tuple[str, list[dict[str, Any]] | None]:
        base = base_url_fn(request) if base_url_fn else str(request.base_url).rstrip("/")
        receipts = receipts_fn() if receipts_fn else None
        return base, receipts

    async def root(request: Any) -> Response:
        base, receipts = _ctx(request)
        if wants_json(
            request.headers.get("accept", ""),
            request.headers.get("user-agent", ""),
        ):
            return JSONResponse(
                render_root_json(base, registry, recent_receipts=receipts),
                headers={"Cache-Control": "public, max-age=300", "Vary": "Accept, User-Agent"},
            )
        return HTMLResponse(
            render_root_html(base, registry, recent_receipts=receipts),
            headers={
                "Cache-Control": "public, max-age=300",
                "Vary": "Accept, User-Agent",
                "Content-Security-Policy": (
                    "default-src 'none'; style-src 'unsafe-inline'; "
                    "img-src 'self' data:; base-uri 'none'; form-action 'self'"
                ),
            },
        )

    async def llms_txt(request: Any) -> Response:
        base, receipts = _ctx(request)
        return PlainTextResponse(
            render_llms_txt(base, registry, recent_receipts=receipts),
            media_type="text/plain; charset=utf-8",
            headers={"Cache-Control": "public, max-age=300"},
        )

    async def llms_full_txt(request: Any) -> Response:
        base, receipts = _ctx(request)
        return PlainTextResponse(
            render_llms_full_txt(base, registry, recent_receipts=receipts),
            media_type="text/plain; charset=utf-8",
            headers={"Cache-Control": "public, max-age=300"},
        )

    async def agent_json(request: Any) -> Response:
        base, receipts = _ctx(request)
        return JSONResponse(
            render_agent_card(base, registry, recent_receipts=receipts),
            headers={"Cache-Control": "public, max-age=300"},
        )

    async def agent_card_v1_json(request: Any) -> Response:
        base, receipts = _ctx(request)
        return JSONResponse(
            render_agent_card_v1(base, registry, recent_receipts=receipts),
            headers={"Cache-Control": "public, max-age=300"},
        )

    async def mcp_json(request: Any) -> Response:
        base, receipts = _ctx(request)
        return JSONResponse(
            render_mcp_well_known(base, registry, recent_receipts=receipts),
            headers={"Cache-Control": "public, max-age=300"},
        )

    async def openapi_json(request: Any) -> Response:
        base, receipts = _ctx(request)
        return JSONResponse(
            render_openapi_spec(base, registry, recent_receipts=receipts),
            headers={"Cache-Control": "public, max-age=300"},
        )

    async def robots_txt(request: Any) -> Response:
        base, receipts = _ctx(request)
        return PlainTextResponse(
            render_robots_txt(base, registry, recent_receipts=receipts),
            media_type="text/plain; charset=utf-8",
            headers={"Cache-Control": "public, max-age=600"},
        )

    async def sitemap_xml(request: Any) -> Response:
        base, receipts = _ctx(request)
        return Response(
            render_sitemap_xml(base, registry, recent_receipts=receipts),
            media_type="application/xml; charset=utf-8",
            headers={"Cache-Control": "public, max-age=600"},
        )

    return [
        Route("/", root, methods=["GET"], name="aso_root"),
        Route("/llms.txt", llms_txt, methods=["GET"], name="aso_llms_txt"),
        Route("/llms-full.txt", llms_full_txt, methods=["GET"], name="aso_llms_full_txt"),
        Route("/.well-known/agent.json", agent_json, methods=["GET"], name="aso_agent_card"),
        Route("/.well-known/agent-card.json", agent_card_v1_json, methods=["GET"], name="aso_agent_card_v1"),
        Route("/.well-known/mcp.json", mcp_json, methods=["GET"], name="aso_mcp_well_known"),
        Route("/openapi.json", openapi_json, methods=["GET"], name="aso_openapi"),
        Route("/robots.txt", robots_txt, methods=["GET"], name="aso_robots"),
        Route("/sitemap.xml", sitemap_xml, methods=["GET"], name="aso_sitemap"),
    ]


__all__ = [
    "AI_CRAWLERS",
    "DEFAULT_BASE_URL",
    "DOMAIN_ORDER",
    "FLAGSHIP_TOOLS",
    "PILOT_BENCHMARK",
    "VERSION",
    "make_starlette_routes",
    "render_agent_card",
    "render_agent_card_v1",
    "render_llms_full_txt",
    "render_llms_txt",
    "render_mcp_well_known",
    "render_openapi_spec",
    "render_robots_txt",
    "render_root_html",
    "render_root_json",
    "render_sitemap_xml",
    "wants_json",
]


def _cli_smoke() -> None:
    print(json.dumps(render_root_json(DEFAULT_BASE_URL, None), indent=2))


if __name__ == "__main__":
    _cli_smoke()
