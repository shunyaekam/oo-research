import json
from pathlib import Path
import sys
import unittest

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "exchange"))
from decision_test import Decision, Interval, choose_measurement, interpret_measurement


class DecisionTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(
            (root / "evidence" / "battery-decision.json").read_text()
        )["decision"]

    def plan(self):
        self.decision = Decision.model_validate(self.data)
        return choose_measurement(self.decision)

    def test_missing_provenance_and_quotes(self):
        result = self.plan()
        self.assertIsNone(result["selected"])
        self.assertIn("missing_evidence_requirements", result["options"][0]["reasons"])
        self.assertIn("all_in_price_unknown", result["options"][-1]["reasons"])

    def test_cheapest_feasible_then_fastest(self):
        self.data["budget_minor"] = 12
        for opt, price, days in zip(self.data["options"], (2, 1, 1, 13), (0, 2, 1, 0)):
            opt.update(
                access="available",
                confirmed_requirements=self.data["requirements"],
                price_minor=price,
                days=days,
            )
        self.assertEqual(self.plan()["selected"], self.data["options"][2]["name"])
        self.data["options"][2]["under_a"]["low"] = 0
        self.assertEqual(self.plan()["selected"], self.data["options"][1]["name"])
        self.data["options"][1]["days"] = 400
        self.assertEqual(self.plan()["selected"], self.data["options"][0]["name"])

    def test_score_ambiguity_scope_and_commitment(self):
        result = self.plan()

        def score(low, high, conditions=None, digest=None, unit="percent"):
            return interpret_measurement(
                self.decision,
                digest or result["plan_id"],
                self.data["options"][0]["name"],
                Interval(low=low, high=high),
                unit,
                "fixture:reading",
                self.data["requirements"] if conditions is None else conditions,
            )

        self.assertEqual(score(12, 15)["next_action"], self.data["action_if_a"])
        self.assertEqual(score(-5, -2)["next_action"], self.data["action_if_b"])
        self.assertEqual(score(1, 5)["state"], "outside_both_predictions")
        self.assertEqual(score(-2, 12)["state"], "inconclusive")
        self.assertEqual(score(1, 11)["state"], "inconclusive")
        self.assertIsNone(score(-100, -29)["next_action"])
        self.assertIsNone(score(12, 15, [])["next_action"])
        with self.assertRaises(ValueError):
            score(12, 15, digest="stale")
        with self.assertRaises(ValueError):
            score(12, 15, unit="cycles")

    def test_invalid_input(self):
        opt = self.data["options"][0]
        for key, value in (
            ("price_minor", -1),
            ("under_a", {"low": 30, "high": 10}),
            ("under_b", {"low": 0, "high": float("inf")}),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                Decision.model_validate({**self.data, "options": [{**opt, key: value}]})
