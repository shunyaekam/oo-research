from pathlib import Path
import json
import os
import subprocess
import tempfile
import unittest

from ops import solve_efficiency as efficiency


class SolveEfficiencyTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.git("init", "-q")
        self.git("config", "user.email", "research@example.test")
        self.git("config", "user.name", "Research Test")

    def git(self, *args, date="2026-12-02T00:00:00+00:00"):
        env = dict(os.environ, GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date)
        return subprocess.check_output(["git", *args], cwd=self.root, env=env, text=True).strip()

    def commit(self, message, *, date="2026-12-02T00:00:00+00:00"):
        self.git("add", ".")
        self.git("commit", "-qm", message, "--allow-empty", date=date)
        return self.git("rev-parse", "HEAD")

    def save(self, relative, item):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(item))

    def save_run(self, identifier, revision, **updates):
        run = dict(run_id=identifier, problem_id="PHYS-test", stage="scout", method="benchmark-paper-intake",
                   revision=revision, started_at="2026-12-02T00:00:00Z", status="completed",
                   elapsed_seconds=10, outcome="shortlist", model="fixture-model", hosted_invoked=True,
                   hosted_elapsed_seconds=8, usage=None, usage_complete=False)
        run.update(updates)
        self.save(f"campaign/method-runs/{identifier}.json", run)
        return run

    def test_policy_is_ancestry_even_with_misleading_timestamps_and_a_merge(self):
        hourly = self.commit("hourly", date="2026-12-03T12:00:00+00:00")
        daily = self.commit("serial", date="2026-12-01T12:00:00+00:00")
        serial_job = self.commit("serial job")
        self.git("branch", "serial-side", serial_job)
        parallel = self.commit("parallel")
        self.git("checkout", "-q", "--detach", hourly)
        unrelated = self.commit("side work", date="2026-12-02T03:00:00+00:00")
        self.git("checkout", "-q", "--detach", parallel)
        self.git("merge", "--no-edit", unrelated)
        parallel_job = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "serial-side")
        serial_after_parallel = self.commit("still serial", date="2026-12-04T00:00:00+00:00")
        classify, available = efficiency.revision_classifier(self.root, daily, parallel)
        self.assertTrue(available)
        self.assertEqual(
            [classify(revision) for revision in
             (hourly, daily, serial_job, serial_after_parallel, parallel, parallel_job, unrelated, "a" * 40, None)],
            ["hourly", "daily_serial", "daily_serial", "daily_serial", "daily_parallel", "daily_parallel",
             "unclassified", "unclassified", "unclassified"],
        )
        classify, available = efficiency.revision_classifier(self.root, daily, "b" * 40)
        self.assertFalse(available)
        self.assertEqual(classify(hourly), "unclassified")

    def test_failures_tokens_overlap_and_available_zero(self):
        hourly = self.commit("hourly")
        daily = self.commit("serial")
        parallel = self.commit("parallel")
        complete = dict(input_tokens=40, cached_input_tokens=25, output_tokens=7)
        partial = dict(input_tokens=10, cached_input_tokens=5, output_tokens=3)
        self.save_run("one", parallel, usage=complete, usage_complete=True)
        self.save_run("two", parallel, started_at="2026-12-02T00:00:04Z", status="timeout",
                      outcome=None, usage=partial)
        self.save_run("preflight", parallel, hosted_invoked=False, hosted_elapsed_seconds=None,
                      status="failed", outcome=None, usage=complete)
        self.save_run("running", parallel, started_at="2026-12-02T00:01:00Z", status="running",
                      outcome=None, hosted_invoked=False, hosted_elapsed_seconds=None, elapsed_seconds=None)
        self.save_run("unmetered", daily)
        self.save_run("hourly", hourly, model=None, usage=dict.fromkeys(efficiency.TOKEN_FIELDS, 0))
        report = efficiency.build(self.root, daily=daily, parallel=parallel)
        data = report["cohorts"]["daily_parallel"]["benchmark_runs"]
        self.assertEqual(data["status"], {"completed": 1, "timeout": 1, "failed": 1, "running": 1})
        self.assertEqual(data["hosted_confirmed"], 2)
        self.assertEqual(data["hosted_intended"], 4)
        self.assertEqual(data["hosted_agent_seconds"], {"seconds": 16, "covered": 2, "runs": 2})
        self.assertEqual(data["hosted_stage_wall"]["occupied_wall_seconds"], 14)
        self.assertEqual(data["hosted_stage_wall"]["peak_overlapping_intervals"], 2)
        self.assertEqual(data["stage_seconds"], {"seconds": 30, "covered": 3, "runs": 4})
        self.assertEqual(data["tokens"]["with_complete_usage"], 1)
        self.assertEqual(data["tokens"]["with_observed_usage"], 2)
        self.assertEqual(data["tokens"]["observed_totals"]["uncached_input_tokens"], 20)
        self.assertEqual(data["tokens"]["complete_totals"]["output_tokens"], 7)
        self.assertIsNone(report["cohorts"]["daily_serial"]["benchmark_runs"]["tokens"]["observed_totals"])
        self.assertIsNone(report["cohorts"]["hourly"]["benchmark_runs"]["hosted_agent_seconds"]["seconds"])
        self.assertEqual(report["cohorts"]["daily_parallel"]["exact_checker_outputs"], [])
        self.assertIsNone(report["cohorts"]["daily_parallel"]["accepted_external_full_solves"])
        self.assertIsNone(report["publication_and_board"]["release_certificates"])

    def test_review_receipts_and_board_credit_stay_separate(self):
        hourly = self.commit("hourly")
        daily = self.commit("serial")
        parallel = self.commit("parallel")
        base = "campaign/scouting/continue-test.json"
        challenge = base.replace(".json", "-challenge.json")
        self.save(base, dict(lead={"id": "PHYS-test"}, completed_at="2026-12-01T23:59:59Z"))
        self.save(challenge, dict(lead={"id": "PHYS-test"}, completed_at="2026-12-02T00:00:09Z",
                                  review={"verdict": "shortlist", "evidence_kind": "new_claim"}))
        self.save_run("review", daily, method="independent-benchmark-challenge", evidence=challenge,
                      evidence_kind="new_claim")
        self.save(efficiency.LEFT_TO_SOLVE_PATH, {"solutions": [{"id": "PHYS-test", "outcome": "known",
                                                                "accepted_at": "2026-12-02T00:01:00Z"}]})
        self.save(efficiency.BOARD_PATH, {"board": {"full_solutions": 1, "checked_at": "2026-12-02T00:01:00Z"}})
        publication = self.commit("external acceptance")
        report = efficiency.build(self.root, daily=daily, parallel=parallel, publication_ref=publication)
        cohorts = report["cohorts"]
        self.assertEqual(cohorts["daily_serial"]["paired_review_turnaround"]["median_seconds"], 10)
        self.assertEqual(cohorts["daily_serial"]["benchmark_runs"]["outcomes"], {"shortlist": 1})
        self.assertEqual(cohorts["daily_serial"]["benchmark_runs"]["evidence_kinds"], {"new_claim": 1})
        self.assertEqual(cohorts["daily_serial"]["exact_checker_outputs"], [])
        self.assertTrue(all(cohort["accepted_external_full_solves"] is None for cohort in cohorts.values()))
        self.assertEqual(report["publication_and_board"]["unsolved_science"]["full_solutions"], 1)

    def test_certificate_requires_same_witness_and_run_in_the_research_snapshot(self):
        hourly = self.commit("hourly")
        daily = self.commit("serial")
        parallel = self.commit("parallel")
        contract = {"mode": "full_construction"}
        contract_hash = efficiency.fingerprint(contract)
        witness = {"value": 12}
        witness_hash = efficiency.fingerprint(witness)
        packet_path = "campaign/proof-flow/test.json"
        self.save("discovery/proof-contracts.json", {"PHYS-test": contract})
        self.save(packet_path, {"contract_hash": contract_hash, "problem_id": "PHYS-test",
                                "attempts": [{"witness": witness, "witness_hash": witness_hash,
                                              "result": {"decisive": True}}]})
        self.save_run("solve", daily, stage="solve", method="notebook-witness", outcome="decisive_witness",
                      evidence=packet_path, contract_hash=contract_hash, witness_hash=witness_hash,
                      attempt_number=1)
        snapshot = self.commit("recorded")
        self.save(efficiency.CERTIFICATES_PATH, {"PHYS-test": {"file": "test.json"}})
        self.save("certificates/test.json", {"witness": witness, "contract_hash": contract_hash,
                                            "research_commit": snapshot})
        publication = self.commit("published")
        self.save_run("later", parallel, stage="solve", method="notebook-witness", outcome="decisive_witness",
                      evidence=packet_path, contract_hash=contract_hash, witness_hash=witness_hash,
                      attempt_number=1, started_at="2026-12-02T00:00:30Z")
        report = efficiency.build(self.root, daily=daily, parallel=parallel, publication_ref=publication)
        self.assertEqual(report["cohorts"]["daily_serial"]["attributed_release_certificates"], ["PHYS-test"])
        self.assertEqual(len(report["cohorts"]["daily_serial"]["exact_checker_outputs"]), 1)
        self.assertEqual(report["cohorts"]["daily_parallel"]["exact_checker_outputs"], [])
        self.assertEqual(report["publication_and_board"]["release_certificates"][0]["worker_solve"],
                         {"epoch": "daily_serial", "run_id": "solve"})
        self.save("certificates/test.json", {"witness": witness, "contract_hash": contract_hash,
                                            "research_commit": parallel})
        unlinked = self.commit("certificate without link")
        report = efficiency.build(self.root, daily=daily, parallel=parallel, publication_ref=unlinked)
        self.assertIsNone(report["publication_and_board"]["release_certificates"][0]["worker_solve"])


if __name__ == "__main__":
    unittest.main()
