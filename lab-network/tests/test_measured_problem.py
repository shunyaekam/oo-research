import copy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import unittest
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import measured_problem as m


class MeasurementContractTest(unittest.TestCase):
    problem = "SEA-001@20261202T0154Z"
    elapsed = m.FIRST + timedelta(minutes=10)

    @staticmethod
    def source(url):
        query = parse_qs(urlsplit(url).query)
        assert url.startswith(m.COOPS) and query["station"] == ["8443970"]
        row = {"t": "2026-12-02 01:54", "v": "1.000"}
        if query["product"] == ["predictions"]:
            assert query["begin_date"] < query["end_date"]
            return m.encoded({"predictions": [row]})
        return m.encoded(
            {
                "metadata": {"id": "8443970"},
                "data": [{**row, "v": "1.099", "q": "p", "f": "0,0,0,0"}],
            }
        )

    def run_check(self, action, candidate=None, load=None):
        return m.handle(
            action, self.problem, candidate, load=load or self.source, now=self.elapsed
        )

    def test_number_and_simulation_are_insufficient(self):
        valid = self.run_check("solve")
        self.assertEqual(
            valid["answer"], {"departure_mm": 99, "reached_plus_100_mm": False}
        )
        self.assertEqual(self.run_check("verify", valid)["state"], "verified")
        for change in (
            "missing",
            "simulation",
            "other_station",
            "other_time",
            "wrong_answer",
            "boolean_as_number",
        ):
            with self.subTest(change):
                bad = copy.deepcopy(valid)
                if change == "missing":
                    del bad["evidence"]
                if change == "simulation":
                    bad["evidence"]["kind"] = "simulation"
                if change == "other_station":
                    bad["evidence"]["measurement"]["source"] = (
                        "https://example.com/my-reading"
                    )
                if change == "other_time":
                    bad["evidence"]["measurement"]["row"]["t"] = "2026-12-02 01:48"
                if change == "wrong_answer":
                    bad["answer"]["departure_mm"] = -99
                if change == "boolean_as_number":
                    bad["answer"]["reached_plus_100_mm"] = 0
                self.assertEqual(self.run_check("verify", bad)["state"], "rejected")

    def test_embargo_flags_and_threshold(self):
        future = m.handle(
            "solve",
            self.problem,
            load=lambda url: self.fail("read before target"),
            now=m.FIRST - timedelta(seconds=1),
        )
        self.assertEqual(future["state"], "pending")

        def flagged(url):
            return self.source(url).replace(b"0,0,0,0", b"1,0,0,0")

        self.assertEqual(self.run_check("solve", load=flagged)["state"], "unresolved")

        def boundary(url):
            return self.source(url).replace(b"1.099", b"1.100")

        self.assertEqual(
            self.run_check("solve", load=boundary)["answer"]["reached_plus_100_mm"],
            True,
        )
        with self.assertRaises(ValueError):
            m.slot("SEA-001@20261202T0155Z")
        with self.assertRaises(ValueError):
            m.slot("SEA-001@20261202T0148Z")

    def test_changed_archive_refuses_grading(self):
        fake = m.handle(
            "solve", m.KEPLER, load=lambda url: b"plausible artificial photometry"
        )
        self.assertEqual(fake["state"], "unresolved")


if __name__ == "__main__":
    unittest.main()
