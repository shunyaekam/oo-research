"""Offline integration coverage for the global catalog and its public APIs."""

import json
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path

import httpx
import pytest
from jsonschema import Draft202012Validator
from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import Settings, create_app
from engine.adapters import universal_science as science
from engine.catalog import ExecutionContext

CAPABILITIES = {
    "cern.opendata.search": "particle.search",
    "pdbe.structure.summary": "protein.structure",
    "pubchem.compound.properties": "chemistry.properties",
    "nasa.exoplanets.query": "exoplanet.query",
    "usgs.earthquakes.query": "geophysics.earthquakes",
    "openmeteo.marine.current": "ocean.marine",
    "clinicaltrials.studies.search": "clinical.trials",
    "re3data.repositories.search": "repositories.global",
    "ror.facilities.search": "facilities.global",
    science.FACILITY_SEARCH: "facilities.search",
    science.FACILITY_RFQ: "facilities.rfq",
}
REPOSITORIES = "re3data.repositories.search"
FACILITIES = "ror.facilities.search"
NASA = "nasa.exoplanets.query"
CRAWLER = science.REGISTRY


def unexpected(request):
    pytest.fail(f"Unexpected request to {request.url}")


def adapter(handler=unexpected):
    return science.UniversalScienceAdapter(transport=httpx.MockTransport(handler))


def execute(integration, endpoint, params):
    return integration.execute(
        endpoint, params, ExecutionContext("org", "call", endpoint, billing_mode="live")
    )


def assert_completed(result):
    assert result.state == "completed", result.payload
    assert result.cost_micro == 0
    return result.payload


def test_create_app_catalog_and_routed_local_call(tmp_path, monkeypatch):
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", unexpected)
    settings = Settings(tmp_path)
    app = create_app(settings)
    with TestClient(app, base_url=settings.public_origin) as client:
        assert client.get("/health").status_code == 200
        entries = app.state.registry.entries
        assert len(entries) >= 126
        for item in entries.values():
            Draft202012Validator.check_schema(item["input_schema"])
            Draft202012Validator.check_schema(item["output_schema"])
            if item["kind"] == "routed":
                assert item["metadata"]["routes"]
                for target_id in item["metadata"]["routes"]:
                    target = entries[target_id]
                    assert target["kind"] != "routed"
                    assert target["capability"] == item["capability"]
        for endpoint, capability in CAPABILITIES.items():
            concrete = entries[endpoint]
            routed = entries[f"toorus.{capability}"]
            assert routed["metadata"]["routes"] == [endpoint]
            assert routed["input_schema"] == concrete["input_schema"]
            for item in (concrete, routed):
                assert item["capability"] == capability
                assert item["mode"] == "free"
                assert item["price_micro"] == 0
                assert item["input_schema"]["$schema"] == science.DRAFT

        response = client.post(
            "/orgs",
            json={"name": "Universal Science"},
            headers={"Idempotency-Key": "registration-key-for-science-12345"},
        )
        assert response.status_code == 200, response.text
        response = client.post(
            "/call/toorus.repositories.global",
            headers={
                "Authorization": f"Bearer {response.json()['token']}",
                "Idempotency-Key": "lookup",
            },
            json={"query": "r3d100015006"},
        )
        assert response.status_code == 200, response.text
        assert response.headers["X-Toorus-Served-By"] == REPOSITORIES
        assert response.headers["X-Toorus-Cost-Micro"] == "0"
        assert response.json()["results"][0]["name"] == "BERD@NFDI Data Portal"


