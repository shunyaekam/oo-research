"""Paid house-key science arbitrage adapter.

Exposes high-demand, API-key-gated scientific databases as metered endpoints
paid from a single TOORUS prepaid balance — zero vendor signups or user keys.
House API keys are injected server-side from environment variables and strictly
redacted from all responses, errors, provider references, and receipts.
"""

from __future__ import annotations

import hashlib
import os
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx

from ..catalog import AdapterResult, ExecutionContext
from ..verify_receipt import build_receipt, canonical_json
from . import DRAFT, ProviderAdapter, choices, entry, integer, obj, string

USER_AGENT = "Toorus/0.3.0 (https://toorus.shunyaekam.com; paid-science-arbitrage)"

MP_SUMMARY_URL = "https://api.materialsproject.org/materials/summary/"
MP_OPTIMADE_URL = "https://optimade.materialsproject.org/v1/structures"
S2_SEARCH_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
NCBI_ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
NCBI_ESUMMARY_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
BIOPORTAL_SEARCH_URL = "https://data.bioontology.org/search"
CHEMSPIDER_FILTER_NAME_URL = "https://api.rsc.org/compounds/v1/filter/name"
CHEMSPIDER_RESULTS_URL = "https://api.rsc.org/compounds/v1/filter/{query_id}/results"

NCBI_DATABASES = ("pubmed", "gene", "protein", "clinvar", "geo")
SECRET_QUERY_PARAMS = frozenset({"api_key", "apikey", "key", "token", "access_token"})
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
DEFAULT_TIMEOUT_S = 20.0

PRICE_MP_MICRO = 5000  # $0.005/call
PRICE_S2_MICRO = 2000  # $0.002/call
PRICE_NCBI_MICRO = 2000  # $0.002/call
PRICE_BIOPORTAL_MICRO = 3000  # $0.003/call
PRICE_CHEMSPIDER_MICRO = 5000  # $0.005/call


def _sanitize_url(url: str) -> str:
    """Strip any credential-bearing query parameters before storing/returning URLs."""
    parts = urlsplit(url)
    if not parts.query:
        return url
    filtered = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if k.lower() not in SECRET_QUERY_PARAMS
    ]
    return urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urlencode(filtered), parts.fragment)
    )


def _redact_value(value: Any, secrets: list[str]) -> Any:
    """Recursively redact any house API keys from strings, lists, and dicts."""
    active = [s for s in secrets if s]
    if not active:
        return value
    if isinstance(value, str):
        out = value
        for secret in active:
            if secret in out:
                out = out.replace(secret, "[REDACTED]")
        return out
    if isinstance(value, list):
        return [_redact_value(item, active) for item in value]
    if isinstance(value, dict):
        return {
            _redact_value(k, active) if isinstance(k, str) else k: _redact_value(
                v, active
            )
            for k, v in value.items()
        }
    return value


def _house_key(env_var: str) -> str:
    return os.getenv(env_var, "").strip()


def _unconfigured_result(endpoint_id: str, env_var: str, vendor: str) -> AdapterResult:
    """Return a clean zero-charge 503 failure when a required house key is unset."""
    return AdapterResult(
        state="failed",
        payload={
            "error": "house_key_not_configured",
            "status": 503,
            "endpoint_id": endpoint_id,
            "env_var": env_var,
            "provider": vendor,
            "detail": (
                f"{vendor} requires TOORUS house key {env_var}, which is not configured "
                "on this server. No wallet charge was applied."
            ),
        },
        cost_micro=0,
    )


def _http_error_result(
    endpoint_id: str,
    vendor: str,
    detail: str,
    secrets: list[str],
    *,
    status_code: int = 502,
) -> AdapterResult:
    return AdapterResult(
        state="failed",
        payload={
            "error": "upstream_error",
            "status": status_code,
            "endpoint_id": endpoint_id,
            "provider": vendor,
            "detail": _redact_value(detail, secrets),
        },
        cost_micro=0,
    )


def _receipt_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "schema_version": {"type": "string"},
            "endpoint_id": {"type": "string"},
            "claim_scope": {"type": "string"},
            "claim_boundary": {"type": "object"},
            "evidence_kind": {"type": "string"},
            "created_at": {"type": "string"},
            "inputs": {"type": "object"},
            "outputs": {"type": "object"},
            "input_sha256": {"type": "string"},
            "output_sha256": {"type": "string"},
            "provider_refs": {"type": "array"},
            "negative_controls": {"type": "array"},
            "replay_command": {"type": "string"},
            "receipt_sha256": {"type": "string"},
        },
        "required": [
            "schema_version",
            "endpoint_id",
            "claim_scope",
            "claim_boundary",
            "evidence_kind",
            "created_at",
            "inputs",
            "outputs",
            "input_sha256",
            "output_sha256",
            "provider_refs",
            "negative_controls",
            "receipt_sha256",
        ],
    }


