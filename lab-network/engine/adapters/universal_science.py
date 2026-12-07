"""Free public scientific archives, marine models, and directory searches."""

import json
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
from functools import lru_cache
from urllib.parse import quote

import httpx
from jsonschema import Draft202012Validator

from ..catalog import AdapterResult
from . import DRAFT, ProviderAdapter, choices, entry, integer, obj, provider, string

REGISTRY = provider("global_crawler")
INDEX = REGISTRY.INDEX
ROR = REGISTRY.ROR

CERN = "https://opendata.cern.ch/api/records/"
PDBE = "https://www.ebi.ac.uk/pdbe/api/pdb/entry/summary/"
PUBCHEM = "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/"
NASA = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
USGS = "https://earthquake.usgs.gov/fdsnws/event/1/query"
MARINE = "https://marine-api.open-meteo.com/v1/marine"
CLINICAL_TRIALS = "https://clinicaltrials.gov/api/v2/studies"

QUERY = string(200, minimum=1, pattern=r"\S")
LIMIT = integer(1, 100)
DIRECTORY_QUERY = string(200)
# The TAP service accepts ADQL text. Names are limited to astronomical identifier
# characters and placed inside literals. Columns, operators and ordering are fixed.
ASTRONOMICAL_NAME = string(
    120, pattern=r"^[A-Za-z0-9][A-Za-z0-9 .+_()/−–-]{0,119}(?![\s\S])"
)
USGS_TIME = string(
    28, pattern=r"^\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z?)?(?![\s\S])"
)
CHEMICAL_PROPERTIES = (
    "MolecularFormula",
    "MolecularWeight",
    "IUPACName",
    "SMILES",
    "InChIKey",
)
MARINE_VARIABLES = (
    "wave_height",
    "wave_period",
    "wave_direction",
    "wind_wave_height",
    "swell_wave_height",
    "sea_surface_temperature",
    "sea_level_height_msl",
    "ocean_current_velocity",
    "ocean_current_direction",
)
TRIAL_STATUSES = (
    "ACTIVE_NOT_RECRUITING",
    "COMPLETED",
    "ENROLLING_BY_INVITATION",
    "NOT_YET_RECRUITING",
    "RECRUITING",
    "SUSPENDED",
    "TERMINATED",
    "WITHDRAWN",
    "UNKNOWN",
    "AVAILABLE",
    "NO_LONGER_AVAILABLE",
    "TEMPORARILY_NOT_AVAILABLE",
    "APPROVED_FOR_MARKETING",
    "WITHHELD",
)


def number(low, high):
    return {"type": "number", "minimum": low, "maximum": high}


def array(items, maximum):
    return {
        "type": "array",
        "items": items,
        "minItems": 1,
        "maxItems": maximum,
        "uniqueItems": True,
    }


def forwarded(params, names):
    return {
        target: params[source] for source, target in names.items() if source in params
    }


def schema_entry(
    endpoint,
    provider,
    capability,
    inputs,
    description,
    url,
    *,
    output=None,
    evidence="archive",
):
    item = entry(
        endpoint,
        provider,
        capability,
        inputs,
        description,
        evidence=evidence,
        metadata={"upstream_url": url},
    )
    item["output_schema"] = {"$schema": DRAFT, **(output or {"type": "object"})}
    return item


def directory_output(id_key, sources, **metadata):
    fields = {
        "source": choices(*sources),
        "results": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {id_key: string(), "name": string()},
                "required": [id_key, "name"],
            },
        },
        "total_matches": integer(0),
    }
    return obj({**fields, **metadata}, fields)


@lru_cache(maxsize=1)
def local_index():
    document = json.loads(INDEX.read_bytes())
    if document["sha256"] != REGISTRY.snapshot_digest(document):
        raise ValueError("Global science index checksum mismatch")
    searchable = {}
    for key, columns in (
        ("re3data_repositories", ("name", "id", "doi")),
        (
            "ror_facilities",
            ("name", "ror_id", "city", "country", "country_code", "website"),
        ),
    ):
        searchable[key] = [
            (
                row,
                " ".join(
                    [
                        *(str(row.get(column) or "") for column in columns),
                        *row.get("aliases", []),
                    ]
                ).casefold(),
            )
            for row in document[key]
        ]
    return document, searchable


