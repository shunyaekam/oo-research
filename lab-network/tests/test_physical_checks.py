"""Regression checks for future observations, durable commitments and bounded hardware orders."""

import asyncio
import copy
from datetime import timedelta
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import sys

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
import physical_check as coast
import quantum_check as quantum


class PhysicalCheckTest(unittest.TestCase):
    def test_deadline_and_first_prediction_win(self):
        p = dict(
            protocol=coast.PROTOCOL,
            problem="example",
            station="8443970",
            baseline_mm=1000,
            last_residual_mm=12,
            target_utc=(coast.now() + timedelta(minutes=1)).isoformat(),
        )
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            first = coast.commit(state, p, 1045)
            self.assertEqual(first, coast.commit(state, p, None))
            with self.assertRaises(ValueError):
                coast.commit(state, p, 1030)
            with patch.object(
                coast, "now", return_value=coast.now() + timedelta(minutes=2)
            ):
                with self.assertRaises(ValueError):
                    coast.commit(state / "late", p, None)

    def test_flagged_and_baseline_wins(self):
        c = {"baseline_mm": 1000, "forecast_mm": 1060}
        row = dict(q="p", f="0,0,0,0", v="1.002")
        self.assertEqual(coast.grade(c, row)["improvement_mm"], -56)
        self.assertEqual(
            coast.grade(c, {**row, "f": "1,0,0,0"})["outcome"], "inconclusive"
        )
        with self.assertRaises(ValueError):
            coast.exact(
                [{"t": "2026-12-01 12:06", "v": "1"}], coast.stamp("2026-12-01 12:00")
            )

    def test_operator_routing_and_restart(self):
        routes = LAB.parent / "toorus/routes"
        spec = json.loads((routes / "quantum-contract.json").read_bytes())
        raw = json.loads((routes / "kingston.json").read_bytes())
        calls = []

        def wrapped(data):
            return SimpleNamespace(isError=False, structuredContent=data)

        async def call(name, args):
            calls.append(name)
            if name == "quantum_offers":
                return wrapped(
                    {
                        "offers": [
                            dict(
                                provider="rigetti",
                                device="paid",
                                qpu_usd=0.4,
                                submission="operator_approved_prepaid",
                            ),
                            dict(
                                provider="ibm",
                                device=raw["device"],
                                qpu_usd=0,
                                submission="allocation_required",
                            ),
                        ]
                    }
                )
            if name == "submit_open_quantum":
                self.assertEqual(args["device"], raw["device"])
                raw["order_id"] = args["order_id"]
                return wrapped({"state": "submitted"})
            self.assertEqual(name, "quantum_result")
            return wrapped(raw)

        client = SimpleNamespace(call_tool=call)
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            result = asyncio.run(quantum.acquire(spec, state, client))
            self.assertEqual(result["count"], 249)
            self.assertEqual(asyncio.run(quantum.acquire(spec, state, client)), result)
            self.assertEqual(
                calls, ["quantum_offers", "submit_open_quantum", "quantum_result"]
            )
            with self.assertRaises(ValueError):
                asyncio.run(
                    quantum.acquire({**spec, "replicate": "changed"}, state, client)
                )
            altered = copy.deepcopy(raw)
            altered["raw_shots"].reverse()
            with self.assertRaises(ValueError):
                quantum.grade(spec, altered, raw["device"], raw["order_id"])
