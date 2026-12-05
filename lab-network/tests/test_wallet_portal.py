import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "exchange"))
from research_accounts import ResearchAccounts
from wallet_http import buyer_app
from wallet_identity import account


def digest(key):
    return hashlib.sha256(key.encode()).hexdigest()


def bound_buyer() -> dict:
    return {"buyer": Path(account()[0]).stem}


class WalletPortal(TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.roster = Path(directory) / "buyers.json"
        self.roster.write_text(
            json.dumps([{"buyer": "invited", "token_sha256": digest("invitation")}])
        )
        self.base = "http://127.0.0.1:8765"

    def client(self, cap=2, hourly=1):
        app = buyer_app(
            self.roster,
            (bound_buyer,),
            "https://wallet.example",
            ResearchAccounts(self.roster, cap, hourly),
        )
        return self.enterContext(TestClient(app, base_url=self.base))

    def rpc(self, client, token, name, args=None):
        return client.post(
            "/mcp",
            headers={
                "Authorization": "Bearer " + token,
                "Accept": "application/json, text/event-stream",
                "Origin": "https://wallet.example",
                "Host": "wallet.example",
            },
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": name, "arguments": args or {}},
            },
        )

    def buyer(self, client, token):
        response = self.rpc(client, token, "bound_buyer")
        self.assertEqual(response.status_code, 200)
        result = response.json()["result"]
        return (
            result.get("structuredContent") or json.loads(result["content"][0]["text"])
        )["buyer"]

    def test_enrollment_key_recovery_isolation_and_limits(self):
        client = self.client()
        payload = {"token_sha256": digest("new-fixture-buyer")}
        self.assertTrue(client.get("/accounts").json()["self_service_enabled"])
        self.assertEqual(
            client.post(
                "/accounts", json=payload, headers={"Origin": "https://wrong.example"}
            ).status_code,
            403,
        )
        self.assertEqual(
            client.post("/accounts", json={"token_sha256": "short"}).status_code, 400
        )
        self.assertEqual(client.post("/accounts", json=payload).status_code, 201)
        self.assertEqual(client.post("/accounts", json=payload).status_code, 200)
        self.assertEqual(
            client.post(
                "/accounts", json={"token_sha256": digest("extra")}
            ).status_code,
            429,
        )
        buyer = self.buyer(client, "new-fixture-buyer")
        self.assertNotEqual(buyer, self.buyer(client, "invitation"))
        self.assertEqual(self.rpc(client, "wrong", "bound_buyer").status_code, 401)
        closed = self.client(0)
        self.assertEqual(self.buyer(closed, "new-fixture-buyer"), buyer)
        self.assertFalse(closed.get("/accounts").json()["self_service_enabled"])
        self.assertEqual(
            closed.post("/accounts", json={"token_sha256": digest("new")}).status_code,
            403,
        )
        full = self.client(1, 30)
        self.assertEqual(
            full.post(
                "/accounts", json={"token_sha256": digest("overcap")}
            ).status_code,
            409,
        )
        path = self.roster.parent / ".research-accounts.sqlite"
        self.assertNotIn(b"new-fixture-buyer", path.read_bytes())

    def test_general_service_uses_buyer_ledger(self):
        from research_http import build_app

        env = {
            "OO_RESEARCH_SELF_SERVE_LIMIT": "1",
            "OO_RESEARCH_PUBLIC_ORIGIN": "https://wallet.example",
            "OO_BILLING_DB": str(self.roster.parent / "wallet.sqlite"),
            "OO_BILLING_MODE": "test",
        }
        with (
            patch.dict(os.environ, env),
            TestClient(build_app(self.roster), base_url=self.base) as client,
        ):
            self.assertEqual(client.get("/pay").status_code, 200)
            self.assertEqual(
                client.post(
                    "/accounts", json={"token_sha256": digest("second")}
                ).status_code,
                201,
            )

            def balance(token):
                result = self.rpc(client, token, "research_balance").json()["result"]
                self.assertFalse(result.get("isError"), result)
                return result.get("structuredContent") or json.loads(
                    result["content"][0]["text"]
                )

            self.assertEqual(balance("invitation")["available_cents"], 0)
            self.assertEqual(
                client.get(
                    "/supplier/orders", headers={"Authorization": "Bearer invitation"}
                ).status_code,
                401,
            )
            self.assertEqual(
                client.get(
                    "/supplier/orders", headers={"Origin": "https://wrong.example"}
                ).status_code,
                403,
            )
            # Already-settled test deposit, without calling a payment processor.
            from contextlib import closing

            with closing(sqlite3.connect(env["OO_BILLING_DB"])) as db, db:
                buyer_id = digest(
                    str((self.roster.parent / "invited.sqlite").resolve())
                )
                db.execute(
                    "INSERT INTO funding(ref,buyer,mode,request,amount,credited,created) VALUES(?,?,?,?,?,?,?)",
                    (
                        "settled-fixture",
                        buyer_id,
                        "test",
                        "previous-deposit",
                        50000,
                        50000,
                        1,
                    ),
                )
            self.assertEqual(balance("invitation")["available_cents"], 50000)
            self.assertEqual(balance("second")["available_cents"], 0)
            self.assertEqual(
                self.rpc(client, "unknown", "research_balance").status_code, 401
            )