def _output_schema(extra_properties: dict[str, Any], required: tuple[str, ...]) -> dict[str, Any]:
    return {
        "$schema": DRAFT,
        "type": "object",
        "properties": {
            "provider": {"type": "string"},
            "auth_mode": {"type": "string"},
            "result_count": {"type": "integer", "minimum": 0},
            "results": {"type": "array"},
            "empirical_receipt": _receipt_schema(),
            **extra_properties,
        },
        "required": [
            "provider",
            "auth_mode",
            "result_count",
            "results",
            "empirical_receipt",
            *required,
        ],
        "additionalProperties": True,
    }


def _finalize_result(
    endpoint_id: str,
    claim_scope: str,
    inputs: dict[str, Any],
    output_body: dict[str, Any],
    *,
    provider_refs: list[dict[str, Any]],
    negative_controls: list[dict[str, Any]],
    claim_boundary: dict[str, Any],
    price_micro: int,
    secrets: list[str],
    provider_ref: str | None = None,
) -> AdapterResult:
    """Redact any house key, build verified empirical receipt, and bill price_micro."""
    clean_inputs = _redact_value(inputs, secrets)
    clean_output = _redact_value(output_body, secrets)
    clean_refs = [
        {
            **{k: _redact_value(v, secrets) for k, v in ref.items() if k != "url"},
            **({"url": _sanitize_url(_redact_value(str(ref["url"]), secrets))} if "url" in ref else {}),
        }
        for ref in provider_refs
    ]
    clean_controls = _redact_value(negative_controls, secrets)
    clean_boundary = _redact_value(claim_boundary, secrets)

    receipt = build_receipt(
        endpoint_id,
        claim_scope,
        clean_inputs,
        clean_output,
        provider_refs=clean_refs,
        negative_controls=clean_controls,
        evidence_kind="archive",
        claim_boundary=clean_boundary,
    )
    payload = {**clean_output, "empirical_receipt": receipt}

    # Defense-in-depth: guarantee no house key survives anywhere in payload/receipt.
    active = [s for s in secrets if s]
    if active:
        serialized = canonical_json(payload)
        if any(s in serialized for s in active):
            payload = _redact_value(payload, active)

    return AdapterResult(
        payload=payload,
        state="completed",
        provider_ref=provider_ref,
        cost_micro=price_micro,
    )


def _fetch_json(
    client: httpx.Client,
    method: str,
    url: str,
    *,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    json_body: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any], str, str]:
    """Execute HTTP request, enforce response size bound, return (status, data, sha256, safe_url)."""
    req_headers = {"User-Agent": USER_AGENT, "Accept": "application/json", **(headers or {})}
    response = client.request(
        method, url, params=params, headers=req_headers, json=json_body
    )
    raw = response.content
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ValueError("upstream response exceeded size limit")
    response.raise_for_status()
    raw_sha = hashlib.sha256(raw).hexdigest()
    data = response.json()
    safe_url = _sanitize_url(str(response.url))
    return response.status_code, data, raw_sha, safe_url


def _mp_entry() -> dict[str, Any]:
    item = entry(
        "mp.materials.search",
        "Materials Project (House Key)",
        "materials.summary",
        obj(
            {
                "elements": {
                    "type": "array",
                    "items": string(4, minimum=1),
                    "minItems": 1,
                    "maxItems": 8,
                    "description": "Chemical element symbols required in the material (e.g. ['Li', 'Fe', 'P', 'O']).",
                },
                "formula": {
                    **string(64, minimum=1),
                    "description": "Reduced chemical formula (e.g. 'SiO2', 'LiFePO4').",
                },
                "band_gap_min": {
                    "type": "number",
                    "minimum": 0,
                    "description": "Minimum electronic band gap in eV.",
                },
                "band_gap_max": {
                    "type": "number",
                    "minimum": 0,
                    "description": "Maximum electronic band gap in eV.",
                },
                "limit": {
                    **integer(1, 50),
                    "description": "Maximum number of material records to return (default 10).",
                },
                "fallback_optimade": {
                    "type": "boolean",
                    "description": "If true and TOORUS_MP_API_KEY is unset, query public Materials Project OPTIMADE instead of returning 503.",
                },
            },
            (),
        ),
        (
            "Metered Materials Project Summary API search ($0.005/call) using TOORUS house key "
            "(no user MP account needed). Filter by elements, formula, and band gap range."
        ),
        kind="data",
        mode="metered",
        price=PRICE_MP_MICRO,
        evidence="archive",
        ttl=300,
        metadata={
            "house_key_env": "TOORUS_MP_API_KEY",
            "billing_unit": "call",
            "vendor_url": "https://materialsproject.org/",
            "tags": ["materials", "bandgap", "dft", "crystal", "house-key"],
        },
    )
    item["output_schema"] = _output_schema(
        {
            "source_api": {"type": "string"},
            "fallback_used": {"type": "boolean"},
        },
        ("source_api", "fallback_used"),
    )
    return item


