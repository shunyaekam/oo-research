"""Free scientific archives, local registries and public instruments."""

import json
from hashlib import sha256
from http.client import HTTPException

import httpx

from ..catalog import AdapterResult
from . import (
    ROOT,
    ProviderAdapter,
    choices,
    entry,
    integer,
    invoke,
    obj,
    provider,
    provider_env,
    string,
)

BOOL = {"type": "boolean"}
DATE = string(pattern=r"^\d{4}-\d{2}-\d{2}$")
DATE_TIME = {"type": "string", "format": "date-time"}
DAY = 86_400
HOUR = 3600


def page(maximum, query_max=250, **extra):
    return obj(
        {
            "query": string(query_max),
            "offset": integer(0),
            "limit": integer(1, maximum),
            **extra,
        }
    )


def read(module, function):
    def acquire(params, _context):
        return invoke(getattr(provider(module), function), **params)

    return acquire


def public_read(function):
    """A failed read has no ambiguous order or charge to reconcile."""

    def execute(params, context):
        try:
            return AdapterResult(payload=function(params, context), cost_micro=0)
        except (ValueError, KeyError, OSError, HTTPException, httpx.HTTPError):
            return AdapterResult(state="failed")

    return execute


def network_search(params, _context):
    response = provider("data_networks").search_data_networks(**params)
    # Keep source-specific diagnostics for an explicit source selection. An
    # outage across every default network can fall through to another index.
    if params.get("source_ids") is None and not any(
        row["status"] in {"ok", "empty"} for row in response["results"]
    ):
        raise ValueError("The default scientific data networks are unavailable.")
    return response


def noaa(service):
    def acquire(params, _context):
        module = provider("research_providers")
        return module.deliver(getattr(module, service), params)

    return acquire


def landsat(params, _context):
    module = provider("landsat_orders")
    return module.deliver(module.FREE, params)


def legacy_research_read(params, context):
    name, args = params["service"], params["parameters"]
    module = provider("research_providers")
    if name == module.DAILY:
        return noaa("DAILY")(args, context)
    if name == module.TIDE:
        return noaa("TIDE")(args, context)
    return landsat(args, context)


def dataset_files(params, _context):
    if "name" in params:
        return provider("zenodo_files").read_zenodo_file(**params)
    return provider("science").get_dataset_files(**params)


def reference_clock(data_dir):
    def acquire(params, context):
        # The legacy round database has no tenant column, so namespace round IDs.
        scoped = sha256(
            (context.org_id + "\0" + params["round_id"]).encode()
        ).hexdigest()
        with provider_env({"TOORUS_CLOCK_STATE": str(data_dir / "clock")}):
            return provider("reference_clock").measure_reference_clock(
                **{**params, "round_id": scoped}
            )

    return acquire


def specimens(data_dir):
    def acquire(params, _context):
        with provider_env({"TOORUS_DATA_CACHE": str(data_dir / "specimens")}):
            return provider("specimens").search_specimens(**params)

    return acquire


def provider_coverage(_params, _context):
    snapshot = json.loads((ROOT / "registry" / "provider-access.json").read_bytes())
    networks = provider("data_networks").list_data_sources(limit=1)
    index = provider("research_index")
    topics, topic_rows = index.topics()
    world_bank, series = index.indicators()
    return {
        **snapshot,
        "public_data_sources": {
            "as_of": networks["roster_as_of"],
            "audit_by_network": networks["audit_by_network"],
            "by_network": networks["by_network"],
            "units": {
                "cmr": "provider namespaces",
                "dataone": "member nodes",
                "dataverse": "installations",
                "gbif": "publisher IDs",
                "ghcn": "weather stations",
                "datacite": "repository accounts",
            },
            "search": "search_data_networks",
            "list": "list_data_sources",
        },
        "research_topics": {
            "as_of": topics["as_of"],
            "topics": len(topic_rows),
            "with_dataset_records": sum(
                row["datasets"] > 0 for row in topic_rows.values()
            ),
            "primary_topic_dataset_records": sum(
                row["datasets"] for row in topic_rows.values()
            ),
            "search": "search_research_topics",
        },
        "country_statistics": {
            "as_of": world_bank["as_of"],
            "series": len(series),
            "economies_with_values": world_bank["economies_with_values"],
            "reported_values": sum(row["values"] for row in series.values()),
            "search": "search_indicators",
        },
        "seismic_data_centers": {
            key: list(value["repositories"])
            for key, value in provider("seismic").seismic_registry()["centers"].items()
        },
        "materials_federation": [
            {
                "id": row["id"],
                "status": row["status"],
                "databases": len(row["databases"]),
            }
            for row in provider("measurement_plan").optimade_registry()["providers"]
        ],
    }


