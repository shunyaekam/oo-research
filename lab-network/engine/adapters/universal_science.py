"""Free public scientific archives, marine models, and directory searches."""

import json
import re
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
LABS = provider("facilities")
INDEX = REGISTRY.INDEX
ROR = REGISTRY.ROR
FACILITY_SEARCH = "facility_registry.search"
FACILITY_RFQ = "facility_registry.rfq"
FACILITY_SOURCES = ("labs", "stations", "ror")
ROR_ID = r"https://ror\.org/0[0-9a-hj-km-np-tv-z]{6}[0-9]{2}"
ROR_PAGE_SIZE = 20
ROR_RESULT_LIMIT = 10_000
ROR_ERRORS = (
    httpx.HTTPError,
    ValueError,
    KeyError,
    TypeError,
    StopIteration,
    AttributeError,
)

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


@lru_cache(maxsize=1)
def lab_directory():
    return json.loads((INDEX.parent / "catalog.json").read_bytes())


@lru_cache(maxsize=1)
def station_index():
    document = json.loads((INDEX.parent / "measurement-stations.json").read_bytes())
    rows = {}
    for station, name, country_code, lat, lng, readings, _ in document["stations"]:
        facility_id = f"ghcn/{station}"
        rows[facility_id] = {
            "id": facility_id,
            "kind": "weather_station",
            "name": name,
            "country": document["countries"].get(country_code, country_code),
            "country_code": country_code,
            "lat": lat,
            "lng": lng,
            "observations": readings,
            "source": "https://doi.org/" + document["doi"],
            "year": document["year"],
            "access": "archive_only",
        }
    return rows


@lru_cache(maxsize=1)
def lab_index():
    return {
        row["id"]: row
        for row in LABS.matching_facilities("", "all", directory=lab_directory())
    }


@lru_cache(maxsize=1)
def ror_index():
    document, _ = local_index()
    return {
        row["ror_id"]: ror_facility(row)
        for row in document["ror_facilities"]
        if row["status"] == "active"
    }


def ror_facility(row):
    return {
        **row,
        "id": row["ror_id"],
        "kind": "ror_facility",
        "source": row["ror_id"],
    }


