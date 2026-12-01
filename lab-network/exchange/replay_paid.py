# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp==1.30.0", "qiskit==2.6.2", "qiskit-ibm-runtime==0.52.1", "quickjs==1.19.4"]
# ///
"""Exercise the actual payment ledger and adapters using recorded-shaped Stripe and Braket replies."""

import json
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import quantum_agent as agent
import research_wallet as wallet


class PaidRoute(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(
            patch.dict(
                os.environ,
                OO_QUANTUM_DB=str(root / "alice.sqlite"),
                OO_BILLING_DB=str(root / "billing.sqlite"),
                OO_BILLING_MODE="live",
                OO_BRAKET_BUCKET="amazon-braket-fixture",
                OO_CHECKOUT_RETURN_URL="https://example.test/",
            )
        )
        prepared = json.loads(
            (
                Path(__file__).resolve().parents[1]
                / "evidence/quantum/rigetti-bell-order.json"
            ).read_text()
        )
        self.enterContext(
            patch.object(agent, "prepare_rigetti_order", return_value=prepared)
        )
        self.paid = False
        self.refunded = 0
        self.sessions = {}

        def stripe(method, path, fields=None, retry_key=None, mode="test"):
            if method == "POST":
                sid = "cs_" + retry_key
                self.sessions[sid] = {
                    "id": sid,
                    "client_reference_id": retry_key,
                    "amount_total": int(
                        fields["line_items[0][price_data][unit_amount]"]
                    ),
                    "mode": "payment",
                    "livemode": mode == "live",
                    "currency": "usd",
                    "url": "https://checkout.stripe.test/session",
                }
            else:
                sid = path.split("?")[0].lstrip("/")
            session = self.sessions[sid]
            return dict(
                session,
                status="complete" if self.paid else "open",
                payment_status="paid" if self.paid else "unpaid",
                payment_intent={
                    "latest_charge": {
                        "amount": session["amount_total"],
                        "paid": self.paid,
                        "disputed": False,
                        "amount_refunded": self.refunded,
                    }
                },
            )

        self.enterContext(patch.object(wallet, "stripe_request", side_effect=stripe))
        self.tasks = {}
        self.terminal = "COMPLETED"

        def aws(service, op, *args):
            if op == "create-quantum-task":
                req = json.loads(args[1])
                ref = req["clientToken"]
                if ref in self.tasks:
                    self.assertEqual(self.tasks[ref], req)
                self.tasks[ref] = req
                return {"quantumTaskArn": "arn:test/" + ref}
            ref = args[1].split("/")[-1]
            req = self.tasks[ref]
            return {
                "quantumTaskArn": args[1],
                "deviceArn": req["deviceArn"],
                "status": self.terminal,
                "outputS3Bucket": req["outputS3Bucket"],
                "outputS3Directory": req["outputS3KeyPrefix"] + "/task",
            }

        self.enterContext(patch.object(wallet, "aws_json", side_effect=aws))

        def s3(cmd, **kwargs):
            ref = next(p for p in cmd if p.startswith("s3://")).split("/")[-3]
            req = self.tasks[ref]
            data = {
                "taskMetadata": {"id": "arn:test/" + ref, "deviceId": req["deviceArn"]},
                "measurements": [[0, 0], [1, 1]] * 128,
                "measuredQubits": [0, 1],
            }
            return type("Output", (), {"stdout": json.dumps(data).encode()})()

        self.enterContext(patch.object(wallet.subprocess, "run", side_effect=s3))

    def fund(self, amount=1000):
        wallet.fund_research("deposit", amount)
        self.assertEqual(
            wallet.confirm_research_funding("deposit")["wallet"]["available_cents"], 0
        )
        self.paid = True
        wallet.confirm_research_funding("deposit")
        self.assertEqual(
            wallet.confirm_research_funding("deposit")["wallet"]["available_cents"],
            amount,
        )
        self.assertEqual(len(self.sessions), 1)

    def quote(self, number):
        return wallet.quote_rigetti("job-" + str(number), 2, ["h 0", "cx 0 1"], 256)[
            "quote_id"
        ]

    def test_unconfigured_live_funding(self):
        with patch.dict(os.environ, OO_BRAKET_BUCKET=""), self.assertRaises(ValueError):
            wallet.fund_research("deposit", 1000)
        self.assertFalse(self.sessions)

    def test_expired_quote(self):
        self.fund()
        ref = self.quote(1)
        wallet.approve_quote(ref, 41)
        with wallet.ledger() as db:
            db.execute("UPDATE purchases SET expires=0 WHERE ref=?", (ref,))
        with self.assertRaises(ValueError):
            wallet.book_rigetti(ref, 41)
        self.assertFalse(self.tasks)
        self.assertEqual(wallet.research_balance()["available_cents"], 1000)

    def test_delivery(self):
        self.fund()
        ref = self.quote(1)
        with self.assertRaises(ValueError):
            wallet.book_rigetti(ref, 41)
        wallet.approve_quote(ref, 41)
        with self.assertRaises(ValueError):
            wallet.book_rigetti(ref, 40)
        wallet.book_rigetti(ref, 41)
        wallet.book_rigetti(ref, 41)
        self.assertEqual(len(self.tasks), 1)
        self.assertEqual(wallet.research_balance()["held_cents"], 41)
        result = wallet.paid_rigetti_result(ref)
        self.assertEqual(result, wallet.paid_rigetti_result(ref))
        self.assertEqual(result["counts"], {"00": 128, "11": 128})
        self.assertEqual(
            wallet.research_balance(),
            {
                "mode": "live",
                "currency": "USD",
                "funded_cents": 1000,
                "held_cents": 0,
                "spent_cents": 41,
                "available_cents": 959,
            },
        )

    def test_failure(self):
        self.fund()
        ref = self.quote(1)
        wallet.approve_quote(ref, 41)
        wallet.book_rigetti(ref, 41)
        self.terminal = "FAILED"
        self.assertEqual(wallet.paid_rigetti_result(ref)["charged_cents"], 0)
        self.assertEqual(wallet.research_balance()["available_cents"], 1000)

    def test_refund_and_modes_and_buyers(self):
        self.fund()
        ref = self.quote(1)
        wallet.approve_quote(ref, 41)
        self.refunded = 1000
        with self.assertRaises(ValueError):
            wallet.book_rigetti(ref, 41)
        self.assertEqual(wallet.research_balance()["available_cents"], 0)
        with patch.dict(os.environ, OO_BILLING_MODE="test"):
            test_ref = self.quote(2)
            with self.assertRaises(ValueError):
                wallet.approve_quote(test_ref, 41)
            with self.assertRaises(ValueError):
                wallet.book_rigetti(ref, 41)
        with (
            patch.dict(os.environ, OO_QUANTUM_DB="/different/buyer.sqlite"),
            self.assertRaises(ValueError),
        ):
            wallet.paid_rigetti_result(ref)
        self.assertFalse(self.tasks)

    def test_racing_orders(self):
        self.fund(50)
        refs = [self.quote(i) for i in range(2)]
        for ref in refs:
            wallet.approve_quote(ref, 41)

        def attempt(ref):
            try:
                return wallet.book_rigetti(ref, 41)["state"]
            except ValueError:
                return "refused"

        with ThreadPoolExecutor(max_workers=2) as workers:
            self.assertEqual(
                sorted(workers.map(attempt, refs)), ["refused", "submitted"]
            )
        self.assertEqual(wallet.research_balance()["available_cents"], 9)

    def test_timeout_after_provider_accepts(self):
        self.fund()
        ref = self.quote(1)
        wallet.approve_quote(ref, 41)

        def lost(row):
            original(row)
            raise TimeoutError()

        original = wallet.send_task
        with (
            patch.object(wallet, "send_task", side_effect=lost),
            self.assertRaises(TimeoutError),
        ):
            wallet.book_rigetti(ref, 41)
        self.assertEqual(wallet.research_balance()["held_cents"], 41)
        wallet.book_rigetti(ref, 41)
        self.assertEqual(len(self.tasks), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
