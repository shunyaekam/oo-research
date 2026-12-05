import json
import sys
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "registry"))
import facilities


class DrinkingWaterLabs(TestCase):
    def test_named_facilities_are_searchable_and_resolve(self):
        data = facilities.jjm_snapshot()
        sample = data["labs"][0]
        results = facilities.search_facilities(source="jjm")
        self.assertEqual(results["count"], len(data["labs"]))
        self.assertEqual(len({row["id"] for row in data["labs"]}), results["count"])
        self.assertGreater(results["count"], 2000)
        record = facilities.facility_details(sample["id"])
        self.assertEqual(record["source"], sample["source"])
        self.assertEqual(record["booking"], "discovery_only")
        self.assertTrue(
            record["source"].startswith(
                data["source"].split("/location_lab")[0] + "/labpara_sample_list?"
            )
        )
        self.assertEqual(
            facilities.search_facilities(query=sample["id"], source="jjm")["results"][
                0
            ]["id"],
            sample["id"],
        )

    def test_districts_and_parameter_counts(self):
        rows = facilities.jjm_snapshot()["labs"]
        self.assertTrue(all(r["state"] and r["name"] and r["location"] for r in rows))
        self.assertTrue(
            all(
                type(r["listed_parameters"]) is int and r["listed_parameters"] >= 0
                for r in rows
            )
        )
        self.assertGreater(sum(bool(r.get("district")) for r in rows), 2000)
        self.assertTrue(all("@" not in r["location"] for r in rows))
