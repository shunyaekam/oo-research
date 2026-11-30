import json
import math
import unittest
from unittest.mock import patch

import science


class ScienceTests(unittest.TestCase):
    def test_group_delay_via_phase_derivative(self):
        # Independent numerical slope of k(omega), with omega scaled to inverse microns.
        def k(w):
            squared = 1
            for b, c in [(0.6961663, 0.0684043), (0.4079426, 0.1162414), (0.8974794, 9.896161)]:
                squared += b / (1 - (c * w)**2)
            return w * math.sqrt(squared)
        for wavelength_nm in [260, 800, 1550, 3000]:
            w = 1000 / wavelength_nm
            h = 1e-6
            group = (k(w+h) - k(w-h)) / (2*h)
            result = science.check_window_delay(wavelength_nm=wavelength_nm)
            self.assertAlmostEqual(group, result["group_index"], places=8)
        self.assertAlmostEqual(science.check_window_delay()["added_delay_ps"], 15.43056, places=5)

    def test_quality_and_missing_hours(self):
        def decision(rows):
            doc = {"metadata": {"id": "8443970", "name": "Boston"}, "data": rows}
            with patch.object(science, "read", return_value=json.dumps(doc).encode()):
                return science.check_water_level("8443970", "2024-01-12", 3.5)["decision"]
        data = json.loads((science.HERE / "boston-20240112.json").read_bytes())["data"]
        self.assertEqual(decision(data), "observed_above")
        below = [dict(row, v="3.5") for row in data]
        self.assertEqual(decision(below), "no_hourly_sample_above")
        self.assertEqual(decision(below[:-1]), "insufficient_coverage")
        self.assertEqual(decision([dict(below[0], v="4", f="1,0")]), "insufficient_coverage")
        with self.assertRaises(ValueError):
            decision([data[0], data[0]])

    def test_partial_provider_outage(self):
        def reply(url):
            if "crossref" in url:
                raise TimeoutError()
            return b'{"data":[]}'
        with patch.object(science, "read", side_effect=reply):
            result = science.find_evidence("fused silica")
        self.assertEqual([s["status"] for s in result["sources"]], ["source_error", "ok"])

    def test_invalid_inputs(self):
        for arguments in [{"thickness_mm": -1}, {"wavelength_nm": 4000}, {"budget_ps": float("nan")}]:
            with self.assertRaises(ValueError):
                science.check_window_delay(**arguments)
        with self.assertRaises(ValueError):
            science.get_dataset_files("https://invalid.example")
        with self.assertRaises(ValueError):
            science.find_evidence("???")
