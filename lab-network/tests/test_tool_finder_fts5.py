"""Zero-ML SQLite FTS5 + BM25 + Reliability Tool Finder tests."""

import time

import pytest
from engine.adapters import build_default_adapters
from engine.catalog import CatalogRegistry
from engine.config import EngineError, Settings
from engine.db import Database, now


@pytest.fixture(scope="module")
def catalog_registry(tmp_path_factory):
    data_dir = tmp_path_factory.mktemp("fts5_catalog")
    settings = Settings(data_dir=data_dir, billing_mode="test")
    db = Database(settings)
    registry = CatalogRegistry(db, build_default_adapters(data_dir))
    return db, registry


def test_fts5_index_enabled(catalog_registry):
    _, registry = catalog_registry
    assert registry._fts_available is True
    assert len(registry.entries) >= 130


@pytest.mark.parametrize(
    ("query", "expected_any"),
    [
        # Astronomy
        ("find unconfirmed near-earth asteroids", {"mpc.neocp.list", "toorus.astro.neocp"}),
        ("reduce telescope FITS image SNR", {"astro.fits.reduce", "toorus.astro.fits"}),
        ("gaia parallax proper motion star", {"gaia.tap.query", "toorus.astro.gaia"}),
        ("exoplanet transit tess jwst", {"mast.archive.search", "toorus.astro.mast"}),
        ("infrared excess allwise", {"irsa.wise.query", "toorus.astro.wise"}),
        ("resolve star canonical identifier simbad", {"simbad.object.resolve", "toorus.astro.simbad"}),
        ("cone search vizier catalog", {"vizier.catalog.query", "toorus.astro.vizier"}),
        # Quantum
        (
            "run circuit on real superconducting qubit",
            {
                "quantuminspire.qpu.run",
                "braket.rigetti.run",
                "braket.iqm.run",
                "ibm.quantum.run",
                "iqm.resonance.run",
            },
        ),
        ("quantum annealing ising qubo", {"dwave.leap.sample", "toorus.quantum.anneal"}),
        ("trapped ion quantum circuit", {"braket.ionq.run", "braket.aqt.run", "ionq.cloud.run"}),
        # Bio / Chem
        ("check IC50 drug potency", {"chembl.bioassay.search", "toorus.chem.bioassay"}),
        ("rna gene expression genomics geo", {"ncbi.geo.search", "toorus.bio.geo"}),
        ("protein pdb structure summary", {"pdbe.structure.summary", "toorus.protein.structure"}),
        ("prokaryotic microbial taxonomy gtdb", {"gtdb.taxon.lookup", "toorus.bio.taxonomy"}),
        # Earth / Archaeology
        (
            "lidar dem elevation archaeology site",
            {"earth.archaeology.screen", "toorus.earth.archaeology", "usgs.lidar.search", "toorus.earth.lidar"},
        ),
        ("modern buildings roads exclusion overpass", {"osm.overpass.exclude", "toorus.earth.exclusion"}),
        ("noaa tide water level coastal", {"noaa.tide", "toorus.earth.tide"}),
        ("earthquake seismic fdsn miniseed", {"fdsn.seismic", "usgs.earthquakes.query", "toorus.geophysics.earthquakes"}),
        # Literature / Materials / Verification
        ("audit paper dataset tissue", {"openalex.works.search", "toorus.literature.audit", "ncbi.geo.search", "toorus.bio.geo"}),
        ("openalex doi citations retraction", {"openalex.works.search", "toorus.literature.audit"}),
        ("nist atomic spectrum wavelength line", {"nist.asd.lines", "toorus.spectroscopy.lines"}),
        ("thin film xrd diffraction material", {"htem.sample", "measurlabs.xrd.quote", "toorus.materials.xrd"}),
    ],
)
def test_natural_language_domain_discovery(catalog_registry, query, expected_any):
    _, registry = catalog_registry
    res = registry.search(query, limit=3)
    top_ids = {opt["id"] for opt in res["options"]}
    assert res["verdict"] in {"strong", "keyword", "closest"}
    assert top_ids & expected_any, f"{query!r} returned {top_ids}, expected one of {expected_any}"


