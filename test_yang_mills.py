from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch

from lab import load, write
from ops import yang_mills as ym
from ops.hosted import ResearchLimit


class YangMillsCampaign(unittest.TestCase):
    def test_solver_challenge_and_retry(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            folder = root / ym.DIR
            folder.mkdir(parents=True)
            write(folder / "start.json", {"next_test": "seed"})
            stages = []
            def ask(prompt, fields, **options):
                stages.append(options["stage"])
                return dict(dict.fromkeys(fields, "example"), sources='["https://arxiv.org"]', scope="partial")
            with patch.object(ym, "measure") as measure:
                measure.return_value.__enter__.return_value = {}
                self.assertTrue(ym.run(root, ask, "2026-11-30"))
                self.assertFalse(ym.due(root, "2026-11-30"))
                self.assertTrue(ym.run(root, ask, "2026-12-01"))
                def denied(*args, **kwargs):
                    raise ResearchLimit
                self.assertFalse(ym.run(root, denied, "2026-12-02"))
                self.assertTrue(ym.due(root, "2026-12-02"))
            self.assertEqual(stages, ["solve", "math_review"])
            self.assertEqual(load(folder/"2026-12-01.json")["previous"], "2026-11-30.json")

    def test_reviewed_release_is_the_only_notification(self):
        release = dict(target=ym.TARGET, status="verified", scope="full_clay_statement",
                       statement_audit="https://example.org/a", independent_review="https://example.org/b",
                       clean_replay="https://example.org/c", priority_review="https://example.org/d")
        self.assertFalse(ym.reviewed_release(dict(release, scope="partial")))
        self.assertFalse(ym.reviewed_release(dict(release, clean_replay="pending")))
        with TemporaryDirectory() as td, patch.object(ym.subprocess, "run") as proc:
            root = Path(td)
            proc.return_value.returncode = 0
            proc.return_value.stdout = json.dumps(release).encode()
            self.assertTrue(ym.notify_release(root, root))
            self.assertFalse(ym.notify_release(root, root))
            self.assertEqual(sum(c.args[0][0]=="/usr/bin/osascript" for c in proc.call_args_list), 1)
