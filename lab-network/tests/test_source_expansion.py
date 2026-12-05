"""Contract tests for station evidence and repository-owned dataset records."""

import json
import sys
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evidence"))
import data_networks as networks
import source_expansion as sources

STATION = "USW00094728"
DAY = "2025-06-01"


def reading(station=STATION, day=DAY, **values):
    return {"STATION": station, "DATE": day, **values}


def doi_row(doi, owner="cern.zenodo", kind="Dataset"):
    return {
        "id": doi,
        "attributes": {
            "titles": [{"title": "Study"}],
            "types": {"resourceTypeGeneral": kind},
            "contentUrl": ["https://example.com/data", "javascript:alert(1)"],
        },
        "relationships": {"client": {"data": {"id": owner}}},
    }


class SourceExpansion(TestCase):
    def test_archive_has_true_source_observations(self):
        group = networks.list_data_sources(network="ghcn", verified_only=True, limit=1)
        data, stations = sources.weather()
        self.assertEqual(group["matching_sources"], len(stations))
        self.assertEqual(group["sources"][0]["verification"], "archived_observation")
        self.assertEqual(len(stations), data["station_count"])
        self.assertEqual(sum(r[5] for r in stations.values()), data["observation_rows"])
        with patch.object(
            networks, "request", side_effect=AssertionError("Archive should be local")
        ):
            result = networks.search_one("ghcn:" + STATION, "", 0, 1)
        sample = result["records"][0]
        self.assertEqual(sample["station"], STATION)
        self.assertEqual(len(sample["archive_sha256"]), 64)
        self.assertEqual(sample["quality_flag"], "")

    def test_station_record_preserves_zero_and_trace_rejects_bad_quality(self):
        payload = json.dumps(
            [
                reading(
                    PRCP="0.0",
                    PRCP_ATTRIBUTES="T,,W,1200",
                    TMAX="17.0",
                    TMAX_ATTRIBUTES=",X,W,",
                    TMIN="0",
                    SNOW="-9999",
                    SNOW_ATTRIBUTES=",,W,",
                )
            ]
        ).encode()
        with patch.object(networks, "request", return_value=(payload, {})):
            search = networks.search_one("ghcn:" + STATION, DAY, 0, 5)
            reread = networks.read_network_record("ghcn:" + STATION, DAY + "/PRCP")
        self.assertEqual(search["excluded_by_quality_or_missing_flags"], 3)
        self.assertEqual(search["records"], reread["records"])
        row = search["records"][0]
        self.assertEqual(
            (row["value"], row["measurement_flag"], row["unit"]), (0.0, "T", "mm")
        )
        self.assertEqual(len(search["response_sha256"]), 64)

    def test_wrong_station_day_duplicate_and_outsize_range(self):
        for payload in (
            [reading(station="OTHER")],
            [reading(day="2025-01-01")],
            [reading(PRCP="1.0", PRCP_ATTRIBUTES=",,W,")] * 2,
        ):
            with (
                patch.object(
                    networks, "request", return_value=(json.dumps(payload).encode(), {})
                ),
                self.assertRaises(ValueError),
            ):
                networks.read_network_record("ghcn:" + STATION, DAY + "/PRCP")
        with patch.object(
            networks, "request", side_effect=AssertionError("Oversized range")
        ):
            self.assertEqual(
                networks.search_one(
                    "ghcn:" + STATION, "2025-01-01 2025-03-01 PRCP", 0, 1
                )["status"],
                "unavailable",
            )

    def test_doi_type_and_owner_required_on_read(self):
        doi = "10.5281/zenodo.1234"
        for item in [
            doi_row(doi, "wrong.client"),
            doi_row(doi, kind="Software"),
            doi_row(doi + "0"),
        ]:
            with (
                patch.object(
                    networks,
                    "request",
                    return_value=(json.dumps({"data": item}).encode(), {}),
                ),
                self.assertRaises(ValueError),
            ):
                sources.repository_record(networks.request, "cern.zenodo", doi)
        record = sources.dataset_record(doi_row(doi), "cern.zenodo")
        self.assertEqual(record["listed_content_urls"], ["https://example.com/data"])

    def test_doi_search_handles_non_aligned_pages(self):
        def service(url, params):
            self.assertEqual(params["client-id"], "cern.zenodo")
            offset = (params["page[number]"] - 1) * params["page[size]"]
            items = [doi_row("10.5281/" + str(i)) for i in range(offset, offset + 2)]
            return {"data": items, "meta": {"total": 6}}, url, {}

        result = sources.repository_search(service, "cern.zenodo", "optics", 1, 2)
        self.assertEqual(
            [r["id"] for r in result["records"]], ["10.5281/1", "10.5281/2"]
        )

    def test_repository_catalog_witnesses(self):
        data = sources.repositories()
        ids = [row["client_id"] for row in data["repositories"]]
        self.assertEqual(len(set(ids)), data["repository_count"])
        self.assertTrue(
            all(r["sample_doi"].startswith("10.") for r in data["repositories"])
        )
        self.assertEqual(
            networks.list_data_sources(network="datacite", verified_only=True)[
                "matching_sources"
            ],
            len(ids),
        )