@pytest.mark.parametrize(
    "endpoint, params, url, upstream, payload",
    [
        (
            "cern.opendata.search",
            {"query": "Higgs & CMS", "limit": 3, "page": 2},
            science.CERN,
            {"q": "Higgs & CMS", "size": "3", "page": "2"},
            {"hits": {"total": 4, "hits": [{"id": 1}]}},
        ),
        (
            "pdbe.structure.summary",
            {"pdb_id": "1CBS"},
            science.PDBE + "1cbs",
            {},
            {"1cbs": [{"title": "Retinoic acid binding protein"}]},
        ),
        (
            "pubchem.compound.properties",
            {
                "name": "sodium chloride",
                "properties": ["MolecularFormula", "MolecularWeight"],
            },
            science.PUBCHEM
            + "sodium%20chloride/property/MolecularFormula,MolecularWeight/JSON",
            {},
            {
                "PropertyTable": {
                    "Properties": [{"CID": 5234, "MolecularFormula": "ClNa"}]
                }
            },
        ),
        (
            NASA,
            {
                "planet_name": "Kepler-22 b",
                "host_star": "Kepler-22",
                "min_period_days": 0.01,
                "max_period_days": 300,
                "max_radius_earth": 3.5,
                "limit": 1,
            },
            science.NASA,
            {
                "format": "json",
                "query": (
                    "SELECT TOP 1 pl_name, hostname, pl_orbper, pl_rade, discoverymethod, disc_year "
                    "FROM pscomppars WHERE pl_name = 'Kepler-22 b' AND hostname = 'Kepler-22' "
                    "AND pl_orbper >= 0.01 AND pl_orbper <= 300 AND pl_rade <= 3.5 ORDER BY pl_name"
                ),
            },
            [{"pl_name": "Kepler-22 b", "pl_orbper": 289.86}],
        ),
        (
            "usgs.earthquakes.query",
            {
                "start_time": "2025-01-01",
                "end_time": "2025-02-01T00:00:00Z",
                "min_magnitude": 5,
                "limit": 10,
            },
            science.USGS,
            {
                "format": "geojson",
                "limit": "10",
                "starttime": "2025-01-01",
                "endtime": "2025-02-01T00:00:00Z",
                "minmagnitude": "5",
            },
            {"type": "FeatureCollection", "features": [{"id": "us7000abcd"}]},
        ),
        (
            "openmeteo.marine.current",
            {
                "latitude": 43.4,
                "longitude": -60.1,
                "variables": ["wave_height", "ocean_current_velocity"],
            },
            science.MARINE,
            {
                "latitude": "43.4",
                "longitude": "-60.1",
                "timezone": "UTC",
                "current": "wave_height,ocean_current_velocity",
            },
            {"current": {"wave_height": 1.2, "ocean_current_velocity": 0.3}},
        ),
        (
            "clinicaltrials.studies.search",
            {
                "query": "exercise therapy",
                "condition": "asthma",
                "status": "RECRUITING",
                "page_token": "next+page=",
                "limit": 4,
            },
            science.CLINICAL_TRIALS,
            {
                "query.term": "exercise therapy",
                "query.cond": "asthma",
                "filter.overallStatus": "RECRUITING",
                "pageToken": "next+page=",
                "countTotal": "true",
                "format": "json",
                "pageSize": "4",
            },
            {
                "studies": [
                    {
                        "protocolSection": {
                            "identificationModule": {"nctId": "NCT00000001"}
                        }
                    }
                ]
            },
        ),
    ],
)
def test_public_api_preserves_provider_json(endpoint, params, url, upstream, payload):
    raw = json.dumps(payload, indent=2).encode() + b"\n"
    seen = []

    def transport(request):
        seen.append(request)
        assert request.method == "GET"
        assert str(request.url.copy_with(query=None)) == url
        assert dict(request.url.params) == upstream
        assert "authorization" not in request.headers
        return httpx.Response(200, content=raw)

    integration = adapter(transport)
    result = execute(integration, endpoint, params)
    assert assert_completed(result) == payload
    assert result.raw_json == raw
    assert len(seen) == 1
    catalog = {entry["id"]: entry for entry in integration.catalog_entries()}
    Draft202012Validator(catalog[endpoint]["output_schema"]).validate(payload)


