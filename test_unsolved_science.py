from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from lab import write
from ops.proof_flow import dispatch
from ops.scout import pending, screen
from ops.unsolved_science import CATALOGUE, QUEUE, build_queue


class UnsolvedScienceTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.now = datetime.now(timezone.utc)
        self.problem = dict(id="PHYS-0001", title="Fixture", statement="Quantified fixture",
                            domain="Physical Sciences", field="Physics & Astronomy", status="open",
                            source_type="curated_flagship", verification={"criteria": "exact"},
                            sources=[], subfield="Quantum Physics", spec_audit="verified_spec")
        self.milestone = dict(id="PHYS-0001.M1", parent_problem_id="PHYS-0001", status="open")

    def save(self, relative, value):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        write(path, value)

    def fixture(self):
        self.save("web/data/shards/physical-sciences.json", [
            self.problem,
            dict(self.problem, id="PHYS-0002", field="Engineering"),
            dict(self.problem, id="ASTR-0003"),
            dict(self.problem, id="PHYS-0004", source_type="openalex_literature"),
            dict(self.problem, id="PHYS-0005", status="solved"),
        ])
        self.save("web/data/milestones.json", [self.milestone])
        self.save("web/data/graveyard.json", [
            dict(problem_id="PHYS-0001", approach="old approach", reason="test", category="theoretical_barrier"),
        ])
        rules = self.root / "tools/submission_lib.py"
        rules.parent.mkdir()
        rules.write_text('raise RuntimeError("Upstream code must not execute")\n'
                         'POINTS = {"solution": 500, "milestone": 150, "spec_audit": 50, '
                         '"reduction": 40, "dead_end": 20, "replication": 40}\n')
        self.save("discovery/targets.json", [])
        self.save("campaign/catalogue-index/left-to-solve.json", {"rows": [
            dict(id="lts-old", source="Left to Solve", url="https://lefttosolve.com/p/old",
                 title="Old", physics=True, kind="problem", status="open"),
        ]})
        self.save("campaign/left-to-solve/proof-queue.json", {"targets": [{"id": "old"}]})

    def merge_milestone(self, **extra):
        self.save("submissions/solutions/PHYS-0001/alice-fixture.json",
                  dict(problem_id="PHYS-0001", contribution_type="milestone",
                       milestone_id=self.milestone["id"], summary="Prior fixture", **extra))

    def test_queue_filters_scope_and_records_merge_separately_from_credit(self):
        self.fixture()
        self.merge_milestone(replication_of="prior-claim")
        queue = build_queue(self.root, "test-pin", self.now)
        self.assertEqual(queue["physics_count"], 2)
        self.assertEqual(queue["scoring_rules"]["independent_replication"], 40)
        self.assertEqual([target["id"] for target in queue["targets"]], ["PHYS-0001"])
        lead = queue["targets"][0]
        self.assertFalse(lead["milestones"][0]["already_claimed"])
        self.assertEqual(lead["prior_contributions"][0]["status"], "merged_upstream")
        self.assertNotIn("points", lead)
        self.merge_milestone()
        queue = build_queue(self.root, "test-pin", self.now)
        self.assertTrue(queue["targets"][0]["milestones"][0]["already_claimed"])

    def test_record_has_a_separate_stable_solver_assignment(self):
        from lab import load
        from ops.scout import pick_benchmark
        self.fixture()
        record = dict(quantity="exact distance at fixed rate", direction="max", best_known=6,
                      beat_this="At least seven at the stated rate", as_of="2026-12-02")
        self.save("seed/frontier_targets.json", {"targets": [
            {"problem_id": "PHYS-0001", "frontier": record}]})
        queue = build_queue(self.root, "pin", self.now)
        lead, path = pick_benchmark(self.root, queue, set())
        self.assertEqual(lead["frontier"], record)
        self.assertEqual(lead["question"], record["beat_this"])
        self.assertEqual(lead["parent_question"], self.problem["statement"])
        self.assertTrue(any(t["question"] == self.problem["statement"] for t in queue["targets"]))
        self.save(path, {"review": {"verdict": "insufficient_evidence"}})
        shard = "web/data/shards/physical-sciences.json"
        rows = load(self.root / shard)
        rows[0]["frontier"] = dict(record, as_of="2026-12-03")
        self.save(shard, rows)
        queue = build_queue(self.root, "next-pin", self.now)
        self.assertNotIn("frontier", pick_benchmark(self.root, queue, set())[0])
        rows[0]["frontier"]["best_known"] = 8
        self.save(shard, rows)
        queue = build_queue(self.root, "next-pin", self.now)
        new_lead, new_path = pick_benchmark(self.root, queue, set())
        self.assertEqual(new_lead["frontier"]["best_known"], 8)
        self.assertNotEqual(new_path, path)

    def test_benchmark_attempt_and_independent_challenge_keep_archives_inactive(self):
        self.fixture()
        queue = build_queue(self.root, "test-pin", self.now)
        self.save(QUEUE, queue)
        handoff = [{"kind": "dead_end", "source": "https://example.org/pull/636"}]
        self.save("discovery/unsolved-science-inflight.json", {"PHYS-0001": handoff})
        lead, first = pending(self.root)
        self.assertEqual(lead["catalogue"], CATALOGUE)
        self.assertEqual(lead["local_handoff"], handoff)
        attempts = []

        def ask(prompt, fields, **options):
            attempts.append((prompt, options))
            result = {field: "fixture" for field in fields}
            return dict(result, verdict="shortlist", primary_sources='["https://example.org/source"]')

        screen((lead, first), ask)
        lead, second = pending(self.root)
        self.assertEqual(second.name, first.stem + "-challenge.json")
        self.assertEqual(lead["prior_attempt"]["remaining_obligation"], "fixture")
        screen((lead, second), ask)
        self.assertIn("fresh independent challenge", attempts[1][0])
        self.assertEqual(attempts[1][1]["prior_proof"], "fixture")
        self.assertIsNone(pending(self.root))

        queue["targets"][0]["question"] = "Revised target"
        self.save(QUEUE, queue)
        self.assertNotEqual(pending(self.root)[1], first)
        queue["checked_at"] = (self.now - timedelta(days=2)).isoformat()
        self.save(QUEUE, queue)
        self.assertIsNone(pending(self.root))

    def test_parallel_wave_keeps_distinct_quantum_problems_and_sources(self):
        from ops.scout import benchmark_job, benchmark_wave
        self.fixture()
        q = build_queue(self.root, "pin", self.now)
        rows = [dict(id=pid, title=title, checker=False, source=source, route="read_primary_source")
                for pid, title, source in [
                    ("PHYS-Q1", "Finite quantum channel", "https://arxiv.org/abs/2000.01234v1"),
                    ("PHYS-Q2", "Quantum version two", "https://arxiv.org/pdf/2000.01234v2"),
                    ("PHYS-Q3", "Qubit experiment", "https://example.org/q3"),
                    ("PHYS-Q4", "Open qubit question", "https://example.org/q4"),
                    ("PHYS-C5", "Classical relativity", "https://example.org/c5")]]
        self.save(QUEUE, dict(q, targets=[], screening=rows))
        primary = benchmark_job(self.root)
        self.assertEqual(benchmark_wave(self.root, primary, 0), [])
        wave = benchmark_wave(self.root, primary, 3)
        self.assertEqual([j[0]["id"] for j in wave], ["PHYS-Q1", "PHYS-Q3", "PHYS-Q4"])
        self.assertTrue(all(x[1] != y[1] for i,x in enumerate(wave) for y in wave[i+1:]))
        self.assertEqual(benchmark_job(self.root, only="PHYS-Q4")[0]["id"], "PHYS-Q4")

    def test_timeout_retry_rotates_and_returns_to_exact_task(self):
        from ops.scout import benchmark_job, record_timeout
        self.fixture()
        queue = build_queue(self.root, "test-pin", self.now)
        first = queue["targets"][0]
        other = dict(first, id="PHYS-0010")
        self.save(QUEUE, dict(queue, targets=[first, other]))
        _, receipt = benchmark_job(self.root)
        record_timeout(receipt, self.now.isoformat())
        item, retry = benchmark_job(self.root)
        self.assertEqual((retry, item["previous_timeouts"]), (receipt, 1))
        record_timeout(receipt, self.now.isoformat())
        self.assertEqual(benchmark_job(self.root)[0]["id"], other["id"])
        self.save(QUEUE, dict(queue, targets=[first]))
        self.assertEqual(benchmark_job(self.root)[1], receipt)
        self.save(QUEUE, dict(queue, targets=[first, other]))
        record_timeout(receipt, (self.now - timedelta(hours=3)).isoformat())
        self.assertEqual(benchmark_job(self.root)[1], receipt)

    def test_ranked_paper_section_and_pending_independent_review(self):
        self.fixture()
        shard = self.root / "web/data/shards/physical-sciences.json"
        from lab import load
        rows = load(shard)
        row = dict(self.problem, id="ARXP-30034", source_type="arxiv_preprint",
                   sources=[{"url": "http://arxiv.org/abs/2404.02236v1"}])
        self.save("web/data/shards/physical-sciences.json", rows + [row])
        queue = build_queue(self.root, "test-pin", self.now)
        self.save(QUEUE, queue)
        lead, path = pending(self.root)
        self.assertEqual(lead["research_section"]["section"], "4.1")
        self.assertIn("primitive distance-regular", lead["question"])
        self.save(QUEUE, dict(queue, targets=[q for q in queue["targets"] if q["id"] == "PHYS-0001"]))
        _, earlier = pending(self.root)
        earlier.parent.mkdir(parents=True, exist_ok=True)
        write(earlier, {"review": {"verdict": "shortlist", "proof_or_witness": "evidence",
                                   "primary_sources": "[]", "remaining_obligation": "review"}})
        self.save(QUEUE, queue)
        self.assertEqual(pending(self.root)[1].stem, earlier.stem + "-challenge")
        row["sources"] = [{"url": "https://arxiv.org/abs/2404.022360"}]
        self.save("web/data/shards/physical-sciences.json", rows + [row])
        self.assertFalse(any(q.get("research_section") for q in build_queue(
            self.root, "test-pin", self.now)["targets"]))

    def test_full_screen_and_intake_challenge(self):
        from lab import load
        self.fixture()
        shard = self.root / "web/data/shards/physical-sciences.json"
        row = dict(self.problem, id="ARXP-33333", source_type="arxiv_preprint",
                   sources=[{"url": "https://arxiv.org/abs/0000.1111"}], title="Finite spin chain")
        self.save("web/data/shards/physical-sciences.json", load(shard) + [row])
        queue = build_queue(self.root, "some-revision", self.now)
        self.save(QUEUE, queue)
        listed = {r["id"]: r["route"] for r in queue["screening"]}
        self.assertEqual(listed[row["id"]], "read_primary_source")
        self.assertEqual(listed["PHYS-0004"], "locate_primary_source")
        lead, path = pending(self.root)
        self.assertTrue(lead["source_intake"])
        path.parent.mkdir(parents=True)
        review = dict(verdict="shortlist", statement="Exact finite case", primary_sources="[]",
                      settlement_test="test", proof_or_witness="candidate", remaining_obligation="proof")
        write(path, {"review": review})
        challenge, dest = pending(self.root)
        self.assertEqual(challenge["question"], "Exact finite case")
        self.assertEqual(challenge["prior_attempt"], review)
        write(path, {"review": dict(review, evidence_kind="control_only")})
        self.assertNotEqual(pending(self.root)[1], dest)
        self.assertNotEqual(path, dest)

    def test_source_review_drives_one_bounded_solve_and_audit(self):
        from ops.scout import benchmark_job
        self.fixture()
        queue = build_queue(self.root, "pin", self.now)
        row = dict(id="PHYS-9999", title="Source problem", checker=None,
                   route="read_primary_source", source="https://example.org/paper")
        self.save(QUEUE, dict(queue, targets=[], screening=[row]))
        _, source = benchmark_job(self.root)
        review = dict(verdict="shortlist", statement="Exact question", primary_sources="[]",
                      settlement_test="test", proof_or_witness="prior proof", remaining_obligation="gap")
        self.save(source, {"review": review})
        _, audit = benchmark_job(self.root)
        self.save(audit, {"review": dict(review, next_calculation="none")})
        self.assertIsNone(benchmark_job(self.root))
        self.save(audit, {"review": dict(review, next_calculation="Differentiate matrix A at zero")})
        job, solve = benchmark_job(self.root)
        self.assertTrue(job["continuation"])
        self.assertFalse(job["source_intake"])
        self.assertEqual(job["remaining_obligation"], "Differentiate matrix A at zero")
        self.save(solve, {"review": dict(review, evidence_kind="new_claim")})
        job, replay = benchmark_job(self.root)
        self.assertIn("prior_attempt", job)
        self.save(replay, {"review": review})
        self.assertIsNone(benchmark_job(self.root))

    def test_registered_review_feeds_one_solver_and_only_new_claims_get_challenged(self):
        from ops.scout import benchmark_job

        self.fixture()
        queue = build_queue(self.root, "pin", self.now)
        target = queue["targets"][0]
        worksheet = "control.py"
        (self.root / worksheet).write_text("print(1)")
        section = dict(next_test="Try a new family", worksheet=worksheet, family_proof="prior.md")
        (self.root / "prior.md").write_text("Known family")
        target["research_section"] = section
        self.save(QUEUE, queue)
        lead, first = benchmark_job(self.root)
        review = dict(verdict="shortlist", proof_or_witness="one proof", primary_sources="[]",
                      remaining_obligation="difficult case")
        self.save(first, {"review": review})
        _, challenge = benchmark_job(self.root)
        self.save(challenge, {"review": review})
        lead, solve = benchmark_job(self.root)
        self.assertTrue(lead["continuation"])
        self.assertEqual(lead["basis_receipt"], challenge.name)
        self.assertEqual(lead["remaining_obligation"], review["remaining_obligation"])
        self.save(solve, {"review": dict(review, evidence_kind="control_only")})
        self.assertIsNone(benchmark_job(self.root))
        self.save(solve, {"review": dict(review, evidence_kind="new_claim")})
        audit_job = benchmark_job(self.root)
        self.assertEqual(audit_job[0]["basis_receipt"], solve.name)

        def review_once(prompt, fields, **options):
            self.assertIn("one critical step", prompt)
            self.assertNotIn("then attempt a distinct", prompt)
            self.assertNotIn("one proof", prompt)
            self.assertEqual(options["prior_proof"], "one proof")
            return dict({field: "value" for field in fields}, verdict="shortlist",
                        primary_sources='["https://example.org/theorem"]', evidence_kind="new_claim")
        screen(audit_job, review_once)
        self.assertIsNone(benchmark_job(self.root))
        (self.root / worksheet).write_text("print(2)")
        self.assertNotEqual(benchmark_job(self.root)[1], solve)

    def test_dispatch_preserves_independent_rotation_and_decisive_reviews(self):
        independent = (True, False, "b", "golay43")
        decisive = (False, False, "z", "other")
        self.assertEqual(dispatch([independent], True, "rotation", benchmark=True), ("benchmark_first", None))
        self.assertEqual(dispatch([independent], True, "benchmark_first", benchmark=True),
                         ("benchmark_second", None))
        self.assertEqual(dispatch([independent], True, "benchmark_second", benchmark=True),
                         ("rotation", independent))
        self.assertEqual(dispatch([independent, decisive], True, "rotation", benchmark=True),
                         ("review", decisive))

