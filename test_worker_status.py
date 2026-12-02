import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from ops.worker_status import last_hosted, next_benchmark


class WorkerFocusTests(unittest.TestCase):
    def test_last_hosted_excludes_running_and_skipped_receipts(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            runs = root / "campaign/method-runs"
            runs.mkdir(parents=True)
            for minute, status, invoked in [(12, "timeout", True), (20, "running", True), (22, "ok", False)]:
                row = dict(problem_id="ARXP-30034", stage="solve", method="independent-benchmark-challenge",
                           started_at=f"2026-12-01T20:{minute}:00+00:00", elapsed_seconds=23,
                           status=status, hosted_invoked=invoked)
                (runs / f"{minute}.json").write_text(json.dumps(row))
            self.assertEqual(last_hosted(root), dict(title="Quantum-walk rank", stage="Independent review",
                             at="2026-12-01T20:12:23+00:00", outcome="Timed out"))

    @patch("ops.scout.benchmark_job")
    def test_next_uses_current_scheduler_choice(self, pick):
        root = Path(".")
        pick.return_value = None
        self.assertIsNone(next_benchmark(root))
        pick.return_value = (dict(id="ARXP-30034", title="Quantum walks", prior_attempt="attempt"), "text")
        self.assertEqual(next_benchmark(root), dict(title="Quantum-walk rank", stage="Independent review"))
        pick.assert_called_with(root)