@pytest.mark.parametrize(
    "endpoint, params",
    [
        (NASA, {"query": "SELECT * FROM TAP_SCHEMA.tables"}),
        (NASA, {"planet_name": "Kepler-22 b' OR '1'='1"}),
        (NASA, {"host_star": "Kepler-22; DROP TABLE pscomppars"}),
        (NASA, {"planet_name": "Kepler-22 b\n"}),
        (NASA, {"limit": "1; SELECT 1"}),
        (NASA, {"limit": True}),
        (NASA, {"max_radius_earth": float("nan")}),
        (NASA, {"min_period_days": 30, "max_period_days": 3}),
        ("pdbe.structure.summary", {"pdb_id": "../x"}),
        (
            "pubchem.compound.properties",
            {"name": "ethanol", "properties": ["MolecularWeight/JSON"]},
        ),
        ("openmeteo.marine.current", {"latitude": 91, "longitude": 52}),
        ("usgs.earthquakes.query", {"start_time": "2026-02-31"}),
        (
            "usgs.earthquakes.query",
            {"start_time": "2026-04-01", "end_time": "2026-03-01"},
        ),
        ("clinicaltrials.studies.search", {"limit": 300}),
    ],
)
def test_invalid_input_never_reaches_http(endpoint, params):
    assert execute(adapter(), endpoint, params).state == "failed"


def test_provider_error_is_terminal_for_read_only_api():
    result = execute(
        adapter(lambda _: httpx.Response(503)),
        "pdbe.structure.summary",
        {"pdb_id": "1cbs"},
    )
    assert result.state == "failed"
    assert result.payload == {"error": "upstream_http_error", "status": 503}


def test_cern_uses_fixed_alternate_path_when_the_list_url_redirects():
    paths = []

    def transport(request):
        assert request.url.host == "opendata.cern.ch"
        assert request.url.params["q"] == "Higgs"
        paths.append(request.url.path)
        if request.url.path.endswith("/"):
            return httpx.Response(308, headers={"Location": "/api/records"})
        return httpx.Response(200, json={"hits": {"hits": []}})

    assert_completed(
        execute(adapter(transport), "cern.opendata.search", {"query": "Higgs"})
    )
    assert paths == ["/api/records/", "/api/records"]


def test_repositories_searches_all_indexed_rows():
    integration = adapter()
    seen = set()
    for offset in range(0, 3548, 100):
        result = assert_completed(
            execute(integration, REPOSITORIES, {"limit": 100, "offset": offset})
        )
        assert result["source"] == "snapshot"
        assert result["total_matches"] == result["indexed"] == 3548
        seen.update(row["id"] for row in result["results"])
    document = json.loads(science.INDEX.read_bytes())
    assert len(seen) == 3548
    assert seen == {row["id"] for row in document["re3data_repositories"]}
    tagged = assert_completed(execute(integration, REPOSITORIES, {"oecd_field": "6"}))
    assert tagged["results"]
    assert all("6" in row["oecd_fields"] for row in tagged["results"])
    assert set().union(
        *(set(row["oecd_fields"]) for row in document["re3data_repositories"])
    ) == set("123456")


def facility_record(index=1):
    return {
        "id": f"https://ror.org/000000{index:03d}",
        "names": [
            {"types": ["ror_display", "label"], "value": f"Physics Facility {index}"}
        ],
        "locations": [
            {
                "geonames_details": {
                    "country_name": "Poland",
                    "country_code": "PL",
                    "name": "Warsaw",
                    "lat": 52.23,
                    "lng": 21.01,
                }
            }
        ],
        "links": [{"type": "website", "value": "https://example.org/"}],
        "status": "active",
        "types": ["facility"],
    }


def test_live_ror_search_paginates_and_normalizes():
    def transport(request):
        assert request.url.host == "api.ror.org"
        assert request.url.path == "/v2/organizations"
        page = int(request.url.params["page"])
        assert request.url.params["filter"] == "types:facility"
        assert request.url.params["query"] == "Physics Facility"
        items = [
            facility_record(index)
            for index in (range(1, 21) if page == 1 else range(21, 24))
        ]
        return httpx.Response(200, json={"number_of_results": 23, "items": items})

    result = assert_completed(
        execute(
            adapter(transport), FACILITIES, {"query": "Physics Facility", "limit": 21}
        )
    )
    assert result["source"] == "live"
    assert result["total_matches"] == 23
    assert len(result["results"]) == 21
    assert result["results"][-1]["name"] == "Physics Facility 21"
    assert result["results"][-1]["city"] == "Warsaw"


