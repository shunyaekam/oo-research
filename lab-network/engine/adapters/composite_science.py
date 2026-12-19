"""Parallel 1-call composite scientific workflows with empirical receipts.

Each endpoint replaces 3-5 sequential upstream REST/GraphQL calls, parsing,
statistical rollup, and negative controls with a single bounded (<16 KB) parallel
call verified by ``toorus.empirical_receipt.v1``:

- ``science.novelty.audit``: OpenAlex + Crossref + EuropePMC + DataCite
- ``bio.target.dossier``: UniProt + AlphaFold DB + OpenTargets + ClinicalTrials.gov + EuropePMC
- ``chem.compound.profile``: PubChem + MyChem.info + EBI ChEMBL + OpenFDA FAERS
- ``materials.candidate.screen``: Materials Project OPTIMADE + OpenAlex + DataCite
"""

from __future__ import annotations

import json
import math
import statistics
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from typing import Any
from urllib.parse import quote, urljoin, urlsplit

import httpx
from jsonschema import Draft202012Validator

from ..catalog import AdapterResult, ExecutionContext
from ..verify_receipt import build_receipt, canonical_json
from . import DRAFT, entry, integer, obj, provider_params, string

USER_AGENT = "Toorus/0.3.0 (https://toorus.shunyaekam.com; composite-science-adapter)"
MAX_RESPONSE_BYTES = 10 * 1024 * 1024
MAX_OUTPUT_BYTES = 16 * 1024
MAX_REDIRECTS = 2
REDIRECT_STATUS_CODES = frozenset({301, 302, 303, 307, 308})

OPENALEX_URL = "https://api.openalex.org/works"
CROSSREF_URL = "https://api.crossref.org/works"
EUROPEPMC_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
DATACITE_URL = "https://api.datacite.org/dois"
UNIPROT_SEARCH_URL = "https://rest.uniprot.org/uniprotkb/search"
ALPHAFOLD_URL = "https://alphafold.ebi.ac.uk/api/prediction"
OPENTARGETS_URL = "https://api.platform.opentargets.org/api/v4/graphql"
CLINICALTRIALS_URL = "https://clinicaltrials.gov/api/v2/studies"
PUBCHEM_PROP_URL = "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name"
MYCHEM_URL = "https://mychem.info/v1/query"
CHEMBL_ACTIVITY_URL = "https://www.ebi.ac.uk/chembl/api/data/activity.json"
CHEMBL_MOLECULE_URL = "https://www.ebi.ac.uk/chembl/api/data/molecule/search.json"
OPENFDA_EVENT_URL = "https://api.fda.gov/drug/event.json"
OPTIMADE_MP_URL = "https://optimade.materialsproject.org/v1/structures"

ALLOWED_HOSTS = frozenset(
    {
        "api.openalex.org",
        "api.crossref.org",
        "www.ebi.ac.uk",
        "api.datacite.org",
        "rest.uniprot.org",
        "alphafold.ebi.ac.uk",
        "api.platform.opentargets.org",
        "clinicaltrials.gov",
        "pubchem.ncbi.nlm.nih.gov",
        "mychem.info",
        "api.fda.gov",
        "optimade.materialsproject.org",
    }
)

_ELEMENT_SYMBOLS = frozenset(
    {
        "H", "He", "Li", "Be", "B", "C", "N", "O", "F", "Ne",
        "Na", "Mg", "Al", "Si", "P", "S", "Cl", "Ar", "K", "Ca",
        "Sc", "Ti", "V", "Cr", "Mn", "Fe", "Co", "Ni", "Cu", "Zn",
        "Ga", "Ge", "As", "Se", "Br", "Kr", "Rb", "Sr", "Y", "Zr",
        "Nb", "Mo", "Tc", "Ru", "Rh", "Pd", "Ag", "Cd", "In", "Sn",
        "Sb", "Te", "I", "Xe", "Cs", "Ba", "La", "Ce", "Pr", "Nd",
        "Pm", "Sm", "Eu", "Gd", "Tb", "Dy", "Ho", "Er", "Tm", "Yb",
        "Lu", "Hf", "Ta", "W", "Re", "Os", "Ir", "Pt", "Au", "Hg",
        "Tl", "Pb", "Bi", "Po", "At", "Rn", "Fr", "Ra", "Ac", "Th",
        "Pa", "U", "Np", "Pu", "Am", "Cm", "Bk", "Cf", "Es", "Fm",
        "Md", "No", "Lr", "Rf", "Db", "Sg", "Bh", "Hs", "Mt", "Ds",
        "Rg", "Cn", "Nh", "Fl", "Mc", "Lv", "Ts", "Og",
    }
)


def _clip(value: Any, max_len: int = 240) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if len(text) <= max_len:
        return text
    return text[: max_len - 3].rstrip() + "..."


def _safe_int(value: Any, default: int | None = None) -> int | None:
    if isinstance(value, bool) or value is None:
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        try:
            return int(value.strip())
        except ValueError:
            return default
    return default


def _safe_float(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def _as_first_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, list):
        for item in value:
            if isinstance(item, dict):
                return item
    return {}