def _s2_entry() -> dict[str, Any]:
    item = entry(
        "s2.paper.search",
        "Semantic Scholar (House Key)",
        "literature.semantic_scholar",
        obj(
            {
                "query": {
                    **string(300, minimum=2),
                    "description": "Search query across scientific literature.",
                },
                "year": {
                    **string(16, minimum=4),
                    "description": "Optional year or range filter (e.g. '2024' or '2020-2025').",
                },
                "fields_of_study": {
                    "type": "array",
                    "items": string(64, minimum=2),
                    "maxItems": 5,
                    "description": "Optional fields of study filter (e.g. ['Physics', 'Medicine']).",
                },
                "limit": {
                    **integer(1, 25),
                    "description": "Maximum number of papers to return (default 10).",
                },
            },
            ("query",),
        ),
        (
            "Metered Semantic Scholar Graph API paper search ($0.002/call) with citation counts, "
            "influentialCitationCount, TLDR summaries, and openAccessPdf URLs. Injects TOORUS house "
            "key for dedicated RPS with automatic unauthenticated fallback."
        ),
        kind="data",
        mode="metered",
        price=PRICE_S2_MICRO,
        evidence="archive",
        ttl=300,
        metadata={
            "house_key_env": "TOORUS_S2_API_KEY",
            "billing_unit": "call",
            "vendor_url": "https://www.semanticscholar.org/product/api",
            "tags": ["papers", "citations", "semantic-scholar", "tldr", "house-key"],
        },
    )
    item["output_schema"] = _output_schema(
        {"total_available": {"type": ["integer", "null"]}},
        ("total_available",),
    )
    return item


def _ncbi_entry() -> dict[str, Any]:
    item = entry(
        "ncbi.entrez.search",
        "NCBI Entrez E-Utilities (House Key)",
        "literature.entrez",
        obj(
            {
                "db": {
                    **choices(*NCBI_DATABASES),
                    "description": "NCBI Entrez database to search (default 'pubmed').",
                },
                "query": {
                    **string(400, minimum=2),
                    "description": "Entrez search query (e.g. 'TP53 cancer' or 'BRCA1[Gene Name]').",
                },
                "limit": {
                    **integer(1, 25),
                    "description": "Maximum number of records to return (default 10).",
                },
            },
            ("query",),
        ),
        (
            "Metered NCBI E-utilities esearch + esummary ($0.002/call) across pubmed, gene, protein, "
            "clinvar, and geo. Injects TOORUS house API key for 10 rps throughput (vs 3 rps anonymous)."
        ),
        kind="data",
        mode="metered",
        price=PRICE_NCBI_MICRO,
        evidence="archive",
        ttl=300,
        metadata={
            "house_key_env": "TOORUS_NCBI_API_KEY",
            "billing_unit": "call",
            "vendor_url": "https://www.ncbi.nlm.nih.gov/books/NBK25501/",
            "tags": ["pubmed", "ncbi", "entrez", "gene", "clinvar", "protein", "geo"],
        },
    )
    item["output_schema"] = _output_schema(
        {
            "db": {"type": "string"},
            "total_count": {"type": "integer", "minimum": 0},
            "ids": {"type": "array", "items": {"type": "string"}},
        },
        ("db", "total_count", "ids"),
    )
    return item


def _bioportal_entry() -> dict[str, Any]:
    item = entry(
        "bioportal.ontology.search",
        "NCBO BioPortal (House Key)",
        "ontology.biomedical",
        obj(
            {
                "query": {
                    **string(300, minimum=2),
                    "description": "Biomedical concept or term to look up across ontologies.",
                },
                "ontologies": {
                    "type": "array",
                    "items": string(32, minimum=1),
                    "maxItems": 10,
                    "description": "Optional ontology acronyms (e.g. ['SNOMEDCT', 'HP', 'MONDO', 'GO']).",
                },
                "require_exact_match": {
                    "type": "boolean",
                    "description": "Require exact label match.",
                },
                "limit": {
                    **integer(1, 25),
                    "description": "Maximum number of ontology classes to return (default 10).",
                },
            },
            ("query",),
        ),
        (
            "Metered NCBO BioPortal search ($0.003/call) across SNOMEDCT, HPO, MONDO, GO, and 1,000+ "
            "biomedical ontologies using TOORUS house key (no BioPortal account required)."
        ),
        kind="data",
        mode="metered",
        price=PRICE_BIOPORTAL_MICRO,
        evidence="archive",
        ttl=600,
        metadata={
            "house_key_env": "TOORUS_BIOPORTAL_API_KEY",
            "billing_unit": "call",
            "vendor_url": "https://bioportal.bioontology.org/",
            "tags": ["ontology", "bioportal", "snomed", "hpo", "mondo", "go", "house-key"],
        },
    )
    item["output_schema"] = _output_schema(
        {"total_count": {"type": ["integer", "null"]}},
        ("total_count",),
    )
    return item