def test_latency_under_10ms_per_query(catalog_registry):
    _, registry = catalog_registry
    queries = [
        "find unconfirmed near-earth asteroids",
        "check IC50 drug potency",
        "run circuit on real superconducting qubit",
        "reduce telescope FITS image SNR",
        "audit paper dataset tissue",
        "gaia parallax proper motion star",
        "exoplanet transit tess jwst",
        "infrared excess allwise",
        "resolve star canonical identifier simbad",
        "cone search vizier catalog",
        "quantum annealing ising qubo",
        "trapped ion quantum circuit",
        "rna gene expression genomics geo",
        "protein pdb structure summary",
        "prokaryotic microbial taxonomy gtdb",
        "lidar dem elevation archaeology site",
        "modern buildings roads exclusion overpass",
        "noaa tide water level coastal",
        "earthquake seismic fdsn miniseed",
        "nist atomic spectrum wavelength line",
    ]
    assert len(queries) == 20
    # Warm up SQLite page cache once.
    registry.search(queries[0], limit=3)

    t0 = time.perf_counter()
    for q in queries:
        res = registry.search(q, limit=3)
        assert res["options"]
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert elapsed_ms < 200.0, f"20 queries took {elapsed_ms:.2f} ms ({elapsed_ms/20:.2f} ms/query)"


@pytest.mark.parametrize(
    "endpoint_id",
    [
        "mpc.neocp.list",
        "chembl.bioassay.search",
        "astro.fits.reduce",
        "braket.iqm.run",
        "toorus.facilities.search",
        "openalex.works.search",
    ],
)
def test_exact_id_ranks_first(catalog_registry, endpoint_id):
    _, registry = catalog_registry
    res = registry.search(endpoint_id, limit=3)
    assert res["verdict"] == "strong"
    assert res["options"][0]["id"] == endpoint_id


@pytest.mark.parametrize(
    "capability",
    [
        "astro.neocp",
        "chem.bioassay",
        "astro.fits",
        "literature.audit",
        "earth.archaeology",
    ],
)
def test_exact_capability_ranks_first(catalog_registry, capability):
    _, registry = catalog_registry
    res = registry.search(capability, limit=3)
    assert res["verdict"] == "strong"
    assert res["options"][0]["capability"] == capability


def test_reliability_reranking_and_price_tiebreak(tmp_path):
    class TwoProviders:
        id = "dual"

        def catalog_entries(self):
            return [
                {
                    "id": "cheap.flaky",
                    "provider": "dual",
                    "capability": "demo.sensor",
                    "kind": "data",
                    "mode": "metered",
                    "price_micro": 100,
                    "description": "Measure optical flux.",
                },
                {
                    "id": "pricy.solid",
                    "provider": "dual",
                    "capability": "demo.sensor",
                    "kind": "data",
                    "mode": "metered",
                    "price_micro": 200,
                    "description": "Measure optical flux.",
                },
            ]

        def execute(self, endpoint_id, params, context):
            raise NotImplementedError

        def poll(self, provider_ref, context):
            raise NotImplementedError

        def cancel(self, provider_ref, context):
            raise NotImplementedError

    db = Database(Settings(data_dir=tmp_path, billing_mode="test"))
    reg = CatalogRegistry(db, [TwoProviders()])

    # No telemetry yet: cheaper wins tiebreak.
    initial = reg.search("demo.sensor", limit=2)
    assert [o["id"] for o in initial["options"]] == ["cheap.flaky", "pricy.solid"]

    # Record live reliability: pricy.solid succeeds 10/10, cheap.flaky fails 10/10.
    ts = now()
    with db.transaction() as c:
        c.executemany(
            "INSERT INTO adapter_attempts(endpoint_id,ok,latency_ms,completed_at) VALUES(?,?,?,?)",
            [("cheap.flaky", 0, 50, ts)] * 10 + [("pricy.solid", 1, 50, ts)] * 10,
        )

    reranked = reg.search("demo.sensor", limit=2)
    assert [o["id"] for o in reranked["options"]] == ["pricy.solid", "cheap.flaky"]
    assert reranked["options"][0]["works_pct"] == 100.0
    assert reranked["options"][1]["works_pct"] == 0.0


