import hashlib
import hmac
import json
import os
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "exchange"))
import lab_partner
import research_orders as orders
import research_wallet as wallet

SERVICE = "lab.fixture.reference"
PARAMS = {"sample": "reference-water"}


class NonQuantumPurchases(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.directory = base / "contracts.json"
        self.lab = {
            "id": "fixture",
            "mode": "test",
            "stripe_account": "acct_Synthetic",
            "token_sha256": "a" * 64,
            "services": [
                {
                    "id": "reference",
                    "method": "water_conductivity",
                    "sample_id": "reference-water",
                    "sample_name": "Synthetic control",
                    "price_cents": 2450,
                    "payout_cents": 2200,
                    "method_description": "Measure conductivity on stocked water",
                    "source": "https://example.test/standing-contract",
                    "delivery_hours": 24,
                }
            ],
        }
        self.directory.write_text(json.dumps([self.lab]))
        self.enterContext(
            patch.dict(
                os.environ,
                {
                    "OO_BILLING_MODE": "test",
                    "OO_RESEARCH_DB": str(base / "buyer"),
                    "TOORUS_LAB_CONTRACTS": str(self.directory),
                    "OO_BILLING_DB": str(base / "ledger"),
                    "OO_STRIPE_KEY": "sk_test_fixture",
                    "OO_MAX_DEPOSIT_CENTS": "50000",
                },
            )
        )
        self.sessions = {}

        def stripe(method, resource, fields=None, retry_key=None, mode="test"):
            if method == "POST":
                sid = "cs_test_" + retry_key
                self.sessions[sid] = {
                    "client_reference_id": retry_key,
                    "livemode": False,
                    "id": sid,
                    "mode": "payment",
                    "currency": "usd",
                    "amount_total": int(
                        fields["line_items[0][price_data][unit_amount]"]
                    ),
                    "status": "complete",
                    "payment_status": "paid",
                    "url": "https://checkout.stripe.com/fixture",
                    "payment_intent": {
                        "latest_charge": {
                            "amount": int(
                                fields["line_items[0][price_data][unit_amount]"]
                            ),
                            "paid": True,
                            "disputed": False,
                            "amount_refunded": 0,
                        }
                    },
                }
                return self.sessions[sid]
            return self.sessions[resource.split("?")[0].strip("/")]

        self.enterContext(patch.object(wallet, "stripe_request", side_effect=stripe))

    def fund(self, amount=5000):
        wallet.fund_research("deposit", amount)
        return wallet.confirm_research_funding("deposit")["wallet"]

    def quote(self, key="order"):
        return orders.quote_research_order(SERVICE, PARAMS, key)["quote_id"]

    def test_checkout_to_raw_delivery_and_supplier_transfer(self):
        self.assertEqual(self.fund(50000)["available_cents"], 50000)
        self.assertEqual(len(self.sessions), 1)
        ref = self.quote()
        self.assertEqual(ref, self.quote())
        with self.assertRaises(ValueError):
            orders.place_research_order(ref, 2449)
        self.assertEqual(orders.place_research_order(ref, 2450)["state"], "submitted")
        self.assertEqual(orders.place_research_order(ref, 2450)["state"], "submitted")
        self.assertEqual(wallet.research_balance()["held_cents"], 2450)
        self.assertEqual(
            lab_partner.supplier_request("other", "GET", "/supplier/orders", {}, {})[
                "orders"
            ],
            [],
        )
        self.assertEqual(
            lab_partner.supplier_request("fixture", "GET", "/supplier/orders", {}, {})[
                "orders"
            ][0]["order"],
            ref,
        )
        path = f"/supplier/orders/{ref}/deliver"
        raw = (
            "sample,observed_utc,instrument,value,unit\n"
            + f"reference-water,{datetime.now(timezone.utc).isoformat()},fixture-meter,91,uS/cm\n"
        )
        with self.assertRaises(ValueError):
            lab_partner.supplier_request(
                "fixture", "POST", path, {"raw_csv": raw.replace("uS/cm", "kg")}, {}
            )
        payment = Mock()
        payment.json.return_value = {
            "livemode": False,
            "id": "tr_Synthetic",
            "amount": 2200,
            "reversed": False,
            "currency": "usd",
            "destination": "acct_Synthetic",
            "transfer_group": "toorus_" + ref,
        }
        # Retry after a simulated lost response from Stripe: identical transfer idempotency key.
        import httpx

        with patch.object(
            lab_partner.httpx,
            "post",
            side_effect=[httpx.ReadTimeout("fixture"), payment],
        ) as post:
            self.assertEqual(
                lab_partner.supplier_request(
                    "fixture", "POST", path, {"raw_csv": raw}, {}
                )["settlement"],
                "pending",
            )
            for _ in range(2):
                self.assertEqual(
                    lab_partner.supplier_request(
                        "fixture", "POST", path, {"raw_csv": raw}, {}
                    )["transfer"],
                    "tr_Synthetic",
                )
            self.assertEqual(post.call_count, 2)
            self.assertEqual(post.call_args_list[0], post.call_args_list[1])
        result = orders.research_order_result(ref)
        self.assertEqual(
            result["result"]["sha256"], hashlib.sha256(raw.encode()).hexdigest()
        )
        self.assertEqual(result["result"]["raw_csv"], raw)
        self.assertEqual(wallet.research_balance()["available_cents"], 47550)
        self.assertEqual(wallet.research_balance()["held_cents"], 0)
        with patch.dict(os.environ, OO_RESEARCH_DB="/separate/buyer"):
            with self.assertRaises(ValueError):
                orders.research_order_result(ref)

    def test_webhook_credits_without_buyer_session_and_rejects_bad_signature(self):
        import funding_events

        wallet.fund_research("left", 50000)
        source = next(iter(self.sessions.values()))
        event = {
            "livemode": False,
            "type": "checkout.session.completed",
            "data": {"object": source},
        }
        raw = json.dumps(event).encode()
        stamp = str(int(time.time()))
        sig = hmac.new(
            b"fixture", stamp.encode() + b"." + raw, hashlib.sha256
        ).hexdigest()
        verified = funding_events.verified_event(raw, f"t={stamp},v1={sig}", "fixture")
        with self.assertRaises(ValueError):
            funding_events.verified_event(raw + b" ", f"t={stamp},v1={sig}", "fixture")
        with patch.dict(os.environ, OO_RESEARCH_DB="/different-context"):
            funding_events.process_event(verified)
            funding_events.process_event(verified)
            self.assertEqual(wallet.research_balance()["available_cents"], 0)
        self.assertEqual(wallet.research_balance()["available_cents"], 50000)

    def test_concurrent_orders_and_timeout(self):
        self.fund(2450)
        refs = [self.quote(i) for i in ("a", "b")]

        def place(ref):
            try:
                return orders.place_research_order(ref, 2450)["state"]
            except ValueError:
                return "insufficient"

        with ThreadPoolExecutor(max_workers=2) as pool:
            states = list(pool.map(place, refs))
        self.assertCountEqual(states, ["insufficient", "submitted"])
        with wallet.ledger() as db:
            db.execute(
                "UPDATE research_orders SET submitted=? WHERE state='submitted'",
                (int(time.time()) - 90000,),
            )
        self.assertEqual(wallet.research_balance()["available_cents"], 2450)
        self.assertEqual(
            orders.research_order_result(refs[states.index("submitted")])["state"],
            "failed",
        )

    def test_changed_contract_and_unavailable_service(self):
        self.fund()
        ref = self.quote()
        self.lab["stripe_account"] = "acct_Changed"
        self.directory.write_text(json.dumps([self.lab]))
        with self.assertRaisesRegex(ValueError, "Terms changed"):
            orders.place_research_order(ref, 2450)
        self.assertEqual(wallet.research_balance()["held_cents"], 0)
        with self.assertRaises(ValueError):
            orders.quote_research_order(SERVICE, {"sample": "unknown"}, "changed")

    def test_decline_releases_balance(self):
        self.fund()
        ref = self.quote()
        orders.place_research_order(ref, 2450)
        response = lab_partner.supplier_request(
            "fixture", "POST", f"/supplier/orders/{ref}/decline", {}, {}
        )
        self.assertEqual(response["buyer_charge_cents"], 0)
        self.assertEqual(wallet.research_balance()["available_cents"], 5000)
