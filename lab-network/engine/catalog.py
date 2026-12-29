"""Adapter ABI and the common REST/MCP execution service.

Adapters are synchronous and called on worker threads. Return a failed result only
for a definitive rejection or terminal failure. On ambiguous submission raise an
exception: Toorus retains the hold and external reference for reconciliation.
"""

import hmac
import json
import math
import re
import sqlite3
import threading
import time
from dataclasses import dataclass, field, replace
from typing import Any, Protocol

import jsonschema

from .auth import Auth, SecretVault, authorize
from .campaigns import Campaigns
from .config import EngineError, canonical, digest, integer, string, validate_schema
from .db import now, one, uid, unpack
from .ledger import Ledger
from .safety import SafetyGate


@dataclass(frozen=True)
class ExecutionContext:
    org_id: str
    call_id: str
    endpoint_id: str
    secret: str | None = field(default=None, repr=False)
    max_cost_micro: int = 0
    billing_mode: str = "test"
    no_cache: bool = False


@dataclass(frozen=True)
class AdapterResult:
    payload: Any = None
    state: str = "completed"
    provider_ref: str | None = None
    cost_micro: int | None = None
    raw_json: bytes | None = field(default=None, repr=False)


class Adapter(Protocol):
    id: str

    def catalog_entries(self) -> list[dict]: ...
    def execute(
        self, endpoint_id: str, params: dict, context: ExecutionContext
    ) -> AdapterResult: ...
    def poll(self, provider_ref: str, context: ExecutionContext) -> AdapterResult: ...
    def cancel(self, provider_ref: str, context: ExecutionContext) -> AdapterResult: ...


@dataclass
class CallResponse:
    payload: Any
    status: int
    headers: dict
    raw_body: bytes | None = field(default=None, repr=False)


SYNONYM_GROUPS: tuple[tuple[str, ...], ...] = (
    # Astronomy
    ("gaia", "astrometry", "parallax", "ruwe", "star", "stellar", "magnitude"),
    ("simbad", "cds", "canonical", "spectral", "redshift", "identifier", "resolve"),
    ("vizier", "catalog", "catalogue", "votable", "cone", "survey"),
    (
        "fits",
        "centroid",
        "snr",
        "rms",
        "background",
        "header",
        "reduce",
        "reduction",
    ),
    (
        "mast",
        "tess",
        "jwst",
        "hst",
        "hubble",
        "kepler",
        "roman",
        "archive",
        "lightcurve",
    ),
    (
        "wise",
        "allwise",
        "irsa",
        "infrared",
        "midir",
        "excess",
        "dyson",
        "w1",
        "w4",
    ),
    (
        "asteroid",
        "neo",
        "neocp",
        "mpc",
        "unconfirmed",
        "minor",
        "planet",
        "comet",
    ),
    ("ephemeris", "horizons", "orbit", "asteroid", "comet", "solar"),
    (
        "telescope",
        "lco",
        "itelescope",
        "skynet",
        "microobservatory",
        "telescopelive",
        "observe",
        "exposure",
        "observatory",
        "robotic",
    ),
    ("exoplanet", "transit", "kepler", "tess"),
    ("neutron", "pulsar", "blackhole", "compact", "transient", "supernova"),
    ("falsify", "falsification", "contaminant", "spike", "anomaly", "candidate"),
    # Quantum (keep vendor hardware families distinct so IBM queries don't boost Rigetti/IQM)
    (
        "quantum",
        "qpu",
        "qubit",
        "openqasm",
        "cqasm",
        "bell",
        "entanglement",
        "sampler",
        "shots",
    ),
    ("superconducting", "transmon"),
    ("ibm", "heron", "kingston"),
    ("iqm", "garnet"),
    ("rigetti", "cepheus"),
    ("ion", "ionq", "forte", "aqt", "ibex", "quantinuum"),
    ("neutral", "quera", "aquila", "rydberg"),
    ("anneal", "annealer", "ising", "qubo", "dwave", "leap"),
    ("photonic", "photon", "quandela", "perceval", "xanadu"),
    # Bio / Chem
    (
        "ncbi",
        "geo",
        "sra",
        "rna",
        "rnaseq",
        "gene",
        "genomics",
        "expression",
        "transcriptome",
        "tissue",
        "gse",
        "gsm",
        "gpl",
    ),
    (
        "chembl",
        "ic50",
        "ki",
        "kd",
        "ec50",
        "potency",
        "assay",
        "bioassay",
        "pharmacology",
        "drug",
        "inhibitor",
    ),
    (
        "pubchem",
        "molecule",
        "molecular",
        "compound",
        "chemical",
        "formula",
        "mass",
        "smiles",
        "enamine",
        "chemspace",
    ),
    ("protein", "pdb", "pdbe", "structure", "assembly"),
    (
        "taxonomy",
        "gtdb",
        "microbe",
        "microbial",
        "prokaryotic",
        "bacteria",
        "archaeal",
        "genome",
        "novelty",
        "deduplication",
    ),
    (
        "wetlab",
        "bioreactor",
        "protocol",
        "absorbance",
        "opentrons",
        "strateos",
        "arctoris",
        "ecl",
        "litmus",
        "plate",
    ),
    (
        "dna",
        "oligo",
        "synthesis",
        "synthesize",
        "twist",
        "idt",
        "sequencing",
        "nanopore",
        "plasmidsaurus",
    ),
    ("clinical", "trial", "study", "recruitment", "patient"),
    (
        "adverse",
        "faers",
        "openfda",
        "fda",
        "safety",
        "reaction",
        "reactions",
        "sideeffect",
        "toxicity",
        "pharmacovigilance",
    ),
    (
        "dossier",
        "opentargets",
        "uniprot",
        "alphafold",
        "target",
        "targets",
        "disease",
        "diseases",
        "associations",
    ),
    (
        "compound",
        "profile",
        "drugbank",
        "mychem",
        "small",
        "molecule",
        "pharmacology",
        "drug",
    ),
    # Earth / Archaeology
    (
        "usgs",
        "lidar",
        "3dep",
        "dem",
        "elevation",
        "terrain",
        "pointcloud",
        "topography",
    ),
    (
        "osm",
        "overpass",
        "openstreetmap",
        "exclusion",
        "building",
        "road",
        "modern",
        "quarry",
        "farm",
    ),
    (
        "archaeology",
        "archaeological",
        "site",
        "ruin",
        "mound",
        "earthwork",
        "geoglyph",
    ),
    (
        "satellite",
        "imagery",
        "landsat",
        "skywatch",
        "skyfi",
        "up42",
        "planet",
        "skysat",
        "umbra",
        "sar",
        "radar",
    ),
    (
        "weather",
        "noaa",
        "ghcn",
        "climate",
        "station",
        "temperature",
        "rainfall",
    ),
    ("tide", "coops", "water", "coastal", "sea", "level"),
    ("ocean", "marine", "wave", "current", "openmeteo"),
    ("seismic", "earthquake", "fdsn", "miniseed", "geophysics", "tremor"),
    # Literature / Materials / Metrology / Facilities
    (
        "openalex",
        "doi",
        "paper",
        "scholarly",
        "literature",
        "publication",
        "citation",
        "preprint",
        "retraction",
    ),
    (
        "zenodo",
        "figshare",
        "dataverse",
        "dataone",
        "repository",
        "re3data",
        "dataset",
        "manifest",
        "checksum",
    ),
    (
        "nist",
        "asd",
        "spectrum",
        "spectra",
        "spectroscopy",
        "wavelength",
        "emission",
        "absorption",
        "line",
        "spike",
    ),
    (
        "battery",
        "cathode",
        "anode",
        "lifepo4",
        "perovskite",
        "electrolyte",
        "electrochemistry",
        "starrydata",
        "thermoelectric",
        "curve",
        "material",
        "materials",
        "screen",
        "screening",
        "candidate",
    ),
    (
        "xrd",
        "xrf",
        "diffraction",
        "htem",
        "optimade",
        "crystal",
        "thinfilm",
        "powder",
        "beamline",
        "synchrotron",
        "aps",
        "diamond",
        "measurlabs",
    ),
    (
        "facility",
        "facilities",
        "ror",
        "lab",
        "laboratory",
        "supplier",
        "rfq",
        "quote",
        "budget",
        "spend",
        "cap",
        "approval",
        "procurement",
        "directory",
        "corefacility",
        "ilab",
        "testxchange",
    ),
    ("particle", "cern", "collider", "hep"),
    ("clock", "metrology", "ptb", "time", "frequency"),
    ("radio", "satnogs", "kiwisdr", "waterfall", "receiver", "rf"),
    ("receipt", "proof", "bundle", "tamper", "sha256", "checksum", "verify"),
)

