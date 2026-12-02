import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
import tempfile
import unittest
from pathlib import Path

from unittest.mock import patch

from ops import hosted
from ops.hosted import ResearchLimit, reservation


class HostedQuotaTest(unittest.TestCase):
    def test_timeout_checkpoint_only_copies_bounded_regular_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target, scratch = root/"saved"/"task.txt", root/"Progress.txt"
            scratch.write_text("Checked base case n=3")
            self.assertTrue(hosted.save_benchmark_progress(scratch, target))
            scratch.write_bytes(b"x" * 8193)
            self.assertFalse(hosted.save_benchmark_progress(scratch, target))
            scratch.unlink()
            scratch.symlink_to(target)
            self.assertFalse(hosted.save_benchmark_progress(scratch, target))
            self.assertEqual(target.read_text(), "Checked base case n=3")

    def test_parallel_reservations_share_caps_and_reconcile_latest_ledger(self):
        with tempfile.TemporaryDirectory() as directory:
            service = Path(directory)
            ready = Barrier(4)
            finish = Event()

            def job():
                with reservation(service) as allowance:
                    ready.wait(timeout=5)
                    if not finish.wait(timeout=5):
                        raise TimeoutError("Test did not release reservation")
                    return allowance

            with ThreadPoolExecutor(max_workers=3) as pool:
                jobs = [pool.submit(job) for _ in range(3)]
                try:
                    ready.wait(timeout=5)
                    now = hosted.time.time()
                    self.assertEqual(hosted.capacity(service, now), 0)
                    active = hosted.budget(service, now)
                    self.assertEqual(len(active["pending"]), 3)
                    self.assertEqual([seconds for _, seconds in active["runs"]], [1200] * 3)
                    with self.assertRaises(ResearchLimit), reservation(service):
                        pass
                finally:
                    finish.set()
                self.assertEqual([job.result(timeout=5) for job in jobs], [1200] * 3)
            reconciled = hosted.budget(service, hosted.time.time())
            self.assertEqual([start for start, _ in reconciled["runs"]], [start for start, _ in active["runs"]])
            self.assertEqual(reconciled["pending"], {})
            self.assertTrue(all(seconds < 1200 for _, seconds in reconciled["runs"]))
            for _ in range(21):
                with reservation(service):
                    pass
            with self.assertRaises(ResearchLimit), reservation(service):
                pass
            self.assertEqual(hosted.check_budget(service, hosted.time.time() + 86401), 1200)

    def test_scarce_budget_is_split_into_useful_slots(self):
        with tempfile.TemporaryDirectory() as directory:
            service = Path(directory)
            now = hosted.time.time()
            (service/"hosted-budget.json").write_text(json.dumps(
                {"runs": [[now, hosted.ACTIVE_SECONDS - 1000]], "retry_after": 0}))
            self.assertEqual(hosted.capacity(service, now), 3)
            with reservation(service) as first, reservation(service) as second, reservation(service) as third:
                self.assertEqual((first, second, third), (333, 333, 334))
                self.assertEqual(hosted.capacity(service, hosted.time.time()), 0)

    def test_expired_reservation_retains_full_charge(self):
        with tempfile.TemporaryDirectory() as directory:
            service = Path(directory)
            now = hosted.time.time()
            ledger = {"runs": [[now, 1200]] * 3, "retry_after": 0,
                      "pending": {str(i): {"start": now, "expires_at": now + 1230} for i in range(3)}}
            (service/"hosted-budget.json").write_text(json.dumps(ledger))
            self.assertEqual(hosted.capacity(service, now), 0)
            state = hosted.budget(service, now + 1231)
            self.assertEqual(state["pending"], {})
            self.assertEqual(hosted.remaining_seconds(state), hosted.ACTIVE_SECONDS - 3600)
            self.assertEqual(hosted.capacity(service, now + 1231), 3)

    def test_migrates_recent_usage_and_enforces_remaining_minutes(self):
        from datetime import datetime, timezone
        with tempfile.TemporaryDirectory() as directory:
            service = Path(directory)
            receipts = service / "checkout/campaign/method-runs"
            receipts.mkdir(parents=True)
            now = hosted.time.time()
            date = datetime.fromtimestamp(now - 20, timezone.utc).isoformat()
            (receipts/"a.json").write_text(json.dumps(dict(started_at=date,
                hosted_invoked=True, hosted_elapsed_seconds=95)))
            (service/"hosted-hour.json").write_text(json.dumps({"started_at":now-19}))
            self.assertEqual(len(hosted.budget(service,now)["runs"]),1)
            ledger = {"runs":[[now, 5670]], "retry_after":0}
            (service/"hosted-budget.json").write_text(json.dumps(ledger))
            with reservation(service) as allowance:
                self.assertEqual(allowance, 90)
            ledger["runs"][0][1] = 5710
            (service/"hosted-budget.json").write_text(json.dumps(ledger))
            with self.assertRaises(ResearchLimit), reservation(service):
                pass

    def test_provider_cooldown(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with reservation(root):
                with self.assertRaises(hosted.ProviderUsageLimit), reservation(root):
                    raise hosted.ProviderUsageLimit()
                retry_after = hosted.budget(root, hosted.time.time())["retry_after"]
            state = hosted.budget(root, hosted.time.time())
            self.assertEqual(state["retry_after"], retry_after)
            self.assertEqual(len(state["runs"]), 2)
            self.assertEqual(state["pending"], {})
            self.assertEqual(hosted.capacity(root, hosted.time.time()), 0)
            with self.assertRaises(ResearchLimit), reservation(root):
                pass


class HostedRoutingTest(unittest.TestCase):
    def test_login_timeout_leaves_slot_free(self):
        import subprocess
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text(json.dumps({"hosted_codex": "/fake/codex"}))
            with patch.object(hosted, "SERVICE", root), patch.object(subprocess, "run",
                    side_effect=subprocess.TimeoutExpired("codex login status", 15)) as run:
                with self.assertRaises(hosted.PreflightUnavailable):
                    hosted.generate("test", {})
                self.assertFalse((root / "hosted-hour.json").exists())
                (root/"hosted-budget.json").write_text(json.dumps({"runs": [[hosted.time.time(), 240]] * 24, "retry_after": 0}))
                with self.assertRaises(ResearchLimit):
                    hosted.generate("test", {})
                run.assert_called_once()

    def test_cli_receives_problem_model_and_effort(self):
        for problem, stage, model, effort in [
                ("refined-bmv", "solve", "gpt-6.2-astra", "medium"),
                ("refined-bmv", "math_review", "gpt-6.2-astra", "medium"),
                ("refined-bmv", "priority_review", "gpt-6.2-sol", "low"),
                ("refined-bmv", "scout", "gpt-6.2-sol", "low"),
                ("golay43", "solve", "gpt-6.2-sol", "low"),
                ("new-problem", "solve", "gpt-6.2-sol", "low")]:
            with self.subTest(problem=problem, stage=stage), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                cli = root / "codex"
                cli.write_text("""#!/usr/bin/env python3
import json, sys
from pathlib import Path
if sys.argv[1] == 'login':
    print('Logged in using ChatGPT')
else:
    Path(sys.argv[sys.argv.index('-o')+1]).write_text(json.dumps(sys.argv))
""")
                cli.chmod(0o700)
                (root / "settings.json").write_text(json.dumps({"hosted_codex": str(cli)}))
                with patch.object(hosted, "SERVICE", root):
                    args = hosted.generate("check", {}, problem_id=problem, stage=stage)
                self.assertEqual(args[args.index("--model")+1], model)
                self.assertIn(f'model_reasoning_effort="{effort}"', args)