class SectionCreditTest(unittest.TestCase):
    def test_another_paper_section_requires_review_of_each_exact_submission(self):
        from hashlib import sha256
        from unittest.mock import patch
        from lab import load
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "discovery").mkdir()
            problem = dict(id="PHYS-0001", title="Paper", statement="Several questions",
                           domain="Physical Sciences", field="Physics & Astronomy", status="open",
                           source_type="curated_flagship", verification={}, sources=[dict(url="https://arxiv.org/abs/1234.5678")],
                           subfield="Quantum Physics", spec_audit="fixed")
            for name, data in [("shards/physical-sciences", [problem]), ("milestones", []), ("graveyard", [])]:
                path = root / "web/data" / (name + ".json")
                path.parent.mkdir(parents=True, exist_ok=True)
                write(path, data)
            claim = root / "submissions/solutions/PHYS-0001/prior.json"
            claim.parent.mkdir(parents=True)
            write(claim, dict(problem_id="PHYS-0001", contribution_type="solution", summary="Other question"))
            section = dict(parent=problem["id"], paper=problem["sources"][0]["url"], question="Remaining question",
                           reviewed_other_solutions=[dict(sha256=sha256(claim.read_bytes()).hexdigest())])
            write(root / "discovery/benchmark-sections.json", [section])
            with patch("ops.unsolved_science.ROOT", root), patch("ops.unsolved_science.scoring_rules", return_value={}):
                def build():
                    return build_queue(root, "abc", datetime.now(timezone.utc))
                self.assertEqual(build()["targets"][0]["question"], section["question"])
                write(claim, dict(load(claim), summary="Revised theorem"))
                self.assertEqual(build()["targets"], [])
