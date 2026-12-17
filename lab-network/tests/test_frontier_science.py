"""Offline unit and integration tests for FrontierScienceAdapter and verify_receipt."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from urllib.parse import parse_qs

import httpx
import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.adapters import frontier_science as fs
from engine.catalog import ExecutionContext
from engine.verify_receipt import (
    SCHEMA_VERSION,
    build_receipt,
    canonical_json,
    sha256_canonical,
    verify_receipt,
)

EXPECTED_ENDPOINTS = {
    "gaia.tap.query": ("astro.gaia", "free", 0),
    "mast.archive.search": ("astro.mast", "free", 0),
    "irsa.wise.query": ("astro.wise", "free", 0),
    "jpl.horizons.ephemeris": ("astro.ephemeris", "free", 0),
    "mpc.neocp.list": ("astro.neocp", "free", 0),
    "nist.asd.lines": ("spectroscopy.lines", "free", 0),
    "astro.falsify.target": ("astro.falsify", "free", 0),
    "usgs.lidar.search": ("earth.lidar", "free", 0),
    "osm.overpass.exclude": ("earth.exclusion", "free", 0),
    "earth.archaeology.screen": ("earth.archaeology", "free", 0),
    "ncbi.geo.search": ("bio.geo", "free", 0),
    "openalex.works.search": ("literature.audit", "free", 0),
    "gtdb.taxon.lookup": ("bio.taxonomy", "free", 0),
    "itelescope.observe.quote": ("astro.observe", "quote", 0),
    "simbad.object.resolve": ("astro.simbad", "free", 0),
    "vizier.catalog.query": ("astro.vizier", "free", 0),
    "astro.fits.reduce": ("astro.fits", "free", 0),
    "chembl.bioassay.search": ("chem.bioassay", "free", 0),
}


@pytest.fixture(autouse=True)
def block_real_network(monkeypatch):
    def unexpected(*_args, **_kwargs):
        pytest.fail("Test attempted a real external network call")

    monkeypatch.setattr("socket.create_connection", unexpected)
    monkeypatch.setattr("socket.getaddrinfo", unexpected)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", unexpected)


def ctx(endpoint: str, billing_mode: str = "live") -> ExecutionContext:
    return ExecutionContext("org_test", "call_test", endpoint, billing_mode=billing_mode)


def make_adapter(handler) -> fs.FrontierScienceAdapter:
    return fs.FrontierScienceAdapter(transport=httpx.MockTransport(handler))


def test_catalog_conformance_and_schemas():
    adapter = fs.FrontierScienceAdapter()
    assert adapter.id == "frontier_science"
    entries = adapter.catalog_entries()
    by_id = {item["id"]: item for item in entries}
    assert set(by_id) == set(EXPECTED_ENDPOINTS)

    for eid, (capability, mode, price) in EXPECTED_ENDPOINTS.items():
        item = by_id[eid]
        assert item["capability"] == capability
        assert item["mode"] == mode
        assert item["price_micro"] == price
        Draft202012Validator.check_schema(item["input_schema"])
        Draft202012Validator.check_schema(item["output_schema"])
        assert "upstream_url" in item["metadata"]


def test_input_validation_and_error_handling():
    def failing_handler(request: httpx.Request) -> httpx.Response:
        if "gaia" in str(request.url):
            return httpx.Response(503, text="Service Unavailable")
        raise httpx.ConnectError("offline")

    adapter = make_adapter(failing_handler)

    # Endpoint context mismatch
    res = adapter.execute(
        "gaia.tap.query", {"ra": 10.0, "dec": 20.0}, ctx("mast.archive.search")
    )
    assert res.state == "failed"
    assert res.payload["error"] == "endpoint_context_mismatch"

    # Invalid input (missing required fields / out of range)
    res = adapter.execute("gaia.tap.query", {"ra": 999.0, "dec": 0.0}, ctx("gaia.tap.query"))
    assert res.state == "failed"
    assert res.payload["error"] == "invalid_science_input"

    # NaN rejected
    res = adapter.execute(
        "gaia.tap.query", {"ra": float("nan"), "dec": 0.0}, ctx("gaia.tap.query")
    )
    assert res.state == "failed"
    assert res.payload["error"] == "invalid_science_input"

    # HTTP 503
    res = adapter.execute("gaia.tap.query", {"ra": 10.0, "dec": 20.0}, ctx("gaia.tap.query"))
    assert res.state == "failed"
    assert res.payload == {"error": "upstream_http_error", "status": 503}

    # Connection error
    res = adapter.execute("mpc.neocp.list", {}, ctx("mpc.neocp.list"))
    assert res.state == "failed"
    assert res.payload == {"error": "upstream_unavailable"}


def test_gaia_tap_cone_and_source_id():
    seen_queries = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/tap-server/tap/sync")
        assert "Toorus/" in request.headers["User-Agent"]
        query = request.url.params["QUERY"]
        seen_queries.append(query)
        payload = {
            "metadata": [
                {"name": "source_id"},
                {"name": "ra"},
                {"name": "dec"},
                {"name": "parallax"},
                {"name": "phot_g_mean_mag"},
                {"name": "ruwe"},
                {"name": "radial_velocity"},
                {"name": "separation_deg"},
            ],
            "data": [
                [5853498713190525696, 217.4289, -62.6795, 768.0665, 8.98, 1.04, -22.4, 0.0005],
                [5853498713190525697, 217.4301, -62.6800, None, 15.2, 1.12, float("nan"), 0.0012],
            ],
        }
        return httpx.Response(
            200,
            content=json.dumps(payload, allow_nan=True).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )

    adapter = make_adapter(handler)
    res = adapter.execute(
        "gaia.tap.query",
        {"ra": 217.4289, "dec": -62.6795, "radius_arcsec": 15.0, "limit": 5},
        ctx("gaia.tap.query"),
    )
    assert res.state == "completed"
    assert res.payload["count"] == 2
    assert res.payload["stars"][0]["source_id"] == "5853498713190525696"
    assert res.payload["stars"][0]["separation_arcsec"] == pytest.approx(1.8, abs=1e-3)
    assert res.payload["stars"][1]["radial_velocity"] is None
    assert "gaiadr3.gaia_source" in seen_queries[0]

    # Source ID + DR4
    res2 = adapter.execute(
        "gaia.tap.query",
        {"source_id": "5853498713190525696", "release": "dr4"},
        ctx("gaia.tap.query"),
    )
    assert res2.state == "completed"
    assert "gaiadr4.gaia_source" in seen_queries[1]
    assert "source_id = 5853498713190525696" in seen_queries[1]


def test_mast_archive_search():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        form = parse_qs(request.content.decode("utf-8"))
        req_obj = json.loads(form["request"][0])
        assert req_obj["service"] == "Mast.Caom.Filtered.Position"
        assert req_obj["params"]["filters"][0]["values"] == ["JWST"]
        return httpx.Response(
            200,
            json={
                "status": "COMPLETE",
                "data": [
                    {
                        "obs_id": "jw02731-o001_t017_nircam_clear-f090w",
                        "obs_collection": "JWST",
                        "instrument_name": "NIRCAM/IMAGE",
                        "filters": "F090W",
                        "target_name": "NGC-3324",
                        "dataproduct_type": "image",
                        "t_exptime": 1245.5,
                        "s_ra": 159.25,
                        "s_dec": -58.62,
                        "dataURL": "mast:JWST/product/jw02731_i2d.fits",
                    },
                    {
                        "obs_id": "hst_ignored",
                        "obs_collection": "HST",
                        "instrument_name": "WFC3",
                    },
                ],
            },
        )

    adapter = make_adapter(handler)
    res = adapter.execute(
        "mast.archive.search",
        {"ra": 159.25, "dec": -58.62, "radius_deg": 0.02, "obs_collection": "JWST"},
        ctx("mast.archive.search"),
    )
    assert res.state == "completed"
    assert res.payload["count"] == 1
    assert res.payload["observations"][0]["obs_collection"] == "JWST"
    assert res.payload["observations"][0]["filters"] == "F090W"


def test_irsa_wise_query_and_excess_detection():
    def handler(request: httpx.Request) -> httpx.Response:
        assert "allwise_p3as_psd" in request.url.params["QUERY"]
        return httpx.Response(
            200,
            json={
                "metadata": [
                    {"name": "designation"},
                    {"name": "ra"},
                    {"name": "dec"},
                    {"name": "w1mpro"},
                    {"name": "w2mpro"},
                    {"name": "w3mpro"},
                    {"name": "w4mpro"},
                ],
                "data": [
                    ["J123456.78+123456.7", 188.7366, 12.5824, 13.5, 12.4, 9.8, 7.2],
                    ["J123457.00+123458.0", 188.7375, 12.5828, 14.0, 13.9, 13.5, 13.1],
                ],
            },
        )

    adapter = make_adapter(handler)
    res = adapter.execute(
        "irsa.wise.query",
        {"ra": 188.7366, "dec": 12.5824, "radius_arcsec": 12.0},
        ctx("irsa.wise.query"),
    )
    assert res.state == "completed"
    assert res.payload["count"] == 2
    assert res.payload["any_mid_ir_excess"] is True
    assert res.payload["sources"][0]["mid_ir_excess"] is True
    assert res.payload["sources"][0]["w1_minus_w2"] == pytest.approx(1.1)
    assert res.payload["sources"][1]["mid_ir_excess"] is False


def test_jpl_horizons_ephemeris():
    horizons_text = (
        "Revised: Apr 12, 2026                99942 Apophis / (Sun)               2099942\n"
        "Target body name: 99942 Apophis (2004 MN4)        {source: JPL#216}\n"
        "$$SOE\n"
        " 2029-Apr-13 00:00     09 18 44.12 +14 22 10.5   3.45   0.000254\n"
        " 2029-Apr-14 00:00     11 02 18.40 +18 05 33.1   4.12   0.000310\n"
        "$$EOE\n"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["COMMAND"] == "'99942'"
        return httpx.Response(
            200,
            json={
                "signature": {"source": "NASA/JPL Horizons API", "version": "1.2"},
                "result": horizons_text,
            },
        )

    adapter = make_adapter(handler)
    res = adapter.execute(
        "jpl.horizons.ephemeris",
        {
            "command": "99942",
            "start_time": "2029-04-13",
            "stop_time": "2029-04-14",
            "step_size": "1 d",
        },
        ctx("jpl.horizons.ephemeris"),
    )
    assert res.state == "completed"
    assert res.payload["target_body"].startswith("99942 Apophis")
    assert res.payload["ephemeris_count"] == 2
    assert res.payload["ephemeris"][0]["epoch_utc"] == "2029-Apr-13 00:00"


def test_mpc_neocp_parsing_and_filtering():
    neocp_sample = (
        "P11xYz9  99 2026 12 17.2   12.0000  +12.3456 18.5 Updated Dec. 17.25 UT        6 0.12 20.1   0.04\n"
        "C99AbC1  45 2026 12 16.8    6.5000  -24.1000 21.4 Added Dec. 16.90 UT          4 0.08 23.5   0.30\n"
        "A10Def2  88 2026 12 17.1   18.2500   +5.5000 19.2 Updated Dec. 17.20 UT        9 0.45 21.0   0.02"
    )

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=neocp_sample)

    adapter = make_adapter(handler)
    res = adapter.execute(
        "mpc.neocp.list",
        {"max_vmag": 20.0, "min_score": 80},
        ctx("mpc.neocp.list"),
    )
    assert res.state == "completed"
    assert res.payload["total_parsed"] == 3
    assert res.payload["count"] == 2
    first = res.payload["objects"][0]
    assert first["temp_desig"] == "P11xYz9"
    assert first["score"] == 99
    assert first["ra_deg"] == pytest.approx(180.0)
    assert first["dec_deg"] == pytest.approx(12.3456)
    assert first["vmag"] == pytest.approx(18.5)
    assert first["n_obs"] == 6
    assert first["arc_days"] == pytest.approx(0.12)
    assert first["not_seen_days"] == pytest.approx(0.04)


def test_nist_asd_lines_parsing():
    tsv = (
        'element\tsp_num\tobs_wl_air(nm)\tritz_wl_air(nm)\tintens\tAki(s^-1)\n'
        '="H"\t="1"\t="656.279"\t="656.280"\t="500"\t="4.41e+07"\n'
        '="N"\t="2"\t="658.345"\t="658.345"\t="100"\t="2.91e-03"\n'
    )

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["format"] == "3"
        return httpx.Response(200, text=tsv)

    adapter = make_adapter(handler)
    res = adapter.execute(
        "nist.asd.lines",
        {"wavelength_nm": 656.3, "tolerance_nm": 0.5},
        ctx("nist.asd.lines"),
    )
    assert res.state == "completed"
    assert res.payload["known_line_match"] is True
    assert res.payload["count"] == 1
    assert res.payload["lines"][0]["species"] == "H 1"
    assert res.payload["lines"][0]["observed_wavelength_nm"] == pytest.approx(656.279)


def test_astro_falsify_target_clean_and_contaminated_with_receipt_replay():
    def clean_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "gea.esac.esa.int" in url:
            return httpx.Response(
                200,
                json={
                    "metadata": [
                        {"name": "source_id"},
                        {"name": "ra"},
                        {"name": "dec"},
                        {"name": "parallax"},
                        {"name": "phot_g_mean_mag"},
                        {"name": "ruwe"},
                        {"name": "radial_velocity"},
                    ],
                    "data": [[111222333, 150.0, 2.0, 0.5, 17.5, 1.02, None]],
                },
            )
        if "irsa.ipac.caltech.edu" in url:
            return httpx.Response(
                200,
                json={
                    "metadata": [
                        {"name": "designation"},
                        {"name": "ra"},
                        {"name": "dec"},
                        {"name": "w1mpro"},
                        {"name": "w2mpro"},
                        {"name": "w3mpro"},
                        {"name": "w4mpro"},
                    ],
                    "data": [["J100000+020000", 150.0, 2.0, 15.1, 15.0, 14.8, 14.5]],
                },
            )
        if "mast.stsci.edu" in url:
            return httpx.Response(
                200,
                json={"status": "COMPLETE", "data": [{"obs_id": "tess_s01", "obs_collection": "TESS"}]},
            )
        if "physics.nist.gov" in url:
            return httpx.Response(200, text="element\tsp_num\tobs_wl_air(nm)\n")
        raise AssertionError(f"Unexpected URL: {url}")

    adapter = make_adapter(clean_handler)
    params = {"ra": 150.0, "dec": 2.0, "radius_arcsec": 10.0, "wavelength_nm": 512.34}
    res = adapter.execute("astro.falsify.target", params, ctx("astro.falsify.target"))
    assert res.state == "completed"
    payload = res.payload
    assert payload["falsification_verdict"] == "survived_archive_falsification"
    assert payload["checks_passed"] == 4
    receipt = payload["empirical_receipt"]
    assert receipt["schema_version"] == SCHEMA_VERSION

    # Verify receipt offline AND with live replay against the same deterministic adapter
    verified = verify_receipt(
        receipt,
        live_replay=lambda ep, inp: adapter.execute(ep, inp, ctx(ep)),
    )
    assert verified["verified"] is True
    assert verified["integrity_ok"] is True
    assert verified["replay_status"] == "matched"
    assert verified["negative_controls"] == {"total": 4, "passed": 4, "failed": 0}

    # Contaminated case: high RUWE + WISE excess + NIST atomic line match
    def contaminated_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "gea.esac.esa.int" in url:
            return httpx.Response(
                200,
                json={
                    "metadata": [
                        {"name": "source_id"},
                        {"name": "ra"},
                        {"name": "dec"},
                        {"name": "parallax"},
                        {"name": "phot_g_mean_mag"},
                        {"name": "ruwe"},
                        {"name": "radial_velocity"},
                    ],
                    "data": [[999888, 150.0, 2.0, 1.2, 10.5, 3.8, 15.0]],
                },
            )
        if "irsa.ipac.caltech.edu" in url:
            return httpx.Response(
                200,
                json={
                    "metadata": [
                        {"name": "designation"},
                        {"name": "ra"},
                        {"name": "dec"},
                        {"name": "w1mpro"},
                        {"name": "w2mpro"},
                        {"name": "w3mpro"},
                        {"name": "w4mpro"},
                    ],
                    "data": [["J100000+020000", 150.0, 2.0, 12.0, 10.8, 8.2, 5.1]],
                },
            )
        if "mast.stsci.edu" in url:
            return httpx.Response(200, json={"status": "COMPLETE", "data": []})
        if "physics.nist.gov" in url:
            return httpx.Response(
                200,
                text='element\tsp_num\tobs_wl_air(nm)\n="H"\t="1"\t="656.28"\n',
            )
        raise AssertionError(f"Unexpected URL: {url}")

    bad_adapter = make_adapter(contaminated_handler)
    bad_res = bad_adapter.execute(
        "astro.falsify.target",
        {"ra": 150.0, "dec": 2.0, "wavelength_nm": 656.28},
        ctx("astro.falsify.target"),
    )
    assert bad_res.state == "completed"
    assert bad_res.payload["falsification_verdict"] == "falsified_known_contaminant"
    assert "gaia_high_ruwe_binary_or_blend" in bad_res.payload["flags"]
    assert "wise_mid_ir_excess_detected" in bad_res.payload["flags"]
    assert "nist_known_atomic_line_match" in bad_res.payload["flags"]
    bad_check = verify_receipt(bad_res.payload["empirical_receipt"])
    assert bad_check["integrity_ok"] is True
    assert bad_check["negative_controls"]["failed"] == 3


def test_usgs_lidar_osm_exclude_and_archaeology_screen():
    def clear_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "tnmaccess.nationalmap.gov" in url:
            return httpx.Response(
                200,
                json={
                    "total": 1,
                    "items": [
                        {
                            "title": "USGS 1 Meter 13 x50y400 2023",
                            "sourceId": "tile-1",
                            "downloadURL": "https://prd-tnm.s3.amazonaws.com/tile-1.tif",
                            "publicationDate": "2024-03-15",
                            "format": "GeoTIFF",
                            "sizeInBytes": 54321098,
                        }
                    ],
                },
            )
        if "overpass-api.de" in url:
            return httpx.Response(200, json={"elements": []})
        raise AssertionError(f"Unexpected URL: {url}")

    adapter = make_adapter(clear_handler)
    lidar_res = adapter.execute(
        "usgs.lidar.search", {"lat": 36.1, "lon": -107.9, "radius_km": 1.5}, ctx("usgs.lidar.search")
    )
    assert lidar_res.state == "completed"
    assert lidar_res.payload["count"] == 1
    assert lidar_res.payload["products"][0]["resolution"] == "1m"

    osm_res = adapter.execute(
        "osm.overpass.exclude", {"lat": 36.1, "lon": -107.9, "radius_m": 300}, ctx("osm.overpass.exclude")
    )
    assert osm_res.state == "completed"
    assert osm_res.payload["clear_of_modern_structures"] is True
    assert osm_res.payload["modern_feature_count"] == 0

    screen_res = adapter.execute(
        "earth.archaeology.screen",
        {"lat": 36.1, "lon": -107.9, "radius_km": 1.5, "exclusion_radius_m": 300},
        ctx("earth.archaeology.screen"),
    )
    assert screen_res.state == "completed"
    assert screen_res.payload["verdict"] == "candidate_clear_with_lidar"
    assert screen_res.payload["clear_of_modern_structures"] is True
    assert screen_res.payload["lidar_tile_count"] == 1
    verified = verify_receipt(
        screen_res.payload["empirical_receipt"],
        live_replay=lambda ep, inp: adapter.execute(ep, inp, ctx(ep)),
    )
    assert verified["verified"] is True
    assert verified["replay_status"] == "matched"

    # Now with modern buildings + powerlines -> excluded
    def modern_handler(request: httpx.Request) -> httpx.Response:
        if "tnmaccess.nationalmap.gov" in str(request.url):
            return httpx.Response(200, json={"total": 0, "items": []})
        return httpx.Response(
            200,
            json={
                "elements": [
                    {
                        "type": "way",
                        "id": 101,
                        "tags": {"building": "warehouse", "name": "Modern Barn"},
                        "center": {"lat": 36.1, "lon": -107.9},
                    },
                    {
                        "type": "way",
                        "id": 102,
                        "tags": {"power": "line"},
                        "center": {"lat": 36.101, "lon": -107.901},
                    },
                ]
            },
        )

    modern_adapter = make_adapter(modern_handler)
    excluded = modern_adapter.execute(
        "earth.archaeology.screen",
        {"lat": 36.1, "lon": -107.9},
        ctx("earth.archaeology.screen"),
    )
    assert excluded.state == "completed"
    assert excluded.payload["verdict"] == "excluded_modern_structures"
    assert excluded.payload["clear_of_modern_structures"] is False
    assert excluded.payload["modern_feature_count"] == 2
    assert excluded.payload["category_counts"]["buildings"] == 1
    assert excluded.payload["category_counts"]["powerlines"] == 1


def test_ncbi_geo_search():
    def handler(request: httpx.Request) -> httpx.Response:
        if "esearch.fcgi" in str(request.url):
            assert request.url.params["db"] == "gds"
            assert request.url.params["term"] == "GSE147507[Accession]"
            return httpx.Response(
                200,
                json={"esearchresult": {"count": "1", "idlist": ["200147507"]}},
            )
        if "esummary.fcgi" in str(request.url):
            assert request.url.params["id"] == "200147507"
            return httpx.Response(
                200,
                json={
                    "result": {
                        "uids": ["200147507"],
                        "200147507": {
                            "accession": "GSE147507",
                            "title": "Transcriptional response to SARS-CoV-2 infection",
                            "taxon": "Homo sapiens",
                            "n_samples": 110,
                            "gpl": "18573;28369",
                            "summary": "RNA-seq profiling of human airway cells.",
                            "ftplink": "ftp://ftp.ncbi.nlm.nih.gov/geo/series/GSE147nnn/GSE147507/",
                            "pdat": "2020/03/24",
                        },
                    }
                },
            )
        raise AssertionError(f"Unexpected URL: {request.url}")

    adapter = make_adapter(handler)
    res = adapter.execute("ncbi.geo.search", {"accession": "GSE147507"}, ctx("ncbi.geo.search"))
    assert res.state == "completed"
    assert res.payload["count"] == 1
    ds = res.payload["datasets"][0]
    assert ds["accession"] == "GSE147507"
    assert ds["organism"] == "Homo sapiens"
    assert ds["sample_count"] == 110
    assert ds["ftp_link"].startswith("ftp://")


def test_openalex_works_search():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["filter"] == "doi:https://doi.org/10.1038/s41586-023-00001-x"
        return httpx.Response(
            200,
            json={
                "meta": {"count": 1},
                "results": [
                    {
                        "id": "https://openalex.org/W123456",
                        "doi": "https://doi.org/10.1038/s41586-023-00001-x",
                        "display_name": "Room-temperature superconductivity claim",
                        "publication_year": 2023,
                        "cited_by_count": 215,
                        "is_retracted": True,
                        "best_oa_location": {"pdf_url": "https://example.org/paper.pdf"},
                        "datasets": ["https://openalex.org/W999999"],
                    }
                ],
            },
        )

    adapter = make_adapter(handler)
    res = adapter.execute(
        "openalex.works.search",
        {"doi": "https://doi.org/10.1038/s41586-023-00001-x"},
        ctx("openalex.works.search"),
    )
    assert res.state == "completed"
    assert res.payload["count"] == 1
    assert res.payload["any_retracted"] is True
    work = res.payload["works"][0]
    assert work["is_retracted"] is True
    assert work["open_access_pdf_url"] == "https://example.org/paper.pdf"
    assert work["datasets"] == ["https://openalex.org/W999999"]


def test_gtdb_taxon_lookup_known_and_novel():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.params["search"] == "Pelagibacter":
            return httpx.Response(
                200,
                json={
                    "totalRows": 1,
                    "rows": [
                        {
                            "gid": "RS_GCF_000012345.1",
                            "ncbiOrgName": "Candidatus Pelagibacter ubique",
                            "gtdbDomain": "d__Bacteria",
                            "gtdbPhylum": "p__Pseudomonadota",
                            "gtdbClass": "c__Alphaproteobacteria",
                            "gtdbOrder": "o__Pelagibacterales",
                            "gtdbFamily": "f__Pelagibacteraceae",
                            "gtdbGenus": "g__Pelagibacter",
                            "gtdbSpecies": "s__Pelagibacter ubique",
                            "gtdbRep": True,
                        }
                    ],
                },
            )
        return httpx.Response(200, json={"totalRows": 0, "rows": []})

    adapter = make_adapter(handler)
    known = adapter.execute("gtdb.taxon.lookup", {"query": "Pelagibacter"}, ctx("gtdb.taxon.lookup"))
    assert known.state == "completed"
    assert known.payload["candidate_novel_taxon"] is False
    assert known.payload["taxa"][0]["species"] == "s__Pelagibacter ubique"

    novel = adapter.execute("gtdb.taxon.lookup", {"query": "Xenobacterium_xyz99"}, ctx("gtdb.taxon.lookup"))
    assert novel.state == "completed"
    assert novel.payload["candidate_novel_taxon"] is True
    assert novel.payload["count"] == 0


def test_itelescope_observe_quote_and_injectable_fetcher_and_client():
    # Pure computation, no network needed
    adapter = fs.FrontierScienceAdapter()
    north = adapter.execute(
        "itelescope.observe.quote",
        {
            "ra": 180.0,
            "dec": 35.0,
            "vmag": 19.2,
            "exposure_sec": 300,
            "n_exposures": 4,
            "obs_utc": "2026-12-09T03:00:00Z",
        },
        ctx("itelescope.observe.quote"),
    )
    assert north.state == "completed"
    assert north.payload["recommended_site"] == "new_mexico"
    assert north.payload["observable"] is True
    assert 15.0 <= north.payload["estimated_usd"] <= 45.0
    assert "moon_phase_note" in north.payload
    assert "altitude_note" in north.payload

    south = adapter.execute(
        "itelescope.observe.quote",
        {"ra": 100.0, "dec": -45.0, "vmag": 11.5, "exposure_sec": 120},
        ctx("itelescope.observe.quote"),
    )
    assert south.state == "completed"
    assert south.payload["recommended_site"] == "siding_spring"
    assert south.payload["recommended_exposure_sec"] == 60.0
    assert 15.0 <= south.payload["estimated_usd"] <= 45.0

    # Test fetcher injection
    def custom_fetcher(method, url, **_kwargs):
        assert method == "GET"
        assert "gtdb" in url
        return {"totalRows": 0, "rows": []}

    fetch_adapter = fs.FrontierScienceAdapter(fetcher=custom_fetcher)
    res_f = fetch_adapter.execute("gtdb.taxon.lookup", {"query": "NovelClade"}, ctx("gtdb.taxon.lookup"))
    assert res_f.state == "completed"
    assert res_f.payload["candidate_novel_taxon"] is True

    # Test http_client injection
    client = httpx.Client(
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(200, json={"totalRows": 0, "rows": []})
        )
    )
    try:
        client_adapter = fs.FrontierScienceAdapter(http_client=client)
        res_c = client_adapter.execute(
            "gtdb.taxon.lookup", {"query": "ClientInjected"}, ctx("gtdb.taxon.lookup")
        )
        assert res_c.state == "completed"
        assert res_c.payload["count"] == 0
    finally:
        client.close()


def test_verify_receipt_integrity_tampering_and_replay():
    assert canonical_json({"b": 1, "a": 2}) == '{"a":2,"b":1}'
    assert sha256_canonical({"b": 1, "a": 2}) == sha256_canonical({"a": 2, "b": 1})

    inputs = {"ra": 120.5, "dec": -15.2, "radius_arcsec": 10.0}
    outputs = {"verdict": "survived_archive_falsification", "gaia_count": 0}
    receipt = build_receipt(
        "astro.falsify.target",
        "Check target against Gaia + WISE + MAST",
        inputs,
        outputs,
        provider_refs=[{"provider": "ESA Gaia Archive", "url": fs.GAIA_TAP_URL}],
        negative_controls=[{"name": "gaia_astrometry_clean", "passed": True}],
        evidence_kind="archive",
    )

    # 1. Valid receipt passes
    ok = verify_receipt(receipt)
    assert ok["verified"] is True
    assert ok["integrity_ok"] is True
    assert ok["replay_status"] == "not_run"
    assert ok["receipt_sha256"] == receipt["receipt_sha256"]
    assert ok["claim_scope"] == "Check target against Gaia + WISE + MAST"
    assert "verified" in ok["claim_boundary"]
    assert "unestablished" in ok["claim_boundary"]

    # 2. Tampered output fails integrity
    tampered_out = copy.deepcopy(receipt)
    tampered_out["outputs"]["gaia_count"] = 99
    res_out = verify_receipt(tampered_out)
    assert res_out["verified"] is False
    assert res_out["integrity_ok"] is False
    checks_out = {c["name"]: c["passed"] for c in res_out["checks"]}
    assert checks_out["output_sha256"] is False
    assert checks_out["receipt_sha256"] is False
    assert checks_out["input_sha256"] is True

    # 3. Tampered input fails integrity
    tampered_in = copy.deepcopy(receipt)
    tampered_in["inputs"]["ra"] = 121.0
    res_in = verify_receipt(tampered_in)
    assert res_in["verified"] is False
    assert res_in["integrity_ok"] is False
    checks_in = {c["name"]: c["passed"] for c in res_in["checks"]}
    assert checks_in["input_sha256"] is False
    assert checks_in["receipt_sha256"] is False
    assert checks_in["output_sha256"] is True

    # 4. Tampered metadata fails receipt_sha256
    tampered_meta = copy.deepcopy(receipt)
    tampered_meta["claim_scope"] = "Proven extraterrestrial discovery"
    res_meta = verify_receipt(tampered_meta)
    assert res_meta["verified"] is False
    assert res_meta["integrity_ok"] is False

    # 5. Live replay matched (0-arg, 1-arg, 2-arg)
    for replay_fn in (
        lambda: copy.deepcopy(outputs),
        lambda _r: copy.deepcopy(outputs),
        lambda _ep, _inp: copy.deepcopy(outputs),
    ):
        matched = verify_receipt(receipt, live_replay=replay_fn)
        assert matched["verified"] is True
        assert matched["integrity_ok"] is True
        assert matched["replay_status"] == "matched"

    # 6. Live replay drift detected
    drifted = verify_receipt(
        receipt,
        live_replay=lambda _ep, _inp: {
            "verdict": "falsified_known_contaminant",
            "gaia_count": 2,
        },
    )
    assert drifted["verified"] is False
    assert drifted["integrity_ok"] is True
    assert drifted["replay_status"] == "drifted"
    replay_check = next(c for c in drifted["checks"] if c["name"] == "live_replay")
    assert replay_check["diff"]["changed_keys"] == ["gaia_count", "verdict"]

    # 7. Live replay error handled cleanly
    errored = verify_receipt(
        receipt,
        live_replay=lambda _ep, _inp: (_ for _ in ()).throw(RuntimeError("upstream timeout")),
    )
    assert errored["verified"] is False
    assert errored["replay_status"] == "error"

    # 8. Invalid schema version fails
    bad_schema = copy.deepcopy(receipt)
    bad_schema["schema_version"] = "wrong.v0"
    res_schema = verify_receipt(bad_schema)
    assert res_schema["verified"] is False
    assert res_schema["integrity_ok"] is False


def test_server_guest_verify_skills_and_cli_integration(tmp_path, monkeypatch, capsys):
    from engine import cli
    from engine.config import Settings
    from engine.server import create_app
    from starlette.testclient import TestClient

    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.delenv("TOORUS_TOKEN", raising=False)
    monkeypatch.delenv("TOORUS_URL", raising=False)

    settings = Settings(
        data_dir=tmp_path / "data",
        public_origin="https://api.toorus.test",
        billing_mode="test",
        master_key="m" * 32,
        admin_token="a" * 32,
    )
    app = create_app(settings=settings)
    assert len(app.state.registry.entries) >= 155
    for eid in (
        "gaia.tap.query",
        "toorus.astro.falsify",
        "toorus.earth.archaeology",
        "toorus.bio.geo",
        "toorus.literature.audit",
        "itelescope.observe.quote",
    ):
        assert eid in app.state.registry.entries

    with TestClient(app) as client:
        # 1. Instant $0 guest session
        g = client.post("/orgs/guest", json={})
        assert g.status_code == 200
        guest = g.json()
        assert guest["guest"] is True
        assert guest["balance_micro"] == 0
        assert guest["token"]

        # 2. Verify valid and tampered receipts via POST /verify
        receipt = build_receipt(
            endpoint_id="astro.falsify.target",
            claim_scope="Archive falsification check",
            inputs={"ra": 150.0, "dec": 2.0},
            outputs={"verdict": "survived_archive_falsification"},
            negative_controls=[{"name": "gaia_ruwe", "passed": True, "detail": "ok"}],
        )
        v_raw = client.post("/verify", json=receipt)
        assert v_raw.status_code == 200
        assert v_raw.json()["verified"] is True

        v_wrapped = client.post("/verify", json={"receipt": receipt})
        assert v_wrapped.status_code == 200
        assert v_wrapped.json()["verified"] is True

        tampered = copy.deepcopy(receipt)
        tampered["outputs"]["verdict"] = "tampered"
        v_bad = client.post("/verify", json=tampered)
        assert v_bad.status_code == 200
        assert v_bad.json()["verified"] is False

        # 3. Packaged viral skills served directly
        for slug in ("audit-paper", "hunt-empirical", "measure-live"):
            sk = client.get(f"/skills/{slug}/SKILL.md")
            assert sk.status_code == 200
            assert "toorus" in sk.text.lower()

        # 4. CLI login --guest and CLI verify (server + offline)
        class _Borrow:
            def __enter__(self):
                return client

            def __exit__(self, *exc):
                return False

        def factory(**kwargs):
            return _Borrow()

        assert cli.main(["--json", "login", "--guest"], client_factory=factory) == 0
        login_out = json.loads(capsys.readouterr().out)
        assert login_out["guest"] is True

        rfile = tmp_path / "receipt.json"
        rfile.write_text(json.dumps(receipt), encoding="utf-8")
        assert (
            cli.main(["--json", "verify", str(rfile)], client_factory=factory) == 0
        )
        ver_out = json.loads(capsys.readouterr().out)
        assert ver_out["verified"] is True

        assert (
            cli.main(
                ["--json", "verify", "--offline", str(rfile)], client_factory=factory
            )
            == 0
        )
        ver_off = json.loads(capsys.readouterr().out)
        assert ver_off["verified"] is True


def _synthetic_fits(nx: int = 16, ny: int = 16) -> bytes:
    import struct

    cards = [
        "SIMPLE  =                    T / Standard FITS",
        "BITPIX  =                  -32 / IEEE float",
        "NAXIS   =                    2 / 2D image",
        f"NAXIS1  = {nx:20d}",
        f"NAXIS2  = {ny:20d}",
        "OBJECT  = 'TEST_STAR'          / Target",
        "TELESCOP= 'LCO 1m'             / Telescope",
        "EXPTIME =                 60.0 / Exposure seconds",
        "END",
    ]
    header = "".join(c.ljust(80) for c in cards).encode("ascii")
    header += b" " * ((2880 - len(header) % 2880) % 2880)

    pixels = []
    for y in range(ny):
        for x in range(nx):
            base = 100.0 + ((x + y) % 3) * 1.5
            if x == 8 and y == 7:
                base += 250.0
            pixels.append(base)
    data = struct.pack(">" + "f" * len(pixels), *pixels)
    data += b"\x00" * ((2880 - len(data) % 2880) % 2880)
    return header + data


def test_dark_archives_fits_reducer_and_quantum_summary():
    from engine.adapters.labs_and_hardware import _quantum_summary

    fits_blob = _synthetic_fits()

    def fake_fetch(method, url, **kwargs):
        if "simbad.cfa.harvard.edu" in url:
            return {
                "metadata": [
                    {"name": "main_id"},
                    {"name": "ra"},
                    {"name": "dec"},
                    {"name": "otype_txt"},
                    {"name": "sp_type"},
                    {"name": "rvz_radvel"},
                    {"name": "nbref"},
                    {"name": "sep_deg"},
                ],
                "data": [["V* Cyg X-1", 299.59, 35.20, "HMXB", "O9.7Iab", -5.1, 4200, 0.0002]],
            }
        if "vizier.cfa.harvard.edu" in url:
            return (
                "# VizieR mock\n"
                "RAJ2000\tDEJ2000\tJmag\n"
                "deg\tdeg\tmag\n"
                "-------\t-------\t----\n"
                "299.5903\t35.2016\t6.87\n"
            )
        if "archive.lco.global" in url:
            return fits_blob
        if "ebi.ac.uk/chembl" in url:
            return {
                "page_meta": {"total_count": 2},
                "activities": [
                    {
                        "molecule_chembl_id": "CHEMBL1",
                        "target_chembl_id": "CHEMBL203",
                        "target_pref_name": "EGFR",
                        "standard_type": "IC50",
                        "standard_relation": "=",
                        "standard_value": "12.5",
                        "standard_units": "nM",
                        "pchembl_value": "7.90",
                        "assay_chembl_id": "CHEMBL100",
                        "document_chembl_id": "CHEMBL200",
                    },
                    {
                        "molecule_chembl_id": "CHEMBL2",
                        "target_chembl_id": "CHEMBL203",
                        "target_pref_name": "EGFR",
                        "standard_type": "IC50",
                        "standard_relation": "=",
                        "standard_value": "100.0",
                        "standard_units": "nM",
                        "pchembl_value": "7.00",
                        "assay_chembl_id": "CHEMBL101",
                        "document_chembl_id": "CHEMBL201",
                    },
                ],
            }
        raise AssertionError(f"Unexpected URL: {url}")

    adapter = fs.FrontierScienceAdapter(fetcher=fake_fetch)

    r_sim = adapter.execute(
        "simbad.object.resolve",
        {"ra": 299.59, "dec": 35.20, "radius_arcsec": 10.0},
        ctx("simbad.object.resolve"),
    )
    assert r_sim.state == "completed"
    assert r_sim.payload["known_in_simbad"] is True
    assert verify_receipt(r_sim.payload["empirical_receipt"])["verified"] is True

    r_viz = adapter.execute(
        "vizier.catalog.query",
        {"catalog": "II/246/out", "ra": 299.59, "dec": 35.20, "radius_arcsec": 10.0},
        ctx("vizier.catalog.query"),
    )
    assert r_viz.state == "completed"
    assert r_viz.payload["row_count"] == 1
    assert verify_receipt(r_viz.payload["empirical_receipt"])["verified"] is True

    r_fits = adapter.execute(
        "astro.fits.reduce",
        {"url": "https://archive.lco.global/frame-test.fits"},
        ctx("astro.fits.reduce"),
    )
    assert r_fits.state == "completed"
    assert r_fits.payload["shape"] == [16, 16]
    assert r_fits.payload["header"]["object"] == "TEST_STAR"
    assert r_fits.payload["peak_snr"] > 50.0
    assert r_fits.payload["bright_sources"][0]["x"] == 8
    assert r_fits.payload["bright_sources"][0]["y"] == 7
    assert verify_receipt(r_fits.payload["empirical_receipt"])["verified"] is True

    # SSRF host guard rejects untrusted hosts
    r_bad_host = adapter.execute(
        "astro.fits.reduce",
        {"url": "https://evil.example.com/frame.fits"},
        ctx("astro.fits.reduce"),
    )
    assert r_bad_host.state == "failed"

    r_chem = adapter.execute(
        "chembl.bioassay.search",
        {"target_chembl_id": "CHEMBL203", "standard_type": "IC50"},
        ctx("chembl.bioassay.search"),
    )
    assert r_chem.state == "completed"
    assert r_chem.payload["summary"]["pchembl_max"] == 7.9
    assert verify_receipt(r_chem.payload["empirical_receipt"])["verified"] is True

    qsum = _quantum_summary({"00": 512, "11": 512}, 1024, 2)
    assert qsum["shannon_entropy_bits"] == 1.0
    assert qsum["parity_expectation"] == 1.0
    assert qsum["tvd_from_uniform"] == 0.5