def local_search(key, params):
    document, searchable = local_index()
    terms = params.get("query", "").casefold().split()
    field = params.get("oecd_field")
    matches = [
        row
        for row, haystack in searchable[key]
        if (not field or field in row["oecd_fields"])
        and all(term in haystack for term in terms)
    ]
    offset = int(params.get("offset", 0))
    limit = int(params.get("limit", 20))
    return {
        "results": deepcopy(matches[offset : offset + limit]),
        "total_matches": len(matches),
        "indexed": len(searchable[key]),
        "snapshot_sha256": document["sha256"],
        "snapshot_crawled_utc": document["crawled_utc"],
    }


class UniversalScienceAdapter(ProviderAdapter):
    def __init__(self, *, transport=None):
        self.transport = transport
        operations = [
            (
                schema_entry(
                    "cern.opendata.search",
                    "CERN Open Data",
                    "particle.search",
                    obj(
                        {"query": QUERY, "limit": LIMIT, "page": integer(1, 100)},
                        ("query",),
                    ),
                    "Search published CERN particle-physics records and datasets.",
                    CERN,
                ),
                self.cern,
            ),
            (
                schema_entry(
                    "pdbe.structure.summary",
                    "EMBL-EBI PDBe",
                    "protein.structure",
                    obj(
                        {"pdb_id": string(4, pattern=r"^[0-9][A-Za-z0-9]{3}$")},
                        ("pdb_id",),
                    ),
                    "Read the experimental and assembly summary for a PDB entry.",
                    PDBE,
                ),
                self.pdbe,
            ),
            (
                schema_entry(
                    "pubchem.compound.properties",
                    "NCBI PubChem",
                    "chemistry.properties",
                    obj(
                        {
                            "name": QUERY,
                            "properties": array(choices(*CHEMICAL_PROPERTIES), 5),
                        },
                        ("name",),
                    ),
                    "Look up molecular formulas, masses and identifiers by compound name.",
                    PUBCHEM,
                ),
                self.pubchem,
            ),
            (
                schema_entry(
                    "nasa.exoplanets.query",
                    "NASA Exoplanet Archive",
                    "exoplanet.query",
                    obj(
                        {
                            "planet_name": ASTRONOMICAL_NAME,
                            "host_star": ASTRONOMICAL_NAME,
                            "min_period_days": number(0, 1e12),
                            "max_period_days": number(0, 1e12),
                            "max_radius_earth": number(0, 1e9),
                            "limit": LIMIT,
                        }
                    ),
                    "Query confirmed planets by exact planet or host name, orbital period and radius.",
                    NASA,
                    output={"type": "array", "items": {"type": "object"}},
                ),
                self.exoplanets,
            ),
            (
                schema_entry(
                    "usgs.earthquakes.query",
                    "USGS",
                    "geophysics.earthquakes",
                    obj(
                        {
                            "start_time": USGS_TIME,
                            "end_time": USGS_TIME,
                            "event_id": string(100, minimum=1),
                            "min_magnitude": number(-10, 20),
                            "max_magnitude": number(-10, 20),
                            "min_latitude": number(-90, 90),
                            "max_latitude": number(-90, 90),
                            "min_longitude": number(-360, 360),
                            "max_longitude": number(-360, 360),
                            "limit": LIMIT,
                        }
                    ),
                    "Read cataloged earthquake events as GeoJSON.",
                    USGS,
                ),
                self.earthquakes,
            ),
            (
                schema_entry(
                    "openmeteo.marine.current",
                    "Open-Meteo",
                    "ocean.marine",
                    obj(
                        {
                            "latitude": number(-90, 90),
                            "longitude": number(-180, 180),
                            "variables": array(
                                choices(*MARINE_VARIABLES), len(MARINE_VARIABLES)
                            ),
                        },
                        ("latitude", "longitude"),
                    ),
                    "Read current model estimates of ocean waves, sea level and currents. Public API for non-commercial use.",
                    MARINE,
                    evidence="model",
                ),
                self.marine,
            ),
            (
                schema_entry(
                    "clinicaltrials.studies.search",
                    "ClinicalTrials.gov",
                    "clinical.trials",
                    obj(
                        {
                            "query": QUERY,
                            "condition": QUERY,
                            "status": choices(*TRIAL_STATUSES),
                            "page_token": string(4096, minimum=1),
                            "limit": LIMIT,
                        }
                    ),
                    "Search registered clinical studies by keyword, condition or recruitment status.",
                    CLINICAL_TRIALS,
                ),
                self.clinical_trials,
            ),
            (
                schema_entry(
                    "re3data.repositories.search",
                    "re3data.org",
                    "repositories.global",
                    obj(
                        {
                            "query": DIRECTORY_QUERY,
                            "oecd_field": choices(*REGISTRY.OECD_FIELDS),
                            "offset": integer(0),
                            "limit": LIMIT,
                        }
                    ),
                    "Search the bundled worldwide research repository index by name, ID, DOI or OECD field.",
                    "https://www.re3data.org/",
                    output=directory_output(
                        "id",
                        ("snapshot",),
                        indexed=integer(0),
                        snapshot_sha256=string(),
                        snapshot_crawled_utc=string(),
                    ),
                    evidence="existing",
                ),
                self.repositories,
            ),
            (
                schema_entry(
                    "ror.facilities.search",
                    "Research Organization Registry",
                    "facilities.global",
                    obj({"query": DIRECTORY_QUERY, "limit": LIMIT}),
                    "Search active facilities in ROR with a bundled snapshot fallback.",
                    ROR,
                    output=directory_output(
                        "ror_id",
                        ("live", "snapshot"),
                        total_facilities=integer(0),
                        sampled=integer(0),
                        indexed=integer(0),
                        snapshot_sha256=string(),
                        snapshot_crawled_utc=string(),
                    ),
                    evidence="existing",
                ),
                self.facilities,
            ),
        ]
        super().__init__("universal_science", operations)
        self.validators = {
            item["id"]: Draft202012Validator(item["input_schema"])
            for item, _ in operations
        }

    def execute(self, endpoint_id, params, context):
        if endpoint_id != context.endpoint_id:
            return AdapterResult(
                state="failed", payload={"error": "endpoint_context_mismatch"}
            )
        try:
            json.dumps(params, allow_nan=False)
        except (TypeError, ValueError):
            return AdapterResult(
                state="failed", payload={"error": "invalid_science_input"}
            )
        if not self.validators[endpoint_id].is_valid(params):
            return AdapterResult(
                state="failed", payload={"error": "invalid_science_input"}
            )
        try:
            return super().execute(endpoint_id, params, context)
        except httpx.HTTPStatusError as error:
            return AdapterResult(
                state="failed",
                payload={
                    "error": "upstream_http_error",
                    "status": error.response.status_code,
                },
            )
        except (httpx.RequestError, OSError, ValueError, TypeError):
            return AdapterResult(
                state="failed", payload={"error": "upstream_unavailable"}
            )

    def client(self):
        return httpx.Client(
            transport=self.transport,
            timeout=15,
            trust_env=False,
            headers={"Accept": "application/json", "User-Agent": "Toorus/0.3.0"},
        )

    def get(self, url, params=None, *, response_type=dict):
        with self.client() as client:
            response = client.get(url, params=params).raise_for_status()
        payload = json.loads(response.content.decode("utf-8"))
        if not isinstance(payload, response_type):
            raise TypeError("Unexpected upstream JSON type")
        json.dumps(payload, allow_nan=False)
        return AdapterResult(payload=payload, raw_json=response.content, cost_micro=0)

    def cern(self, params, _context):
        options = {
            "q": params["query"],
            "size": int(params.get("limit", 20)),
            "page": int(params.get("page", 1)),
        }
        try:
            return self.get(CERN, options)
        except httpx.HTTPStatusError as error:
            if error.response.status_code != 404 and not error.response.is_redirect:
                raise
        # The CERN client also uses the path without the terminal slash.
        return self.get(CERN.rstrip("/"), options)

    def pdbe(self, params, _context):
        return self.get(PDBE + params["pdb_id"].lower())

    def pubchem(self, params, _context):
        name = quote(params["name"], safe="")
        properties = ",".join(params.get("properties", CHEMICAL_PROPERTIES))
        return self.get(f"{PUBCHEM}{name}/property/{properties}/JSON")

    def exoplanets(self, params, _context):
        if params.get("min_period_days", 0) > params.get("max_period_days", 1e12):
            return AdapterResult(
                state="failed", payload={"error": "invalid_period_range"}
            )
        conditions = [
            f"{column} = '{params[key]}'"
            for key, column in (("planet_name", "pl_name"), ("host_star", "hostname"))
            if key in params
        ]
        for key, predicate in (
            ("min_period_days", "pl_orbper >="),
            ("max_period_days", "pl_orbper <="),
            ("max_radius_earth", "pl_rade <="),
        ):
            if key in params:
                conditions.append(f"{predicate} {Decimal(str(params[key])):f}")
        limit = int(params.get("limit", 20))
        query = f"SELECT TOP {limit} pl_name, hostname, pl_orbper, pl_rade, discoverymethod, disc_year FROM pscomppars"
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        return self.get(
            NASA,
            {"query": query + " ORDER BY pl_name", "format": "json"},
            response_type=list,
        )

    def earthquakes(self, params, _context):
        times = {}
        try:
            for key in ("start_time", "end_time"):
                if key in params:
                    times[key] = datetime.fromisoformat(params[key]).replace(
                        tzinfo=timezone.utc
                    )
        except ValueError:
            return AdapterResult(
                state="failed", payload={"error": "invalid_earthquake_time"}
            )
        for low, high in (
            ("start_time", "end_time"),
            ("min_magnitude", "max_magnitude"),
            ("min_latitude", "max_latitude"),
            ("min_longitude", "max_longitude"),
        ):
            bounds = times if low == "start_time" else params
            if low in bounds and high in bounds and bounds[low] > bounds[high]:
                return AdapterResult(
                    state="failed", payload={"error": "invalid_earthquake_range"}
                )
        names = {
            key: key.replace("_", "")
            for key in (
                "start_time",
                "end_time",
                "event_id",
                "min_magnitude",
                "max_magnitude",
                "min_latitude",
                "max_latitude",
                "min_longitude",
                "max_longitude",
            )
        }
        return self.get(
            USGS,
            {
                "format": "geojson",
                "limit": int(params.get("limit", 20)),
                **forwarded(params, names),
            },
        )

    def marine(self, params, _context):
        return self.get(
            MARINE,
            {
                "latitude": params["latitude"],
                "longitude": params["longitude"],
                "current": ",".join(params.get("variables", MARINE_VARIABLES)),
                "timezone": "UTC",
            },
        )

    def clinical_trials(self, params, _context):
        names = {
            "query": "query.term",
            "condition": "query.cond",
            "status": "filter.overallStatus",
            "page_token": "pageToken",
        }
        return self.get(
            CLINICAL_TRIALS,
            {
                "format": "json",
                "countTotal": "true",
                "pageSize": int(params.get("limit", 20)),
                **forwarded(params, names),
            },
        )

    def repositories(self, params, _context):
        result = local_search("re3data_repositories", params)
        return AdapterResult(payload={"source": "snapshot", **result}, cost_micro=0)

    def facilities(self, params, _context):
        try:
            payload = self.live_facilities(params)
        except (
            httpx.HTTPError,
            ValueError,
            KeyError,
            TypeError,
            StopIteration,
            AttributeError,
        ):
            result = local_search("ror_facilities", params)
            document, _ = local_index()
            payload = {
                "source": "snapshot",
                **result,
                "sampled": document["ror_facilities_sampled"],
                "total_facilities": document["ror_facilities_total"],
            }
        return AdapterResult(payload=payload, cost_micro=0)

    def live_facilities(self, params):
        options = {"filter": "types:facility"}
        if query := params.get("query", "").strip():
            options["query"] = query
        limit = int(params.get("limit", 20))
        records = {}
        with self.client() as client:
            for page in range(1, (limit + 19) // 20 + 1):
                data = (
                    client.get(ROR, params={**options, "page": page})
                    .raise_for_status()
                    .json()
                )
                count = data["number_of_results"]
                items = data["items"]
                if type(count) is not int or count < 0 or not isinstance(items, list):
                    raise ValueError("Invalid ROR search results")
                for item in items:
                    if item["status"] == "active" and "facility" in item["types"]:
                        row = REGISTRY.ror_record(item)
                        records.setdefault(row["ror_id"], REGISTRY.tagged(row))
                if page * 20 >= count:
                    break
        return {
            "source": "live",
            "total_matches": count,
            "results": list(records.values())[:limit],
        }
