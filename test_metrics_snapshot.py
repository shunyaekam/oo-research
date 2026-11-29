import json
import subprocess
import unittest

from ops.build_metrics_snapshot import ROOT, hosted_rates, snapshot


class MetricsSnapshotTest(unittest.TestCase):
    def test_rates_use_the_same_metered_hosted_jobs_for_both_totals(self):
        example = {
            "problem_id": "target",
            "model": "model",
            "hosted_invoked": True,
            "hosted_elapsed_seconds": 5,
            "elapsed_seconds": 20,
            "usage": {"input_tokens": 200, "output_tokens": 10},
            "usage_complete": True,
        }
        rows = [
            example,
            {**example, "hosted_elapsed_seconds": 7, "usage": {"output_tokens": 30}},
            {**example, "usage_complete": False},
            {**example, "hosted_elapsed_seconds": None},
            {**example, "hosted_elapsed_seconds": 0},
            {**example, "model": None},
            {**example, "hosted_invoked": False},
        ]
        self.assertEqual(hosted_rates(rows), {
            "target": {"samples": 2, "output_tokens": 40, "hosted_seconds": 12},
        })

    def test_fallback_certificate_links_are_valid(self):
        fallback = json.loads((ROOT / "live/metrics-data.json").read_text())
        certificates = json.loads((ROOT / "certificates" / "index.json").read_text())
        for problem, certificate in fallback["certificates"].items():
            self.assertEqual(certificate["file"], certificates[problem]["file"])
            self.assertTrue((ROOT / "certificates" / certificate["file"]).is_file())

    def test_fallback_matches_pinned_worker_report(self):
        fallback = json.loads((ROOT / "live/metrics-data.json").read_text())
        ref = fallback["research_revision"]
        result = subprocess.run(
            ["git", "-C", str(ROOT), "cat-file", "-e", ref],
            capture_output=True,
        )
        if result.returncode != 0:
            self.skipTest("Public research history is unavailable in this checkout")
        data = snapshot(ROOT, ref, "HEAD")
        self.assertEqual(fallback["research_updated_at"], data["research_updated_at"])
        self.assertEqual(fallback["methods"]["problems"], data["methods"]["problems"])
        self.assertEqual(fallback["hosted_rates"], data["hosted_rates"])
        self.assertTrue(any("/" in row["tokens"] for row in fallback["methods"]["problems"]))
        self.assertTrue(any(row["tokens"] == "—" for row in fallback["methods"]["problems"]))


if __name__ == "__main__":
    unittest.main()
