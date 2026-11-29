import unittest
from ops.proof_flow import dispatch


class DispatchTests(unittest.TestCase):
    def test_launchd_entrypoint_loads(self):
        from ops import worker
        self.assertTrue(callable(worker.run))

    def test_physics_rotation_and_intake_share_slots(self):
        golay=(True,False,"b","golay43")
        older=(True,False,"a","refined-bmv")
        ready=(False,False,"z","e27-schmidt")
        self.assertEqual(dispatch([golay,older],True,None),("scout",None))
        self.assertEqual(dispatch([golay,older],True,"scout"),("rotation",older))
        self.assertEqual(dispatch([golay,older,ready],True,None),("review",ready))
        self.assertEqual(dispatch([],False,None),("idle",None))

    def test_parked_statement_survives_catalogue_fallback(self):
        import json
        from datetime import datetime, timezone
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from ops.scout import pending
        from ops.witness import fingerprint

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            def save(name, data):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(data))

            url = "https://lefttosolve.com/p/example"
            row = dict(id="example", title="physics", kind="known", points=3,
                       statement="original", source="paper", difficulty=20)
            queue = dict(checked_at=datetime.now(timezone.utc).isoformat(), targets=[row])
            save("discovery/targets.json", [])
            save("discovery/parked-board-methods.json", {url: {"statement_hash":fingerprint("original")}})
            save("campaign/left-to-solve/proof-queue.json", queue)
            save("campaign/catalogue-index/test.json", {"rows":[{
                "id":"lts-example", "title":"physics","url":url,"kind":"problem","task_kind":"known",
                "status":"open","source":"Left to Solve","physics":True,"difficulty":20,"origin":"arXiv"
            }]})
            self.assertIsNone(pending(root))
            row["statement"] = "new formulation"
            save("campaign/left-to-solve/proof-queue.json", queue)
            self.assertEqual(pending(root)[0]["question"], "new formulation")