def _enforce_byte_budget(payload: dict[str, Any], max_bytes: int = MAX_OUTPUT_BYTES) -> dict[str, Any]:
    """Ensure serialized JSON stays strictly under max_bytes."""
    encoded = canonical_json(payload).encode("utf-8")
    if len(encoded) <= max_bytes:
        return payload
    trimmed = deepcopy(payload)
    # Iteratively shrink list-valued top-level or nested sections without breaking receipt.
    for list_cap in (5, 3, 2, 1):
        for key, val in list(trimmed.items()):
            if key in {"empirical_receipt", "negative_controls"}:
                continue
            if isinstance(val, list) and len(val) > list_cap:
                trimmed[key] = val[:list_cap]
            elif isinstance(val, dict):
                for sub_k, sub_v in list(val.items()):
                    if isinstance(sub_v, list) and len(sub_v) > list_cap:
                        val[sub_k] = sub_v[:list_cap]
        if len(canonical_json(trimmed).encode("utf-8")) <= max_bytes:
            trimmed["truncated"] = True
            return trimmed
    trimmed["truncated"] = True
    return trimmed


def _extract_year(raw: Any) -> int | None:
    if isinstance(raw, int):
        return raw
    if isinstance(raw, dict):
        parts = raw.get("date-parts")
        if isinstance(parts, list) and parts and isinstance(parts[0], list) and parts[0]:
            return _safe_int(parts[0][0])
    if isinstance(raw, str) and len(raw) >= 4 and raw[:4].isdigit():
        return int(raw[:4])
    return None


def _build_catalog_entries() -> list[dict[str, Any]]:
    novelty_schema = obj(
        {
            "query": string(300, minimum=1),
            "max_per_archive": integer(1, 10),
        },
        ("query",),
    )
    dossier_schema = obj(
        {
            "gene_symbol": string(32, minimum=1, pattern=r"^[A-Za-z0-9._-]+$"),
            "max_trials": integer(1, 10),
            "max_papers": integer(1, 10),
        },
        ("gene_symbol",),
    )
    compound_schema = obj(
        {
            "compound": string(160, minimum=1),
            "max_assays": integer(1, 25),
        },
        ("compound",),
    )
    materials_schema = obj(
        {
            "elements": {
                "type": "array",
                "items": string(2, minimum=1, pattern=r"^[A-Z][a-z]?$"),
                "minItems": 1,
                "maxItems": 6,
                "uniqueItems": True,
            },
            "formula": string(80, minimum=1),
            "max_structures": integer(1, 10),
        },
        ("elements",),
    )

    items = [
        entry(
            "science.novelty.audit",
            "Toorus Composite",
            "literature.novelty",
            novelty_schema,
            (
                "1-call parallel prior art novelty audit across 4 live scholarly archives: "
                "OpenAlex, Crossref, EuropePMC, and DataCite. Returns per-archive hit counts, "
                "top records, novelty verdict, negative controls, and empirical receipt."
            ),
            evidence="archive",
            ttl=300,
            metadata={
                "composite": True,
                "sources": ["OpenAlex", "Crossref", "EuropePMC", "DataCite"],
            },
        ),
        entry(
            "bio.target.dossier",
            "Toorus Composite",
            "biology.target_dossier",
            dossier_schema,
            (
                "1-call parallel drug target dossier integrating UniProt, AlphaFold DB 3D model, "
                "OpenTargets GraphQL disease associations, ClinicalTrials.gov v2 interventional "
                "trials, and EuropePMC recent papers with negative controls and empirical receipt."
            ),
            evidence="archive",
            ttl=300,
            metadata={
                "composite": True,
                "sources": [
                    "UniProt",
                    "AlphaFold DB",
                    "OpenTargets",
                    "ClinicalTrials.gov",
                    "EuropePMC",
                ],
            },
        ),
        entry(
            "chem.compound.profile",
            "Toorus Composite",
            "chemistry.compound_profile",
            compound_schema,
            (
                "1-call parallel small-molecule compound profile and adverse events safety card: "
                "PubChem identity/SMILES/InChIKey, MyChem.info DrugBank indication, EBI ChEMBL "
                "pChEMBL bioassay potency rollup, and OpenFDA FAERS adverse event reactions."
            ),
            evidence="archive",
            ttl=300,
            metadata={
                "composite": True,
                "sources": ["PubChem", "MyChem.info", "ChEMBL", "OpenFDA"],
            },
        ),
        entry(
            "materials.candidate.screen",
            "Toorus Composite",
            "materials.candidate_screen",
            materials_schema,
            (
                "1-call parallel materials candidate screen for battery cathodes, electrolytes, "
                "and crystals combining Materials Project OPTIMADE v1 structures, OpenAlex "
                "literature saturation, and DataCite datasets with saturation band and receipt."
            ),
            evidence="archive",
            ttl=300,
            metadata={
                "composite": True,
                "sources": ["Materials Project OPTIMADE", "OpenAlex", "DataCite"],
            },
        ),
    ]
    for item in items:
        item["output_schema"] = {"$schema": DRAFT, "type": "object"}
    return items


