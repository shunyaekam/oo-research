from datetime import timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ops import methods_researcher as methods
from ops import intake_trial as trial
from ops.scout import screen


class ResearchMethodsTests(unittest.TestCase):
    def test_notebook_is_only_enabled_for_compute_arm(self):
        with TemporaryDirectory() as tmp:
            def ask(prompt, fields, **options):
                seen.append(options.get("notebook"))
                return dict(dict.fromkeys(fields, "fixture"), evidence_kind="control_only",
                            verdict="shortlist", primary_sources='["https://example.org/result"]')
            seen = []
            for arm in trial.ARMS:
                screen((dict(id="PHYS-0111", title="Finite quantum case", source="https://example.org",
                             source_intake=True, intake_variant=arm), Path(tmp)/arm), ask)
            self.assertEqual(seen, [None, ("discovery/solver-methods/intake-notebook.md",)])

    def test_enrollment_maturity_and_missing_evidence(self):
        start = trial.START
        self.assertIsNone(trial.assignment("p", start-timedelta(seconds=1)))
        self.assertIsNone(trial.assignment("p", trial.END))
        self.assertEqual(trial.assignment("p", start), trial.assignment("p", start+timedelta(days=3)))
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root/"campaign/method-runs"
            path.mkdir(parents=True)
            j = root/"discovery/solver-methods/intake-judgments.json"
            j.parent.mkdir(parents=True)
            j.write_text("{}")
            row = dict(trial=trial.NAME, trial_arm="compute", problem_id="p", run_id="a",
                       hosted_invoked=True, status="timeout", started_at=start.isoformat())
            (path/"a.json").write_text(json.dumps(row))
            report = trial.report(root, start+timedelta(days=8))
            self.assertIn("| compute | 0 | 1 | 0 | 0 |", report)
            self.assertIn("[timeout](method-runs/a.json)", report)
            j.write_text(json.dumps({"p": dict(outcome="reproduced", source="paper", review="review",
                     replay="code", reproduced_at=(start+timedelta(days=4)).isoformat())}))
            self.assertIn("| compute | 0 | 0 | 1 | 0 |", trial.report(root, start+timedelta(days=8)))

    def test_methods_agent_weekly_idempotence(self):
        with TemporaryDirectory() as tmp, patch.object(methods,"check_budget"), patch("ops.method_runs.revision", return_value="0"):
            root = Path(tmp)
            def ask(prompt, fields, **opts):
                calls.append(opts["notebook"])
                opts["metrics"]["hosted_invoked"] = True
                return dict(dict.fromkeys(fields, "draft"), source_urls='["https://example.org/a","https://example.org/b"]')
            calls = []
            methods.run(root, trial.START, ask)
            methods.run(root, trial.START, ask)
            self.assertEqual(len(calls), 1)
            self.assertIn("campaign/solve-efficiency.md", calls[0])
            self.assertEqual(len(list((root/"campaign/methods-reviews").glob("*.json"))), 1)