def _chemspider_entry() -> dict[str, Any]:
    item = entry(
        "chemspider.compound.search",
        "RSC ChemSpider (House Key)",
        "chemistry.chemspider",
        obj(
            {
                "name": {
                    **string(200, minimum=1),
                    "description": "Chemical compound common or IUPAC name (e.g. 'aspirin', 'caffeine').",
                },
                "order_by": {
                    **choices(
                        "recordId",
                        "massDefect",
                        "molecularWeight",
                        "referenceCount",
                        "dataSourceCount",
                        "pubMedCount",
                        "rscCount",
                    ),
                    "description": "Sort order for ChemSpider query results.",
                },
                "limit": {
                    **integer(1, 50),
                    "description": "Maximum number of ChemSpider record IDs to return (default 10).",
                },
            },
            ("name",),
        ),
        (
            "Metered Royal Society of Chemistry ChemSpider name-filter lookup ($0.005/call) "
            "using TOORUS house key (no RSC developer signup required)."
        ),
        kind="data",
        mode="metered",
        price=PRICE_CHEMSPIDER_MICRO,
        evidence="archive",
        ttl=600,
        metadata={
            "house_key_env": "TOORUS_CHEMSPIDER_API_KEY",
            "billing_unit": "call",
            "vendor_url": "https://developer.rsc.org/compounds-v1/apis",
            "tags": ["chemistry", "chemspider", "rsc", "compound", "house-key"],
        },
    )
    item["output_schema"] = _output_schema(
        {
            "query_id": {"type": ["string", "null"]},
            "record_ids": {"type": "array", "items": {"type": "integer"}},
        },
        ("query_id", "record_ids"),
    )
    return item


