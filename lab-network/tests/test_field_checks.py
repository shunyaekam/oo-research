import sys
from pathlib import Path
from unittest import TestCase
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from field_checks import check, check_questions


class TableChecks(TestCase):
    base = dict(question="Does sample A exceed 1 g?", evidence="recorded_value",
                source="https://example.org/table", csv_text="id, mass\nA,0.8\n",
                match={"id": "A"}, column="mass", unit="g", op="gt", threshold=1)

    def test_checked_negative_and_replay(self):
        receipt = check(self.base)
        self.assertEqual(receipt["origin"], "caller_supplied_table")
        self.assertFalse(receipt["comparison_holds"])
        self.assertEqual(check(dict(self.base, expected_sha256=receipt["sha256"])), receipt)
        self.assertEqual(check(dict(self.base, threshold="0.8", op="ge"))["comparison_holds"], True)

    def test_failures_isolated_and_freshness_preserved(self):
        batch = [dict(self.base, csv_text="id,mass\nA,1\nA,2\n"),
                 dict(self.base, expected_sha256="changed"),
                 dict(self.base, csv_text="id,mass\nA,NaN\n"),
                 dict(self.base, required_precision=0.01),
                 dict(self.base, evidence="new_experiment"), self.base]
        self.assertEqual(check_questions(batch)["counts"],
                         {"checked": 1, "unresolved": 4, "requires_acquisition": 1})

    def test_new_specimen_produces_an_unsent_quote_request(self):
        result = check({"question": "What is the pH of a second soil specimen?",
                        "evidence": "new_experiment", "service": "soil_acidity",
                        "requirements": {"site": "same field", "specimens": 1}})
        self.assertEqual(result["status"], "requires_acquisition")
        self.assertEqual(result["quote_request"]["state"], "draft")
        self.assertEqual(result["quote_request"]["requirements"]["specimens"], 1)
        self.assertTrue(result["candidate_services"])

    def test_other_hosts_require_supplied_data(self):
        q = self.base.copy()
        del q["csv_text"]
        self.assertEqual(check(q)["status"], "unresolved")