def facility_page(rows, offset, limit, *, total, accessible=None, **provenance):
    accessible = total if accessible is None else min(total, accessible)
    return {
        **provenance,
        "total_matches": total,
        "next_offset": offset + limit if offset + limit < accessible else None,
        "results": rows,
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
            (
                schema_entry(
                    FACILITY_SEARCH,
                    "Toorus Facility Registry",
                    "facilities.search",
                    obj(
                        {
                            "query": DIRECTORY_QUERY,
                            "offset": integer(0),
                            "limit": LIMIT,
                            "sources": array(choices(*FACILITY_SOURCES), 3),
                            "ror_mode": choices("live_api", "snapshot"),
                        }
                    ),
                    "Search bundled labs, weather stations and ROR facilities with separate pagination and provenance for each source.",
                    ROR,
                    evidence="existing",
                ),
                self.facility_search,
            ),
            (
                schema_entry(
                    FACILITY_RFQ,
                    "Toorus Facility Registry",
                    "facilities.rfq",
                    obj(
                        {
                            "facility_ids": array(string(200, minimum=1), 100),
                            "execution_mode": choices("staged_rfq"),
                            "request": obj(
                                {
                                    "capability": string(200, minimum=1, pattern=r"\S"),
                                    "description": string(
                                        8000, minimum=1, pattern=r"\S"
                                    ),
                                    "sample": string(4000),
                                    "deliverables": string(4000),
                                    "timeline": string(1000),
                                },
                                ("capability", "description"),
                            ),
                            "ror_mode": choices("live_api", "snapshot"),
                        },
                        ("facility_ids", "request"),
                    ),
                    "Stage one RFQ for selected facility IDs. Use its call ID and verified Toorus supplier IDs with POST /rfqs to request quotes.",
                    ROR,
                    evidence="existing",
                ),
                self.facility_rfq,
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
        except ROR_ERRORS:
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
        offset = int(params.get("offset", 0))
        first_page = offset // ROR_PAGE_SIZE + 1
        last_page = min(
            (offset + limit - 1) // ROR_PAGE_SIZE + 1, ROR_RESULT_LIMIT // ROR_PAGE_SIZE
        )
        # Even offsets past ROR's paging cap need the query's actual reported count.
        count = 0
        records = {}
        with self.client() as client:
            for page in range(min(first_page, last_page), last_page + 1):
                data = (
                    client.get(ROR, params={**options, "page": page})
                    .raise_for_status()
                    .json()
                )
                count = data["number_of_results"]
                items = data["items"]
                if type(count) is not int or count < 0 or not isinstance(items, list):
                    raise ValueError("Invalid ROR search results")
                start = (page - 1) * ROR_PAGE_SIZE
                for item in items[
                    max(0, offset - start) : max(0, offset + limit - start)
                ]:
                    if item["status"] == "active" and "facility" in item["types"]:
                        row = REGISTRY.ror_record(item)
                        records.setdefault(row["ror_id"], REGISTRY.tagged(row))
                if page * ROR_PAGE_SIZE >= count:
                    break
        return {
            "source": "live",
            "total_matches": count,
            "results": list(records.values())[:limit],
        }

    @staticmethod
    def use_live_ror(params, context):
        return context.billing_mode == "live" and params.get("ror_mode") != "snapshot"

    def facility_search(self, params, context):
        query = params.get("query", "")
        terms = query.casefold().split()
        offset = int(params.get("offset", 0))
        limit = int(params.get("limit", 20))
        sources = params.get("sources", FACILITY_SOURCES)
        pages = {}
        if "labs" in sources:
            rows = LABS.matching_facilities(query, "all", directory=lab_directory())
            pages["labs"] = facility_page(
                rows[offset : offset + limit],
                offset,
                limit,
                total=len(rows),
                indexed=len(lab_index()),
                source="bundled_lab_registry",
                execution_mode="snapshot",
            )
        if "stations" in sources:
            rows = [
                row
                for row in station_index().values()
                if all(
                    term
                    in " ".join(
                        (
                            row["id"],
                            row["name"],
                            row["country"],
                            row["country_code"],
                            "weather station",
                        )
                    ).casefold()
                    for term in terms
                )
            ]
            pages["stations"] = facility_page(
                rows[offset : offset + limit],
                offset,
                limit,
                total=len(rows),
                indexed=len(station_index()),
                source="measurement-stations.json",
                execution_mode="snapshot",
            )
        if "ror" in sources:
            pages["ror"] = self.facility_ror_page(params, context, offset, limit)
        return AdapterResult(
            {
                "execution_mode": (
                    "live_api"
                    if pages.get("ror", {}).get("execution_mode") == "live_api"
                    else "snapshot"
                ),
                "sources": pages,
                "results": [row for page in pages.values() for row in page["results"]],
            },
            cost_micro=0,
        )

    def facility_ror_page(self, params, context, offset, limit):
        document, _ = local_index()
        if self.use_live_ror(params, context):
            try:
                result = self.live_facilities(params)
                return facility_page(
                    [ror_facility(row) for row in result["results"]],
                    offset,
                    limit,
                    total=result["total_matches"],
                    accessible=ROR_RESULT_LIMIT,
                    execution_mode="live_api",
                    source=ROR,
                    result_window_limit=ROR_RESULT_LIMIT,
                )
            except ROR_ERRORS:
                fallback = True
        else:
            fallback = False
        result = local_search("ror_facilities", params)
        return facility_page(
            [ror_facility(row) for row in result["results"]],
            offset,
            limit,
            total=result["total_matches"],
            indexed=result["indexed"],
            snapshot_reported_total=document["ror_facilities_total"],
            snapshot_sha256=result["snapshot_sha256"],
            snapshot_crawled_utc=result["snapshot_crawled_utc"],
            execution_mode="snapshot",
            source="global-science-index.json",
            live_fallback=fallback,
        )

    def facility_rfq(self, params, context):
        recipients = []
        for facility_id in params["facility_ids"]:
            if facility_id.startswith("ghcn/"):
                row = station_index().get(facility_id)
            elif facility_id.startswith("https://ror.org/"):
                row = ror_index().get(facility_id)
            else:
                row = lab_index().get(facility_id)
            provenance = "snapshot"
            if (
                row is None
                and self.use_live_ror(params, context)
                and re.fullmatch(ROR_ID, facility_id)
            ):
                try:
                    item = self.get(ROR + "/" + facility_id.rsplit("/", 1)[1]).payload
                    if (
                        item["id"] == facility_id
                        and item["status"] == "active"
                        and "facility" in item["types"]
                    ):
                        row = ror_facility(REGISTRY.ror_record(item))
                        provenance = "live_api"
                except httpx.HTTPStatusError as exc:
                    if exc.response.status_code != 404:
                        raise
            if row is None or row.get("access") == "archive_only":
                return AdapterResult(
                    {
                        "error": "facility_unavailable_for_rfq",
                        "facility_id": facility_id,
                    },
                    state="failed",
                )
            recipients.append({**row, "provenance": provenance})
        return AdapterResult(
            {
                "execution_mode": "staged_rfq",
                "status": "staged",
                "submitted": False,
                "call_id": context.call_id,
                "recipients": recipients,
                "request": params["request"],
                "handoff": {
                    "method": "POST",
                    "path": "/rfqs",
                    "staged_call_id": context.call_id,
                    "required": ["supplier_id"],
                },
            },
            cost_micro=0,
        )