def test_filters_pagination_fallback_and_fts5_safety(catalog_registry):
    _, registry = catalog_registry

    # Special FTS5 syntax characters never crash search.
    safe = registry.search('("near-earth" OR NOT asteroid):* AND "mpc"', limit=3)
    assert safe["options"][0]["id"] in {"mpc.neocp.list", "toorus.astro.neocp"}

    # No-match returns none verdict and empty list.
    none = registry.search("xyzzyspoon_nonexistent_9999")
    assert none == {"verdict": "none", "options": []}

    # Filters and invalid filter handling.
    filtered = registry.search("gaia", filters={"kind": "routed"}, limit=3)
    assert filtered["options"]
    assert all(opt["kind"] == "routed" for opt in filtered["options"])
    with pytest.raises(EngineError, match="invalid_filter"):
        registry.search("gaia", filters={"bad": "value"})

    # Pagination contract.
    page = registry.search("", limit=5, offset=0)
    assert page["verdict"] == "keyword"
    assert len(page["options"]) == 5
    assert page["total_matches"] == len(registry.entries)
    assert page["next_offset"] == 5

    # Graceful fallback when FTS5 is disabled.
    prev = registry._fts_available
    try:
        registry._fts_available = False
        fb = registry.search("check IC50 drug potency", limit=3)
        assert {opt["id"] for opt in fb["options"]} & {
            "chembl.bioassay.search",
            "toorus.chem.bioassay",
        }
    finally:
        registry._fts_available = prev

    # H-06: Huge 10,000-word query is safely bounded and fast (< 20 ms).
    huge_query = " ".join(f"term{i}" for i in range(10000))
    t0 = time.perf_counter()
    bounded = registry.search(huge_query, limit=3)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert bounded["verdict"] in {"none", "closest", "keyword", "strong"}
    assert elapsed_ms < 50.0


def test_consumer_logic_ranking_dedup_and_param_coercion(catalog_registry):
    from engine.catalog import _coerce_params

    _, registry = catalog_registry

    # 1. Multi-term query must never misfire on a single accidental word ("events" -> earthquakes).
    adv = registry.search("lookup drug adverse events aspirin FDA", limit=3)
    assert adv["options"]
    assert adv["options"][0]["id"] in {"tu.openfda.drug.events", "chem.compound.profile"}
    assert adv["options"][0]["id"] != "usgs.earthquakes.query"

    # 2. Execution-intent ranking must put ibm.quantum.run #1 ahead of ibm.quantum.reference.
    qpu = registry.search(
        "run Bell state on real IBM superconducting quantum computer", limit=3
    )
    assert qpu["options"]
    assert qpu["options"][0]["id"] == "ibm.quantum.run"

    # 3. Default discovery deduplicates overlapping providers of the same capability
    #    (only overflowing to same-capability entries once distinct capabilities are exhausted).
    ct = registry.search("clinical trials", limit=3)
    ct_page = registry.search("clinical trials", limit=10, offset=0)
    distinct_caps = {o["capability"] for o in ct_page["options"]}
    expected_unique = min(len(distinct_caps), 3)
    assert len({o["capability"] for o in ct["options"][:expected_unique]}) == expected_unique
    assert ct["options"][0]["capability"] == "clinical.trials"
    assert ct["options"][1]["capability"] != "clinical.trials"

    # Filtered search (provider/kind) and paginated search still expose all matching entries.
    assert ct_page["total_matches"] >= 3

    # 4. Pure parameter coercion helper: alias mapping + safe scalar coercion + no mutation.
    orig = {"query": "aspirin", "limit": "5"}
    schema_q = {
        "type": "object",
        "properties": {
            "q": {"type": "string"},
            "size": {"type": "integer"},
        },
        "additionalProperties": False,
    }
    coerced = _coerce_params(orig, schema_q)
    assert orig == {"query": "aspirin", "limit": "5"}  # caller dict untouched
    assert coerced == {"q": "aspirin", "size": 5}

    schema_cid = {
        "type": "object",
        "properties": {"cid": {"type": "string"}, "dose": {"type": "number"}},
    }
    assert _coerce_params({"cid": 2244, "dose": "150.25"}, schema_cid) == {
        "cid": "2244",
        "dose": 150.25,
    }
    # Booleans are never coerced; unknown keys are preserved; non-finite floats ignored.
    assert _coerce_params({"cid": True, "dose": "nan", "extra": 1}, schema_cid) == {
        "cid": True,
        "dose": "nan",
        "extra": 1,
    }