@pytest.mark.parametrize("failure", ["timeout", "http", "malformed"])
def test_ror_falls_back_to_bundled_facilities(failure):
    def transport(request):
        if failure == "timeout":
            raise httpx.ConnectTimeout("offline", request=request)
        if failure == "http":
            return httpx.Response(503)
        return httpx.Response(200, json={"errors": ["invalid response"]})

    integration = adapter(transport)
    result = assert_completed(
        execute(integration, FACILITIES, {"query": "Warsaw Poland"})
    )
    document = json.loads(science.INDEX.read_bytes())
    matches = {
        row["ror_id"]
        for row in document["ror_facilities"]
        if row["city"] == "Warsaw" and row["country"] == "Poland"
    }
    assert matches
    assert {row["ror_id"] for row in result["results"]} == matches
    assert result["source"] == "snapshot"
    assert result["sampled"] == 500
    assert result["indexed"] == 439
    assert result["total_facilities"] == 16325
    no_query = assert_completed(execute(integration, FACILITIES, {}))
    assert no_query["total_matches"] == 439


def test_unified_facility_search_counts_sources_and_queries_bundled_tail():
    integration = adapter()
    result = assert_completed(
        execute(
            integration, science.FACILITY_SEARCH, {"limit": 1, "ror_mode": "snapshot"}
        )
    )
    assert result["execution_mode"] == "snapshot"
    labs, stations, ror = (result["sources"][key] for key in science.FACILITY_SOURCES)
    assert labs["indexed"] == labs["total_matches"] == 4323
    assert stations["indexed"] == stations["total_matches"] == 44344
    assert ror["indexed"] == ror["total_matches"] == 439
    assert ror["snapshot_reported_total"] == 16325
    assert labs["next_offset"] == stations["next_offset"] == ror["next_offset"] == 1
    assert len(result["results"]) == 3
    for source, offset in (("labs", 4322), ("stations", 44343), ("ror", 438)):
        tail = assert_completed(
            execute(
                integration,
                science.FACILITY_SEARCH,
                {
                    "offset": offset,
                    "limit": 1,
                    "sources": [source],
                    "ror_mode": "snapshot",
                },
            )
        )
        assert len(tail["results"]) == 1
        assert tail["sources"][source]["next_offset"] is None
    jjm_id = science.LABS.jjm_snapshot()["labs"][-1]["id"]
    match = assert_completed(
        execute(
            integration,
            science.FACILITY_SEARCH,
            {"query": jjm_id, "ror_mode": "snapshot"},
        )
    )
    assert [row["id"] for row in match["results"]] == [jjm_id]


def test_unified_search_merges_local_results_with_later_live_ror_page():
    def transport(request):
        assert request.url.host == "api.ror.org"
        assert request.url.params["filter"] == "types:facility"
        assert request.url.params["page"] == "101"
        return httpx.Response(
            200,
            json={
                "number_of_results": 16325,
                "items": [facility_record(1), facility_record(2)],
            },
        )

    result = assert_completed(
        execute(
            adapter(transport),
            science.FACILITY_SEARCH,
            {"offset": 2001, "limit": 1, "sources": ["labs", "ror"]},
        )
    )
    assert result["execution_mode"] == "live_api"
    assert result["sources"]["labs"]["indexed"] == 4323
    assert result["sources"]["ror"]["total_matches"] == 16325
    assert result["sources"]["ror"]["next_offset"] == 2002
    assert result["results"][-1]["id"] == facility_record(2)["id"]
    assert result["results"][-1]["source"] == facility_record(2)["id"]
    assert len(result["results"]) == 2


def test_unified_search_reports_snapshot_fallback():
    transport = lambda _: httpx.Response(503)
    result = assert_completed(execute(adapter(transport), science.FACILITY_SEARCH, {}))
    assert result["execution_mode"] == "snapshot"
    assert result["sources"]["ror"]["live_fallback"]
    assert result["sources"]["ror"]["total_matches"] == 439