REPOSITORY_FILE = obj(
    {
        "source_id": string(pattern=r"^dataverse:.+"),
        "file_id": {"anyOf": [integer(1), string(pattern=r"^[0-9]{1,20}$")]},
        "checksum_type": string(pattern=r"^(?:[Mm][Dd]5|[Ss][Hh][Aa]-?(?:1|256|512))$"),
        "checksum_value": string(pattern=r"^[0-9a-fA-F]{32,128}$"),
    },
    ("source_id", "file_id", "checksum_type", "checksum_value"),
)
SOURCE = string(pattern=r"^https://[^/\s]+")
QUESTION = {
    "oneOf": [
        {
            **obj(
                {
                    "question": string(minimum=1),
                    "evidence": choices("recorded_value"),
                    "source": SOURCE,
                    "csv_text": string(1_000_000),
                    "expected_sha256": string(pattern=r"^[a-f0-9]{64}$"),
                    "match": {
                        "type": "object",
                        "minProperties": 1,
                        "additionalProperties": string(),
                    },
                    "column": string(minimum=1),
                    "unit": string(minimum=1),
                    "op": choices("gt", "ge", "lt", "le", "eq"),
                    "threshold": {"type": ["number", "string"]},
                    "delimiter": choices(",", ";", "\t"),
                    "decimal_mark": choices(".", ","),
                    "repository_file": REPOSITORY_FILE,
                    "dataone_file": obj(
                        {
                            "source_id": string(minimum=1),
                            "record_id": string(minimum=1),
                        },
                        ("source_id", "record_id"),
                    ),
                },
                ("question", "evidence", "match", "column", "unit", "op", "threshold"),
            ),
            "oneOf": [
                {
                    "required": ["source"],
                    "not": {
                        "anyOf": [
                            {"required": ["repository_file"]},
                            {"required": ["dataone_file"]},
                        ]
                    },
                },
                {"required": ["repository_file"], "not": {"required": ["csv_text"]}},
                {"required": ["dataone_file"], "not": {"required": ["csv_text"]}},
            ],
        },
        obj(
            {
                "question": string(minimum=1),
                "evidence": choices("new_experiment"),
                "source": SOURCE,
                "service": choices(
                    "soil_acidity", "water_chemistry", "powder_diffraction"
                ),
                "requirements": {"type": "object"},
                "budget": obj(
                    {
                        "currency": string(pattern=r"^[A-Z]{3}$"),
                        "maximum_minor": integer(0),
                    },
                    ("currency", "maximum_minor"),
                ),
                "delivery_deadline": DATE_TIME,
            },
            ("question", "evidence"),
        ),
    ]
}