_SYNONYM_MAP: dict[str, set[str]] = {}
for _group in SYNONYM_GROUPS:
    _norm = {w.lower() for w in _group}
    for _word in _norm:
        _SYNONYM_MAP.setdefault(_word, set()).update(_norm)

_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "at",
        "by",
        "check",
        "find",
        "for",
        "from",
        "get",
        "in",
        "is",
        "list",
        "me",
        "my",
        "of",
        "on",
        "or",
        "real",
        "run",
        "search",
        "show",
        "the",
        "to",
        "using",
        "with",
    }
)

_TOKEN_RE = re.compile(r"[^\W_]+")


_QUERY_ALIASES = frozenset({"q", "query", "term"})
_LIMIT_ALIASES = frozenset({"limit", "size", "page_size", "rows"})
_INT_STR_RE = re.compile(r"^-?[0-9]+$")
_NUM_STR_RE = re.compile(r"^-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$")


def _coerce_params(params: dict, schema: dict) -> dict:
    """Return a shallow copy of params with safe alias mapping and scalar coercion."""
    coerced = dict(params)
    props = schema.get("properties") if isinstance(schema, dict) else None
    if not isinstance(props, dict) or not props:
        return coerced

    for group in (_QUERY_ALIASES, _LIMIT_ALIASES):
        expected_keys = group & props.keys()
        if len(expected_keys) != 1:
            continue
        expected_key = next(iter(expected_keys))
        if expected_key in coerced:
            continue
        candidates = [
            k for k in coerced if k in group and k != expected_key and k not in props
        ]
        if len(candidates) == 1:
            alias_key = candidates[0]
            coerced[expected_key] = coerced.pop(alias_key)

    for key, val in list(coerced.items()):
        prop_schema = props.get(key)
        if not isinstance(prop_schema, dict):
            continue
        expected_type = prop_schema.get("type")
        if expected_type == "string":
            if isinstance(val, int) and not isinstance(val, bool):
                coerced[key] = str(val)
        elif expected_type == "integer":
            if isinstance(val, str) and _INT_STR_RE.match(val):
                coerced[key] = int(val)
        elif (
            expected_type == "number"
            and isinstance(val, str)
            and _NUM_STR_RE.match(val)
        ):
            parsed = float(val)
            if math.isfinite(parsed):
                coerced[key] = parsed

    return coerced


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def _simple_stem(token: str) -> str:
    """Lightweight suffix normalizer used for direct-hit checks and non-FTS5 fallback."""
    if len(token) <= 3:
        return token
    for suffix in ("ation", "ing", "ies", "ied", "ment", "ness", "ers", "ed", "es", "s"):
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            base = token[: -len(suffix)]
            if suffix in ("ies", "ied"):
                return base + "y"
            return base
    return token


_IGNORED_META_KEYS = frozenset(
    {
        "safety",
        "price_source",
        "credential_env",
        "upstream_url",
        "operator_form_env",
        "operator_form_fields",
        "consent_field",
        "preview_endpoint",
        "routes",
    }
)


def _metadata_text(value: Any) -> str:
    if isinstance(value, dict):
        return " ".join(
            f"{k} {_metadata_text(v)}"
            for k, v in value.items()
            if k not in _IGNORED_META_KEYS
        )
    if isinstance(value, (list, tuple)):
        return " ".join(_metadata_text(v) for v in value)
    if isinstance(value, bool) or value is None:
        return ""
    return str(value)


def _entry_fields(entry: dict) -> tuple[str, str, str, str, str]:
    eid = entry["id"]
    provider = entry["provider"]
    capability = entry["capability"]
    description = " ".join(
        part
        for part in (
            str(entry.get("title", "")),
            str(entry.get("description", "")),
            _metadata_text(entry.get("metadata", {})),
        )
        if part
    )
    # Expand synonyms from the core semantic fields (avoid bloating from metadata keys).
    core_text = " ".join(
        (
            eid,
            provider,
            capability,
            str(entry.get("title", "")),
            str(entry.get("description", "")),
        )
    )
    core_tokens = set(_tokenize(core_text))
    core_stems = {_simple_stem(t) for t in core_tokens}
    extra: set[str] = set()
    for token in core_tokens:
        group = _SYNONYM_MAP.get(token)
        if group:
            extra.update(group)
    # Also expand when a stemmed entry token matches a synonym key.
    for stem in core_stems:
        group = _SYNONYM_MAP.get(stem)
        if group:
            extra.update(group)
    # Keep only genuinely new synonym tokens to preserve BM25 precision.
    synonyms = " ".join(sorted(extra - core_tokens))
    return eid, provider, capability, description, synonyms