def test_stage_rfq_resolves_live_ror_id_without_submitting():
    record = facility_record(1)
    queries = []

    def transport(request):
        queries.append(request.method)
        assert str(request.url) == science.ROR + "/000000001"
        return httpx.Response(200, json=record)

    integration = adapter(transport)
    result = assert_completed(
        execute(
            integration,
            science.FACILITY_RFQ,
            {
                "facility_ids": [
                    science.LABS.jjm_snapshot()["labs"][0]["id"],
                    record["id"],
                ],
                "request": {
                    "capability": "calibration",
                    "description": "Calibrate a pressure gauge.",
                },
            },
        )
    )
    assert result["execution_mode"] == "staged_rfq"
    assert result["submitted"] is False
    assert [row["provenance"] for row in result["recipients"]] == [
        "snapshot",
        "live_api",
    ]
    assert queries == ["GET"]
    for unavailable in ("https://bad.example/000000001", "ghcn/ACW00011647"):
        rejected = execute(
            integration,
            science.FACILITY_RFQ,
            {"facility_ids": [unavailable], "request": result["request"]},
        )
        assert rejected.payload["error"] == "facility_unavailable_for_rfq"
    invalid_mode = execute(
        integration,
        science.FACILITY_RFQ,
        {
            "facility_ids": [record["id"]],
            "request": result["request"],
            "execution_mode": "live_api",
        },
    )
    assert invalid_mode.payload["error"] == "invalid_science_input"
    assert queries == ["GET"]


def test_routed_facility_rfq_stage_and_supplier_handoff(tmp_path, monkeypatch):
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", unexpected)
    settings = Settings(tmp_path)
    app = create_app(settings)
    with TestClient(app, base_url=settings.public_origin) as client:
        registration = client.post(
            "/orgs",
            json={"name": "Facility buyer"},
            headers={"Idempotency-Key": "a" * 32},
        ).json()
        headers = {"Authorization": "Bearer " + registration["token"]}
        searched = client.post(
            "/call/toorus.facilities.search",
            headers={**headers, "Idempotency-Key": "search"},
            json={"limit": 1, "sources": ["labs", "ror"]},
        )
        assert searched.status_code == 200, searched.text
        assert searched.headers["X-Toorus-Served-By"] == science.FACILITY_SEARCH
        facility_ids = [row["id"] for row in searched.json()["results"]]
        request = {
            "capability": "xrd",
            "description": "Powder X-ray diffraction quote",
            "deliverables": "Raw CSV",
        }
        stage = client.post(
            "/call/toorus.facilities.rfq",
            headers={**headers, "Idempotency-Key": "stage"},
            json={"facility_ids": facility_ids, "request": request},
        )
        assert stage.status_code == 200, stage.text
        assert stage.headers["X-Toorus-Cost-Micro"] == "0"
        assert stage.headers["X-Toorus-Served-By"] == science.FACILITY_RFQ
        packet = stage.json()
        assert packet["status"] == "staged" and packet["submitted"] is False
        assert [row["id"] for row in packet["recipients"]] == facility_ids
        assert client.get("/rfqs", headers=headers).json() == []
        supplier_ids = [
            app.state.auth.add_supplier(name, ["xrd"])["supplier_id"]
            for name in ("First lab", "Second lab")
        ]
        body = {"staged_call_id": packet["call_id"], "supplier_id": supplier_ids}
        outsider = client.post(
            "/orgs", json={"name": "Other buyer"}, headers={"Idempotency-Key": "b" * 32}
        ).json()
        blocked = client.post(
            "/rfqs",
            json=body,
            headers={
                "Authorization": "Bearer " + outsider["token"],
                "Idempotency-Key": "steal",
            },
        )
        assert blocked.status_code == 404, blocked.text
        quote = client.post(
            "/rfqs", headers={**headers, "Idempotency-Key": "submit"}, json=body
        )
        assert quote.status_code == 200, quote.text
        rfqs = quote.json()["rfqs"]
        assert {row["supplier_id"] for row in rfqs} == set(supplier_ids)
        assert all(
            row["request"] == {**request, "staged_call_id": packet["call_id"]}
            for row in rfqs
        )
        assert {row["request_id"] for row in rfqs} == {quote.json()["request_id"]}