def build_free_science(data_dir):
    operations = []

    def add(
        endpoint,
        supplier,
        capability,
        schema,
        description,
        handler,
        *,
        ttl=HOUR,
        **metadata,
    ):
        operations.append(
            (
                entry(
                    endpoint,
                    supplier,
                    capability,
                    schema,
                    description,
                    ttl=ttl,
                    **metadata,
                ),
                public_read(handler),
            )
        )

    add(
        "data_networks.search",
        "Data networks",
        "data.search",
        obj(
            {
                "query": string(300),
                "source_ids": {
                    "type": ["array", "null"],
                    "items": string(250, minimum=1),
                    "minItems": 1,
                    "maxItems": 8,
                },
                "offset": integer(0, 9900),
                "limit": integer(1, 20),
            }
        ),
        "Search GBIF, Dataverse, DataONE, DataCite, NASA CMR and GHCN.",
        network_search,
        legacy="search_data_networks",
    )
    add(
        "data_networks.sources",
        "Data networks",
        "data.sources",
        page(
            100,
            network=choices("", *provider("data_networks").NETWORKS),
            verified_only=BOOL,
        ),
        "List audited source IDs and coverage for the six public data networks.",
        read("data_networks", "list_data_sources"),
        ttl=DAY,
        legacy="list_data_sources",
    )
    add(
        "data_networks.record",
        "Data networks",
        "data.record",
        obj(
            {"source_id": string(250, minimum=1), "record_id": string(2048, minimum=1)},
            ("source_id", "record_id"),
        ),
        "Retrieve a public record from its registered source and provider record ID.",
        read("data_networks", "read_network_record"),
        legacy="read_network_record",
    )
    add(
        "data_networks.file",
        "Dataverse",
        "data.file",
        REPOSITORY_FILE,
        "Retrieve original Dataverse bytes and verify the supplied checksum.",
        read("data_networks", "read_repository_file"),
        ttl=DAY,
        legacy="read_repository_file",
    )
    add(
        "evidence.search",
        "Crossref and DataCite",
        "data.search",
        obj(
            {
                "query": string(300, minimum=1),
                "kind": choices("all", "paper", "dataset", "science_journal"),
                "limit": integer(1, 10),
            },
            ("query",),
        ),
        "Find published papers and public datasets.",
        read("science", "find_evidence"),
        legacy="find_evidence",
    )
    add(
        "research_index.topics",
        "OpenAlex",
        "research.topics",
        page(50),
        "Search the checked-in OpenAlex topic index and its dataset counts.",
        read("research_index", "search_research_topics"),
        ttl=DAY,
        legacy="search_research_topics",
    )
    add(
        "research_index.topic_datasets",
        "OpenAlex",
        "data.search",
        obj(
            {
                "topic_id": string(pattern=r"^[Tt]\d+$"),
                "query": string(200),
                "page": integer(1, 100),
                "limit": integer(1, 25),
            },
            ("topic_id",),
        ),
        "Search datasets assigned to a registered OpenAlex primary topic.",
        read("research_index", "topic_datasets"),
        legacy="topic_datasets",
    )
    zenodo = r"^10\.5281/[Zz][Ee][Nn][Oo][Dd][Oo]\.\d+$"
    figshare = r"^10\.6084/[Mm]9\.[Ff][Ii][Gg][Ss][Hh][Aa][Rr][Ee]\.\d+(?:\.[Vv]\d+)?$"
    add(
        "research_index.zenodo",
        "Zenodo and Figshare",
        "data.file",
        {
            "anyOf": [
                obj(
                    {"doi": string(pattern=zenodo), "name": string(255, minimum=1)},
                    ("doi",),
                ),
                obj({"doi": string(pattern=figshare)}, ("doi",)),
            ]
        },
        "Resolve a Zenodo or Figshare dataset manifest or verify a named Zenodo file.",
        dataset_files,
        ttl=DAY,
        legacy="get_dataset_files",
    )
    add(
        "research_index.zenodo_file",
        "Zenodo",
        "data.file",
        obj(
            {"doi": string(pattern=zenodo), "name": string(255, minimum=1)},
            ("doi", "name"),
        ),
        "Verify a named file against its Zenodo version manifest.",
        read("zenodo_files", "read_zenodo_file"),
        ttl=DAY,
        legacy="read_zenodo_file",
    )
    add(
        "research_index.indicators",
        "World Bank",
        "research.indicators",
        page(50),
        "Search the World Development Indicators directory.",
        read("research_index", "search_indicators"),
        ttl=DAY,
        legacy="search_indicators",
    )
    add(
        "research_index.indicator",
        "World Bank",
        "research.indicator",
        obj(
            {
                "indicator": string(100, minimum=1),
                "economy": string(pattern=r"^[A-Za-z0-9]{3}$"),
                "year": integer(1900, 2100),
            },
            ("indicator", "economy", "year"),
        ),
        "Retrieve a reported World Bank value for one series, economy and year.",
        read("research_index", "read_indicator"),
        ttl=DAY,
        legacy="read_indicator",
    )
    add(
        "science_fields.coverage",
        "OECD field coverage",
        "science.coverage",
        page(42),
        "Inspect documented verification coverage across all 42 OECD fields.",
        read("science_fields", "science_field_coverage"),
        ttl=DAY,
        legacy="science_field_coverage",
    )
    add(
        "field_checks.verify",
        "Toorus",
        "table.check",
        obj(
            {
                "questions": {
                    "type": "array",
                    "items": QUESTION,
                    "minItems": 1,
                    "maxItems": 100,
                },
            },
            ("questions",),
        ),
        "Verify exact CSV record comparisons and return sourced receipts.",
        read("field_checks", "check_questions"),
        legacy="check_questions",
    )
    station_schema = obj(
        {
            "station": string(pattern=r"^[A-Za-z0-9]{11}$"),
            "date": DATE,
            "element": string(
                pattern=r"^(?:[Tt][Mm][Aa][Xx]|[Tt][Mm][Ii][Nn]|[Pp][Rr][Cc][Pp]|[Ss][Nn][Oo][Ww]|[Ss][Nn][Ww][Dd])$"
            ),
        },
        ("station", "date", "element"),
    )
    tide_schema = obj(
        {"station": string(pattern=r"^[0-9]{7}$"), "date": DATE}, ("station", "date")
    )
    landsat_module = provider("landsat_orders")
    landsat_schema = obj(
        {"date": choices(*(row["date"] for row in landsat_module.catalog()["scenes"]))},
        ("date",),
    )
    add(
        "research.free.read",
        "NOAA and USGS Landsat",
        "earth.observation",
        {
            "anyOf": [
                obj(
                    {"service": choices(service), "parameters": schema},
                    ("service", "parameters"),
                )
                for service, schema in (
                    ("noaa_station_daily", station_schema),
                    ("noaa_tide_verified", tide_schema),
                    (landsat_module.FREE, landsat_schema),
                )
            ]
        },
        "Read a registered free public NOAA observation or Landsat calibration.",
        legacy_research_read,
        ttl=DAY,
        legacy="read_free_research",
    )
    add(
        "noaa.station",
        "NOAA GHCN",
        "earth.weather",
        station_schema,
        "Read an archived quality-screened NOAA daily station measurement.",
        noaa("DAILY"),
        ttl=DAY,
    )
    add(
        "noaa.tide",
        "NOAA CO-OPS",
        "earth.tide",
        tide_schema,
        "Read one completed UTC day of verified six-minute water levels.",
        noaa("TIDE"),
        ttl=DAY,
    )
    add(
        "landsat.calibration",
        "USGS Landsat",
        "earth.satellite",
        landsat_schema,
        "Replay a Landsat 8 desert calibration footprint from its free public mirror.",
        landsat,
        ttl=DAY,
    )
    add(
        "clock.reference",
        "NIST and PTB",
        "clock.reference",
        obj(
            {
                "round_id": string(pattern=r"^[A-Za-z0-9_-]{1,100}$"),
                "provider": choices("NIST", "PTB"),
                "tolerance_ms": integer(1, 60_000),
            },
            ("round_id",),
        ),
        "Compare the server clock against a public metrology time reference.",
        reference_clock(data_dir),
        kind="instrument",
        evidence="instrument",
        ttl=0,
        legacy="measure_reference_clock",
    )
    add(
        "fdsn.seismic",
        "FDSN",
        "earth.seismic",
        {
            **obj(
                {
                    "center": string(100, minimum=1),
                    "repository": string(150, minimum=1),
                    "network": string(pattern=r"^[A-Z0-9]{1,8}$"),
                    "station": string(pattern=r"^[A-Z0-9]{1,8}$"),
                    "channel": string(pattern=r"^(?:[A-Z0-9]{3})?$"),
                    "location": string(pattern=r"^[A-Z0-9]{0,2}$"),
                    "start_utc": {"anyOf": [choices(""), DATE_TIME]},
                    "seconds": integer(1, 120),
                },
                ("center", "repository", "network", "station"),
            ),
            "if": {
                "required": ["start_utc"],
                "properties": {"start_utc": {"minLength": 1}},
            },
            "then": {
                "required": ["channel"],
                "properties": {"channel": {"minLength": 3}},
            },
        },
        "Read registered station metadata or a checksum-bound MiniSEED segment.",
        read("seismic", "seismic_observation"),
        legacy="seismic_observation",
    )
    add(
        "lco.archive",
        "Las Cumbres Observatory",
        "astro.exposure",
        obj(
            {
                "target": string(80, minimum=1),
                "limit": integer(1, 20),
                "offset": integer(0, 10_000),
                "reduction_level": {"anyOf": [integer(0, 99), {"type": "null"}]},
            },
            ("target",),
        ),
        "Find public telescope exposures by exact target name.",
        read("lco", "lco_public_frames"),
        legacy="lco_public_frames",
    )
    add(
        "lco.archive.frame",
        "Las Cumbres Observatory",
        "astro.frame",
        obj({"id": integer(1, 2**63 - 1), "include_headers": BOOL}, ("id",)),
        "Read one public telescope frame and its provenance.",
        read("lco", "lco_public_frame"),
        legacy="lco_public_frame",
    )
    add(
        "starrydata.curves",
        "Starrydata",
        "materials.curves",
        obj(
            {
                "composition": string(100, minimum=1),
                "property_name": string(100, minimum=1),
                "limit": integer(1, 20),
                "project": choices(
                    "HighThermalConductivityMaterials",
                    "AirBatteryMaterials",
                    "SolidStateBatteryMaterials",
                    "BatteryMaterials",
                ),
            },
            ("composition", "property_name"),
        ),
        "Retrieve digitized paper-linked materials curves and provider units.",
        read("starrydata", "starrydata_curves"),
        ttl=DAY,
        legacy="starrydata_curves",
    )
    add(
        "htem.sample",
        "HTEM",
        "materials.sample",
        obj({"sample_id": integer(1, 2_147_483_647)}, ("sample_id",)),
        "Retrieve public thin-film XRD, XRF or sheet resistance data for a sample.",
        read("htem", "htem_sample"),
        ttl=DAY,
        legacy="htem_sample",
    )
    add(
        "optimade.structures",
        "OPTIMADE",
        "materials.structure",
        obj(
            {
                "formula": string(100, minimum=1),
                "limit": integer(1, 5),
                "scope": string(100, minimum=1),
            },
            ("formula",),
        ),
        "Search experimental or computed structure archives by exact reduced formula.",
        read("measurement_plan", "search_reference_structures"),
        ttl=DAY,
        legacy="search_reference_structures",
    )
    add(
        "smithsonian.specimens",
        "Smithsonian NMNH",
        "specimen.order",
        obj(
            {
                "query": string(200, minimum=1),
                "offset": integer(0),
                "limit": integer(1, 50),
            },
            ("query",),
        ),
        "Find mineral specimens, physical custodians and loan terms.",
        specimens(data_dir),
        ttl=DAY,
        legacy="search_specimens",
    )
    add(
        "directory.labs",
        "Toorus directory",
        "lab.find",
        obj(
            {
                "query": string(300),
                "mode": choices("", *sorted(provider("registry").MODES)),
            }
        ),
        "Find curated labs by scientific method and lab access mode.",
        read("registry", "search"),
        ttl=300,
        legacy="find_labs",
    )
    add(
        "directory.facilities",
        "Toorus facilities",
        "lab.find",
        page(
            100,
            300,
            source=choices("all", "directory", "element", "cpsc", "elap", "jjm"),
        ),
        "Search recognized facilities across the CPSC, ELAP and JJM directories.",
        read("facilities", "search_facilities"),
        ttl=300,
        legacy="search_facilities",
    )
    add(
        "directory.measurements",
        "Toorus services",
        "lab.find",
        {
            **page(
                100,
                300,
                currency=string(10),
                unit=string(100),
                cheapest_first=BOOL,
                view=choices("full", "prices"),
            ),
            "allOf": [
                {
                    "if": {
                        "anyOf": [
                            {
                                "required": ["cheapest_first"],
                                "properties": {"cheapest_first": {"const": True}},
                            },
                            {
                                "required": ["view"],
                                "properties": {"view": {"const": "prices"}},
                            },
                        ]
                    },
                    "then": {
                        "required": ["currency", "unit"],
                        "properties": {
                            "currency": {"minLength": 1},
                            "unit": {"minLength": 1},
                        },
                    },
                }
            ],
        },
        "Compare published measurement services and indicative price components.",
        read("measurements", "search_measurements"),
        ttl=DAY,
        legacy="search_measurements",
    )
    add(
        "directory.provider_coverage",
        "Toorus",
        "directory.coverage",
        obj(),
        "Inspect audited data networks, supplier access and materials federation coverage.",
        provider_coverage,
        ttl=DAY,
        legacy="provider_coverage",
    )
    return ProviderAdapter("free_science", operations)
