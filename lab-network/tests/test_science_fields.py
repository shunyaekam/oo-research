import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "registry"))
from science_fields import science_field_coverage


class FieldCoverageTests(unittest.TestCase):
    def test_specialty_requires_its_own_evidence(self):
        astronomy = science_field_coverage("astrophysics")["fields"][0]
        specific = astronomy["matching_specialties"][0]
        self.assertEqual(specific["graded_example"]["level"], "checked_value")
        nuclear = science_field_coverage("10304")["fields"][0]
        self.assertNotIn("new_observations", nuclear)
        self.assertNotIn("graded_example", nuclear["matching_specialties"][0])
        self.assertNotIn("example", nuclear)

    def test_summary_counts_fields_once(self):
        result = science_field_coverage(limit=42)
        self.assertEqual(len(result["fields"]), result["counts"]["fields"])
        self.assertEqual(sum(result["counts"]["by_level"].values()), result["matching_fields"])
        self.assertEqual(result["fields"][7:9], science_field_coverage(offset=7, limit=2)["fields"])
