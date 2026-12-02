import base64
import json
from pathlib import Path
from subprocess import CompletedProcess
import tempfile
import unittest
from unittest.mock import patch

from ops.worker_status import Heartbeat, last_hosted, next_benchmark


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


    @patch("ops.worker_status.subprocess.run")
    @patch("ops.worker_status.os.kill")
    @patch("ops.worker_status.time.time", return_value=100)
    def test_heartbeat_joins_active_titles_and_excludes_stale_jobs(self, clock, kill, run):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            rows = {
                "active-hosted.json": dict(pid=10, problem="ARXP-30034", stage="solve", model="sol"),
                "active-hosted-20.json": dict(pid=20, owner_pid=7, problem="new-target",
                                              title="A new benchmark", stage="math_review",
                                              model="astra", started_at=90, expires_at=200),
                "active-hosted-30.json": dict(pid=30, owner_pid=7, problem="expired", model="sol",
                                              started_at=30, expires_at=99),
                "active-hosted-40.json": dict(pid=40, owner_pid=8, problem="orphan", model="sol",
                                              started_at=90, expires_at=200),
            }
            for name, host in rows.items():
                (root / name).write_text(json.dumps(host))

            def check_pid(pid, signal):
                if pid == 8:
                    raise ProcessLookupError

            kill.side_effect = check_pid
            run.return_value = CompletedProcess([], 0, stdout="sha")
            heartbeat = Heartbeat(root)
            heartbeat.send("running")
            request = json.loads(run.call_args.kwargs["input"])
            data = json.loads(base64.b64decode(request["content"]))
            self.assertTrue(data["hosted"])
            self.assertEqual(data["model"], "sol")
            self.assertEqual(data["task"], "Quantum-walk rank · Proof attempt | A new benchmark · Independent review")
            self.assertEqual(data["focus"]["active"], [
                dict(title="Quantum-walk rank", stage="Proof attempt", model="sol"),
                dict(title="A new benchmark", stage="Independent review", model="astra"),
            ])
            heartbeat.send("idle")
            request = json.loads(run.call_args.kwargs["input"])
            data = json.loads(base64.b64decode(request["content"]))
            self.assertEqual(data["focus"]["active"], [])