class CatalogRegistry:
    def __init__(self, db, adapters=()):
        self.db = db
        self.adapters = {}
        self.entries = {}
        with db.transaction() as c:
            c.execute("UPDATE catalog_entries SET enabled=0")
            for adapter in adapters:
                if adapter.id in self.adapters:
                    raise ValueError("Duplicate adapter ID")
                self.adapters[adapter.id] = adapter
                for raw in adapter.catalog_entries():
                    e = {
                        "price_unit": "call",
                        "input_schema": {"type": "object"},
                        "output_schema": {},
                        "metadata": {},
                        "enabled": True,
                        **raw,
                    }
                    eid = string(e["id"], "id", 200)
                    if (
                        not re.fullmatch(r"[a-zA-Z0-9_.:/-]+", eid)
                        or eid in self.entries
                        or e["kind"]
                        not in {"data", "instrument", "lab_api", "lab_inbox", "routed"}
                        or e["mode"] not in {"free", "metered", "byok", "quote"}
                    ):
                        raise ValueError("Invalid or duplicate catalog entry " + eid)
                    for k in ("provider", "capability"):
                        string(e[k], k, 200)
                    integer(e["price_micro"], "price_micro")
                    if e["mode"] == "free" and e["price_micro"]:
                        raise ValueError("Free entry has a price")
                    for k in ("input_schema", "output_schema"):
                        validate_schema(e[k])
                    e["adapter_id"] = adapter.id
                    if e["enabled"]:
                        self.entries[eid] = e
                    c.execute(
                        "INSERT INTO catalog_entries VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET provider=excluded.provider,capability=excluded.capability,kind=excluded.kind,mode=excluded.mode,price_micro=excluded.price_micro,entry_json=excluded.entry_json,enabled=excluded.enabled",
                        (
                            eid,
                            e["provider"],
                            e["capability"],
                            e["kind"],
                            e["mode"],
                            e["price_micro"],
                            canonical(e),
                            int(e["enabled"]),
                        ),
                    )
        self._fts_lock = threading.Lock()
        self._fts_conn = None
        self._fts_available = False
        self._search_docs: dict[str, tuple[set[str], set[str], set[str], set[str]]] = {}
        self._idf: dict[str, float] = {}
        self._build_search_index()

    def _build_search_index(self):
        """Build an in-memory SQLite FTS5 BM25 index (with graceful fallback)."""
        rows = []
        df: dict[str, int] = {}
        self._search_docs = {}
        for eid, entry in self.entries.items():
            fields = _entry_fields(entry)
            rows.append(fields)
            direct_tokens = set(_tokenize(" ".join(fields[:4])))
            syn_tokens = set(_tokenize(fields[4]))
            direct_stems = {_simple_stem(t) for t in direct_tokens}
            syn_stems = {_simple_stem(t) for t in syn_tokens}
            self._search_docs[eid] = (direct_tokens, syn_tokens, direct_stems, syn_stems)
            for stem in direct_stems | syn_stems:
                df[stem] = df.get(stem, 0) + 1
        n_docs = max(len(self.entries), 1)
        self._idf = {
            stem: math.log((n_docs - count + 0.5) / (count + 0.5) + 1.0)
            for stem, count in df.items()
        }
        try:
            conn = sqlite3.connect(":memory:", check_same_thread=False)
            conn.execute(
                "CREATE VIRTUAL TABLE catalog_fts USING fts5("
                "id, provider, capability, description, synonyms, "
                "tokenize='porter unicode61')"
            )
            conn.executemany(
                "INSERT INTO catalog_fts(id, provider, capability, description, synonyms) "
                "VALUES(?,?,?,?,?)",
                rows,
            )
            self._fts_conn = conn
            self._fts_available = True
        except sqlite3.OperationalError:
            self._fts_conn = None
            self._fts_available = False

    def close(self) -> None:
        with self._fts_lock:
            conn = self._fts_conn
            self._fts_conn = None
            self._fts_available = False
            if conn is not None:
                try:
                    conn.close()
                except sqlite3.Error:
                    pass

    def _fts_match(
        self, terms: list[str], candidate_limit: int | None = None
    ) -> dict[str, float]:
        if not self._fts_available or self._fts_conn is None or not terms:
            return {}
        fts_terms = (
            [t for t in terms if t != "tu"]
            if len(terms) > 1 and any(t != "tu" for t in terms)
            else terms
        )
        fts_query = " OR ".join(f'"{t}"' for t in fts_terms)
        with self._fts_lock:
            if candidate_limit is not None:
                rows = self._fts_conn.execute(
                    "SELECT id, bm25(catalog_fts, 3.0, 2.0, 2.5, 1.5, 0.8) AS score "
                    "FROM catalog_fts WHERE catalog_fts MATCH ? "
                    "ORDER BY score ASC LIMIT ?",
                    (fts_query, candidate_limit),
                ).fetchall()
            else:
                rows = self._fts_conn.execute(
                    "SELECT id, bm25(catalog_fts, 3.0, 2.0, 2.5, 1.5, 0.8) AS score "
                    "FROM catalog_fts WHERE catalog_fts MATCH ?",
                    (fts_query,),
                ).fetchall()
        return {eid: max(0.0, -float(score)) for eid, score in rows}

    def _doc_tokens(self, eid: str, entry: dict):
        doc = self._search_docs.get(eid)
        if doc is not None:
            return doc
        fields = _entry_fields(entry)
        direct_tokens = set(_tokenize(" ".join(fields[:4])))
        syn_tokens = set(_tokenize(fields[4]))
        return (
            direct_tokens,
            syn_tokens,
            {_simple_stem(t) for t in direct_tokens},
            {_simple_stem(t) for t in syn_tokens},
        )

    def _fallback_score(self, doc, terms: list[str]) -> float:
        direct_tokens, syn_tokens, direct_stems, syn_stems = doc
        score = 0.0
        for term in terms:
            stem = _simple_stem(term)
            idf = self._idf.get(stem, 1.5)
            if term in direct_tokens or stem in direct_stems:
                score += 2.0 * idf
            elif term in syn_tokens or stem in syn_stems:
                score += 0.8 * idf
        return score

    def _stats_map(self, eids):
        unique = list(dict.fromkeys(eids))
        if not unique:
            return {}
        placeholders = ",".join("?" for _ in unique)
        with self.db.read() as c:
            rows = c.execute(
                f"SELECT * FROM catalog_stats WHERE id IN ({placeholders})",
                unique,
            ).fetchall()
        out = {}
        for row in rows:
            n = row["calls_total"]
            out[row["id"]] = {
                "works_pct": 100 * row["calls_ok"] / n if n else None,
                "sample_size": n,
                "median_ms": row["median_ms"],
                "last_ok": row["last_ok_unix"],
                "total_votes": row["total_votes"],
                "useful_votes": row["useful_votes"],
            }
        return out

    def _entry(self, eid):
        if eid not in self.entries:
            raise EngineError(404, "endpoint_not_found")
        return self.entries[eid]

    def _stats(self, eid):
        with self.db.read() as c:
            row = one(c, "SELECT * FROM catalog_stats WHERE id=?", (eid,))
        n = row["calls_total"]
        return {
            "works_pct": 100 * row["calls_ok"] / n if n else None,
            "sample_size": n,
            "median_ms": row["median_ms"],
            "last_ok": row["last_ok_unix"],
            "total_votes": row["total_votes"],
            "useful_votes": row["useful_votes"],
        }

    def _visible(self, org_id):
        entries = dict(self.entries)
        if org_id:
            with self.db.read() as c:
                for row in c.execute(
                    """SELECT t.endpoint_id,coalesce(a.target,t.endpoint_id) AS target FROM org_tools t
                        LEFT JOIN tool_aliases a USING(org_id,tool_id) WHERE t.org_id=?""",
                    (org_id,),
                ):
                    target = self.entries.get(row["target"])
                    if target:
                        eid = row["endpoint_id"]
                        entries[eid] = {
                            **target,
                            "id": eid,
                            "target_endpoint_id": target["id"],
                            "platform_price_micro": target["price_micro"],
                            "mode": "byok",
                            "price_micro": 0,
                        }
        return entries

    def get(self, endpoint_id, org_id=None):
        entries = self._visible(org_id)
        e = entries.get(endpoint_id)
        if e is None:
            raise EngineError(404, "endpoint_not_found")
        return {
            **e,
            **self._stats(e.get("target_endpoint_id", endpoint_id)),
            "alternatives": [
                v["id"]
                for v in entries.values()
                if v["capability"] == e["capability"] and v != e
            ],
            "http": {
                "method": "POST",
                "path": "/call/" + endpoint_id,
                "headers": {
                    "Authorization": "Bearer $TOORUS_TOKEN",
                    "Idempotency-Key": "$REQUEST_ID",
                    "Content-Type": "application/json",
                },
                "body_schema": e["input_schema"],
            },
            "cli": "toorus call " + endpoint_id,
        }

    def search(self, query="", filters=None, limit=3, org_id=None, offset=None):
        filters = filters or {}
        if set(filters) - {"kind", "mode", "provider", "capability"}:
            raise EngineError(422, "invalid_filter")
        if not isinstance(query, str):
            raise EngineError(422, "invalid_query")
        q_norm = query[:512].strip().lower()
        raw_terms = list(dict.fromkeys(_tokenize(q_norm)))[:24]
        content_terms = ([t for t in raw_terms if t not in _STOPWORDS] or raw_terms)[:24]
        content_stems = [_simple_stem(t) for t in content_terms]
        entries = self._visible(org_id)
        filtered = {
            eid: e
            for eid, e in entries.items()
            if all(e[k] == v for k, v in filters.items())
        }

        if not content_terms:
            matched_scores: dict[str, float] = {eid: 0.0 for eid in filtered}
            max_bm25 = 0.0
        else:
            if self._fts_available:
                cand_lim = (
                    max(80, integer(limit, "limit", 1, 100) * 8)
                    if (offset is None and not filters)
                    else None
                )
                raw_scores = self._fts_match(content_terms, candidate_limit=cand_lim)
                matched_scores = {
                    eid: score for eid, score in raw_scores.items() if eid in filtered
                }
                # Score org-scoped dynamic entries (e.g. BYOK aliases) not in static FTS5 table.
                for eid, e in filtered.items():
                    if eid not in self._search_docs:
                        score = self._fallback_score(
                            self._doc_tokens(eid, e), content_terms
                        )
                        if score > 0:
                            matched_scores[eid] = score
            else:
                matched_scores = {}
                for eid, e in filtered.items():
                    score = self._fallback_score(
                        self._doc_tokens(eid, e), content_terms
                    )
                    if score > 0:
                        matched_scores[eid] = score
            # Guarantee exact ID / capability matches are always included.
            for eid, e in filtered.items():
                if q_norm and q_norm in {eid.lower(), e["capability"].lower()}:
                    matched_scores.setdefault(eid, 1.0)
            max_bm25 = max(matched_scores.values(), default=0.0)

        target_ids = [
            filtered[eid].get("target_endpoint_id", eid) for eid in matched_scores
        ]
        stats_map = self._stats_map(target_ids)
        default_stats = {
            "works_pct": None,
            "sample_size": 0,
            "median_ms": None,
            "last_ok": None,
            "total_votes": 0,
            "useful_votes": 0,
        }

        results = []
        n_terms = len(content_terms)
        exec_intent = bool(
            {"run", "execute", "submit", "launch", "schedule", "measure", "observe"}
            & set(raw_terms)
        )
        ref_intent = bool(
            {"reference", "recorded", "replay", "example", "demo", "sample"}
            & set(raw_terms)
        )
        vet_intent = bool(
            {"animal", "animals", "vet", "veterinary", "animalvet", "livestock", "pet", "canine", "feline", "equine"}
            & set(raw_terms)
        )
        verdict_order = {"strong": 0, "keyword": 1, "closest": 2}
        for eid, raw_bm25 in matched_scores.items():
            e = filtered[eid]
            eid_lower = eid.lower()
            cap_lower = e["capability"].lower()
            if not content_terms:
                exact_boost = 0.0
                direct_hits = 0
                any_hits = 0
                verdict = "keyword"
            else:
                doc_direct, doc_syn, doc_direct_stems, doc_syn_stems = self._doc_tokens(
                    eid, e
                )
                direct_hits = sum(
                    1
                    for term, stem in zip(content_terms, content_stems)
                    if term in doc_direct or stem in doc_direct_stems
                )
                any_hits = sum(
                    1
                    for term, stem in zip(content_terms, content_stems)
                    if term in doc_direct
                    or stem in doc_direct_stems
                    or term in doc_syn
                    or stem in doc_syn_stems
                )
                if q_norm == eid_lower:
                    exact_boost = 10.0
                    verdict = "strong"
                elif q_norm == cap_lower:
                    exact_boost = 6.0
                    verdict = "strong"
                elif any_hits == n_terms:
                    exact_boost = 0.0
                    verdict = "keyword"
                else:
                    exact_boost = 0.0
                    verdict = "closest"

            bm25_norm = raw_bm25 / max_bm25 if max_bm25 > 0 else 0.0
            any_cov = (any_hits / n_terms) if n_terms else 0.0
            direct_cov = (direct_hits / n_terms) if n_terms else 0.0
            if n_terms >= 3:
                cov_weight = any_cov**1.5
                bm25_term = 3.0 * bm25_norm * (0.15 + 0.85 * cov_weight)
                single_hit_penalty = -2.0 if (any_hits == 1 and n_terms >= 4) else 0.0
            else:
                bm25_term = 3.0 * bm25_norm * (0.35 + 0.65 * any_cov)
                single_hit_penalty = 0.0
            intent_boost = 0.0
            if exec_intent:
                if eid_lower.endswith(".run") or ".run." in eid_lower:
                    intent_boost = 1.0
                elif "reference" in eid_lower or eid_lower.endswith(".reference"):
                    intent_boost = -0.8
            elif not ref_intent and (
                "reference" in eid_lower or eid_lower.endswith(".reference")
            ):
                intent_boost = -0.5
            if not vet_intent and ("animalvet" in eid_lower or "veterinary" in e.get("description", "").lower()):
                intent_boost -= 0.4
            st = stats_map.get(e.get("target_endpoint_id", eid), default_stats)
            rel_score = (
                st["works_pct"] / 100.0
                if st["sample_size"] > 0 and st["works_pct"] is not None
                else 0.5
            )
            price_pref = 1.0 / (1.0 + math.log10(1 + max(0, e["price_micro"])))
            zero_key_boost = (
                0.5
                if e["mode"] == "free"
                or (e["mode"] == "metered" and e["price_micro"] == 0)
                else (-0.2 if e["mode"] == "quote" else 0.0)
            )
            composite_boost = 0.8 if e.get("metadata", {}).get("composite") else 0.0
            # When a single-route wrapper simply forwards to a richer direct adapter
            # (e.g., frontier_science with empirical receipts), prefer the direct entry
            # so BM25 length normalization does not hide the richer documentation.
            routes = e.get("metadata", {}).get("routes") or ()
            if (
                e["kind"] == "routed"
                and len(routes) == 1
                and routes[0] in filtered
                and filtered[routes[0]].get("adapter_id") == "frontier_science"
            ):
                stub_adjust = -0.25
            else:
                stub_adjust = 0.0
            total_score = (
                exact_boost
                + intent_boost
                + bm25_term
                + 1.5 * direct_cov
                + single_hit_penalty
                + 0.35 * rel_score
                + 0.10 * price_pref
                + zero_key_boost
                + composite_boost
                + stub_adjust
            )
            is_preferred_rep = 0 if (
                e["kind"] == "routed" or e.get("adapter_id") == "composite_science"
            ) else 1
            results.append(
                (
                    verdict_order[verdict],
                    -total_score,
                    eid,
                    verdict,
                    st,
                    is_preferred_rep,
                )
            )

        start = 0 if offset is None else integer(offset, "offset")
        lim = integer(limit, "limit", 1, 100)
        stop = start + lim
        ordered = sorted(results, key=lambda r: (r[0], r[1], r[2]))
        if offset is None and not ({"provider", "kind"} & set(filters)):
            # Deduplicate overlapping capability providers in top-N agent discovery.
            # Keep the highest-scoring representative per capability (preferring
            # routed toorus.* or composite workflows on exact score ties).
            rep_ordered = sorted(
                results, key=lambda r: (r[0], round(r[1], 9), r[5], r[2])
            )
            seen_caps: set[str] = set()
            primary = []
            overflow = []
            for row in rep_ordered:
                cap = filtered[row[2]]["capability"]
                if cap not in seen_caps:
                    seen_caps.add(cap)
                    primary.append(row)
                else:
                    overflow.append(row)
            rows = (primary + overflow)[:lim]
        else:
            rows = ordered[start:stop]
        options = []
        for _, _, eid, _, st, _ in rows:
            entry = filtered[eid]
            option = {
                k: entry[k]
                for k in ("id", "capability", "kind", "mode", "provider", "price_micro")
            }
            if "description" in entry:
                option["description"] = entry["description"]
            options.append({**option, **st})
        response = {"verdict": rows[0][3] if rows else "none", "options": options}
        if offset is not None:
            response["total_matches"] = len(results)
            response["next_offset"] = stop if stop < len(results) else None
        return response


