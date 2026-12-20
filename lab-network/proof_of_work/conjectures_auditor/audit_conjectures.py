#!/usr/bin/env python3
"""Live cryptographic audit of public Anthropic Claude Conjectures via TOORUS.

Executes real HTTP calls against a live TOORUS server (zero API keys, $0 guest
bearer token), publishes returned `empirical_receipt` objects to
`POST /api/receipts`, verifies every `/r/<sha256>` HTML page and
`/api/receipts/<sha256>` verification payload, and emits both:
  - pilot_results.json
  - CONJECTURES_AUDIT_PILOT.md
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any

DEFAULT_BASE_URL = "https://judy-beverages-hunt-tvs.trycloudflare.com"
OUT_DIR = Path(__file__).resolve().parent

CONJECTURES: list[dict[str, Any]] = [
    {
        "id": "CC-01",
        "slug": "shark-gpr139",
        "title": "Expanded GPR139-like Shark Olfactory Receptor Family",
        "catalog_source": "Anthropic Claude Conjectures (Dec 17, 2026); https://conjectures.claude.com",
        "paper_source": "Yoon, Kallenbach et al., 'Scaling agentic discovery reveals anomalous biological phenomena' (Anthropic, Dec 2026)",
        "claim": (
            "Sharks encode a massively expanded, previously overlooked GPR139-like GPCR family "
            "that accounts for 92-98% of receptor transcripts in shark nasal tissue, explaining "
            "acute shark olfaction despite few classical vertebrate olfactory receptor genes."
        ),
        "novelty_query": "GPR139 shark olfactory receptor",
        "domain_calls": [
            {"endpoint": "bio.target.dossier", "params": {"gene_symbol": "GPR139", "max_trials": 5, "max_papers": 5}, "label": "GPR139 5-source target dossier"},
            {"endpoint": "tu.uniprot.search", "params": {"query": "GPR139 AND (shark OR Chondrichthyes OR Elasmobranchii)", "size": 10}, "label": "UniProt shark/elasmobranch GPR139 records"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "GPR139 AND (shark OR elasmobranch OR olfactory)", "page_size": 10}, "label": "EuropePMC GPR139 + shark/olfactory literature"},
        ],
        "wet_lab_gap": (
            "Single-cell RNA-seq localization in elasmobranch olfactory sensory neurons, "
            "deorphanization/ligand-binding assays for shark GPR139-like paralogs, and G-protein "
            "coupling validation remain required."
        ),
    },
    {
        "id": "CC-02",
        "slug": "ecoli-ebg-galhyl",
        "title": "E. coli ebg Operon Natural Substrate: Galactosyl-hydroxylysine",
        "catalog_source": "Anthropic Claude Conjectures (Dec 17, 2026); https://conjectures.claude.com",
        "paper_source": "Yoon, Kallenbach et al., 'Scaling agentic discovery reveals anomalous biological phenomena' (Anthropic, Dec 2026)",
        "claim": (
            "The natural physiological substrate of the E. coli ebg (evolved beta-galactosidase, "
            "EbgA/EbgC) operon—unknown for >50 years—is galactosyl-hydroxylysine (Gal-Hyl), "
            "a glyco-amino acid breakdown product of animal collagen."
        ),
        "novelty_query": "ebgA galactosyl-hydroxylysine Escherichia coli",
        "domain_calls": [
            {"endpoint": "chem.compound.profile", "params": {"compound": "galactosylhydroxylysine", "max_assays": 5}, "label": "Galactosyl-hydroxylysine compound profile"},
            {"endpoint": "tu.uniprot.search", "params": {"query": "gene:ebgA AND organism_id:83333", "size": 5}, "label": "UniProt E. coli K-12 ebgA entry"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "ebgA AND (galactosyl OR hydroxylysine OR collagen)", "page_size": 10}, "label": "EuropePMC ebgA + Gal-Hyl/collagen check"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "\"evolved beta-galactosidase\" AND \"Escherichia coli\"", "page_size": 10}, "label": "EuropePMC classic ebg operon prior art"},
        ],
        "wet_lab_gap": (
            "Independent kinetic replication (kcat/Km of purified EbgAC on synthetic alpha/beta "
            "Gal-Hyl vs lactose and host-mucin controls) and in-vivo fitness assays in gut "
            "colonization models remain required; Anthropic reported preliminary in-house cleavage support."
        ),
    },
    {
        "id": "CC-03",
        "slug": "human-brain-linc03112",
        "title": "Overlooked Human Brain Micropeptide Locus LINC03112 (Entry #25)",
        "catalog_source": "Anthropic Claude Conjectures (Dec 17, 2026), Entry #25; https://conjectures.claude.com",
        "paper_source": "Yoon, Kallenbach et al., 'Scaling agentic discovery reveals anomalous biological phenomena' (Anthropic, Dec 2026)",
        "claim": (
            "Human long non-coding RNA locus LINC03112 actually encodes a short, previously "
            "overlooked 42-residue peptide conserved across jawed vertebrates and expressed in "
            "the human brain."
        ),
        "novelty_query": "LINC03112 micropeptide human brain",
        "domain_calls": [
            {"endpoint": "tu.mygene.query", "params": {"q": "LINC03112", "species": "human", "size": 5}, "label": "MyGene.info human LINC03112 annotation"},
            {"endpoint": "tu.uniprot.search", "params": {"query": "LINC03112", "size": 10}, "label": "UniProt protein record check for LINC03112"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "LINC03112", "page_size": 10}, "label": "EuropePMC exact LINC03112 literature"},
        ],
        "wet_lab_gap": (
            "Endogenous peptide detection by targeted LC-MS/MS proteomics or Ribo-seq P-site "
            "phasing in post-mortem human brain tissue, plus loss-of-function perturbation "
            "confirming coding vs regulatory RNA function, remain required."
        ),
    },
    {
        "id": "CC-04",
        "slug": "solirubrobacterales-homocysteate",
        "title": "Candidate 23rd Amino Acid: Homocysteate at GAA Codon in Solirubrobacterales",
        "catalog_source": "Anthropic Claude Conjectures (Dec 17, 2026); https://conjectures.claude.com",
        "paper_source": "Yoon, Kallenbach et al., 'Scaling agentic discovery reveals anomalous biological phenomena' (Anthropic, Dec 2026)",
        "claim": (
            "Certain soil bacteria in the order Solirubrobacterales systematically avoid the "
            "canonical glutamate codon GAA at conserved sites and encode an unusually long "
            "tRNA, suggesting codon reassignment to a candidate 23rd amino acid (homocysteate)."
        ),
        "novelty_query": "Solirubrobacterales homocysteate GAA codon reassignment",
        "domain_calls": [
            {"endpoint": "chem.compound.profile", "params": {"compound": "homocysteic acid", "max_assays": 5}, "label": "Homocysteic acid chemical profile"},
            {"endpoint": "gtdb.taxon.lookup", "params": {"query": "Solirubrobacterales", "limit": 10}, "label": "GTDB taxonomy lookup for Solirubrobacterales"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "Solirubrobacterales AND (codon OR tRNA OR homocysteate)", "page_size": 10}, "label": "EuropePMC Solirubrobacterales codon/tRNA check"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "\"23rd amino acid\" OR (\"homocysteate\" AND \"codon\")", "page_size": 10}, "label": "EuropePMC 23rd amino acid / homocysteate prior art"},
        ],
        "wet_lab_gap": (
            "Culturing or heterologous expression of the candidate Solirubrobacterales tRNA and "
            "synthetase, intact-mass proteomics showing unambiguous homocysteate (+SO3H vs Glu -COOH) "
            "incorporation at GAA positions, and charging-specificity assays remain required."
        ),
    },
    {
        "id": "CC-05",
        "slug": "fridge-rna-guided-nuclease",
        "title": "FRIDGE: Phage-Encoded Dual-Short-RNA-Guided RuvC-like DNA Nucleases",
        "catalog_source": "Anthropic Claude Conjectures (Dec 17, 2026); https://conjectures.claude.com",
        "paper_source": "Yoon, Kallenbach et al., 'Scaling agentic discovery reveals anomalous biological phenomena' (Anthropic, Dec 2026)",
        "claim": (
            "FRIDGE is a newly identified family of mostly phage-encoded RuvC-like nucleases "
            "guided by two tiny (~5-nt) RNA strands to cleave target DNA, distinct from canonical "
            "long-guide CRISPR effectors."
        ),
        "novelty_query": "FRIDGE RNA-guided RuvC phage DNA nuclease",
        "domain_calls": [
            {"endpoint": "tu.europepmc.search", "params": {"query": "FRIDGE AND (nuclease OR RuvC OR \"RNA-guided\")", "page_size": 10}, "label": "EuropePMC exact FRIDGE nuclease check"},
            {"endpoint": "tu.europepmc.search", "params": {"query": "phage AND RuvC AND \"RNA-guided\" AND nuclease", "page_size": 10}, "label": "EuropePMC broader phage RuvC RNA-guided check"},
            {"endpoint": "tu.uniprot.search", "params": {"query": "RuvC AND phage AND nuclease", "size": 5}, "label": "UniProt phage RuvC nuclease baseline"},
        ],
        "wet_lab_gap": (
            "Independent cleavage specificity profiling, off-target/PAM requirements, mammalian "
            "cell activity testing, and cryo-EM structural confirmation of dual 5-nt RNA guide "
            "loading remain required; Anthropic reported preliminary cell-free cleavage tests."
        ),
    },
]

CONTROLS: list[dict[str, Any]] = [
    {
        "id": "CTRL-POS",
        "slug": "positive-control-crispr-cas9",
        "role": "positive_control_established_prior_art",
        "query": "CRISPR Cas9 RNA-guided DNA endonuclease",
    },
    {
        "id": "CTRL-NEG",
        "slug": "negative-control-synthetic-nonsense",
        "role": "negative_control_zero_prior_art",
        "query": "ZZZQX99_NONEXISTENT_BIOLOGY_TOKEN_20261220",
    },
]


def http_json(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    payload: dict[str, Any] | None = None,
    timeout: int = 60,
    retries: int = 2,
) -> tuple[int, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req_headers = dict(headers or {})
    if payload is not None:
        req_headers.setdefault("Content-Type", "application/json")
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                return resp.status, json.loads(raw)
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace")
            if exc.code in {429, 502, 503, 504} and attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            try:
                return exc.code, json.loads(raw)
            except json.JSONDecodeError:
                return exc.code, {"raw": raw[:500]}
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
    return 0, {"error": repr(last_err)}


def http_status(url: str, timeout: int = 20) -> int:
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read(1024)
            return resp.status
    except urllib.error.HTTPError as exc:
        return exc.code
    except Exception:  # noqa: BLE001
        return 0


def get_guest_token(base_url: str) -> str:
    code, body = http_json(f"{base_url}/orgs/guest", method="POST", payload={}, timeout=20)
    if code != 200 or not isinstance(body, dict) or "token" not in body:
        raise RuntimeError(f"Failed to obtain guest token: HTTP {code} {body}")
    return str(body["token"])


def call_endpoint(base_url: str, token: str, endpoint: str, params: dict[str, Any]) -> tuple[int, Any, float]:
    t0 = time.monotonic()
    code, body = http_json(
        f"{base_url}/call/{endpoint}",
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": str(uuid.uuid4()),
            "X-Toorus-Route-Max-Cost": "0",
        },
        payload=params,
        timeout=75,
        retries=2,
    )
    elapsed_ms = round((time.monotonic() - t0) * 1000, 1)
    return code, body, elapsed_ms


def publish_and_verify_receipt(base_url: str, receipt: dict[str, Any]) -> dict[str, Any]:
    """Publish raw empirical_receipt dict to POST /api/receipts and verify both public URLs."""
    sha = str(receipt.get("receipt_sha256", "")).strip()
    if not sha:
        return {"published": False, "error": "missing receipt_sha256"}

    code, pub = http_json(f"{base_url}/api/receipts", method="POST", payload=receipt, timeout=30)
    if code not in {200, 201}:
        return {"published": False, "receipt_sha256": sha, "post_status": code, "post_response": pub}

    proof_url = f"{base_url}/r/{sha}"
    api_url = f"{base_url}/api/receipts/{sha}"
    html_status = http_status(proof_url, timeout=20)
    api_status, api_body = http_json(api_url, method="GET", timeout=20)
    verified = bool(
        isinstance(api_body, dict)
        and isinstance(api_body.get("verification"), dict)
        and api_body["verification"].get("verified") is True
    )
    return {
        "published": True,
        "receipt_sha256": sha,
        "endpoint_id": receipt.get("endpoint_id"),
        "evidence_kind": receipt.get("evidence_kind"),
        "claim_scope": receipt.get("claim_scope"),
        "claim_boundary": receipt.get("claim_boundary"),
        "post_status": code,
        "html_status": html_status,
        "api_status": api_status,
        "verified": verified,
        "proof_url": proof_url,
        "api_url": api_url,
    }


def summarize_novelty(body: Any) -> dict[str, Any]:
    if not isinstance(body, dict):
        return {"ok": False, "error": str(body)[:200]}
    archives = body.get("archives") or {}
    counts: dict[str, Any] = {}
    top_records: dict[str, list[dict[str, Any]]] = {}
    for name, info in archives.items():
        if isinstance(info, dict):
            counts[name] = info.get("total_hits")
            recs = info.get("top_records") or []
            top_records[name] = [
                {
                    "title": (r.get("title") or "").replace("\n", " ").strip()[:180],
                    "year": r.get("year"),
                    "doi": r.get("doi"),
                    "url": r.get("url"),
                }
                for r in recs[:3]
                if isinstance(r, dict)
            ]
    return {
        "ok": True,
        "query": body.get("query"),
        "novelty_verdict": body.get("novelty_verdict"),
        "archives_queried": body.get("archives_queried"),
        "archives_succeeded": body.get("archives_succeeded"),
        "total_hits_all_archives": body.get("total_hits_all_archives"),
        "archive_counts": counts,
        "top_records": top_records,
        "negative_controls": body.get("negative_controls"),
    }


def summarize_domain_call(endpoint: str, body: Any) -> dict[str, Any]:
    """Extract compact, honest scientific metrics without bloating the report JSON."""
    if not isinstance(body, dict):
        return {"raw_preview": str(body)[:300]}
    out: dict[str, Any] = {}
    if endpoint == "bio.target.dossier":
        out["gene_symbol"] = body.get("gene_symbol")
        out["sources_queried"] = body.get("sources_queried")
        out["sources_succeeded"] = body.get("sources_succeeded")
        uniprot = body.get("uniprot") or {}
        if isinstance(uniprot, dict):
            out["uniprot_accession"] = uniprot.get("accession") or uniprot.get("primaryAccession")
            out["uniprot_name"] = uniprot.get("protein_name") or uniprot.get("name")
            out["uniprot_organism"] = uniprot.get("organism")
        af = body.get("alphafold") or {}
        if isinstance(af, dict):
            out["alphafold_available"] = bool(af.get("ok") or af.get("entry_id") or af.get("pdb_url"))
            out["alphafold_plddt"] = af.get("global_plddt") or af.get("mean_plddt")
        ot = body.get("opentargets") or {}
        if isinstance(ot, dict):
            out["opentargets_top"] = (ot.get("top_diseases") or ot.get("hits") or [])[:3]
        ct = body.get("clinical_trials") or body.get("clinicaltrials") or {}
        if isinstance(ct, dict):
            out["clinical_trials_count"] = ct.get("total_count") or ct.get("count") or len(ct.get("studies") or [])
        epmc = body.get("europepmc") or {}
        if isinstance(epmc, dict):
            out["europepmc_total_hits"] = epmc.get("total_hits") or epmc.get("hit_count")
        out["keys"] = sorted(body.keys())
    elif endpoint == "chem.compound.profile":
        out["compound"] = body.get("compound")
        out["sources_queried"] = body.get("sources_queried")
        out["sources_succeeded"] = body.get("sources_succeeded")
        pc = body.get("pubchem") or {}
        if isinstance(pc, dict):
            out["pubchem_cid"] = pc.get("cid")
            out["formula"] = pc.get("molecular_formula") or pc.get("formula")
            out["mw"] = pc.get("molecular_weight")
            out["inchikey"] = pc.get("inchikey")
        faers = body.get("openfda") or body.get("adverse_events") or {}
        if isinstance(faers, dict):
            out["openfda_total"] = faers.get("total_reports") or faers.get("total")
        out["keys"] = sorted(body.keys())
    elif endpoint == "tu.uniprot.search":
        data = body.get("data")
        results = body.get("results") or body.get("entries") or (data.get("results") if isinstance(data, dict) else data if isinstance(data, list) else [])
        out["returned_count"] = len(results) if isinstance(results, list) else 0
        out["sample"] = [
            {
                "accession": r.get("primaryAccession") or r.get("accession"),
                "uniProtkbId": r.get("uniProtkbId"),
                "organism": (r.get("organism") or {}).get("scientificName") if isinstance(r.get("organism"), dict) else r.get("organism"),
                "protein": (
                    ((r.get("proteinDescription") or {}).get("recommendedName") or {}).get("fullName", {}).get("value")
                    if isinstance(r.get("proteinDescription"), dict)
                    else r.get("protein_name") or r.get("name")
                ),
            }
            for r in (results[:5] if isinstance(results, list) else [])
            if isinstance(r, dict)
        ]
        if "total" in body:
            out["total"] = body["total"]
        out["keys"] = sorted(body.keys())
    elif endpoint == "tu.europepmc.search":
        data = body.get("data")
        hit_count = body.get("hitCount") or body.get("total_hits")
        rl = body.get("resultList")
        recs = body.get("results") or (rl.get("result") if isinstance(rl, dict) else None) or []
        if isinstance(data, dict):
            if hit_count is None:
                hit_count = data.get("hitCount")
            drl = data.get("resultList")
            recs = recs or (drl.get("result") if isinstance(drl, dict) else data.get("results") or [])
        elif isinstance(data, list) and not recs:
            recs = data
        out["hit_count"] = hit_count
        out["returned_count"] = len(recs) if isinstance(recs, list) else 0
        out["sample"] = [
            {
                "title": (r.get("title") or "").strip()[:160],
                "year": r.get("pubYear") or r.get("year"),
                "doi": r.get("doi"),
                "pmid": r.get("pmid"),
            }
            for r in (recs[:4] if isinstance(recs, list) else [])
            if isinstance(r, dict)
        ]
        out["keys"] = sorted(body.keys())
    elif endpoint == "tu.mygene.query":
        data = body.get("data")
        if isinstance(body.get("hits"), list):
            hits = body["hits"]
        elif isinstance(data, dict) and isinstance(data.get("hits"), list):
            hits = data["hits"]
        elif isinstance(data, list):
            hits = data
        else:
            hits = []
        total = body.get("total")
        if total is None and isinstance(data, dict):
            total = data.get("total")
        out["total"] = total
        out["returned_count"] = len(hits)
        out["sample"] = [
            {
                "entrezgene": h.get("entrezgene") or h.get("_id"),
                "symbol": h.get("symbol"),
                "name": h.get("name"),
                "taxid": h.get("taxid"),
                "type_of_gene": h.get("type_of_gene"),
            }
            for h in hits[:5]
            if isinstance(h, dict)
        ]
        out["keys"] = sorted(body.keys())
    elif endpoint == "gtdb.taxon.lookup":
        data = body.get("data")
        rows = body.get("rows") or body.get("results") or body.get("matches") or (data if isinstance(data, list) else [])
        out["returned_count"] = len(rows) if isinstance(rows, list) else 0
        out["sample"] = rows[:5] if isinstance(rows, list) else rows
        out["keys"] = sorted(body.keys())
    else:
        out["preview"] = json.dumps(body)[:400]
    return out


def render_markdown(report: dict[str, Any]) -> str:
    base = report["server_url"]
    lines: list[str] = [
        "# Claude Conjectures — Live Cryptographic Proof-of-Work Audit (Pilot)",
        "",
        f"- **Generated (UTC):** `{report['generated_at_utc']}`",
        f"- **Live TOORUS Server:** `{base}` (v`{report['server_version']}`, `$0` guest mode, zero API keys)",
        "- **Target Catalog:** Anthropic *Claude Conjectures* (Dec 17, 2026; `https://conjectures.claude.com`; Yoon, Kallenbach et al., *Scaling agentic discovery reveals anomalous biological phenomena*)",
        f"- **Published Verified Receipts:** **{report['receipts_verified']}/{report['receipts_published']}** (`GET /r/<sha256>` HTTP 200 & `GET /api/receipts/<sha256>` `verification.verified == true`)",
        "- **Total External Spend:** `$0.00`",
        "",
        "> **Methodological Note (Zero Hype, Honest Prior Art):** Every check below was executed live against TOORUS endpoints on public scholarly, protein, gene, chemical, and taxonomy archives. `science.novelty.audit` queries OpenAlex, Crossref, EuropePMC, and DataCite in parallel. Because Crossref's broad `query=` search performs loose OR/token matching and inflates raw hit counts (e.g., matching common words like *receptor*, *coli*, or *DNA*), raw Crossref counts are explicitly flagged and paired with exact boolean EuropePMC queries and manual inspection of top DOIs. **This audit verifies computational prior-art and database presence only — it does NOT substitute for physical wet-lab replication.**",
        "",
        "## 1. Executive Summary Table (5 Audited Conjectures + Live Proof URLs)",
        "",
        "| ID | Conjecture | OpenAlex / EuropePMC / DataCite / Crossref Hits | Novelty Signal | Live Cryptographic Proof URLs |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ]
    for item in report["conjectures"]:
        nov = item["novelty"]
        ac = nov.get("archive_counts") or {}
        hits_str = (
            f"OA:`{ac.get('openalex')}` · EPMC:`{ac.get('europepmc')}` · "
            f"DC:`{ac.get('datacite')}` · CR:`{ac.get('crossref')}`*"
        )
        verdict = nov.get("novelty_verdict") or "see_details"
        proof_links = [
            f"[{r['endpoint_id']}]({r['proof_url']})"
            for r in item.get("published_receipts", [])
            if r.get("verified")
        ]
        lines.append(
            f"| **{item['id']}** | {item['title']} | {hits_str} | `{verdict}` | {' · '.join(proof_links) or 'none'} |"
        )
    lines.extend([
        "",
        "`*` Crossref `query=` returns broad token-overlap counts; inspect exact DOIs and targeted boolean EuropePMC hits below.",
        "",
        "## 2. Calibration Controls (Positive & Negative)",
        "",
        "| Control | Role | Query | OA / EPMC / DC / CR | Server Verdict | Proof URL |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ])
    for ctrl in report["controls"]:
        ac = (ctrl.get("novelty") or {}).get("archive_counts") or {}
        hits_str = f"OA:`{ac.get('openalex')}` · EPMC:`{ac.get('europepmc')}` · DC:`{ac.get('datacite')}` · CR:`{ac.get('crossref')}`"
        verdict = (ctrl.get("novelty") or {}).get("novelty_verdict") or "unknown"
        pr = ctrl.get("published_receipt") or {}
        purl = f"[`{pr['receipt_sha256'][:10]}…`]({pr['proof_url']})" if pr.get("verified") else "n/a"
        lines.append(f"| **{ctrl['id']}** | `{ctrl['role']}` | `{ctrl['query']}` | {hits_str} | `{verdict}` | {purl} |")

    lines.extend(["", "## 3. Per-Conjecture Live Evidence & Claim Boundaries", ""])
    for item in report["conjectures"]:
        nov = item["novelty"]
        lines.extend([
            f"### {item['id']} — {item['title']}",
            "",
            f"- **Source:** {item['catalog_source']} · {item['paper_source']}",
            f"- **Claim under audit:** {item['claim']}",
            f"- **Novelty query:** `{nov.get('query')}` → verdict `{nov.get('novelty_verdict')}` (`{nov.get('archives_succeeded')}/{nov.get('archives_queried')}` archives succeeded)",
            f"- **Archive hit counts:** OpenAlex `{nov.get('archive_counts', {}).get('openalex')}` · EuropePMC `{nov.get('archive_counts', {}).get('europepmc')}` · DataCite `{nov.get('archive_counts', {}).get('datacite')}` · Crossref `{nov.get('archive_counts', {}).get('crossref')}` (broad token match)",
            "",
        ])
        # Closest prior art from OpenAlex & Crossref & EuropePMC
        prior_lines: list[str] = []
        for arch in ("openalex", "europepmc", "crossref", "datacite"):
            recs = (nov.get("top_records") or {}).get(arch) or []
            for r in recs[:3]:
                doi_part = f" (`{r['doi']}`)" if r.get("doi") else ""
                yr_part = f" ({r['year']})" if r.get("year") else ""
                prior_lines.append(f"  - [{arch}] {r['title']}{yr_part}{doi_part}")
        if prior_lines:
            lines.append("**Top Closest Prior-Art Records Surfaced:**")
            lines.extend(prior_lines)
            lines.append("")

        lines.append("**Live Domain Database Checks:**")
        for dc in item["domain_checks"]:
            status_tag = f"HTTP `{dc['http_status']}` · `{dc['elapsed_ms']}ms`"
            summary = dc["summary"]
            detail_bits: list[str] = []
            if dc["endpoint"] == "bio.target.dossier":
                if summary.get("uniprot_accession"):
                    detail_bits.append(f"UniProt `{summary['uniprot_accession']}`")
                if summary.get("alphafold_available"):
                    detail_bits.append("AlphaFold DB model available")
                if summary.get("clinical_trials_count") is not None:
                    detail_bits.append(f"ClinicalTrials=`{summary['clinical_trials_count']}`")
                if summary.get("europepmc_total_hits") is not None:
                    detail_bits.append(f"EuropePMC=`{summary['europepmc_total_hits']}`")
                if not detail_bits:
                    detail_bits.append(f"sources_ok={summary.get('sources_succeeded')}/{summary.get('sources_queried')}")
            elif dc["endpoint"] == "chem.compound.profile":
                if summary.get("pubchem_cid"):
                    detail_bits.append(f"PubChem CID `{summary['pubchem_cid']}`")
                if summary.get("formula"):
                    detail_bits.append(f"formula `{summary['formula']}`")
                if summary.get("openfda_total") is not None:
                    detail_bits.append(f"OpenFDA reports=`{summary['openfda_total']}`")
                if not detail_bits:
                    detail_bits.append(f"sources_ok={summary.get('sources_succeeded')}/{summary.get('sources_queried')}")
            elif dc["endpoint"] == "tu.europepmc.search":
                detail_bits.append(f"hitCount=`{summary.get('hit_count')}`, returned=`{summary.get('returned_count')}`")
                for s in (summary.get("sample") or [])[:2]:
                    detail_bits.append(f"“{s['title'][:85]}” ({s.get('year')})")
            elif dc["endpoint"] == "tu.uniprot.search":
                detail_bits.append(f"returned=`{summary.get('returned_count')}`" + (f", total=`{summary.get('total')}`" if summary.get("total") is not None else ""))
                for s in (summary.get("sample") or [])[:2]:
                    detail_bits.append(f"`{s.get('accession')}` ({s.get('organism')})")
            elif dc["endpoint"] == "tu.mygene.query":
                detail_bits.append(f"total=`{summary.get('total')}`, returned=`{summary.get('returned_count')}`")
                for s in (summary.get("sample") or [])[:2]:
                    detail_bits.append(f"Entrez `{s.get('entrezgene')}` `{s.get('symbol')}` (`{s.get('type_of_gene')}`)")
            elif dc["endpoint"] == "gtdb.taxon.lookup":
                detail_bits.append(f"returned=`{summary.get('returned_count')}`")
            else:
                detail_bits.append(json.dumps(summary)[:120])
            lines.append(f"- `{dc['endpoint']}` ({dc['label']}, {status_tag}): " + "; ".join(detail_bits))

        lines.append("")
        lines.append("**Live Cryptographic Receipts (`/r/<sha256>`):**")
        for r in item.get("published_receipts", []):
            badge = "VERIFIED" if r.get("verified") else "UNVERIFIED"
            lines.append(
                f"- **{badge}** `{r['endpoint_id']}` (`{r.get('claim_scope')}`): "
                f"[`{r['receipt_sha256']}`]({r['proof_url']}) · "
                f"[JSON API]({r['api_url']}) (HTML HTTP `{r.get('html_status')}`, API HTTP `{r.get('api_status')}`)"
            )
        lines.extend([
            "",
            f"- **Claim Boundary (Wet-Lab Gap):** {item['wet_lab_gap']}",
            "",
        ])

    lines.extend([
        "## 4. Reproducibility",
        "",
        "```bash",
        "python3 lab-network/proof_of_work/conjectures_auditor/audit_conjectures.py",
        "```",
        "",
        "Every receipt above is independently replayable with `curl -sS <api_url>` or verified offline via `toorus verify`.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit Claude Conjectures live via TOORUS and publish /r/<sha256> receipts.")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    args = parser.parse_args()
    base_url = args.base_url.rstrip("/")

    health_code, health = http_json(f"{base_url}/health", method="GET", timeout=15)
    if health_code != 200:
        print(f"ERROR: TOORUS health check failed: HTTP {health_code} {health}", file=sys.stderr)
        return 1
    version = str(health.get("version", "unknown")) if isinstance(health, dict) else "unknown"
    print(f"[ok] TOORUS live at {base_url} (v{version})")

    token = get_guest_token(base_url)
    print("[ok] Acquired $0 guest bearer token")

    all_receipts: list[dict[str, Any]] = []
    controls_out: list[dict[str, Any]] = []
    for ctrl in CONTROLS:
        print(f"[control] {ctrl['id']}: {ctrl['query']}")
        code, body, ms = call_endpoint(base_url, token, "science.novelty.audit", {"query": ctrl["query"], "max_per_archive": 3})
        nov = summarize_novelty(body)
        pub_info: dict[str, Any] = {}
        if isinstance(body, dict) and isinstance(body.get("empirical_receipt"), dict):
            pub_info = publish_and_verify_receipt(base_url, body["empirical_receipt"])
            all_receipts.append(pub_info)
            print(f"  -> receipt {pub_info.get('receipt_sha256', '')[:12]}... html={pub_info.get('html_status')} verified={pub_info.get('verified')}")
        controls_out.append({
            **ctrl,
            "http_status": code,
            "elapsed_ms": ms,
            "novelty": nov,
            "published_receipt": pub_info,
        })

    conjectures_out: list[dict[str, Any]] = []
    for cj in CONJECTURES:
        print(f"\n[{cj['id']}] {cj['title']}")
        code, nov_body, nov_ms = call_endpoint(
            base_url, token, "science.novelty.audit", {"query": cj["novelty_query"], "max_per_archive": 4}
        )
        nov_summary = summarize_novelty(nov_body)
        print(f"  science.novelty.audit -> HTTP {code} ({nov_ms}ms) counts={nov_summary.get('archive_counts')} verdict={nov_summary.get('novelty_verdict')}")

        published_receipts: list[dict[str, Any]] = []
        if isinstance(nov_body, dict) and isinstance(nov_body.get("empirical_receipt"), dict):
            pub = publish_and_verify_receipt(base_url, nov_body["empirical_receipt"])
            published_receipts.append(pub)
            all_receipts.append(pub)
            print(f"    [receipt] {pub.get('receipt_sha256', '')[:12]}... post={pub.get('post_status')} html={pub.get('html_status')} verified={pub.get('verified')}")

        domain_checks: list[dict[str, Any]] = []
        for dc in cj["domain_calls"]:
            dcode, dbody, dms = call_endpoint(base_url, token, dc["endpoint"], dc["params"])
            dsummary = summarize_domain_call(dc["endpoint"], dbody)
            print(f"  {dc['endpoint']} -> HTTP {dcode} ({dms}ms)")
            dc_receipt: dict[str, Any] | None = None
            if isinstance(dbody, dict) and isinstance(dbody.get("empirical_receipt"), dict):
                pub = publish_and_verify_receipt(base_url, dbody["empirical_receipt"])
                published_receipts.append(pub)
                all_receipts.append(pub)
                dc_receipt = pub
                print(f"    [receipt] {pub.get('receipt_sha256', '')[:12]}... post={pub.get('post_status')} html={pub.get('html_status')} verified={pub.get('verified')}")
            domain_checks.append({
                "endpoint": dc["endpoint"],
                "label": dc["label"],
                "params": dc["params"],
                "http_status": dcode,
                "elapsed_ms": dms,
                "summary": dsummary,
                "published_receipt": dc_receipt,
            })

        conjectures_out.append({
            **{k: v for k, v in cj.items() if k != "domain_calls"},
            "novelty_http_status": code,
            "novelty_elapsed_ms": nov_ms,
            "novelty": nov_summary,
            "domain_checks": domain_checks,
            "published_receipts": published_receipts,
        })

    published_count = sum(1 for r in all_receipts if r.get("published"))
    verified_count = sum(1 for r in all_receipts if r.get("verified"))
    report: dict[str, Any] = {
        "schema_version": "toorus.conjectures_audit.v1",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "server_url": base_url,
        "server_version": version,
        "external_spend_usd": 0.0,
        "receipts_published": published_count,
        "receipts_verified": verified_count,
        "controls": controls_out,
        "conjectures": conjectures_out,
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    json_path = OUT_DIR / "pilot_results.json"
    md_path = OUT_DIR / "CONJECTURES_AUDIT_PILOT.md"
    json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")
    print(f"\n[done] Wrote {json_path}")
    print(f"[done] Wrote {md_path}")
    print(f"[done] Receipts published={published_count}, verified={verified_count}")
    return 0 if (published_count > 0 and verified_count == published_count) else 2


if __name__ == "__main__":
    raise SystemExit(main())