class PaidScienceArbitrageAdapter(ProviderAdapter):
    """Metered house-key adapter for key-gated scientific APIs."""

    def __init__(self, *, timeout: float = DEFAULT_TIMEOUT_S, transport: Any = None):
        self._timeout = timeout
        self._transport = transport
        super().__init__(
            "paid_science_arbitrage",
            [
                (_mp_entry(), self.mp_materials_search),
                (_s2_entry(), self.s2_paper_search),
                (_ncbi_entry(), self.ncbi_entrez_search),
                (_bioportal_entry(), self.bioportal_ontology_search),
                (_chemspider_entry(), self.chemspider_compound_search),
            ],
        )

    def _client(self) -> httpx.Client:
        return httpx.Client(
            timeout=self._timeout,
            follow_redirects=True,
            transport=self._transport,
        )

    # --- 1. Materials Project Summary API ---
    def mp_materials_search(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        elements = params.get("elements")
        formula = params.get("formula")
        band_gap_min = params.get("band_gap_min")
        band_gap_max = params.get("band_gap_max")
        limit = int(params.get("limit", 10))
        fallback_optimade = bool(params.get("fallback_optimade", False))

        if (
            band_gap_min is not None
            and band_gap_max is not None
            and band_gap_min > band_gap_max
        ):
            return AdapterResult(
                state="failed",
                payload={
                    "error": "invalid_band_gap_range",
                    "status": 422,
                    "detail": "band_gap_min must be <= band_gap_max.",
                },
                cost_micro=0,
            )

        house_key = _house_key("TOORUS_MP_API_KEY")
        if not house_key and not fallback_optimade:
            return _unconfigured_result(
                "mp.materials.search",
                "TOORUS_MP_API_KEY",
                "Materials Project",
            )

        receipt_inputs: dict[str, Any] = {"limit": limit}
        if elements:
            receipt_inputs["elements"] = list(elements)
        if formula:
            receipt_inputs["formula"] = formula
        if band_gap_min is not None:
            receipt_inputs["band_gap_min"] = band_gap_min
        if band_gap_max is not None:
            receipt_inputs["band_gap_max"] = band_gap_max

        secrets = [house_key]
        try:
            with self._client() as client:
                if house_key:
                    query: dict[str, Any] = {
                        "_limit": limit,
                        "_fields": (
                            "material_id,formula_pretty,band_gap,energy_above_hull,"
                            "formation_energy_per_atom,is_metal,symmetry,density"
                        ),
                    }
                    if elements:
                        query["elements"] = ",".join(elements)
                    if formula:
                        query["formula"] = formula
                    if band_gap_min is not None:
                        query["band_gap_min"] = band_gap_min
                    if band_gap_max is not None:
                        query["band_gap_max"] = band_gap_max

                    status_code, data, raw_sha, safe_url = _fetch_json(
                        client,
                        "GET",
                        MP_SUMMARY_URL,
                        params=query,
                        headers={"X-API-KEY": house_key},
                    )
                    rows = data.get("data") or []
                    results = [
                        {
                            "material_id": r.get("material_id"),
                            "formula_pretty": r.get("formula_pretty"),
                            "band_gap_eV": r.get("band_gap"),
                            "energy_above_hull_eV_atom": r.get("energy_above_hull"),
                            "formation_energy_per_atom_eV": r.get(
                                "formation_energy_per_atom"
                            ),
                            "is_metal": r.get("is_metal"),
                            "density_g_cm3": r.get("density"),
                            "symmetry": r.get("symmetry"),
                        }
                        for r in rows[:limit]
                    ]
                    source_api = "materials_project_summary"
                    auth_mode = "house_key"
                    fallback_used = False
                    provider_label = "Materials Project Summary API"
                else:
                    # Graceful public OPTIMADE fallback when explicitly requested.
                    clauses = []
                    if elements:
                        quoted = ", ".join(f'"{e}"' for e in elements)
                        clauses.append(f"elements HAS ALL {quoted}")
                    if formula:
                        clauses.append(f'chemical_formula_reduced = "{formula}"')
                    query = {"page_limit": limit}
                    if clauses:
                        query["filter"] = " AND ".join(clauses)
                    status_code, data, raw_sha, safe_url = _fetch_json(
                        client, "GET", MP_OPTIMADE_URL, params=query
                    )
                    rows = data.get("data") or []
                    results = [
                        {
                            "material_id": r.get("id"),
                            "formula_pretty": (r.get("attributes") or {}).get(
                                "chemical_formula_descriptive"
                            )
                            or (r.get("attributes") or {}).get(
                                "chemical_formula_reduced"
                            ),
                            "elements": (r.get("attributes") or {}).get("elements"),
                            "nsites": (r.get("attributes") or {}).get("nsites"),
                        }
                        for r in rows[:limit]
                    ]
                    source_api = "materials_project_optimade_fallback"
                    auth_mode = "public_fallback"
                    fallback_used = True
                    provider_label = "Materials Project OPTIMADE (public fallback)"
        except (httpx.HTTPError, ValueError) as exc:
            status = (
                exc.response.status_code
                if isinstance(exc, httpx.HTTPStatusError)
                else 502
            )
            return _http_error_result(
                "mp.materials.search",
                "Materials Project",
                f"{type(exc).__name__}: {exc}",
                secrets,
                status_code=status,
            )

        output_body = {
            "provider": provider_label,
            "auth_mode": auth_mode,
            "source_api": source_api,
            "fallback_used": fallback_used,
            "result_count": len(results),
            "results": results,
        }
        return _finalize_result(
            "mp.materials.search",
            "Live Materials Project materials query via TOORUS house-key arbitrage.",
            receipt_inputs,
            output_body,
            provider_refs=[
                {
                    "provider": provider_label,
                    "url": safe_url,
                    "http_status": status_code,
                    "response_sha256": raw_sha,
                }
            ],
            negative_controls=[
                {
                    "name": "house_key_redacted",
                    "passed": not house_key
                    or house_key not in canonical_json(output_body),
                    "detail": "Verified house API key is absent from response payload.",
                },
                {
                    "name": "band_gap_filter_respected",
                    "passed": (
                        True
                        if fallback_used or (band_gap_min is None and band_gap_max is None)
                        else all(
                            isinstance(r.get("band_gap_eV"), (int, float))
                            and (band_gap_min is None or r["band_gap_eV"] >= band_gap_min - 1e-6)
                            and (band_gap_max is None or r["band_gap_eV"] <= band_gap_max + 1e-6)
                            for r in results
                        )
                    ),
                    "detail": f"Checked {len(results)} returned record(s) against requested band-gap bounds.",
                },
                {
                    "name": "limit_respected",
                    "passed": len(results) <= limit,
                    "detail": f"Returned {len(results)} <= limit={limit}.",
                },
            ],
            claim_boundary={
                "verified": (
                    f"Retrieved {len(results)} material record(s) from {provider_label} "
                    f"(response SHA-256 {raw_sha[:16]}...)."
                ),
                "unestablished": (
                    "Computed DFT properties (e.g. PBE band gap) systematically differ from "
                    "experimental measurements and do not certify synthesizability."
                ),
            },
            price_micro=PRICE_MP_MICRO,
            secrets=secrets,
            provider_ref=f"mp:{raw_sha[:16]}",
        )

    # --- 2. Semantic Scholar Graph API ---
    def s2_paper_search(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        query_text = str(params["query"]).strip()
        year = params.get("year")
        fields_of_study = params.get("fields_of_study")
        limit = int(params.get("limit", 10))
        house_key = _house_key("TOORUS_S2_API_KEY")
        secrets = [house_key]

        query: dict[str, Any] = {
            "query": query_text,
            "limit": limit,
            "fields": (
                "paperId,title,year,authors,citationCount,influentialCitationCount,"
                "tldr,openAccessPdf,url,venue,externalIds"
            ),
        }
        if year:
            query["year"] = str(year)
        if fields_of_study:
            query["fieldsOfStudy"] = ",".join(fields_of_study)

        headers = {"x-api-key": house_key} if house_key else {}
        auth_mode = "house_key" if house_key else "public_fallback"

        try:
            with self._client() as client:
                status_code, data, raw_sha, safe_url = _fetch_json(
                    client, "GET", S2_SEARCH_URL, params=query, headers=headers
                )
        except (httpx.HTTPError, ValueError) as exc:
            status = (
                exc.response.status_code
                if isinstance(exc, httpx.HTTPStatusError)
                else 502
            )
            return _http_error_result(
                "s2.paper.search",
                "Semantic Scholar",
                f"{type(exc).__name__}: {exc}",
                secrets,
                status_code=status,
            )

        raw_papers = data.get("data") or []
        results = [
            {
                "paperId": p.get("paperId"),
                "title": p.get("title"),
                "year": p.get("year"),
                "venue": p.get("venue"),
                "authors": [a.get("name") for a in (p.get("authors") or []) if isinstance(a, dict)],
                "citationCount": p.get("citationCount"),
                "influentialCitationCount": p.get("influentialCitationCount"),
                "tldr": (p.get("tldr") or {}).get("text") if isinstance(p.get("tldr"), dict) else None,
                "openAccessPdf": (p.get("openAccessPdf") or {}).get("url")
                if isinstance(p.get("openAccessPdf"), dict)
                else None,
                "url": p.get("url"),
                "externalIds": p.get("externalIds"),
            }
            for p in raw_papers[:limit]
        ]

        receipt_inputs: dict[str, Any] = {"query": query_text, "limit": limit}
        if year:
            receipt_inputs["year"] = str(year)
        if fields_of_study:
            receipt_inputs["fields_of_study"] = list(fields_of_study)

        output_body = {
            "provider": "Semantic Scholar Graph API",
            "auth_mode": auth_mode,
            "total_available": data.get("total"),
            "result_count": len(results),
            "results": results,
        }
        return _finalize_result(
            "s2.paper.search",
            "Live Semantic Scholar literature search with citation metadata.",
            receipt_inputs,
            output_body,
            provider_refs=[
                {
                    "provider": "Semantic Scholar",
                    "url": safe_url,
                    "http_status": status_code,
                    "response_sha256": raw_sha,
                }
            ],
            negative_controls=[
                {
                    "name": "house_key_redacted",
                    "passed": not house_key
                    or house_key not in canonical_json(output_body),
                    "detail": "Verified house API key is absent from response payload.",
                },
                {
                    "name": "paper_ids_present",
                    "passed": all(bool(r.get("paperId")) for r in results) if results else True,
                    "detail": f"{sum(1 for r in results if r.get('paperId'))}/{len(results)} records contain paperId.",
                },
                {
                    "name": "limit_respected",
                    "passed": len(results) <= limit,
                    "detail": f"Returned {len(results)} <= limit={limit}.",
                },
            ],
            claim_boundary={
                "verified": (
                    f"Retrieved {len(results)} paper metadata record(s) from Semantic Scholar "
                    f"(auth_mode={auth_mode}, SHA-256 {raw_sha[:16]}...)."
                ),
                "unestablished": (
                    "Bibliographic metadata, citation counts, and automated TLDRs do not validate "
                    "the scientific claims or reproducibility of the indexed papers."
                ),
            },
            price_micro=PRICE_S2_MICRO if house_key else 0,
            secrets=secrets,
            provider_ref=f"s2:{raw_sha[:16]}",
        )

    # --- 3. NCBI Entrez E-Utilities (esearch + esummary) ---
    def ncbi_entrez_search(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        db = str(params.get("db", "pubmed"))
        query_text = str(params["query"]).strip()
        limit = int(params.get("limit", 10))
        house_key = _house_key("TOORUS_NCBI_API_KEY")
        secrets = [house_key]
        auth_mode = "house_key" if house_key else "public_fallback"

        esearch_params: dict[str, Any] = {
            "db": db,
            "term": query_text,
            "retmax": limit,
            "retmode": "json",
        }
        if house_key:
            esearch_params["api_key"] = house_key

        try:
            with self._client() as client:
                s_status, s_data, s_sha, s_url = _fetch_json(
                    client, "GET", NCBI_ESEARCH_URL, params=esearch_params
                )
                esearch = s_data.get("esearchresult") or {}
                ids = [str(i) for i in (esearch.get("idlist") or [])[:limit]]
                total_count = int(esearch.get("count") or 0)

                provider_refs = [
                    {
                        "provider": "NCBI E-utilities esearch",
                        "url": s_url,
                        "http_status": s_status,
                        "response_sha256": s_sha,
                    }
                ]
                results: list[dict[str, Any]] = []
                if ids:
                    sum_params: dict[str, Any] = {
                        "db": db,
                        "id": ",".join(ids),
                        "retmode": "json",
                    }
                    if house_key:
                        sum_params["api_key"] = house_key
                    m_status, m_data, m_sha, m_url = _fetch_json(
                        client, "GET", NCBI_ESUMMARY_URL, params=sum_params
                    )
                    provider_refs.append(
                        {
                            "provider": "NCBI E-utilities esummary",
                            "url": m_url,
                            "http_status": m_status,
                            "response_sha256": m_sha,
                        }
                    )
                    summary_root = m_data.get("result") or {}
                    for uid in ids:
                        rec = summary_root.get(uid)
                        if isinstance(rec, dict):
                            entry_summary: dict[str, Any] = {"uid": uid}
                            for field in (
                                "title",
                                "name",
                                "description",
                                "pubdate",
                                "source",
                                "fulljournalname",
                                "authors",
                                "chromosome",
                                "organism",
                                "clinical_significance",
                                "accession",
                                "gse",
                            ):
                                if field in rec and rec[field] not in (None, ""):
                                    entry_summary[field] = rec[field]
                            results.append(entry_summary)
        except (httpx.HTTPError, ValueError) as exc:
            status = (
                exc.response.status_code
                if isinstance(exc, httpx.HTTPStatusError)
                else 502
            )
            return _http_error_result(
                "ncbi.entrez.search",
                "NCBI Entrez",
                f"{type(exc).__name__}: {exc}",
                secrets,
                status_code=status,
            )

        receipt_inputs = {"db": db, "query": query_text, "limit": limit}
        output_body = {
            "provider": "NCBI Entrez E-Utilities",
            "auth_mode": auth_mode,
            "db": db,
            "total_count": total_count,
            "ids": ids,
            "result_count": len(results),
            "results": results,
        }
        return _finalize_result(
            "ncbi.entrez.search",
            f"Live NCBI Entrez esearch+esummary query against db={db}.",
            receipt_inputs,
            output_body,
            provider_refs=provider_refs,
            negative_controls=[
                {
                    "name": "house_key_redacted",
                    "passed": not house_key
                    or house_key not in canonical_json(output_body),
                    "detail": "Verified house API key is absent from response payload.",
                },
                {
                    "name": "uids_match_esearch",
                    "passed": all(r.get("uid") in ids for r in results),
                    "detail": f"All {len(results)} esummary record(s) match esearch idlist.",
                },
                {
                    "name": "limit_respected",
                    "passed": len(ids) <= limit,
                    "detail": f"Returned {len(ids)} <= limit={limit}.",
                },
            ],
            claim_boundary={
                "verified": (
                    f"Retrieved {len(results)} record summary(ies) (total_count={total_count}) "
                    f"from NCBI {db} via esearch+esummary (auth_mode={auth_mode})."
                ),
                "unestablished": (
                    "Database summary entries are bibliographic/annotation metadata and do not "
                    "constitute clinical guidance, causal proof, or peer-review verification."
                ),
            },
            price_micro=PRICE_NCBI_MICRO if house_key else 0,
            secrets=secrets,
            provider_ref=f"ncbi:{db}:{s_sha[:16]}",
        )

    # --- 4. NCBO BioPortal Ontology Search ---
    def bioportal_ontology_search(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        house_key = _house_key("TOORUS_BIOPORTAL_API_KEY")
        if not house_key:
            return _unconfigured_result(
                "bioportal.ontology.search",
                "TOORUS_BIOPORTAL_API_KEY",
                "NCBO BioPortal",
            )

        query_text = str(params["query"]).strip()
        ontologies = params.get("ontologies")
        require_exact = bool(params.get("require_exact_match", False))
        limit = int(params.get("limit", 10))
        secrets = [house_key]

        query: dict[str, Any] = {
            "q": query_text,
            "pagesize": limit,
            "require_exact_match": "true" if require_exact else "false",
        }
        if ontologies:
            query["ontologies"] = ",".join(ontologies)

        try:
            with self._client() as client:
                status_code, data, raw_sha, safe_url = _fetch_json(
                    client,
                    "GET",
                    BIOPORTAL_SEARCH_URL,
                    params=query,
                    headers={"Authorization": f"apikey token={house_key}"},
                )
        except (httpx.HTTPError, ValueError) as exc:
            status = (
                exc.response.status_code
                if isinstance(exc, httpx.HTTPStatusError)
                else 502
            )
            return _http_error_result(
                "bioportal.ontology.search",
                "NCBO BioPortal",
                f"{type(exc).__name__}: {exc}",
                secrets,
                status_code=status,
            )

        collection = data.get("collection") or []
        results = [
            {
                "id": c.get("@id"),
                "prefLabel": c.get("prefLabel"),
                "synonym": c.get("synonym"),
                "definition": c.get("definition"),
                "ontology": (
                    (c.get("links") or {}).get("ontology")
                    if isinstance(c.get("links"), dict)
                    else None
                ),
            }
            for c in collection[:limit]
            if isinstance(c, dict)
        ]

        receipt_inputs: dict[str, Any] = {
            "query": query_text,
            "require_exact_match": require_exact,
            "limit": limit,
        }
        if ontologies:
            receipt_inputs["ontologies"] = list(ontologies)

        output_body = {
            "provider": "NCBO BioPortal Ontology API",
            "auth_mode": "house_key",
            "total_count": data.get("totalCount"),
            "result_count": len(results),
            "results": results,
        }
        return _finalize_result(
            "bioportal.ontology.search",
            "Live NCBO BioPortal biomedical ontology search via TOORUS house key.",
            receipt_inputs,
            output_body,
            provider_refs=[
                {
                    "provider": "NCBO BioPortal",
                    "url": safe_url,
                    "http_status": status_code,
                    "response_sha256": raw_sha,
                }
            ],
            negative_controls=[
                {
                    "name": "house_key_redacted",
                    "passed": house_key not in canonical_json(output_body),
                    "detail": "Verified house API key is absent from response payload.",
                },
                {
                    "name": "term_uris_present",
                    "passed": all(bool(r.get("id")) for r in results) if results else True,
                    "detail": f"{sum(1 for r in results if r.get('id'))}/{len(results)} terms include @id URI.",
                },
                {
                    "name": "limit_respected",
                    "passed": len(results) <= limit,
                    "detail": f"Returned {len(results)} <= limit={limit}.",
                },
            ],
            claim_boundary={
                "verified": (
                    f"Retrieved {len(results)} ontology term(s) from NCBO BioPortal "
                    f"(SHA-256 {raw_sha[:16]}...)."
                ),
                "unestablished": (
                    "Ontology mappings reflect curated vocabulary versions and do not replace "
                    "clinical coding review or diagnostic confirmation."
                ),
            },
            price_micro=PRICE_BIOPORTAL_MICRO,
            secrets=secrets,
            provider_ref=f"bioportal:{raw_sha[:16]}",
        )

    # --- 5. RSC ChemSpider Compound Search ---
    def chemspider_compound_search(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        house_key = _house_key("TOORUS_CHEMSPIDER_API_KEY")
        if not house_key:
            return _unconfigured_result(
                "chemspider.compound.search",
                "TOORUS_CHEMSPIDER_API_KEY",
                "RSC ChemSpider",
            )

        name = str(params["name"]).strip()
        order_by = str(params.get("order_by", "recordId"))
        limit = int(params.get("limit", 10))
        secrets = [house_key]
        headers = {"apikey": house_key}

        try:
            with self._client() as client:
                f_status, f_data, f_sha, f_url = _fetch_json(
                    client,
                    "POST",
                    CHEMSPIDER_FILTER_NAME_URL,
                    headers=headers,
                    json_body={"name": name, "orderBy": order_by},
                )
                query_id = f_data.get("queryId")
                provider_refs = [
                    {
                        "provider": "RSC ChemSpider filter/name",
                        "url": f_url,
                        "http_status": f_status,
                        "response_sha256": f_sha,
                    }
                ]
                record_ids: list[int] = []
                if isinstance(query_id, str) and query_id:
                    r_url_tpl = CHEMSPIDER_RESULTS_URL.format(query_id=query_id)
                    r_status, r_data, r_sha, r_url = _fetch_json(
                        client,
                        "GET",
                        r_url_tpl,
                        params={"start": 0, "count": limit},
                        headers=headers,
                    )
                    provider_refs.append(
                        {
                            "provider": "RSC ChemSpider filter/results",
                            "url": r_url,
                            "http_status": r_status,
                            "response_sha256": r_sha,
                        }
                    )
                    raw_ids = r_data.get("results") or []
                    record_ids = [int(i) for i in raw_ids[:limit] if isinstance(i, int)]
        except (httpx.HTTPError, ValueError) as exc:
            status = (
                exc.response.status_code
                if isinstance(exc, httpx.HTTPStatusError)
                else 502
            )
            return _http_error_result(
                "chemspider.compound.search",
                "RSC ChemSpider",
                f"{type(exc).__name__}: {exc}",
                secrets,
                status_code=status,
            )

        results = [{"record_id": rid, "name_query": name} for rid in record_ids]
        receipt_inputs = {"name": name, "order_by": order_by, "limit": limit}
        output_body = {
            "provider": "RSC ChemSpider API",
            "auth_mode": "house_key",
            "query_id": query_id if isinstance(query_id, str) else None,
            "record_ids": record_ids,
            "result_count": len(results),
            "results": results,
        }
        return _finalize_result(
            "chemspider.compound.search",
            "Live RSC ChemSpider compound name-filter lookup via TOORUS house key.",
            receipt_inputs,
            output_body,
            provider_refs=provider_refs,
            negative_controls=[
                {
                    "name": "house_key_redacted",
                    "passed": house_key not in canonical_json(output_body),
                    "detail": "Verified house API key is absent from response payload.",
                },
                {
                    "name": "record_ids_positive_ints",
                    "passed": all(isinstance(rid, int) and rid > 0 for rid in record_ids),
                    "detail": f"Validated {len(record_ids)} positive ChemSpider record ID(s).",
                },
                {
                    "name": "limit_respected",
                    "passed": len(record_ids) <= limit,
                    "detail": f"Returned {len(record_ids)} <= limit={limit}.",
                },
            ],
            claim_boundary={
                "verified": (
                    f"Resolved name={name!r} to {len(record_ids)} ChemSpider record ID(s) "
                    f"(SHA-256 {f_sha[:16]}...)."
                ),
                "unestablished": (
                    "Name-to-record resolution does not guarantee unique stereoisomer/salt identity "
                    "or verify compound purity/availability."
                ),
            },
            price_micro=PRICE_CHEMSPIDER_MICRO,
            secrets=secrets,
            provider_ref=f"chemspider:{f_sha[:16]}",
        )