class ExecutionEngine:
    def __init__(self, db, registry, approvals=None):
        self.db = db
        self.registry = registry
        self.approvals = approvals
        self.vault = SecretVault(db)
        self._credential_key = db.settings.key("provider-credential-binding")
        self.auth = Auth(db)
        self.ledger = Ledger(db)

    @staticmethod
    def _consume_call_approval(
        conn, org_id, approval_id, endpoint_id, served_endpoint_id, amount_micro, call_id
    ):
        """Atomically verify and consume a human-approved spend sheet for a direct call."""
        if not isinstance(approval_id, str) or not re.fullmatch(
            r"[A-Za-z0-9_-]{1,128}", approval_id
        ):
            raise EngineError(409, "invalid_approval")
        row = conn.execute(
            "SELECT * FROM spend_approvals WHERE approval_id=? AND org_id=?",
            (approval_id, org_id),
        ).fetchone()
        if not row:
            raise EngineError(409, "approval_not_found", approval_id=approval_id)
        data = unpack(row)
        if data["status"] != "approved":
            raise EngineError(
                409,
                "approval_not_approved",
                approval_id=approval_id,
                approval_status=data["status"],
            )
        ts = now()
        if data["expires_at"] <= ts:
            raise EngineError(
                410,
                "approval_expired",
                approval_id=approval_id,
                expires_at=data["expires_at"],
            )
        if data.get("consumed_at") is not None:
            raise EngineError(409, "approval_already_consumed", approval_id=approval_id)
        if (
            data["endpoint_id"] not in {endpoint_id, served_endpoint_id}
            or data["amount_micro"] < amount_micro
        ):
            raise EngineError(409, "approval_scope_mismatch", approval_id=approval_id)
        updated = conn.execute(
            """UPDATE spend_approvals
               SET consumed_at=?, consumed_ref=?
               WHERE approval_id=? AND org_id=? AND status='approved' AND consumed_at IS NULL""",
            (ts, call_id, approval_id, org_id),
        )
        if updated.rowcount != 1:
            raise EngineError(409, "approval_already_consumed", approval_id=approval_id)

    def _read(self, org, cid):
        with self.db.read() as c:
            return unpack(
                one(c, "SELECT * FROM calls WHERE org_id=? AND call_id=?", (org, cid))
            )

    def _response(self, row, replay=False):
        h = {
            "X-Toorus-Call-Id": row["call_id"],
            "X-Toorus-Cost-Micro": str(0 if replay else row["charged_micro"]),
            "X-Toorus-Served-By": row["served_by"] or row["endpoint_id"],
            "X-Toorus-Cache": "hit" if row["cache_hit"] else "miss",
        }
        if replay:
            h["X-Toorus-Original-Cost-Micro"] = str(row["charged_micro"])
        if row["state"] in {"pending", "polling"}:
            h["X-Toorus-Async"] = canonical(
                {
                    **(
                        self.registry.entries.get(row["served_by"], {}).get(
                            "async_descriptor"
                        )
                        or {}
                    ),
                    "poll_url": "/calls/" + row["call_id"] + "/poll",
                }
            )
            return CallResponse(
                {
                    "call_id": row["call_id"],
                    "state": "pending",
                    "provider_ref": row["provider_ref"],
                },
                202,
                h,
            )
        raw = None
        if row["state"] == "completed":
            with self.db.read() as conn:
                raw = one(
                    conn,
                    "SELECT result_json FROM calls WHERE call_id=? AND org_id=?",
                    (row["call_id"], row["org_id"]),
                )["result_json"].encode("utf-8")
        return CallResponse(row["result"], row["http_status"] or 409, h, raw)

    def _replay(self, c, org, key, signature):
        row = c.execute(
            "SELECT * FROM calls WHERE org_id=? AND idempotency_key=?", (org, key)
        ).fetchone()
        if row:
            if row["request_hash"] != signature:
                raise EngineError(409, "idempotency_conflict")
            if row["state"] in {"running", "reconciliation"}:
                raise EngineError(409, "call_" + row["state"], call_id=row["call_id"])
            return self._response(unpack(row), True)

    def call(self, org_id, token, endpoint_id, params, headers):
        identity = self.auth.authenticate(token)
        if identity.org_id != org_id:
            raise EngineError(403, "org_mismatch")
        if not isinstance(params, dict):
            raise EngineError(422, "invalid_params")
        h = {k.lower(): v for k, v in headers.items()}
        key = string(h.get("idempotency-key"), "Idempotency-Key", 200)

        def number_header(name, default):
            if name not in h:
                return default
            if not re.fullmatch("[0-9]{1,16}", str(h[name])):
                raise EngineError(422, "invalid_header", field=name)
            return integer(int(h[name]), name)

        cap = number_header("x-toorus-route-max-cost", 10**15)
        age = number_header("x-toorus-max-age", 10**15)

        def flag(name):
            value = h.get(name, "false").lower()
            if value not in {"true", "false", "1", "0"}:
                raise EngineError(422, "invalid_header", field=name)
            return value in {"true", "1"}

        fresh = (
            "no-cache" in h.get("cache-control", "").lower()
            or params.get("evidence_policy") == "fresh_independent"
        )
        fallback = flag("x-toorus-own-key-fallback")
        shared = flag("x-toorus-share-evidence")
        campaign = h.get("x-toorus-campaign")
        approval_id = h.get("x-toorus-approval-id")
        if approval_id is not None:
            approval_id = string(approval_id, "X-Toorus-Approval-Id", 128)
        signature = digest(
            [endpoint_id, params, cap, age, fresh, fallback, shared, campaign]
        )
        with self.db.transaction() as c:
            authorize(c, org_id, identity.token_id, endpoint_id)
            c.execute(
                "INSERT INTO call_intents VALUES(?,?,?) ON CONFLICT(org_id,key) DO NOTHING",
                (org_id, key, signature),
            )
            intent = one(
                c,
                "SELECT request_hash FROM call_intents WHERE org_id=? AND key=?",
                (org_id, key),
            )
            if intent["request_hash"] != signature:
                raise EngineError(409, "idempotency_conflict")
            replay = self._replay(c, org_id, key, signature)
        if replay:
            return replay
        with self.db.read() as c:
            alias = c.execute(
                "SELECT target FROM tool_aliases WHERE org_id=? AND alias=?",
                (org_id, endpoint_id),
            ).fetchone()
        entry = self.registry._entry(alias[0] if alias else endpoint_id)
        params = _coerce_params(params, entry["input_schema"])
        jsonschema.Draft202012Validator(entry["input_schema"]).validate(params)
        require_acquisition = params.get("evidence_policy") == "fresh_independent"
        if campaign:
            require_acquisition |= Campaigns(self.db).get(org_id, campaign)["config"][
                "require_fresh_replicate"
            ]
        fresh |= require_acquisition
        gate = SafetyGate(self.db)
        gate.require(
            org_id,
            {
                "endpoint_id": endpoint_id,
                "capability": entry["capability"],
                "kind": entry["kind"],
                "evidence_kind": entry["metadata"].get("evidence_kind"),
                "policy": entry["metadata"].get("safety", {}),
                "params": params,
            },
        )
        if entry["kind"] == "routed":
            ids = entry["metadata"].get("routes")
            candidates = [
                e
                for e in self.registry.entries.values()
                if e["kind"] != "routed"
                and e["capability"] == entry["capability"]
                and (ids is None or e["id"] in ids)
            ]
        else:
            candidates = [entry]
        attempts = []
        exclusion_reasons: list[str] = []
        with self.db.read() as c:
            for e in candidates:
                approval = e["metadata"].get("live_approval_param")
                dry_run = approval and params.get(approval) is not True
                evidence_kind = (
                    "validation" if dry_run else e["metadata"].get("evidence_kind")
                )
                is_instant_quote = bool(
                    e["mode"] == "quote"
                    and e["metadata"].get("instant_quote") is True
                    and e["metadata"].get("evidence_kind") == "model"
                )
                if require_acquisition and evidence_kind in {
                    "archive",
                    "existing",
                    "cache",
                    "model",
                    "simulation",
                    "validation",
                }:
                    exclusion_reasons.append(
                        f"{e['id']}: evidence_policy='fresh_independent' excludes evidence_kind='{evidence_kind}'"
                    )
                    continue
                if e["mode"] == "quote" and not is_instant_quote:
                    exclusion_reasons.append(
                        f"{e['id']}: mode='quote' requires RFQ via /rfqs"
                    )
                    continue
                schema_err = next(
                    jsonschema.Draft202012Validator(e["input_schema"]).iter_errors(params),
                    None,
                )
                if schema_err is not None:
                    exclusion_reasons.append(
                        f"{e['id']}: schema mismatch ({schema_err.message})"
                    )
                    continue
                secret = (
                    None
                    if dry_run
                    else self.vault._resolve(org_id, endpoint_id if alias else e["id"])
                )
                if secret is not None:
                    attempts.append((0, "byok", e, secret, evidence_kind))
                if (secret is None or fallback) and e["mode"] != "byok":
                    price = 0 if dry_run else e["price_micro"]
                    attempts.append((price, "platform", e, None, evidence_kind))
                elif secret is None and e["mode"] == "byok":
                    exclusion_reasons.append(
                        f"{e['id']}: mode='byok' requires tenant credential binding at /tools"
                    )
        # Finding a usable BYOK binding limits the entire waterfall to tenant
        # credentials unless the caller explicitly authorizes platform fallback.
        if not fallback and any(attempt[1] == "byok" for attempt in attempts):
            attempts = [
                attempt
                for attempt in attempts
                if attempt[1] == "byok" or attempt[4] == "validation"
            ]
        if not attempts:
            if entry["mode"] == "quote":
                with self.db.read() as c:
                    supplier_ids = [
                        r[0]
                        for r in c.execute(
                            "SELECT supplier_id FROM suppliers WHERE active=1 AND supplier_id NOT GLOB 'mail_*' ORDER BY supplier_id LIMIT 20"
                        ).fetchall()
                    ]
                extras: dict[str, Any] = {
                    "request_url": "/rfqs",
                    "suppliers_url": "/suppliers",
                    "supplier_ids": supplier_ids,
                    "hint": (
                        "Run 'toorus rfq suppliers' to list valid supplier_id values, "
                        "then 'toorus rfq create --supplier <SUPPLIER_ID> --data ...' (or POST /rfqs)."
                    ),
                }
                if entry.get("capability") == "astro.observe" and "itelescope.observe.quote" in self.registry.entries:
                    extras["instant_quote_endpoint"] = "itelescope.observe.quote"
                raise EngineError(409, "quote_required", **extras)
            if entry["mode"] == "byok":
                raise EngineError(409, "byok_required", binding_url="/tools")
            if require_acquisition:
                raise EngineError(
                    409,
                    "no_eligible_route",
                    "evidence_policy='fresh_independent' excludes archive endpoints; omit evidence_policy (or pass --no-cache) to query live upstream archives.",
                    reasons=exclusion_reasons[:8],
                )
            raise EngineError(
                409,
                "no_eligible_route",
                message=(
                    f"No eligible route for {endpoint_id}."
                    + (f" ({'; '.join(exclusion_reasons[:3])})" if exclusion_reasons else "")
                ),
                reasons=exclusion_reasons[:8],
            )
        attempts.sort(
            key=lambda a: (a[1] != "byok", a[0], a[2]["kind"] != "data", a[2]["id"])
        )
        cid = uid("call")
        request_start = time.time()
        last_error = None
        cap_exceeded = None
        for index, (price, via, e, secret, evidence_kind) in enumerate(attempts):
            if e != entry or alias:
                try:
                    gate.require(
                        org_id,
                        {
                            "endpoint_id": e["id"],
                            "capability": e["capability"],
                            "policy": e["metadata"].get("safety", {}),
                            "params": params,
                        },
                    )
                except EngineError as exc:
                    last_error = exc
                    break
            cache_key = digest(
                [
                    e["id"],
                    params,
                    via,
                    e.get("verified_at"),
                    e.get("metadata", {}).get("version"),
                ]
            )
            ttl = integer(
                e["metadata"].get("cache_ttl_seconds", 0), "cache_ttl_seconds"
            )
            opts = {
                "cache_key": cache_key,
                "ttl": ttl,
                "shared": shared and via == "platform",
                "start": time.time(),
                "request_start": request_start,
                "attempt": index,
                "campaign": campaign,
                "evidence_kind": evidence_kind,
                "no_cache": bool(fresh or age == 0),
                "binding": endpoint_id if alias else e["id"],
                "credential_tag": hmac.digest(
                    self._credential_key, secret.encode(), "sha256"
                ).hex()
                if secret
                else None,
            }
            with self.db.transaction() as c:
                if (
                    index == 0
                    or not c.execute(
                        "SELECT 1 FROM calls WHERE call_id=?", (cid,)
                    ).fetchone()
                ):
                    replay = self._replay(c, org_id, key, signature)
                    if replay:
                        return replay
                cache = None
                if ttl and not fresh and via != "byok":
                    cache = c.execute(
                        """SELECT * FROM evidence_cache WHERE canonical_request_hash=? AND (org_id=? OR (opt_in_shared=1 AND ?))
                    AND fetched_at+ttl_seconds>? AND fetched_at>=? ORDER BY fetched_at DESC LIMIT 1""",
                        (cache_key, org_id, shared, now(), now() - age),
                    ).fetchone()
                effective = (price + 9) // 10 if cache else price
                needs_approval = False
                if effective > cap:
                    if approval_id and self.approvals is not None:
                        needs_approval = True
                    else:
                        last_error = self.ledger.payment_error(
                            "route_max_cost",
                            required_micro=effective,
                            max_cost_micro=cap,
                        )
                        if cap_exceeded is None or effective < cap_exceeded[1]:
                            cap_exceeded = (e, effective, via)
                        continue
                hold = self._hold(cid, index)
                try:
                    with self.db.transaction() as tc:
                        if needs_approval:
                            self._consume_call_approval(
                                tc,
                                org_id,
                                approval_id,
                                endpoint_id,
                                e["id"],
                                effective,
                                cid,
                            )
                        self.ledger.reserve_hold(
                            org_id, effective, hold, identity.token_id, endpoint_id
                        )
                        Campaigns(self.db).reserve(org_id, campaign, cid, effective)
                except EngineError as exc:
                    last_error = exc
                    continue
                if not c.execute(
                    "SELECT 1 FROM calls WHERE call_id=?", (cid,)
                ).fetchone():
                    c.execute(
                        """INSERT INTO calls(call_id,org_id,token_id,endpoint_id,idempotency_key,request_hash,state,options_json,created_at)
                    VALUES(?,?,?,?,?,?,'running',?,?)""",
                        (
                            cid,
                            org_id,
                            identity.token_id,
                            endpoint_id,
                            key,
                            signature,
                            canonical(opts),
                            now(),
                        ),
                    )
                c.execute(
                    "UPDATE calls SET served_by=?,served_via=?,reserved_micro=?,options_json=?,cache_hit=? WHERE call_id=?",
                    (e["id"], via, effective, canonical(opts), int(bool(cache)), cid),
                )
                if cache:
                    if hashlib_sha(cache["payload_json"]) != cache["sha256"]:
                        raise EngineError(500, "cache_integrity_failure")
                    self._finish(
                        c,
                        self._read(org_id, cid),
                        json.loads(cache["payload_json"]),
                        effective,
                        cache=True,
                        raw_json=cache["payload_json"].encode("utf-8"),
                    )
                    return self._response(self._read(org_id, cid))
            row = self._read(org_id, cid)
            context = self._context(row, secret)
            adapter = self.registry.adapters[e["adapter_id"]]
            try:
                result = adapter.execute(e["id"], params, context)
                result = self._validate_result(row, result, secret)
            except Exception:  # noqa: BLE001 -- an adapter exception cannot prove a remote job failed
                return self._uncertain(row)
            if result.state == "failed" and index + 1 < len(attempts):
                with self.db.transaction() as c:
                    self._attempt(c, row, False, final=False)
                    self.ledger.release_hold(org_id, hold)
                    c.execute("DELETE FROM campaign_commitments WHERE ref=?", (cid,))
                last_error = EngineError(502, "providers_failed")
                continue
            if (
                result.state == "completed"
                and e["mode"] == "quote"
                and e["metadata"].get("instant_quote") is True
                and isinstance(result.payload, dict)
            ):
                est_micro = result.payload.get("estimated_cost_micro")
                if est_micro is None and isinstance(result.payload.get("estimated_usd"), (int, float)):
                    est_micro = round(float(result.payload["estimated_usd"]) * 1_000_000)
                if isinstance(est_micro, int) and est_micro > cap:
                    with self.db.transaction() as c:
                        self.ledger.release_hold(org_id, hold)
                        c.execute("DELETE FROM campaign_commitments WHERE ref=?", (cid,))
                        cap_err = self.ledger.payment_error(
                            "route_max_cost",
                            required_micro=est_micro,
                            max_cost_micro=cap,
                        )
                        cap_err.body["quote"] = result.payload
                        cap_err.body["charge_micro"] = 0
                        cap_err.body["dry_run"] = True
                        if self.approvals is not None and not approval_id:
                            staged = self.approvals.create_approval(
                                org_id=org_id,
                                endpoint_id=endpoint_id,
                                supplier=str(e.get("provider") or e["id"]),
                                amount_micro=est_micro,
                                cap_micro=cap,
                                reason="price_exceeds_cap",
                                request_summary={
                                    "endpoint_id": endpoint_id,
                                    "served_endpoint_id": e["id"],
                                    "call_id": cid,
                                    "required_micro": est_micro,
                                    "max_cost_micro": cap,
                                    "idempotency_key": key,
                                    "dry_run": True,
                                },
                                agent_token_id=identity.token_id,
                            )
                            cap_err.body["approval_id"] = staged["approval_id"]
                            cap_err.body["approve_url"] = staged["approve_url"]
                            cap_err.body["expires_at"] = staged["expires_at"]
                        c.execute(
                            "UPDATE calls SET state='failed',result_json=?,http_status=?,completed_at=? WHERE call_id=?",
                            (canonical(cap_err.body), cap_err.status, now(), cid),
                        )
                    raise cap_err
                if isinstance(est_micro, int):
                    enriched = {
                        **result.payload,
                        "estimated_cost_micro": est_micro,
                        "within_budget": True,
                        "max_cost_micro": cap if cap < 10**15 else None,
                    }
                    result = replace(result, payload=enriched, raw_json=None)
            return self._apply(row, result)
        if last_error:
            if (
                not approval_id
                and self.approvals is not None
                and last_error.body.get("error") == "route_max_cost"
                and cap_exceeded is not None
            ):
                cap_entry, required_micro, _via = cap_exceeded
                staged = self.approvals.create_approval(
                    org_id=org_id,
                    endpoint_id=endpoint_id,
                    supplier=str(cap_entry.get("provider") or cap_entry["id"]),
                    amount_micro=required_micro,
                    cap_micro=cap,
                    reason="price_exceeds_cap",
                    request_summary={
                        "endpoint_id": endpoint_id,
                        "served_endpoint_id": cap_entry["id"],
                        "call_id": cid,
                        "required_micro": required_micro,
                        "max_cost_micro": cap,
                        "idempotency_key": key,
                    },
                    agent_token_id=identity.token_id,
                )
                last_error.body["approval_id"] = staged["approval_id"]
                last_error.body["approve_url"] = staged["approve_url"]
                last_error.body["expires_at"] = staged["expires_at"]
            with self.db.transaction() as c:
                c.execute(
                    "UPDATE calls SET state='failed',result_json=?,http_status=?,completed_at=? WHERE call_id=?",
                    (canonical(last_error.body), last_error.status, now(), cid),
                )
            raise last_error
        raise EngineError(409, "no_eligible_route")

    @staticmethod
    def _hold(cid, index):
        return cid if index == 0 else f"{cid}.{index}"

    def _context(self, row, secret):
        return ExecutionContext(
            row["org_id"],
            row["call_id"],
            row["served_by"],
            secret,
            row["reserved_micro"],
            self.db.settings.billing_mode,
            no_cache=bool(row.get("options", {}).get("no_cache", False)),
        )

    def _validate_result(self, row, r, secret=None):
        if not isinstance(r, AdapterResult) or r.state not in {
            "failed",
            "pending",
            "completed",
        }:
            raise ValueError("invalid adapter response")
        if r.raw_json is not None:
            if r.state != "completed" or not isinstance(r.raw_json, bytes):
                raise ValueError("raw_json requires completed UTF-8 JSON bytes")
            decoded = json.loads(r.raw_json.decode("utf-8"))
            if r.payload is not None and canonical(r.payload) != canonical(decoded):
                raise ValueError("raw_json differs from adapter payload")
            r = replace(r, payload=decoded)
        if secret and (
            canonical(secret)[1:-1] in canonical(r.payload)
            or secret in (r.provider_ref or "")
        ):
            raise ValueError("Provider echoed credentials")
        if r.state == "completed":
            if r.cost_micro is not None:
                integer(r.cost_micro, "cost_micro", 0, row["reserved_micro"])
            canonical(r.payload)
            jsonschema.Draft202012Validator(
                self.registry._entry(row["served_by"])["output_schema"]
            ).validate(r.payload)
        if r.state == "pending":
            string(r.provider_ref, "provider_ref", 512)
        return r

    def _attempt(self, c, row, ok, final=True):
        latency = max(0, round((time.time() - row["options"]["start"]) * 1000))
        measurements = [(row["served_by"], int(ok), latency, now())]
        if (
            final
            and row["endpoint_id"] != row["served_by"]
            and row["endpoint_id"] in self.registry.entries
        ):
            measurements.append(
                (
                    row["endpoint_id"],
                    int(ok),
                    max(
                        latency,
                        round((time.time() - row["options"]["request_start"]) * 1000),
                    ),
                    now(),
                )
            )
        c.executemany(
            "INSERT INTO adapter_attempts(endpoint_id,ok,latency_ms,completed_at) VALUES(?,?,?,?)",
            measurements,
        )
        return latency

    def _finish(self, c, row, payload, charge, cache=False, raw_json=None):
        org, cid = row["org_id"], row["call_id"]
        opts = row["options"]
        self.ledger.settle_hold(org, self._hold(cid, opts["attempt"]), charge)
        c.execute(
            "UPDATE campaign_commitments SET amount_micro=? WHERE ref=?", (charge, cid)
        )
        encoded = canonical(payload) if raw_json is None else raw_json.decode("utf-8")
        latency = 0 if cache else self._attempt(c, row, True)
        c.execute(
            "UPDATE calls SET state='completed',http_status=200,charged_micro=?,result_json=?,artifact_sha256=?,completed_at=?,latency_ms=? WHERE call_id=?",
            (charge, encoded, hashlib_sha(encoded), now(), latency, cid),
        )
        if opts["ttl"] and not cache and row["served_via"] != "byok":
            c.execute(
                "INSERT OR REPLACE INTO evidence_cache VALUES(?,?,?,?,?,?,?,?)",
                (
                    opts["cache_key"],
                    org,
                    cid,
                    int(opts["shared"]),
                    now(),
                    opts["ttl"],
                    hashlib_sha(encoded),
                    encoded,
                ),
            )

    def _apply(self, row, result):
        org, cid = row["org_id"], row["call_id"]
        with self.db.transaction() as c:
            current = self._read(org, cid)
            if current["state"] in {"completed", "failed", "refunded"}:
                return self._response(current, True)
            if result.state == "failed":
                self.ledger.release_hold(
                    org, self._hold(cid, row["options"]["attempt"])
                )
                self._attempt(c, row, False)
                c.execute("DELETE FROM campaign_commitments WHERE ref=?", (cid,))
                err_payload = {"error": "provider_failed", "call_id": cid}
                http_status = 502
                if isinstance(result.payload, dict) and result.payload.get("error"):
                    err_code = str(result.payload.get("error"))
                    raw_status = result.payload.get("status")
                    if err_code == "upstream_unavailable":
                        http_status = int(raw_status or 503)
                        if http_status not in {502, 503, 504}:
                            http_status = 503
                        err_payload = {"call_id": cid}
                        for key in (
                            "error",
                            "source",
                            "message",
                            "fallback_tool",
                            "fallback_params",
                            "hint",
                        ):
                            if key in result.payload and result.payload[key] is not None:
                                err_payload[key] = result.payload[key]
                    elif err_code == "house_key_not_configured" or raw_status == 503:
                        http_status = 503
                        err_payload = {"call_id": cid}
                        for key in ("error", "endpoint_id", "provider", "detail", "hint"):
                            if key in result.payload and result.payload[key] is not None:
                                err_payload[key] = result.payload[key]
                    elif raw_status in {400, 404, 409, 422, 429, 502, 504}:
                        http_status = int(raw_status)
                        err_payload = {"call_id": cid}
                        for key in ("error", "endpoint_id", "provider", "detail", "hint"):
                            if key in result.payload and result.payload[key] is not None:
                                err_payload[key] = result.payload[key]
                    else:
                        err_payload = {"error": err_code, "call_id": cid}
                        for key in ("detail", "provider", "hint"):
                            if key in result.payload and result.payload[key] is not None:
                                err_payload[key] = result.payload[key]
                c.execute(
                    "UPDATE calls SET state='refunded',result_json=?,http_status=?,completed_at=? WHERE call_id=?",
                    (
                        canonical(err_payload),
                        http_status,
                        now(),
                        cid,
                    ),
                )
            elif result.state == "pending":
                c.execute(
                    "UPDATE calls SET state='pending',provider_ref=?,http_status=202 WHERE call_id=?",
                    (result.provider_ref, cid),
                )
            else:
                self._finish(
                    c,
                    row,
                    result.payload,
                    row["reserved_micro"]
                    if result.cost_micro is None
                    else result.cost_micro,
                    raw_json=result.raw_json,
                )
            return self._response(self._read(org, cid))

    def _uncertain(self, row):
        with self.db.transaction() as c:
            payload = {"error": "reconciliation_required", "call_id": row["call_id"]}
            c.execute(
                "UPDATE calls SET state='reconciliation',result_json=?,http_status=409 WHERE call_id=? AND state='running'",
                (canonical(payload), row["call_id"]),
            )
            return self._response(self._read(row["org_id"], row["call_id"]))

    def poll_call(self, org_id, call_id):
        with self.db.transaction() as c:
            row = self._read(org_id, call_id)
            if row["state"] not in {"pending", "polling"}:
                return self._response(row, True)
            lease = uid("poll")
            claimed = c.execute(
                """INSERT INTO poll_leases VALUES(?,?,?) ON CONFLICT(call_id) DO UPDATE
                SET lease=excluded.lease,expires_at=excluded.expires_at WHERE expires_at<=?""",
                (call_id, lease, now() + 60, now()),
            ).rowcount
            if not claimed:
                return self._response(row, True)
            c.execute("UPDATE calls SET state='polling' WHERE call_id=?", (call_id,))
        try:
            secret = (
                self.vault._resolve(org_id, row["options"]["binding"])
                if row["served_via"] == "byok"
                else None
            )
            if row["served_via"] == "byok" and (
                not secret
                or not hmac.compare_digest(
                    hmac.digest(self._credential_key, secret.encode(), "sha256").hex(),
                    row["options"]["credential_tag"],
                )
            ):
                raise EngineError(409, "provider_key_changed", call_id=call_id)
            adapter = self.registry.adapters[
                self.registry._entry(row["served_by"])["adapter_id"]
            ]
            result = adapter.poll(row["provider_ref"], self._context(row, secret))
            result = self._validate_result(row, result, secret)
        except Exception as exc:
            with self.db.transaction() as c:
                if c.execute(
                    "DELETE FROM poll_leases WHERE call_id=? AND lease=?",
                    (call_id, lease),
                ).rowcount:
                    c.execute(
                        "UPDATE calls SET state='pending' WHERE call_id=?", (call_id,)
                    )
            if (
                isinstance(exc, EngineError)
                and exc.body["error"] == "provider_key_changed"
            ):
                raise
            raise EngineError(503, "poll_retry", call_id=call_id) from exc
        with self.db.transaction() as c:
            if not c.execute(
                "DELETE FROM poll_leases WHERE call_id=? AND lease=?", (call_id, lease)
            ).rowcount:
                return self._response(self._read(org_id, call_id), True)
            return self._apply(row, result)

    def reconcile(self, call_id, result, reason):
        """Apply a verified provider outcome to an ambiguous or abandoned submission."""
        string(reason, "reason")
        with self.db.transaction() as c:
            row = unpack(one(c, "SELECT * FROM calls WHERE call_id=?", (call_id,)))
            if row["state"] != "reconciliation" and not (
                row["state"] == "running" and row["created_at"] < now() - 3600
            ):
                raise EngineError(409, "call_not_reconcilable")
            receipt = AdapterResult(**result)
            secret = (
                self.vault._resolve(row["org_id"], row["options"]["binding"])
                if row["served_via"] == "byok"
                else None
            )
            receipt = self._validate_result(row, receipt, secret)
            c.execute(
                "INSERT INTO call_reconciliations(call_id,reason,outcome,created_at) VALUES(?,?,?,?)",
                (call_id, reason, receipt.state, now()),
            )
            response = self._apply(row, receipt)
            return {
                "call_id": call_id,
                "status": response.status,
                "result": response.payload,
            }

    def request_catalog(self, org_id, query, details=""):
        with self.db.transaction() as c:
            rid = uid("request")
            c.execute(
                "INSERT INTO catalog_requests VALUES(?,?,?,?)",
                (rid, org_id, string(query, "query"), canonical(details)),
            )
            return {"request_id": rid}

    def submit_review(self, org_id, call_id, usefulness, reason=""):
        if type(usefulness) is not bool:
            raise EngineError(422, "boolean_usefulness_required")
        with self.db.transaction() as c:
            self._read(org_id, call_id)
            c.execute(
                "INSERT INTO call_reviews VALUES(?,?,?) ON CONFLICT(call_id) DO UPDATE SET usefulness=excluded.usefulness,reason=excluded.reason",
                (call_id, int(usefulness), reason),
            )
            return {"call_id": call_id, "usefulness": usefulness}

    def submit_feedback(self, org_id, category, message, call_ids=None):
        call_ids = call_ids or []
        with self.db.transaction() as c:
            for cid in call_ids:
                self._read(org_id, cid)
            fid = uid("feedback")
            c.execute(
                "INSERT INTO feedback_entries VALUES(?,?,?,?,?)",
                (
                    fid,
                    org_id,
                    string(category, "category", 128),
                    string(message, "message"),
                    canonical(call_ids),
                ),
            )
            return {"feedback_id": fid}


def hashlib_sha(encoded):
    import hashlib

    return hashlib.sha256(encoded.encode()).hexdigest()
