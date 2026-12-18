"""Verify signed expiring single-use HITL spend approval sheets and strict CSP."""

import hashlib
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import pytest
from starlette.testclient import TestClient

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))


def _extract_fragment_token(approve_url: str) -> str:
    parts = urlsplit(approve_url)
    assert not parts.query, "Approval token must never appear in query string"
    assert parts.fragment.startswith("token=")
    return parse_qs(parts.fragment)["token"][0]


def _make_org(client: TestClient, name: str = "Approval Lab") -> tuple[str, dict]:
    resp = client.post(
        "/orgs",
        json={"name": name},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    return data["org_id"], {"Authorization": "Bearer " + data["token"]}


def _stage_approval(client: TestClient, buyer_headers: dict, **overrides) -> dict:
    payload = {
        "endpoint_id": "ibm.quantum.run",
        "supplier": "ibm_quantum",
        "amount_micro": 12_500_000,
        "cap_micro": 5_000_000,
        "reason": "price_exceeds_cap",
        "request_summary": {"qubits": 5, "shots": 1024, "note": "Bell state check"},
        "eig_bits_per_usd": 0.42,
        "ttl_seconds": 900,
        **overrides,
    }
    resp = client.post(
        "/approvals",
        json=payload,
        headers={**buyer_headers, "Idempotency-Key": str(uuid4())},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_approval_lifecycle_and_security(tmp_path):
    from engine import Settings, create_app
    from engine.approvals import Approvals

    settings = Settings(data_dir=tmp_path, public_origin="https://toorus.test")
    app = create_app(settings, adapters=[])

    # Idempotent table creation on existing DB connection.
    Approvals(app.state.db)

    with TestClient(app, base_url=settings.public_origin) as client:
        org_a, buyer_a = _make_org(client, "Org A")
        _org_b, buyer_b = _make_org(client, "Org B")

        created = _stage_approval(client, buyer_a)
        approval_id = created["approval_id"]
        assert created["status"] == "pending"
        assert created["expires_at"] > 0
        token = _extract_fragment_token(created["approve_url"])
        assert urlsplit(created["approve_url"]).path == f"/approve/{approval_id}"

        # Raw token must never be stored in SQLite plaintext.
        with app.state.db.read() as conn:
            row = conn.execute(
                "SELECT token_hash FROM spend_approvals WHERE approval_id=?",
                (approval_id,),
            ).fetchone()
        assert row is not None
        assert row["token_hash"] == hashlib.sha256(token.encode()).hexdigest()
        assert token not in row["token_hash"]

        # Listing is org-scoped and never exposes token_hash or raw token.
        listed_a = client.get("/approvals", headers=buyer_a)
        assert listed_a.status_code == 200
        assert [r["approval_id"] for r in listed_a.json()] == [approval_id]
        assert "token_hash" not in listed_a.json()[0]
        assert token not in listed_a.text
        assert client.get("/approvals", headers=buyer_b).json() == []
        assert client.get("/approvals").status_code == 401

        # Inspect with valid header succeeds without leaking secrets.
        api_path = f"/api/approvals/{approval_id}"
        ok = client.get(api_path, headers={"X-Toorus-Approval-Token": token})
        assert ok.status_code == 200, ok.text
        body = ok.json()
        assert body["org_id"] == org_a
        assert body["endpoint_id"] == "ibm.quantum.run"
        assert body["supplier"] == "ibm_quantum"
        assert body["amount_micro"] == 12_500_000
        assert body["cap_micro"] == 5_000_000
        assert body["eig_bits_per_usd"] == pytest.approx(0.42)
        assert body["status"] == "pending"
        assert "token_hash" not in body
        assert token not in ok.text
        assert ok.headers["cache-control"] == "private, no-store"

        # Reject missing or invalid token with 403.
        assert client.get(api_path).status_code == 403
        assert (
            client.get(
                api_path, headers={"X-Toorus-Approval-Token": "apr1.1.deadbeef.bad"}
            ).status_code
            == 403
        )
        tampered = token[:-1] + ("0" if token[-1] != "0" else "1")
        assert (
            client.get(
                api_path, headers={"X-Toorus-Approval-Token": tampered}
            ).status_code
            == 403
        )
        # Decide without human Authorization fails with 401; bad approval token with human auth fails with 403.
        assert (
            client.post(
                f"{api_path}/decide",
                json={"decision": "approve"},
                headers={"X-Toorus-Approval-Token": token},
            ).status_code
            == 401
        )
        assert (
            client.post(
                f"{api_path}/decide",
                json={"decision": "approve"},
                headers={**buyer_a, "X-Toorus-Approval-Token": tampered},
            ).status_code
            == 403
        )
        # Cross-org human token cannot decide Org A's approval (403 org_mismatch).
        assert (
            client.post(
                f"{api_path}/decide",
                json={"decision": "approve"},
                headers={**buyer_b, "X-Toorus-Approval-Token": token},
            ).status_code
            == 403
        )
        # Agent token CANNOT self-approve (C-03 regression).
        agent = app.state.auth.mint_agent(
            org_a, ["create_approval", "ibm.quantum.run"]
        )
        agent_headers = {"Authorization": "Bearer " + agent["token"]}
        assert (
            client.post(
                f"{api_path}/decide",
                json={"decision": "approve", "actor": "forged_cfo"},
                headers={**agent_headers, "X-Toorus-Approval-Token": token},
            ).status_code
            == 403
        )

        # Reject token in query string even if header is also sent.
        assert (
            client.get(
                f"{api_path}?token={token}",
                headers={"X-Toorus-Approval-Token": token},
            ).status_code
            == 400
        )
        assert (
            client.get(f"{api_path}?approval_token={token}").status_code == 400
        )
        assert (
            client.post(
                f"{api_path}/decide?token={token}",
                json={"decision": "approve"},
                headers={**buyer_a, "X-Toorus-Approval-Token": token},
            ).status_code
            == 400
        )

        # Cross-ID token substitution fails with 403.
        other = _stage_approval(client, buyer_a, endpoint_id="lco.observe")
        other_id = other["approval_id"]
        assert (
            client.get(
                f"/api/approvals/{other_id}",
                headers={"X-Toorus-Approval-Token": token},
            ).status_code
            == 403
        )

        # Approve once (200) with Org A human token; forged body actor is ignored.
        approved = client.post(
            f"{api_path}/decide",
            json={"decision": "approve", "actor": "forged_cfo"},
            headers={**buyer_a, "X-Toorus-Approval-Token": token},
        )
        assert approved.status_code == 200, approved.text
        assert approved.json()["status"] == "approved"
        assert approved.json()["decided_by"].startswith("human:tok_")
        assert approved.json()["decided_by"] != "forged_cfo"
        assert approved.json()["decided_at"] is not None

        # Replay second decision (both approve and deny) rejected with 409.
        replay_approve = client.post(
            f"{api_path}/decide",
            json={"decision": "approve"},
            headers={**buyer_a, "X-Toorus-Approval-Token": token},
        )
        assert replay_approve.status_code == 409
        replay_deny = client.post(
            f"{api_path}/decide",
            json={"decision": "deny"},
            headers={**buyer_a, "X-Toorus-Approval-Token": token},
        )
        assert replay_deny.status_code == 409

        # Inspect after decision remains readable with recorded state.
        after = client.get(api_path, headers={"X-Toorus-Approval-Token": token})
        assert after.status_code == 200
        assert after.json()["status"] == "approved"


def test_deny_flow_and_replay_rejection(tmp_path):
    from engine import Settings, create_app

    settings = Settings(data_dir=tmp_path, public_origin="https://toorus.test")
    app = create_app(settings, adapters=[])

    with TestClient(app, base_url=settings.public_origin) as client:
        _org, buyer = _make_org(client, "Deny Lab")
        created = _stage_approval(
            client,
            buyer,
            reason="safety_require_approval",
            eig_bits_per_usd=None,
            cap_micro=None,
        )
        approval_id = created["approval_id"]
        token = _extract_fragment_token(created["approve_url"])
        decide_path = f"/api/approvals/{approval_id}/decide"

        denied = client.post(
            decide_path,
            json={"decision": "deny", "actor": "forged_reviewer"},
            headers={**buyer, "X-Toorus-Approval-Token": token},
        )
        assert denied.status_code == 200, denied.text
        assert denied.json()["status"] == "denied"
        assert denied.json()["decided_by"].startswith("human:tok_")

        replay = client.post(
            decide_path,
            json={"decision": "approve"},
            headers={**buyer, "X-Toorus-Approval-Token": token},
        )
        assert replay.status_code == 409


def test_expired_approval_returns_410_and_persists_status(tmp_path):
    from engine import Settings, create_app
    from engine.db import now

    settings = Settings(data_dir=tmp_path, public_origin="https://toorus.test")
    app = create_app(settings, adapters=[])

    with TestClient(app, base_url=settings.public_origin) as client:
        _org, buyer = _make_org(client, "Expiry Lab")
        created = _stage_approval(client, buyer, ttl_seconds=10, reason="manual_review")
        approval_id = created["approval_id"]
        _extract_fragment_token(created["approve_url"])

        with app.state.db.read() as conn:
            row = dict(
                conn.execute(
                    "SELECT * FROM spend_approvals WHERE approval_id=?",
                    (approval_id,),
                ).fetchone()
            )
        past_exp = now() - 5
        past_token = app.state.approvals._issue_token(
            approval_id,
            row["org_id"],
            row["endpoint_id"],
            row["supplier"],
            row["amount_micro"],
            row["cap_micro"],
            row["reason"],
            row["request_summary_json"],
            past_exp,
        )
        with app.state.db.transaction() as conn:
            conn.execute(
                "UPDATE spend_approvals SET expires_at=?, token_hash=? WHERE approval_id=?",
                (
                    past_exp,
                    hashlib.sha256(past_token.encode()).hexdigest(),
                    approval_id,
                ),
            )

        decided = client.post(
            f"/api/approvals/{approval_id}/decide",
            json={"decision": "approve"},
            headers={**buyer, "X-Toorus-Approval-Token": past_token},
        )
        assert decided.status_code == 410, decided.text
        assert decided.json()["error"] == "approval_expired"

        with app.state.db.read() as conn:
            row = conn.execute(
                "SELECT status FROM spend_approvals WHERE approval_id=?",
                (approval_id,),
            ).fetchone()
        assert row["status"] == "expired"

        inspected = client.get(
            f"/api/approvals/{approval_id}",
            headers={"X-Toorus-Approval-Token": past_token},
        )
        assert inspected.status_code == 200
        assert inspected.json()["status"] == "expired"


def test_order_cap_creates_and_consumes_hitl_approval(tmp_path):
    """H-01 + H-07 + M-07 regression: price_exceeds_cap creates sheet; human approval unblocks once."""
    from engine import Settings, create_app
    from engine.db import now

    settings = Settings(
        data_dir=tmp_path,
        public_origin="https://toorus.test",
        signup_credit_micro=100_000_000,
    )
    app = create_app(settings, adapters=[])

    with TestClient(app, base_url=settings.public_origin) as client:
        org_id, human_headers = _make_org(client, "Order Cap Lab")
        supplier = app.state.auth.add_supplier(
            "Cap Lab Supplier", ["xrd"], email="lab@example.org"
        )
        rfq = app.state.orders.create_rfq(
            org_id,
            supplier["supplier_id"],
            {"assay": "xrd", "samples": 2},
        )
        quote = app.state.orders.submit_quote(
            supplier["supplier_id"],
            rfq["rfq_id"],
            rfq["request_hash"],
            price_micro=25_000_000,
            payout_micro=20_000_000,
            expires_at=now() + 3600,
            deliverables={"format": "csv"},
            sample_policy="digital",
        )

        # Exceeding cap triggers 409 price_exceeds_cap with a real spend approval sheet.
        blocked = client.post(
            f"/quotes/{quote['quote_id']}/accept",
            json={"max_total_micro": 5_000_000},
            headers={**human_headers, "Idempotency-Key": str(uuid4())},
        )
        assert blocked.status_code == 409, blocked.text
        err = blocked.json()
        assert err["error"] == "price_exceeds_cap"
        approval_id = err["approval_id"]
        token = _extract_fragment_token(err["approve_url"])

        # DB tampering of amount_micro invalidates HMAC signature (M-07).
        with app.state.db.transaction() as conn:
            conn.execute(
                "UPDATE spend_approvals SET amount_micro=? WHERE approval_id=?",
                (99_000_000, approval_id),
            )
        assert (
            client.get(
                f"/api/approvals/{approval_id}",
                headers={"X-Toorus-Approval-Token": token},
            ).status_code
            == 403
        )
        with app.state.db.transaction() as conn:
            conn.execute(
                "UPDATE spend_approvals SET amount_micro=? WHERE approval_id=?",
                (25_000_000, approval_id),
            )

        # Human approves the sheet.
        approved = client.post(
            f"/api/approvals/{approval_id}/decide",
            json={"decision": "approve"},
            headers={**human_headers, "X-Toorus-Approval-Token": token},
        )
        assert approved.status_code == 200, approved.text

        # Retrying POST /quotes/{quote_id}/accept with approval_id unblocks and books the order.
        booked = client.post(
            f"/quotes/{quote['quote_id']}/accept",
            json={
                "max_total_micro": 5_000_000,
                "approval_id": approval_id,
            },
            headers={**human_headers, "Idempotency-Key": str(uuid4())},
        )
        assert booked.status_code == 200, booked.text
        order_id = booked.json()["order_id"]

        # Verify single-use consumption recorded.
        inspected = client.get(
            f"/api/approvals/{approval_id}",
            headers={"X-Toorus-Approval-Token": token},
        ).json()
        assert inspected["consumed_ref"] == order_id

        # Oversized request_summary (>16 KB) rejected with 422 (H-07).
        oversized = client.post(
            "/approvals",
            json={
                "endpoint_id": "ibm.quantum.run",
                "supplier": "ibm",
                "amount_micro": 1000,
                "request_summary": {"blob": "x" * 20000},
            },
            headers={**human_headers, "Idempotency-Key": str(uuid4())},
        )
        assert oversized.status_code == 422


def test_approve_page_strict_csp_and_assets(tmp_path):
    from engine import Settings, create_app
    from test_engine_web import Markup

    settings = Settings(data_dir=tmp_path, public_origin="https://toorus.test")
    app = create_app(settings, adapters=[])

    with TestClient(app, base_url=settings.public_origin) as client:
        _org, buyer = _make_org(client, "CSP Lab")
        created = _stage_approval(client, buyer)
        approval_id = created["approval_id"]

        page = client.get(f"/approve/{approval_id}")
        assert page.status_code == 200
        assert page.headers["content-type"].startswith("text/html")
        assert page.headers["cache-control"] == "no-store"
        assert page.headers["x-frame-options"] == "DENY"
        assert page.headers["x-content-type-options"] == "nosniff"
        assert page.headers["referrer-policy"] == "no-referrer"

        markup = Markup(page.text)
        assert markup.select("script") == [{"type": "module", "src": "/web/approve.js"}]
        assert markup.select("link") == [{"rel": "stylesheet", "href": "/web/portal.css"}]
        meta_csp = next(
            node["content"]
            for node in markup.select("meta")
            if node.get("http-equiv") == "Content-Security-Policy"
        )
        assert "default-src 'none'" in meta_csp
        assert "script-src 'self'" in meta_csp
        assert "style-src 'self'" in meta_csp
        assert "connect-src 'self'" in meta_csp
        assert "form-action 'none'" in meta_csp
        assert "'unsafe-" not in meta_csp
        assert (
            page.headers["content-security-policy"]
            == meta_csp + "; frame-ancestors 'none'"
        )
        assert set(markup.ids) >= {
            "approval-sheet",
            "approval-status",
            "approval-amount",
            "approval-cap",
            "approval-eig",
            "approval-countdown",
            "approval-endpoint",
            "approval-supplier",
            "approval-reason",
            "approval-summary",
            "btn-approve",
            "btn-deny",
        }

        js = client.get("/web/approve.js")
        assert js.status_code == 200
        assert "javascript" in js.headers["content-type"]
        assert "X-Toorus-Approval-Token" in js.text
        assert "location.hash" in js.text
        assert "location.search" not in js.text
        if node := shutil.which("node"):
            subprocess.run(
                [node, "--input-type=module", "--check"],
                input=js.text,
                capture_output=True,
                text=True,
                check=True,
                timeout=10,
            )