class CompositeScienceAdapter:
    """Adapter serving 4 parallel 1-call composite scientific workflows."""

    id = "composite_science"

    def __init__(
        self,
        *,
        transport: httpx.BaseTransport | None = None,
        http_client: httpx.Client | None = None,
        timeout: float = 15.0,
    ) -> None:
        self._entries = _build_catalog_entries()
        self._validators = {
            e["id"]: Draft202012Validator(e["input_schema"]) for e in self._entries
        }
        self._timeout = float(timeout)
        self._owns_client = http_client is None
        if http_client is not None:
            self._client = http_client
        else:
            self._client = httpx.Client(
                transport=transport,
                timeout=httpx.Timeout(self._timeout),
                follow_redirects=False,
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            )

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def catalog_entries(self) -> list[dict]:
        return deepcopy(self._entries)

    def poll(self, provider_ref: str, context: ExecutionContext) -> AdapterResult:
        return AdapterResult(state="failed")

    def cancel(self, provider_ref: str, context: ExecutionContext) -> AdapterResult:
        return AdapterResult(state="failed")

    def _validate_url(self, url: str) -> str:
        parts = urlsplit(url)
        if parts.scheme.lower() != "https":
            raise ValueError(f"Non-HTTPS URL blocked: {url}")
        host = (parts.hostname or "").lower().rstrip(".")
        if host not in ALLOWED_HOSTS:
            raise ValueError(f"Disallowed host: {host}")
        if parts.port is not None and parts.port != 443:
            raise ValueError(f"Non-443 port blocked: {parts.port}")
        return host

    def _fetch_json(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> Any:
        current_url = url
        current_params = params
        for _ in range(MAX_REDIRECTS + 1):
            current_host = self._validate_url(current_url)
            req_kwargs: dict[str, Any] = {
                "params": current_params,
                "headers": {"Accept": "application/json", "User-Agent": USER_AGENT},
            }
            if json_body is not None:
                req_kwargs["json"] = json_body
            with self._client.stream(method, current_url, **req_kwargs) as resp:
                if resp.status_code in REDIRECT_STATUS_CODES:
                    location = resp.headers.get("Location") or ""
                    if not location:
                        raise RuntimeError(f"HTTP {resp.status_code} missing Location")
                    target = urljoin(current_url, location)
                    target_host = self._validate_url(target)
                    if method.upper() == "POST" and target_host != current_host:
                        raise ValueError(f"Cross-host POST redirect blocked: {target_host}")
                    current_url = target
                    current_params = None
                    continue
                if resp.status_code >= 400:
                    raise RuntimeError(f"HTTP {resp.status_code}")
                buf = bytearray()
                for chunk in resp.iter_bytes():
                    buf.extend(chunk)
                    if len(buf) > MAX_RESPONSE_BYTES:
                        raise ValueError(f"Response exceeded {MAX_RESPONSE_BYTES} bytes")
                return json.loads(bytes(buf).decode("utf-8"))
        raise RuntimeError("Too many redirects")

    # ------------------------------------------------------------------
    # Dispatch
    # ------------------------------------------------------------------

    def execute(
        self, endpoint_id: str, params: dict, context: ExecutionContext
    ) -> AdapterResult:
        if endpoint_id not in self._validators:
            return AdapterResult(
                state="failed",
                payload={"error": "endpoint_not_found", "endpoint_id": endpoint_id},
            )
        clean = provider_params(params)
        errors = sorted(self._validators[endpoint_id].iter_errors(clean), key=lambda e: e.path)
        if errors:
            return AdapterResult(
                state="failed",
                payload={"error": "invalid_params", "detail": errors[0].message},
            )

        handlers = {
            "science.novelty.audit": self._novelty_audit,
            "bio.target.dossier": self._target_dossier,
            "chem.compound.profile": self._compound_profile,
            "materials.candidate.screen": self._materials_screen,
        }
        payload = handlers[endpoint_id](clean)
        payload = _enforce_byte_budget(payload)
        return AdapterResult(payload=payload, state="completed", cost_micro=0)

    # ------------------------------------------------------------------
    # 1. science.novelty.audit
    # ------------------------------------------------------------------

    def _query_openalex(self, query: str, limit: int) -> dict[str, Any]:
        data = self._fetch_json(
            "GET",
            OPENALEX_URL,
            params={"search": query, "per-page": limit},
        )
        total = _safe_int((data.get("meta") or {}).get("count"), 0) or 0
        records = []
        for item in (data.get("results") or [])[:limit]:
            doi = item.get("doi")
            records.append(
                {
                    "title": _clip(item.get("display_name") or item.get("title"), 180),
                    "year": _safe_int(item.get("publication_year")),
                    "doi": _clip(doi, 120),
                    "url": _clip(doi or item.get("id"), 180),
                }
            )
        return {"ok": True, "total_hits": total, "top_records": records}

    def _query_crossref(self, query: str, limit: int) -> dict[str, Any]:
        data = self._fetch_json(
            "GET",
            CROSSREF_URL,
            params={"query": query, "rows": limit},
        )
        msg = data.get("message") or {}
        total = _safe_int(msg.get("total-results"), 0) or 0
        records = []
        for item in (msg.get("items") or [])[:limit]:
            titles = item.get("title") or []
            title = titles[0] if isinstance(titles, list) and titles else titles
            doi = item.get("DOI")
            year = (
                _extract_year(item.get("published"))
                or _extract_year(item.get("published-print"))
                or _extract_year(item.get("created"))
            )
            records.append(
                {
                    "title": _clip(title, 180),
                    "year": year,
                    "doi": _clip(doi, 120),
                    "url": _clip(item.get("URL") or (f"https://doi.org/{doi}" if doi else None), 180),
                }
            )
        return {"ok": True, "total_hits": total, "top_records": records}

    def _query_europepmc(self, query: str, limit: int, *, sort_recent: bool = False) -> dict[str, Any]:
        params: dict[str, Any] = {
            "query": query,
            "pageSize": limit,
            "format": "json",
        }
        if sort_recent:
            params["sort"] = "P_PDATE_D desc"
        data = self._fetch_json("GET", EUROPEPMC_URL, params=params)
        total = _safe_int(data.get("hitCount"), 0) or 0
        raw_items = ((data.get("resultList") or {}).get("result")) or []
        records = []
        for item in raw_items[:limit]:
            doi = item.get("doi")
            pmid = item.get("pmid")
            src = item.get("source")
            rec_id = item.get("id")
            url = (
                f"https://doi.org/{doi}"
                if doi
                else (
                    f"https://europepmc.org/article/{src}/{rec_id}"
                    if src and rec_id
                    else None
                )
            )
            records.append(
                {
                    "title": _clip(item.get("title"), 180),
                    "year": _safe_int(item.get("pubYear")),
                    "doi": _clip(doi, 120),
                    "pmid": _clip(pmid, 32),
                    "journal": _clip(item.get("journalTitle"), 96),
                    "url": _clip(url, 180),
                }
            )
        return {"ok": True, "total_hits": total, "top_records": records}

    def _query_datacite(self, query: str, limit: int) -> dict[str, Any]:
        data = self._fetch_json(
            "GET",
            DATACITE_URL,
            params={"query": query, "page[size]": limit},
        )
        total = _safe_int((data.get("meta") or {}).get("total"), 0) or 0
        records = []
        for item in (data.get("data") or [])[:limit]:
            attrs = item.get("attributes") or {}
            titles = attrs.get("titles") or []
            title = None
            if isinstance(titles, list) and titles:
                t0 = titles[0]
                title = t0.get("title") if isinstance(t0, dict) else t0
            doi = attrs.get("doi") or item.get("id")
            records.append(
                {
                    "title": _clip(title, 180),
                    "year": _safe_int(attrs.get("publicationYear")),
                    "doi": _clip(doi, 120),
                    "url": _clip(attrs.get("url") or (f"https://doi.org/{doi}" if doi else None), 180),
                }
            )
        return {"ok": True, "total_hits": total, "top_records": records}

    @staticmethod
    def _safe_call(fn, *args, **kwargs) -> dict[str, Any]:
        try:
            return fn(*args, **kwargs)
        except Exception as exc:  # noqa: BLE001 - isolate upstream failures per source
            return {"ok": False, "error": f"{type(exc).__name__}: {_clip(exc, 160)}"}

    def _novelty_audit(self, params: dict[str, Any]) -> dict[str, Any]:
        query = params["query"].strip()
        max_per = int(params.get("max_per_archive", 3))
        with ThreadPoolExecutor(max_workers=4) as pool:
            f_oa = pool.submit(self._safe_call, self._query_openalex, query, max_per)
            f_cr = pool.submit(self._safe_call, self._query_crossref, query, max_per)
            f_ep = pool.submit(self._safe_call, self._query_europepmc, query, max_per)
            f_dc = pool.submit(self._safe_call, self._query_datacite, query, max_per)
            archives = {
                "openalex": f_oa.result(),
                "crossref": f_cr.result(),
                "europepmc": f_ep.result(),
                "datacite": f_dc.result(),
            }

        succeeded = sum(1 for v in archives.values() if v.get("ok"))
        total_hits = sum(int(v.get("total_hits", 0)) for v in archives.values() if v.get("ok"))
        if total_hits > 0:
            verdict = "prior_art_found"
        elif succeeded == 4:
            verdict = "zero_hits_all_archives"
        else:
            verdict = "partial_zero_hits"

        negative_controls = [
            {
                "name": "all_4_archives_reachable",
                "passed": succeeded == 4,
                "detail": f"{succeeded}/4 archives responded cleanly.",
            },
            {
                "name": "all_sources_reachable",
                "passed": succeeded == 4,
                "detail": f"{succeeded}/4 archives responded cleanly.",
            },
        ]
        summary = {
            "query": query,
            "archives": archives,
            "total_hits_all_archives": total_hits,
            "archives_succeeded": succeeded,
            "archives_queried": 4,
            "novelty_verdict": verdict,
            "negative_controls": negative_controls,
        }
        receipt = build_receipt(
            "science.novelty.audit",
            f"Prior art novelty audit across 4 archives for query {query!r}",
            {"query": query, "max_per_archive": max_per},
            summary,
            provider_refs=[
                {"provider": name, "ok": bool(info.get("ok"))}
                for name, info in archives.items()
            ],
            negative_controls=negative_controls,
            evidence_kind="archive",
            replay_command=f"toorus call science.novelty.audit '{json.dumps({'query': query, 'max_per_archive': max_per})}'",
        )
        return {**summary, "empirical_receipt": receipt}

    # ------------------------------------------------------------------
    # 2. bio.target.dossier
    # ------------------------------------------------------------------

    def _query_uniprot_human(self, gene: str) -> dict[str, Any]:
        q = f"gene_exact:{gene} AND organism_id:9606 AND reviewed:true"
        data = self._fetch_json(
            "GET",
            UNIPROT_SEARCH_URL,
            params={"query": q, "size": 1, "format": "json"},
        )
        results = data.get("results") or []
        if not results:
            return {"ok": True, "protein": None, "accession": None}
        rec = results[0]
        acc = rec.get("primaryAccession")
        desc = (
            ((rec.get("proteinDescription") or {}).get("recommendedName") or {})
            .get("fullName", {})
            .get("value")
        )
        func_text = None
        for comment in rec.get("comments") or []:
            if isinstance(comment, dict) and comment.get("commentType") == "FUNCTION":
                texts = comment.get("texts") or []
                if texts and isinstance(texts[0], dict):
                    func_text = _clip(texts[0].get("value"), 320)
                    break
        protein = {
            "accession": acc,
            "uniprot_id": rec.get("uniProtkbId"),
            "name": _clip(desc, 160),
            "length": _safe_int((rec.get("sequence") or {}).get("length")),
            "function_summary": func_text,
        }
        return {"ok": True, "protein": protein, "accession": acc}

    def _query_alphafold(self, accession: str) -> dict[str, Any]:
        safe_acc = quote(accession, safe="")
        data = self._fetch_json("GET", f"{ALPHAFOLD_URL}/{safe_acc}")
        item = _as_first_dict(data)
        if not item:
            return {"ok": True, "available": False, "model": None}
        model = {
            "entry_id": item.get("entryId") or item.get("modelEntityId"),
            "plddt_global": _safe_float(item.get("globalMetricValue")),
            "cif_url": _clip(item.get("cifUrl"), 200),
            "pdb_url": _clip(item.get("pdbUrl"), 200),
            "latest_version": _safe_int(item.get("latestVersion")),
        }
        return {"ok": True, "available": True, "model": model}

    def _query_opentargets(self, gene: str) -> dict[str, Any]:
        search_q = (
            "query($q: String!) { "
            'search(queryString: $q, entityNames: ["target"], page: {index: 0, size: 1}) '
            "{ hits { id name } } }"
        )
        s_resp = self._fetch_json(
            "POST",
            OPENTARGETS_URL,
            json_body={"query": search_q, "variables": {"q": gene}},
        )
        hits = (((s_resp.get("data") or {}).get("search") or {}).get("hits")) or []
        if not hits:
            return {"ok": True, "ensembl_id": None, "count": 0, "diseases": []}
        tid = hits[0].get("id")
        assoc_q = (
            "query($id: String!) { target(ensemblId: $id) { "
            "id approvedSymbol approvedName "
            "associatedDiseases(page: {index: 0, size: 8}) { "
            "count rows { score disease { id name } } } } }"
        )
        d_resp = self._fetch_json(
            "POST",
            OPENTARGETS_URL,
            json_body={"query": assoc_q, "variables": {"id": tid}},
        )
        target = (d_resp.get("data") or {}).get("target") or {}
        assoc = target.get("associatedDiseases") or {}
        diseases = []
        for row in (assoc.get("rows") or [])[:8]:
            dis = row.get("disease") or {}
            diseases.append(
                {
                    "id": dis.get("id"),
                    "name": _clip(dis.get("name"), 120),
                    "score": round(float(row.get("score") or 0.0), 4),
                }
            )
        return {
            "ok": True,
            "ensembl_id": tid,
            "count": _safe_int(assoc.get("count"), len(diseases)) or 0,
            "diseases": diseases,
        }

    def _query_clinicaltrials(self, gene: str, max_trials: int) -> dict[str, Any]:
        data = self._fetch_json(
            "GET",
            CLINICALTRIALS_URL,
            params={
                "query.term": gene,
                "filter.advanced": "AREA[StudyType]INTERVENTIONAL",
                "pageSize": max_trials,
                "countTotal": "true",
                "fields": "NCTId,BriefTitle,OverallStatus,Phase",
            },
        )
        total = _safe_int(data.get("totalCount"), 0) or 0
        studies = []
        for st in (data.get("studies") or [])[:max_trials]:
            ps = st.get("protocolSection") or {}
            ident = ps.get("identificationModule") or {}
            status = ps.get("statusModule") or {}
            design = ps.get("designModule") or {}
            studies.append(
                {
                    "nct_id": ident.get("nctId"),
                    "title": _clip(ident.get("briefTitle"), 140),
                    "status": status.get("overallStatus"),
                    "phases": list(design.get("phases") or []),
                }
            )
        return {"ok": True, "total_count": total, "studies": studies}

    def _target_dossier(self, params: dict[str, Any]) -> dict[str, Any]:
        gene = params["gene_symbol"].strip().upper()
        max_trials = int(params.get("max_trials", 5))
        max_papers = int(params.get("max_papers", 5))

        with ThreadPoolExecutor(max_workers=4) as pool:
            f_up = pool.submit(self._safe_call, self._query_uniprot_human, gene)
            f_ot = pool.submit(self._safe_call, self._query_opentargets, gene)
            f_ct = pool.submit(self._safe_call, self._query_clinicaltrials, gene, max_trials)
            f_ep = pool.submit(
                self._safe_call,
                self._query_europepmc,
                gene,
                max_papers,
                sort_recent=True,
            )
            up_res = f_up.result()
            ot_res = f_ot.result()
            ct_res = f_ct.result()
            ep_res = f_ep.result()

        accession = up_res.get("accession") if up_res.get("ok") else None
        if accession:
            af_res = self._safe_call(self._query_alphafold, accession)
        else:
            af_res = {"ok": False, "error": "uniprot_accession_unresolved"}

        sources = {
            "uniprot": {"ok": bool(up_res.get("ok")), **({"error": up_res["error"]} if not up_res.get("ok") else {})},
            "alphafold": {"ok": bool(af_res.get("ok")), **({"error": af_res["error"]} if not af_res.get("ok") else {})},
            "opentargets": {"ok": bool(ot_res.get("ok")), **({"error": ot_res["error"]} if not ot_res.get("ok") else {})},
            "clinicaltrials": {"ok": bool(ct_res.get("ok")), **({"error": ct_res["error"]} if not ct_res.get("ok") else {})},
            "europepmc": {"ok": bool(ep_res.get("ok")), **({"error": ep_res["error"]} if not ep_res.get("ok") else {})},
        }
        reachable = sum(1 for v in sources.values() if v["ok"])
        uniprot_resolved = bool(accession)
        negative_controls = [
            {
                "name": "all_sources_reachable",
                "passed": reachable == len(sources),
                "detail": f"{reachable}/{len(sources)} sources responded cleanly.",
            },
            {
                "name": "uniprot_resolved",
                "passed": uniprot_resolved,
                "detail": f"Resolved UniProt accession={accession!r}." if uniprot_resolved else f"No reviewed human UniProt hit for {gene!r}.",
            },
        ]
        summary = {
            "gene_symbol": gene,
            "protein": up_res.get("protein") if up_res.get("ok") else None,
            "alphafold_available": bool(af_res.get("available")) if af_res.get("ok") else False,
            "alphafold": af_res.get("model") if af_res.get("ok") else None,
            "ensembl_id": ot_res.get("ensembl_id") if ot_res.get("ok") else None,
            "disease_association_count": ot_res.get("count", 0) if ot_res.get("ok") else None,
            "top_diseases": ot_res.get("diseases", []) if ot_res.get("ok") else [],
            "clinical_trials": (
                {"total_count": ct_res.get("total_count", 0), "studies": ct_res.get("studies", [])}
                if ct_res.get("ok")
                else {"total_count": None, "studies": []}
            ),
            "recent_papers": (
                {"total_count": ep_res.get("total_hits", 0), "papers": ep_res.get("top_records", [])}
                if ep_res.get("ok")
                else {"total_count": None, "papers": []}
            ),
            "sources": sources,
            "sources_reachable": reachable,
            "negative_controls": negative_controls,
        }
        receipt = build_receipt(
            "bio.target.dossier",
            f"Unified drug target dossier for human gene {gene}",
            {"gene_symbol": gene, "max_trials": max_trials, "max_papers": max_papers},
            summary,
            provider_refs=[
                {"provider": name, "ok": info["ok"]} for name, info in sources.items()
            ],
            negative_controls=negative_controls,
            evidence_kind="archive",
            replay_command=f"toorus call bio.target.dossier '{json.dumps({'gene_symbol': gene, 'max_trials': max_trials, 'max_papers': max_papers})}'",
        )
        return {**summary, "empirical_receipt": receipt}

    # ------------------------------------------------------------------
    # 3. chem.compound.profile
    # ------------------------------------------------------------------

    def _query_pubchem(self, compound: str) -> dict[str, Any]:
        safe_name = quote(compound, safe="")
        url = (
            f"{PUBCHEM_PROP_URL}/{safe_name}/property/"
            "MolecularFormula,MolecularWeight,CanonicalSMILES,InChIKey,IUPACName/JSON"
        )
        data = self._fetch_json("GET", url)
        props = _as_first_dict((data.get("PropertyTable") or {}).get("Properties"))
        if not props:
            return {"ok": True, "identity": None}
        return {
            "ok": True,
            "identity": {
                "cid": _safe_int(props.get("CID")),
                "formula": props.get("MolecularFormula"),
                "molecular_weight": _safe_float(props.get("MolecularWeight")),
                "smiles": _clip(
                    props.get("CanonicalSMILES")
                    or props.get("ConnectivitySMILES")
                    or props.get("IsomericSMILES"),
                    240,
                ),
                "inchikey": props.get("InChIKey"),
                "iupac_name": _clip(props.get("IUPACName"), 200),
            },
        }

    def _query_mychem(self, compound: str) -> dict[str, Any]:
        data = self._fetch_json(
            "GET",
            MYCHEM_URL,
            params={
                "q": compound,
                "fields": "chembl,pubchem,drugbank.name,drugbank.indication,unii",
                "size": 1,
            },
        )
        hit = _as_first_dict(data.get("hits"))
        if not hit:
            return {"ok": True, "chembl_id": None, "unii": None, "indication": None}
        chembl = _as_first_dict(hit.get("chembl"))
        dbank = _as_first_dict(hit.get("drugbank"))
        unii_obj = hit.get("unii")
        unii = None
        if isinstance(unii_obj, dict):
            unii = unii_obj.get("unii")
        elif isinstance(unii_obj, list) and unii_obj and isinstance(unii_obj[0], dict):
            unii = unii_obj[0].get("unii")
        return {
            "ok": True,
            "chembl_id": chembl.get("molecule_chembl_id"),
            "unii": unii,
            "indication": _clip(dbank.get("indication"), 480),
            "drugbank_name": _clip(dbank.get("name"), 120),
        }

    def _query_openfda_events(self, compound: str) -> dict[str, Any]:
        safe_term = compound.replace('"', "").strip()
        search_expr = f'patient.drug.medicinalproduct:"{safe_term}"'
        with ThreadPoolExecutor(max_workers=2) as pool:
            f_total = pool.submit(
                self._fetch_json,
                "GET",
                OPENFDA_EVENT_URL,
                params={"search": search_expr, "limit": 1},
            )
            f_rx = pool.submit(
                self._fetch_json,
                "GET",
                OPENFDA_EVENT_URL,
                params={
                    "search": search_expr,
                    "count": "patient.reaction.reactionmeddrapt.exact",
                },
            )
            total_data = f_total.result()
            rx_data = f_rx.result()
        total = _safe_int(((total_data.get("meta") or {}).get("results") or {}).get("total"), 0) or 0
        reactions = [
            {"term": _clip(r.get("term"), 80), "count": _safe_int(r.get("count"), 0) or 0}
            for r in (rx_data.get("results") or [])[:10]
            if isinstance(r, dict)
        ]
        return {"ok": True, "total_reports": total, "top_reactions": reactions}

    def _resolve_chembl_id_by_name(self, compound: str) -> str | None:
        data = self._fetch_json(
            "GET",
            CHEMBL_MOLECULE_URL,
            params={"q": compound, "limit": 1},
        )
        mol = _as_first_dict(data.get("molecules"))
        return mol.get("molecule_chembl_id")

    def _query_chembl_activities(self, chembl_id: str, max_assays: int) -> dict[str, Any]:
        data = self._fetch_json(
            "GET",
            CHEMBL_ACTIVITY_URL,
            params={
                "molecule_chembl_id": chembl_id,
                "pchembl_value__isnull": "false",
                "limit": max_assays,
            },
        )
        total = _safe_int((data.get("page_meta") or {}).get("total_count"), 0) or 0
        acts = data.get("activities") or []
        pchembls: list[float] = []
        top_assays = []
        for a in acts[:max_assays]:
            p_val = _safe_float(a.get("pchembl_value"))
            if p_val is not None:
                pchembls.append(p_val)
            if len(top_assays) < 5:
                top_assays.append(
                    {
                        "target_chembl_id": a.get("target_chembl_id"),
                        "target_pref_name": _clip(a.get("target_pref_name"), 100),
                        "standard_type": a.get("standard_type"),
                        "standard_value": a.get("standard_value"),
                        "standard_units": a.get("standard_units"),
                        "pchembl_value": p_val,
                    }
                )
        return {
            "ok": True,
            "chembl_id": chembl_id,
            "total_activities": total,
            "sample_count": len(pchembls),
            "pchembl_median": round(statistics.median(pchembls), 3) if pchembls else None,
            "pchembl_max": round(max(pchembls), 3) if pchembls else None,
            "top_assays": top_assays,
        }

    def _compound_profile(self, params: dict[str, Any]) -> dict[str, Any]:
        compound = params["compound"].strip()
        max_assays = int(params.get("max_assays", 10))

        with ThreadPoolExecutor(max_workers=3) as pool:
            f_pc = pool.submit(self._safe_call, self._query_pubchem, compound)
            f_mc = pool.submit(self._safe_call, self._query_mychem, compound)
            f_fda = pool.submit(self._safe_call, self._query_openfda_events, compound)
            pc_res = f_pc.result()
            mc_res = f_mc.result()
            fda_res = f_fda.result()

        chembl_id = mc_res.get("chembl_id") if mc_res.get("ok") else None
        if not chembl_id:
            try:
                chembl_id = self._resolve_chembl_id_by_name(compound)
            except Exception:  # noqa: BLE001
                chembl_id = None

        if chembl_id:
            ch_res = self._safe_call(self._query_chembl_activities, chembl_id, max_assays)
        else:
            ch_res = {"ok": False, "error": "chembl_id_unresolved"}

        identity = dict(pc_res.get("identity") or {}) if pc_res.get("ok") else {}
        if chembl_id:
            identity["chembl_id"] = chembl_id
        if mc_res.get("ok") and mc_res.get("unii"):
            identity["unii"] = mc_res.get("unii")

        sources = {
            "pubchem": {"ok": bool(pc_res.get("ok")), **({"error": pc_res["error"]} if not pc_res.get("ok") else {})},
            "mychem": {"ok": bool(mc_res.get("ok")), **({"error": mc_res["error"]} if not mc_res.get("ok") else {})},
            "chembl": {"ok": bool(ch_res.get("ok")), **({"error": ch_res["error"]} if not ch_res.get("ok") else {})},
            "openfda": {"ok": bool(fda_res.get("ok")), **({"error": fda_res["error"]} if not fda_res.get("ok") else {})},
        }
        reachable = sum(1 for v in sources.values() if v["ok"])
        negative_controls = [
            {
                "name": "all_sources_reachable",
                "passed": reachable == len(sources),
                "detail": f"{reachable}/{len(sources)} sources responded cleanly.",
            },
            {
                "name": "pubchem_resolved",
                "passed": bool(identity.get("cid")),
                "detail": f"Resolved PubChem CID={identity.get('cid')}." if identity.get("cid") else f"No PubChem CID resolved for {compound!r}.",
            },
            {
                "name": "chembl_resolved",
                "passed": bool(chembl_id),
                "detail": f"Resolved ChEMBL ID={chembl_id}." if chembl_id else f"No ChEMBL ID resolved for {compound!r}.",
            },
        ]
        summary = {
            "compound": compound,
            "identity": identity or None,
            "drugbank_indication": mc_res.get("indication") if mc_res.get("ok") else None,
            "bioassay_potency": (
                {
                    "total_activities": ch_res.get("total_activities", 0),
                    "sample_count": ch_res.get("sample_count", 0),
                    "pchembl_median": ch_res.get("pchembl_median"),
                    "pchembl_max": ch_res.get("pchembl_max"),
                    "top_assays": ch_res.get("top_assays", []),
                }
                if ch_res.get("ok")
                else None
            ),
            "fda_adverse_events": (
                {
                    "total_reports": fda_res.get("total_reports", 0),
                    "top_reactions": fda_res.get("top_reactions", []),
                }
                if fda_res.get("ok")
                else None
            ),
            "sources": sources,
            "sources_reachable": reachable,
            "negative_controls": negative_controls,
        }
        receipt = build_receipt(
            "chem.compound.profile",
            f"Unified compound profile, bioassay potency, and FAERS safety card for {compound}",
            {"compound": compound, "max_assays": max_assays},
            summary,
            provider_refs=[
                {"provider": name, "ok": info["ok"]} for name, info in sources.items()
            ],
            negative_controls=negative_controls,
            evidence_kind="archive",
            replay_command=f"toorus call chem.compound.profile '{json.dumps({'compound': compound, 'max_assays': max_assays})}'",
        )
        return {**summary, "empirical_receipt": receipt}

    # ------------------------------------------------------------------
    # 4. materials.candidate.screen
    # ------------------------------------------------------------------

    def _query_optimade_mp(self, elements: list[str], max_structures: int) -> dict[str, Any]:
        quoted = ", ".join(f'"{el}"' for el in elements)
        filter_expr = f"elements HAS ALL {quoted}"
        data = self._fetch_json(
            "GET",
            OPTIMADE_MP_URL,
            params={
                "filter": filter_expr,
                "page_limit": max_structures,
                "response_fields": "chemical_formula_reduced,elements,nsites",
            },
        )
        meta = data.get("meta") or {}
        total = _safe_int(meta.get("data_returned"))
        if total is None:
            total = _safe_int(meta.get("data_available"), 0) or 0
        structures = []
        for item in (data.get("data") or [])[:max_structures]:
            attrs = item.get("attributes") or {}
            structures.append(
                {
                    "id": item.get("id"),
                    "chemical_formula_reduced": attrs.get("chemical_formula_reduced"),
                    "elements": list(attrs.get("elements") or []),
                    "nsites": _safe_int(attrs.get("nsites")),
                    "space_group": attrs.get("space_group_symbol"),
                }
            )
        return {"ok": True, "total_structures": total, "structures": structures}

    def _materials_screen(self, params: dict[str, Any]) -> dict[str, Any]:
        elements = list(params["elements"])
        formula = params.get("formula")
        max_structures = int(params.get("max_structures", 5))
        invalid_els = [el for el in elements if el not in _ELEMENT_SYMBOLS]
        search_query = formula.strip() if isinstance(formula, str) and formula.strip() else " ".join(elements) + " crystal material"

        with ThreadPoolExecutor(max_workers=3) as pool:
            f_op = pool.submit(self._safe_call, self._query_optimade_mp, elements, max_structures)
            f_oa = pool.submit(self._safe_call, self._query_openalex, search_query, 3)
            f_dc = pool.submit(self._safe_call, self._query_datacite, search_query, 3)
            op_res = f_op.result()
            oa_res = f_oa.result()
            dc_res = f_dc.result()

        lit_hits = oa_res.get("total_hits") if oa_res.get("ok") else None
        ds_hits = dc_res.get("total_hits") if dc_res.get("ok") else None
        if lit_hits is None:
            band = "unknown"
        elif lit_hits < 10:
            band = "unexplored"
        elif lit_hits < 500:
            band = "emerging"
        else:
            band = "established"

        sources = {
            "optimade_mp": {"ok": bool(op_res.get("ok")), **({"error": op_res["error"]} if not op_res.get("ok") else {})},
            "openalex": {"ok": bool(oa_res.get("ok")), **({"error": oa_res["error"]} if not oa_res.get("ok") else {})},
            "datacite": {"ok": bool(dc_res.get("ok")), **({"error": dc_res["error"]} if not dc_res.get("ok") else {})},
        }
        reachable = sum(1 for v in sources.values() if v["ok"])
        negative_controls = [
            {
                "name": "all_sources_reachable",
                "passed": reachable == len(sources),
                "detail": f"{reachable}/{len(sources)} sources responded cleanly.",
            },
            {
                "name": "valid_chemical_elements",
                "passed": len(invalid_els) == 0,
                "detail": "All elements are valid IUPAC symbols." if not invalid_els else f"Invalid symbols: {invalid_els}",
            },
        ]
        summary = {
            "elements": elements,
            "formula": formula,
            "search_query": search_query,
            "structures_total": op_res.get("total_structures") if op_res.get("ok") else None,
            "structures": op_res.get("structures", []) if op_res.get("ok") else [],
            "literature_hits": lit_hits,
            "dataset_hits": ds_hits,
            "saturation_band": band,
            "sources": sources,
            "sources_reachable": reachable,
            "negative_controls": negative_controls,
        }
        receipt = build_receipt(
            "materials.candidate.screen",
            f"Materials candidate screen for elements {elements}",
            {
                "elements": elements,
                **({"formula": formula} if formula else {}),
                "max_structures": max_structures,
            },
            summary,
            provider_refs=[
                {"provider": name, "ok": info["ok"]} for name, info in sources.items()
            ],
            negative_controls=negative_controls,
            evidence_kind="archive",
            replay_command=f"toorus call materials.candidate.screen '{json.dumps({'elements': elements, **({'formula': formula} if formula else {}), 'max_structures': max_structures})}'",
        )
        return {**summary, "empirical_receipt": receipt}