def test_bundled_snapshot_integrity_and_sample_provenance(tmp_path):
    document = json.loads(science.INDEX.read_bytes())
    digest = document.pop("sha256")
    assert sha256(CRAWLER.encoded(document)).hexdigest() == digest
    assert document["re3data_count"] == 3548
    assert document["ror_facilities_total"] == 16325
    assert document["ror_facilities_sampled"] == 500
    rows = document["ror_facilities"]
    assert len(rows) == len({row["ror_id"] for row in rows}) == 439
    counts = document["sources"]["ror_facilities"]["duplicate_id_counts"]
    assert set(counts) <= {row["ror_id"] for row in rows}
    assert len(rows) + sum(count - 1 for count in counts.values()) == 500

    original = ROOT.parent / ".runtime/global-crawl/global_crawl_snapshot.json"
    if original.is_file():
        regenerated = tmp_path / science.INDEX.name
        CRAWLER.import_snapshot(original, regenerated)
        assert regenerated.read_bytes() == science.INDEX.read_bytes()
        snapshot = json.loads(original.read_bytes())
        assert {row["id"] for row in snapshot["re3data_repositories"]} == {
            row["id"] for row in document["re3data_repositories"]
        }
        observed = Counter(row["ror_id"] for row in snapshot["ror_facilities"])
        assert observed == {row["ror_id"]: counts.get(row["ror_id"], 1) for row in rows}
        assert (
            document["source_snapshot_sha256"]
            == sha256(original.read_bytes()).hexdigest()
        )


def test_live_crawler_resumes_after_page_failure(tmp_path):
    checkpoint = tmp_path / "crawl.json"
    seen = []
    interrupted = True

    def transport(request):
        url = str(request.url.copy_with(query=None))
        seen.append((url, request.url.params.get("page")))
        if url == CRAWLER.RE3DATA:
            return httpx.Response(
                200,
                text=(
                    '<repositories xmlns="http://www.re3data.org/schema/4-0">'
                    "<repository><id>r3d1</id><name>Social Sciences Data</name>"
                    '<link href="/api/v40/repository/r3d1"/></repository>'
                    "</repositories>"
                ),
            )
        if url == CRAWLER.ROR:
            assert request.url.params["filter"] == "types:facility"
            if request.url.params["page"] == "1":
                return httpx.Response(
                    200,
                    json={
                        "number_of_results": 21,
                        "items": [facility_record(i) for i in range(1, 21)],
                    },
                )
            if interrupted:
                return httpx.Response(403)
            return httpx.Response(
                200, json={"number_of_results": 21, "items": [facility_record(20)]}
            )
        if url == CRAWLER.KIWI:
            return httpx.Response(
                200, text='<a href="http://receiver.example.org:8073/">Radio</a>'
            )
        if url == CRAWLER.SATNOGS:
            return httpx.Response(200, json=[{"id": 41, "name": "Radio Observatory"}])
        if url == CRAWLER.ATLAS:
            if not request.url.params.get("page"):
                return httpx.Response(
                    200, json={"results": [{"id": 51}], "next": "?page=2"}
                )
            return httpx.Response(200, json={"results": [{"id": 52}], "next": None})
        return unexpected(request)

    with httpx.Client(transport=httpx.MockTransport(transport)) as client:
        with pytest.raises(httpx.HTTPStatusError):
            CRAWLER.crawl(client, checkpoint)
        assert json.loads(checkpoint.read_bytes())["cursors"]["ror_facilities"] == 2
        seen.clear()
        interrupted = False
        document = CRAWLER.crawl(client, checkpoint)
        assert seen == [
            (CRAWLER.ROR, "2"),
            (CRAWLER.KIWI, None),
            (CRAWLER.SATNOGS, None),
            (CRAWLER.ATLAS, None),
            (CRAWLER.ATLAS, "2"),
        ]
        seen.clear()
        assert CRAWLER.crawl(client, checkpoint) == document
        assert not seen

    assert document["ror_facilities_total"] == document["ror_facilities_sampled"] == 21
    assert document["ror_facilities_indexed"] == 20
    assert document["re3data_repositories"][0]["oecd_fields"] == ["5"]
    assert document["kiwisdr_receivers"][0]["oecd_tag_basis"] == "network_scope"
    assert len(document["satnogs_stations"]) == 1
    assert {row["id"] for row in document["ripe_atlas_probes"]} == {51, 52}
