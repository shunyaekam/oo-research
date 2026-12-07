"""Local ledger races, analytic planner controls and tenant-to-supplier ASGI contracts."""

import base64
import hashlib
import hmac
import json
import math
import sqlite3
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import pytest
from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import (
    AdapterResult,
    Auth,
    Campaigns,
    Database,
    EngineError,
    Ledger,
    Orders,
    Settings,
    StripeClient,
    create_app,
    plan_measurement,
    split_price,
    update_posteriors,
)


class Observatory:
    id = "observatory"

    def __init__(self):
        self.executions = []
        self.polls = []
        self.barrier = None

    def catalog_entries(self):
        entries = []
        for id, price in [
            ("archive", 0),
            ("scan", 101),
            ("backup", 200),
            ("async", 400),
            ("toorus.scan", 0),
        ]:
            entries.append(
                {
                    "id": id,
                    "capability": "spectrum",
                    "provider": self.id,
                    "kind": "routed" if id.startswith("toorus.") else "data",
                    "mode": "free" if price == 0 else "metered",
                    "price_micro": price,
                    "input_schema": {"type": "object"},
                    "metadata": {
                        "evidence_kind": "archive" if id == "archive" else "instrument",
                        "cache_ttl_seconds": 600,
                        "routes": ["scan", "backup"],
                    },
                }
            )
        return entries

    def execute(self, endpoint_id, params, context):
        self.executions.append((endpoint_id, params, context))
        if self.barrier:
            self.barrier[0].set()
            assert self.barrier[1].wait(5)
        if context.secret == "expired" or params.get("reject") == endpoint_id:
            return AdapterResult(state="failed")
        if params.get("timeout"):
            raise TimeoutError
        if endpoint_id == "async":
            return AdapterResult(
                state="pending", provider_ref="job-" + params.get("job", "ok")
            )
        return AdapterResult(
            {"endpoint": endpoint_id, "reading": [1, 2.50], "run": len(self.executions)}
        )

    def poll(self, provider_ref, context):
        self.polls.append((provider_ref, context))
        if provider_ref == "job-bad":
            return AdapterResult(state="failed")
        return AdapterResult({"data": "complete"}, cost_micro=240)

    def cancel(self, provider_ref, context):
        return AdapterResult(state="failed")


@pytest.fixture
def settings(tmp_path):
    return Settings(tmp_path, public_origin="http://127.0.0.1", admin_token="operator")


@pytest.fixture
def rig(settings):
    adapter = Observatory()
    app = create_app(settings, [adapter])
    with TestClient(app, base_url=settings.public_origin) as client:
        org = ok(
            client.post(
                "/orgs",
                headers={"Idempotency-Key": "1" * 32},
                json={"name": "Astronomy"},
            )
        )
        yield app.state, adapter, client, org


def headers(user, key=None, **extra):
    token = user if isinstance(user, str) else user["token"]
    h = {"Authorization": "Bearer " + token, **extra}
    if key:
        h["Idempotency-Key"] = key
    return h


def send(client, path, user, key, body=None, **extra):
    return client.post(path, json=body or {}, headers=headers(user, key, **extra))


def ok(res, status=200):
    assert res.status_code == status, res.text
    return res.json()


def test_config_namespace_and_atomic_rollback(settings, monkeypatch):
    monkeypatch.setenv("TOORUS_DATA_DIR", str(settings.data_dir))
    monkeypatch.setenv("TOORUS_PORT", "9000")
    assert Settings.from_env().port == 9000
    assert settings.key("test") == Settings.from_env().key("test")
    assert settings.key("test") != settings.key("vault")
    assert (settings.data_dir / ".master-key").stat().st_mode & 0o077 == 0
    with pytest.raises(ValueError):
        Settings(settings.data_dir, billing_mode="live")
    db = Database(settings)
    with pytest.raises(RuntimeError), db.transaction():
        Auth(db).register("rollback")
        raise RuntimeError
    with db.read() as c:
        assert c.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert not c.execute("SELECT * FROM orgs").fetchall()
    from types import ModuleType

    monkeypatch.setitem(sys.modules, "toorus", ModuleType("toorus"))
    sys.modules["toorus"].__path__ = [str(ROOT)]
    from toorus.engine import create_app as installed_factory

    assert installed_factory.__module__ == "toorus.engine.server"


def test_integer_ledger_concurrency_and_immutability(settings):
    db = Database(settings)
    org = Auth(db).register("physics")["org_id"]
    ledger = Ledger(db)
    ledger.credit_deposit(org, 100, "payment")
    ledger.credit_deposit(org, 100, "payment")
    start = threading.Barrier(6)

    def race(i):
        start.wait()
        try:
            ledger.reserve_hold(org, 80, str(i))
            return str(i)
        except EngineError as e:
            assert e.status == 402

    with ThreadPoolExecutor(6) as pool:
        winners = [v for v in pool.map(race, range(6)) if v is not None]
    assert len(winners) == 1
    ref = winners[0]
    assert ledger.balance(org)["available_micro"] == 20
    ledger.settle_hold(org, ref, 55)
    ledger.settle_hold(org, ref, 55)
    ledger.refund(org, ref, 5)
    with db.read() as c:
        assert (
            c.execute(
                "SELECT amount_micro FROM ledger_entries WHERE kind='release' AND ref=?",
                (ref,),
            ).fetchone()[0]
            == 25
        )
    assert ledger.balance(org) == {
        "currency": "USD",
        "mode": "test",
        "deposited_micro": 100,
        "spent_micro": 55,
        "refunded_micro": 5,
        "available_micro": 50,
        "held_micro": 0,
    }
    with pytest.raises(EngineError):
        ledger.settle_hold(org, ref, 56)
    with pytest.raises(EngineError):
        ledger.refund(org, ref, 100)
    with pytest.raises(EngineError):
        ledger.reserve_hold(org, True, "invalid")
    with pytest.raises(sqlite3.IntegrityError), db.transaction() as c:
        c.execute("DELETE FROM ledger_entries")


def test_auth_vault_agent_scope_and_caps(rig):
    state, adapter, client, user = rig
    org = user["org_id"]
    agent = ok(
        send(
            client,
            "/orgs/agents",
            user,
            "agent",
            {
                "allowed_tools": ["scan"],
                "daily_cap_micro": 150,
                "per_order_cap_micro": 101,
            },
        )
    )
    assert client.get("/secrets", headers=headers(agent)).status_code == 403
    state.ledger.credit_deposit(org, 1000, "payment")
    ok(send(client, "/call/scan", agent, "first"))
    ok(
        send(client, "/call/scan", agent, "second", **{"Cache-Control": "no-cache"}),
        403,
    )
    ok(send(client, "/call/backup", agent, "denied"), 403)
    secret = ok(
        send(
            client,
            "/secrets",
            user,
            "secret",
            {"name": "lab account", "value": "private-key", "kind": "bearer"},
        )
    )
    binding = ok(
        send(
            client,
            "/tools",
            user,
            "bind",
            {"endpoint_id": "scan", "secret_id": secret["secret_id"]},
        )
    )
    assert binding["secret_id"] == secret["secret_id"]
    assert "private-key" not in client.get("/secrets", headers=headers(user)).text
    with state.db.read() as c:
        assert (
            b"private-key"
            not in c.execute("SELECT ciphertext FROM secrets").fetchone()[0]
        )
    response = send(client, "/call/scan", agent, "own-key")
    ok(response)
    assert response.headers["X-Toorus-Cost-Micro"] == "0"
    assert adapter.executions[-1][2].secret == "private-key"
    ok(
        send(
            client,
            "/secrets",
            user,
            "rotate",
            {"name": "lab account", "value": "expired"},
        )
    )
    assert send(client, "/call/scan", user, "expired").status_code == 502
    response = send(
        client,
        "/call/scan",
        user,
        "fallback",
        **{"X-Toorus-Own-Key-Fallback": "true", "Cache-Control": "no-cache"},
    )
    ok(response)
    assert (
        response.headers["X-Toorus-Cost-Micro"] == "101"
        and adapter.executions[-1][2].secret is None
    )
    rotated = ok(
        send(
            client,
            "/orgs/agents/" + agent["token_id"] + "/rotate",
            user,
            "rotate-agent",
        )
    )
    assert state.auth.authenticate(rotated["token"]).token_id == agent["token_id"]
    assert client.get("/orgs/me", headers=headers(agent)).status_code == 401
    ok(
        client.delete(
            "/orgs/agents/" + agent["token_id"], headers=headers(user, "revoke")
        )
    )
    assert client.get("/orgs/me", headers=headers(rotated)).status_code == 401
    member = ok(
        client.post(
            "/orgs",
            headers={"Idempotency-Key": "signup"},
            json={
                "name": "lab",
                "email": "lab@example.test",
                "password": "correct horse battery staple",
            },
        )
    )
    assert (
        ok(
            client.post(
                "/login",
                headers={"Idempotency-Key": "signin"},
                json={
                    "email": "lab@example.test",
                    "password": "correct horse battery staple",
                },
            )
        )["org_id"]
        == member["org_id"]
    )
    assert (
        client.post(
            "/login",
            headers={"Idempotency-Key": "wrong"},
            json={"email": "lab@example.test", "password": "incorrect"},
        ).status_code
        == 401
    )


def test_scoped_daily_reservation_race(settings):
    db = Database(settings)
    auth = Auth(db)
    org = auth.register("lab")["org_id"]
    ledger = Ledger(db)
    ledger.credit_deposit(org, 1000, "fund")
    token = auth.mint_agent(org, ["scan"], 100, 80)["token_id"]
    with pytest.raises(EngineError, match="per_order_cap"):
        ledger.reserve_hold(org, 81, "large", token, "scan")
    barrier = threading.Barrier(2)

    def attempt(ref):
        barrier.wait()
        try:
            ledger.reserve_hold(org, 70, ref, token, "scan")
            return ref
        except EngineError as exc:
            assert exc.body["error"] == "daily_cap"

    with ThreadPoolExecutor(2) as pool:
        winners = list(filter(None, pool.map(attempt, ["a", "b"])))
    assert len(winners) == 1
    ledger.release_hold(org, winners[0])
    ledger.reserve_hold(org, 80, "next", token, "scan")


def test_safety_review_is_persistent_and_bound_to_request(rig):
    state, adapter, c, user = rig
    assert (
        state.safety.screen(user["org_id"], {"method": "optical spectrum"})["decision"]
        == "allow"
    )
    blocked = ok(
        send(
            c, "/call/archive", user, "block", {"specimen": "restricted BSL-4 pathogen"}
        ),
        403,
    )
    assert blocked["decision"] == "block" and not adapter.executions
    assert (
        send(
            c,
            "/admin/api/safety/" + blocked["review_id"] + "/approve",
            "operator",
            "bad",
            {"reason": "review"},
        ).status_code
        == 409
    )
    gated = ok(send(c, "/call/archive", user, "gated", {"sample": "human tissue"}), 202)
    assert gated["decision"] == "require_approval" and not adapter.executions
    path = "/admin/api/safety/" + gated["review_id"] + "/approve"
    ok(
        send(
            c, path, "operator", "approve", {"reason": "institutional review complete"}
        )
    )
    ok(send(c, "/call/archive", user, "gated", {"sample": "human tissue"}))
    revised = ok(
        send(
            c,
            "/call/archive",
            user,
            "changed",
            {"sample": "human tissue", "method": "changed"},
        ),
        202,
    )
    ok(
        send(
            c,
            "/admin/api/safety/" + revised["review_id"] + "/deny",
            "operator",
            "deny",
            {"reason": "outside approved method"},
        )
    )
    assert (
        send(
            c,
            "/call/archive",
            user,
            "changed",
            {"sample": "human tissue", "method": "changed"},
        ).status_code
        == 403
    )


def test_information_gain_evsi_and_posterior():
    p = {"a": 0.25, "b": 0.25, "c": 0.5}
    model = {"type": "discrete", "distributions": {h: {h: 1} for h in p}}
    archive = {
        "id": "reuse",
        "cost_micro": 0,
        "evidence_kind": "archive",
        "likelihood_model": model,
    }
    paid = dict(archive, id="instrument", cost_micro=500000, evidence_kind="physical")
    plan = plan_measurement(
        p,
        [paid, {"id": "unknown", "cost_micro": 2}, archive],
        {h: {k: int(h == k) for k in p} for h in p},
    )
    assert plan["next_measurement"] == "reuse"
    assert plan["missing_inputs"] == [
        {"id": "unknown", "missing": ["likelihood_model"]}
    ]
    opt = plan["ranked"][1]
    assert (
        opt["eig_bits"],
        opt["eig_bits_per_usd"],
        opt["evsi"],
        opt["evsi_per_usd"],
    ) == (1.5, 3, 0.5, 1)
    update = update_posteriors(p, "c", model)
    assert update["posteriors"] == {"a": 0, "b": 0, "c": 1} and update["stop"]
    assert update["bayes_factors"]["c"]["a"] == "Infinity"
    with pytest.raises(EngineError, match="impossible_observation"):
        update_posteriors(p, "d", model)
    with pytest.raises(EngineError, match="invalid_priors"):
        plan_measurement({"a": 0.5, "b": 0.1}, [])


def test_gaussian_quadrature_against_normal_cdf_decision_control():
    p = {"minus": 0.5, "plus": 0.5}
    model = {
        "type": "gaussian",
        "distributions": {
            "minus": {"mean": -1, "std": 1},
            "plus": {"mean": 1, "std": 1},
        },
    }
    m = {"id": "gauss", "cost_micro": 1000000, "likelihood_model": model}
    util = {"left": {"minus": 1, "plus": 0}, "right": {"minus": 0, "plus": 1}}
    row = plan_measurement(p, [m], util)["ranked"][0]
    assert row["evsi"] == pytest.approx(math.erf(1 / math.sqrt(2)) / 2, abs=1e-9)
    assert row["eig_bits"] == pytest.approx(0.4859441541, abs=2e-9)
    up = update_posteriors(p, 1, model)
    assert up["posteriors"]["plus"] == pytest.approx(1 / (1 + math.exp(-2)))
    model["distributions"]["plus"]["mean"] = -1
    assert plan_measurement(p, [m])["ranked"][0]["eig_bits"] == pytest.approx(
        0, abs=1e-10
    )
    model["distributions"]["plus"] = {"mean": 100, "std": 0.001}
    assert plan_measurement(p, [m])["ranked"][0]["eig_bits"] == pytest.approx(
        1, abs=1e-10
    )


def test_campaign_freshness_durability_budget_and_stopping(rig):
    state, _, c, user = rig
    model = {
        "type": "discrete",
        "distributions": {"a": {"yes": 0.8, "no": 0.2}, "b": {"yes": 0.2, "no": 0.8}},
    }
    measurement = {
        "id": "scan",
        "cost_micro": 10,
        "likelihood_model": model,
        "evidence_kind": "instrument",
    }
    body = {
        "source_problem": "phase assignment",
        "hypotheses": {"a": 0.5, "b": 0.5},
        "measurements": [measurement],
        "budget_cap_micro": 30,
        "max_runs": 3,
        "require_fresh_replicate": True,
        "stopping_rule": {"posterior_threshold": 0.93},
    }
    info = ok(send(c, "/campaigns", user, "create", body))
    assert info["next_measurement"] == "scan"
    cid = info["campaign_id"]
    path = "/campaigns/" + cid + "/advance"
    r = {
        "acquisition_id": "run1",
        "measurement_id": "scan",
        "cost_micro": 10,
        "observation": "yes",
        "fresh": True,
    }
    assert (
        send(
            c, path, user, "cached", {"receipt_or_observation": dict(r, cache_hit=True)}
        ).status_code
        == 409
    )
    step = ok(send(c, path, user, "step", {"receipt_or_observation": r}))
    assert step["state"] == "active" and step["hypotheses"]["a"] == pytest.approx(0.8)
    assert (
        len(ok(send(c, path, user, "replay", {"receipt_or_observation": r}))["steps"])
        == 1
    )
    assert (
        send(
            c,
            path,
            user,
            "duplicate",
            {"receipt_or_observation": dict(r, observation="no")},
        ).status_code
        == 409
    )
    r["acquisition_id"] = "run2"
    step = ok(send(c, path, user, "step2", {"receipt_or_observation": r}))
    assert (
        step["state"] == "converged"
        and step["next_measurement"] is None
        and step["remaining_micro"] == 10
    )
    assert Campaigns(Database(state.settings)).get(user["org_id"], cid) == step
    for name, changes in [
        ("max_runs_reached", {"max_runs": 1}),
        ("budget_exhausted", {"budget_cap_micro": 10}),
    ]:
        info = ok(send(c, "/campaigns", user, name, {**body, **changes}))
        step = ok(
            send(
                c,
                "/campaigns/" + info["campaign_id"] + "/advance",
                user,
                name + "-step",
                {"receipt_or_observation": r},
            )
        )
        assert step["state"] == name


def test_idempotency_cache_route_payment_and_feedback(rig):
    s, _adapter, c, user = rig
    res = ok(
        send(c, "/call/scan", user, "k", **{"X-Toorus-Share-Evidence": "true"}), 402
    )
    assert send(c, "/call/scan", user, "k", {"changed": True}).status_code == 409
    assert (
        res["error"] == "insufficient_balance"
        and res["topup_url"].endswith("/pay")
        and "x402" in res["payment_challenge"]
    )
    s.ledger.credit_deposit(user["org_id"], 2000, "test")
    res = ok(
        send(c, "/call/toorus.scan", user, "cap", **{"X-Toorus-Route-Max-Cost": "100"}),
        402,
    )
    assert res["error"] == "route_max_cost"
    assert send(c, "/call/scan", user, None).status_code == 422
    shared = {"X-Toorus-Share-Evidence": "true"}
    first = send(c, "/call/scan", user, "k", **shared)
    ok(first)
    cid = first.headers["X-Toorus-Call-Id"]
    replay = send(c, "/call/scan", user, "k", **shared)
    assert (
        replay.content == first.content
        and replay.headers["X-Toorus-Original-Cost-Micro"] == "101"
    )
    assert replay.headers["X-Toorus-Cost-Micro"] == "0"
    assert send(c, "/call/scan", user, "k", {"different": 1}).status_code == 409
    repeat = send(c, "/call/scan", user, "repeat")
    assert repeat.content == first.content and repeat.headers["X-Toorus-Cache"] == "hit"
    assert repeat.headers["X-Toorus-Cost-Micro"] == "11"
    other = s.auth.register("other")
    s.ledger.credit_deposit(other["org_id"], 500, "deposit")
    cross = send(c, "/call/scan", other, "opted-in", **shared)
    assert cross.content == first.content and cross.headers["X-Toorus-Cache"] == "hit"
    fresh = send(c, "/call/scan", user, "fresh", **{"Cache-Control": "no-cache"})
    assert fresh.content != first.content and fresh.headers["X-Toorus-Cache"] == "miss"
    result = send(c, "/call/toorus.scan", user, "route", {"reject": "scan"})
    ok(result)
    assert (
        result.headers["X-Toorus-Served-By"] == "backup"
        and result.headers["X-Toorus-Cost-Micro"] == "200"
    )
    assert s.ledger.balance(user["org_id"])["held_micro"] == 0
    assert c.get("/calls/" + cid, headers=headers(other)).status_code == 404
    ok(send(c, "/calls/" + cid + "/review", user, "review", {"usefulness": True}))
    ok(send(c, "/catalog/requests", user, "demand", {"query": "next observatory"}))
    ok(
        send(
            c,
            "/feedback",
            user,
            "feedback",
            {"category": "quality", "message": "data imported", "call_ids": [cid]},
        )
    )
    entry = ok(c.get("/catalog/scan"))
    assert (
        entry["works_pct"] == pytest.approx(200 / 3)
        and entry["total_votes"] == 1
        and entry["median_ms"] >= 0
        and entry["last_ok"]
    )
    for query, verdict in [
        ("scan", "strong"),
        ("unknown", "none"),
        ("observatory", "keyword"),
        ("observatory xyz", "closest"),
    ]:
        assert (
            ok(c.get("/catalog/search", params={"query": query}))["verdict"] == verdict
        )


def test_running_idempotency_and_unknown_submission(rig):
    s, adapter, _, user = rig
    adapter.barrier = threading.Event(), threading.Event()

    def issue():
        return s.engine.call(
            user["org_id"], user["token"], "archive", {}, {"Idempotency-Key": "race"}
        )

    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(issue)
        assert adapter.barrier[0].wait(5)
        with pytest.raises(EngineError, match="call_running"):
            issue()
        adapter.barrier[1].set()
        assert future.result().status == 200
    s.ledger.credit_deposit(user["org_id"], 200, "wallet")
    r = s.engine.call(
        user["org_id"],
        user["token"],
        "scan",
        {"timeout": True},
        {"Idempotency-Key": "lost"},
    )
    assert r.status == 409 and s.ledger.balance(user["org_id"])["held_micro"] == 101


def test_async_resume_refund_and_persisted_protocol(rig):
    s, adapter, c, user = rig
    s.ledger.credit_deposit(user["org_id"], 1000, "fund")
    for job in ("ok", "bad"):
        response = send(c, "/call/async", user, job, {"job": job})
        pending = ok(response, 202)
        path = json.loads(response.headers["X-Toorus-Async"])["poll_url"]
        assert pending["call_id"] == response.headers["X-Toorus-Call-Id"]
        assert s.ledger.balance(user["org_id"])["held_micro"] == 400
        assert ok(send(c, "/call/async", user, job, {"job": job}), 202) == pending
        done = c.post(path, headers=headers(user))
        assert done.status_code == (200 if job == "ok" else 502)
        assert s.ledger.balance(user["org_id"])["held_micro"] == 0
        assert c.post(path, headers=headers(user)).content == done.content
    assert len(adapter.executions) == len(adapter.polls) == 2
    assert s.ledger.balance(user["org_id"])["spent_micro"] == 240


def test_rfq_quote_custody_qc_artifact_and_dispute(rig):
    s, _, c, user = rig
    sup = ok(
        send(
            c,
            "/admin/api/suppliers",
            "operator",
            "onboard",
            {"name": "Optics", "capabilities": ["scan"]},
        )
    )
    other = s.auth.add_supplier("other", [])
    q = ok(
        send(
            c,
            "/rfqs",
            user,
            "request",
            {
                "supplier_id": sup["supplier_id"],
                "request": {"method": "optical spectrum"},
            },
        )
    )
    assert ok(c.get("/supplier/api/rfqs", headers=headers(other))) == []
    quote_path = "/supplier/api/rfqs/" + q["rfq_id"] + "/quote"
    body = {
        "request_hash": q["request_hash"],
        "price_micro": 100000,
        "payout_micro": 80000,
        "expires_at": int(time.time()) + 1000,
        "deliverables": {"format": "csv", "columns": ["nm", "intensity"]},
        "sample_policy": "stocked",
    }
    quote = ok(send(c, quote_path, sup, "quote", body))
    assert send(c, quote_path, other, "foreign", body).status_code == 404
    book = "/quotes/" + quote["quote_id"] + "/accept"
    assert send(c, book, user, "cheap", {"max_total_micro": 99999}).status_code == 409
    s.ledger.credit_deposit(user["org_id"], 200000, "fund")
    order = ok(send(c, book, user, "accept", {"max_total_micro": 100000}))
    assert ok(send(c, book, user, "accept", {"max_total_micro": 100000})) == order
    assert (
        order["state"] == "dispatching"
        and s.ledger.balance(user["org_id"])["held_micro"] == 100000
    )
    oid = order["order_id"]
    path = "/supplier/api/orders/" + oid
    assert (
        send(c, path + "/state", sup, "skip", {"state": "running"}).status_code == 409
    )
    for state, details in [
        ("accepted", {}),
        ("sourcing_sample", {}),
        ("in_transit", {"tracking_number": "T1"}),
        ("received", {"lot_id": "lot-1"}),
        ("running", {}),
    ]:
        ok(send(c, path + "/state", sup, state, {"state": state, "details": details}))
    raw = b"nm,intensity\n450,128\n"

    def upload(data):
        return {
            "filename": "scan.csv",
            "data_base64": base64.b64encode(data).decode(),
            "metadata": {"instrument": "S-1"},
        }

    assert (
        send(
            c, path + "/deliver", sup, "qc", upload(b"nm,intensity\n450\n")
        ).status_code
        == 422
    )
    result = ok(send(c, path + "/deliver", sup, "deliver", upload(raw)))
    assert (
        ok(send(c, path + "/deliver", sup, "deliver", upload(raw)))["order"]
        == result["order"]
    )
    artifact = result["artifact"]
    assert hashlib.sha256(raw).hexdigest() == artifact["sha256"]
    response = c.get(artifact["url"])
    assert response.content == raw
    assert c.get(artifact["url"] + "x").status_code == 403
    assert [e["state"] for e in result["order"]["events"]][-3:] == [
        "delivered",
        "qc_passed",
        "settled",
    ]
    assert result["payout"]["amount_micro"] == 80000
    assert s.ledger.balance(user["org_id"])["available_micro"] == 100000
    ok(
        send(
            c,
            "/orders/" + oid + "/dispute",
            user,
            "dispute",
            {"reason": "calibration challenged"},
        )
    )
    ok(
        send(
            c,
            "/admin/api/orders/" + oid + "/refund",
            "operator",
            "refund",
            {"reason": "supplier agreed", "amount_micro": 60000},
        )
    )
    assert s.ledger.balance(user["org_id"])["available_micro"] == 160000


def test_order_expiry_cancellation_and_foreign_buyer(settings, monkeypatch):
    import engine.orders as mod

    db = Database(settings)
    a = Auth(db)
    user = a.register("lab")["org_id"]
    foreign = a.register("other")["org_id"]
    supplier = a.add_supplier("supplier", [])["supplier_id"]
    s = Orders(db)
    q = s.create_rfq(user, supplier, {"method": "spectrum"})
    clock = int(time.time())
    quote = s.submit_quote(
        supplier,
        q["rfq_id"],
        q["request_hash"],
        10,
        8,
        clock + 10,
        {"format": "json"},
        "digital",
        cancel_fee_micro=2,
    )
    with pytest.raises(EngineError, match="not_found"):
        s.place_order(foreign, quote["quote_id"], 10)
    monkeypatch.setattr(mod, "now", lambda: clock + 10)
    with pytest.raises(EngineError, match="quote_expired"):
        s.place_order(user, quote["quote_id"], 10)
    monkeypatch.setattr(mod, "now", lambda: clock)
    s.ledger.credit_deposit(user, 10, "fund")
    order = s.place_order(user, quote["quote_id"], 10)
    s.cancel_order(user, order["order_id"], "request withdrawn")
    assert s.ledger.balance(user)["available_micro"] == 8


def test_market_pooled_second_price_and_exact_delivery(rig, monkeypatch):
    import engine.market as mod

    s, _, c, a = rig
    b = s.auth.register("B")
    loser = s.auth.register("C")
    sup = s.auth.add_supplier("Lab", ["optical"])
    clock = int(time.time())
    slot = ok(
        send(
            c,
            "/supplier/api/slots",
            sup,
            "slot",
            {
                "reserve_micro": 6,
                "closes_at": clock + 60,
                "method": "optical",
                "allow_pooling": True,
            },
        )
    )
    sid = slot["slot_id"]
    for person, cap, pool in [(a, 5, "shared"), (b, 4, "shared"), (loser, 7, None)]:
        s.ledger.credit_deposit(person["org_id"], cap, "fund")
        ok(
            send(
                c,
                "/slots/" + sid + "/bids",
                person,
                "bid",
                {"cap_micro": cap, "allow_sharing": pool is not None, "pool_key": pool},
            )
        )
    path = "/supplier/api/slots/" + sid + "/clear"
    assert send(c, path, sup, "clear").status_code == 409
    monkeypatch.setattr(mod, "now", lambda: clock + 60)
    receipt = ok(send(c, path, sup, "clear"))
    assert ok(send(c, path, sup, "clear")) == receipt
    assert receipt["clearing_micro"] == 7
    assert [w["charged_micro"] for w in receipt["allocations"]] == [4, 3]
    for user, amount in [(a, 4), (b, 3), (loser, 0)]:
        bal = s.ledger.balance(user["org_id"])
        assert bal["spent_micro"] == amount and bal["held_micro"] == 0
    oid = receipt["allocations"][0]["order_id"]
    for state in ("accepted", "running"):
        s.orders.advance_order_state(sup["supplier_id"], oid, state)
    s.orders.deliver_order(sup["supplier_id"], oid, b'{"scan":1}', "scan.json")
    for buyer, row in zip((a, b), receipt["allocations"]):
        res = s.orders.get_result(buyer["org_id"], row["order_id"])
        assert res["order"]["acquisition_id"] == sid
        assert res["payout"]["amount_micro"] == row["charged_micro"]
        assert c.get(res["artifact"]["url"]).content == b'{"scan":1}'
    assert split_price(6000000, [5000000, 4000000]) == [3333333, 2666667]
    assert split_price(1, [1, 1]) == [1, 0]


def test_stripe_checkout_signed_webhook_and_transfer(settings):
    settings.stripe_key = "sk_test_fixture"
    settings.stripe_webhook_secret = "webhook-fixture"
    db = Database(settings)
    org = Auth(db).register("lab")["org_id"]
    requests = []

    def stripe_fixture(req):
        requests.append(req)
        if req.url.path == "/v1/transfers":
            assert b"amount=4" in req.content
            return httpx.Response(
                200,
                json={
                    "id": "tr_fixture",
                    "amount": 4,
                    "currency": "usd",
                    "destination": "acct_fixture",
                },
            )
        assert req.headers["Authorization"] == "Bearer sk_test_fixture"
        assert b"unit_amount%5D=100" in req.content
        return httpx.Response(
            200,
            json={
                "id": "cs_fixture",
                "livemode": False,
                "url": "https://checkout.stripe.test/session",
            },
        )

    stripe = StripeClient(db, httpx.MockTransport(stripe_fixture))
    check = stripe.checkout(org, 1000000, "once")
    assert stripe.checkout(org, 1000000, "once") == check and len(requests) == 1
    with pytest.raises(EngineError, match="idempotency_conflict"):
        stripe.checkout(org, 2000000, "once")
    session = {
        "id": "cs_fixture",
        "livemode": False,
        "client_reference_id": check["funding_id"],
        "mode": "payment",
        "amount_total": 100,
        "currency": "usd",
        "status": "complete",
        "payment_status": "paid",
    }
    event = {
        "id": "evt_1",
        "type": "checkout.session.completed",
        "data": {"object": session},
    }

    def signed(ts, data):
        return (
            "t="
            + str(ts)
            + ",v1="
            + hmac.digest(
                settings.stripe_webhook_secret.encode(),
                str(ts).encode() + b"." + data,
                "sha256",
            ).hex()
        )

    data = json.dumps(event).encode()
    clock = int(time.time())
    with pytest.raises(EngineError, match="invalid_signature"):
        stripe.webhook(data, signed(clock - 400, data))
    with pytest.raises(EngineError, match="invalid_signature"):
        stripe.webhook(data + b" ", signed(clock, data))
    stripe.webhook(data, signed(clock, data))
    stripe.webhook(data, signed(clock, data))
    assert Ledger(db).balance(org)["available_micro"] == 1000000
    session["amount_total"] = 99
    bad = json.dumps(event).encode()
    with pytest.raises(EngineError, match="stripe_terms_mismatch"):
        stripe.webhook(bad, signed(clock, bad))
    sup = Auth(db).add_supplier("Lab", [], stripe_account="acct_fixture")
    Ledger(db).reserve_hold(org, 50000, "order")
    Ledger(db).settle_hold(org, "order", 50000)
    Ledger(db).record_supplier_payout(org, sup["supplier_id"], "order", 40000, 50000)
    assert (
        stripe.transfer("order")
        == stripe.transfer("order")
        == {"transfer_id": "tr_fixture"}
    )
    assert len(requests) == 2 and requests[-1].headers["Idempotency-Key"].startswith(
        "payout_"
    )


def test_mcp_streamable_tools_and_identity(rig):
    _s, _, c, user = rig
    h = headers(user, Accept="application/json, text/event-stream")

    def rpc(method, params):
        return c.post(
            "/mcp/",
            headers=h,
            json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
        )

    listing = ok(rpc("tools/list", {}))["result"]["tools"]
    assert {x["name"] for x in listing} >= {
        "run",
        "call",
        "balance",
        "request_quote",
        "plan_measurement",
        "place_bid",
        "poll_call",
    }

    def invoke(name, arguments):
        message = ok(rpc("tools/call", {"name": name, "arguments": arguments}))[
            "result"
        ]
        assert not message["isError"], message
        return json.loads(message["content"][0]["text"])

    assert invoke("balance", {})["available_micro"] == 0
    assert (
        invoke(
            "call", {"endpoint_id": "archive", "params": {}, "idempotency_key": "mcp"}
        )["status"]
        == 200
    )
    assert invoke(
        "run", {"action": "balance", "select": "currency", "reference": "r"}
    ) == {"reference": "r", "result": {"value": "USD"}}
    assert (
        invoke(
            "run",
            {"action": "replay_reference_quantum", "select": "receipt.request.shots"},
        )["value"]
        == 256
    )
    h.pop("Authorization")
    assert rpc("tools/list", {}).status_code == 401


def test_private_tool_and_scoped_poll_after_restart(rig):
    state, _, client, user = rig
    other = state.auth.register("other")
    sid = ok(
        send(
            client,
            "/secrets",
            user,
            "key",
            {"name": "read-account", "value": "lab-secret"},
        )
    )["secret_id"]
    body = {
        "endpoint_id": "private.spectrum",
        "target_endpoint_id": "scan",
        "secret_id": sid,
    }
    ok(send(client, "/tools", user, "bind-private", body))
    assert (
        ok(client.get("/catalog/private.spectrum", headers=headers(user)))["mode"]
        == "byok"
    )
    assert client.get("/catalog/private.spectrum").status_code == 404
    assert (
        ok(
            client.get(
                "/catalog/search",
                params={"query": "private.spectrum"},
                headers=headers(user),
            )
        )["options"][0]["price_micro"]
        == 0
    )
    assert send(client, "/tools", other, "steal", body).status_code == 404
    assert send(client, "/call/private.spectrum", other, "foreign").status_code == 404
    agent = state.auth.mint_agent(
        user["org_id"], ["private.spectrum", "async"], 1000, 500
    )
    res = send(client, "/call/private.spectrum", agent, "private")
    assert ok(res)["endpoint"] == "scan" and res.headers["X-Toorus-Cost-Micro"] == "0"
    assert send(client, "/call/scan", agent, "direct").status_code == 403
    state.ledger.credit_deposit(user["org_id"], 1000, "fund")
    job = ok(send(client, "/call/async", agent, "async"), 202)
    restored = create_app(state.settings, [Observatory()])
    with TestClient(restored, base_url=state.settings.public_origin) as second:
        response = second.post(
            "/calls/" + job["call_id"] + "/poll", headers=headers(agent)
        )
        assert ok(response) == {"data": "complete"}
        assert ok(
            second.get("/calls/" + job["call_id"] + "/result", headers=headers(agent))
        ) == {"data": "complete"}


def test_waterfall_rejection_and_operator_reconciliation(rig):
    state, adapter, client, user = rig
    state.ledger.credit_deposit(user["org_id"], 101, "fund")
    for _ in range(2):
        res = send(client, "/call/toorus.scan", user, "retry", {"reject": "scan"})
        assert ok(res, 402)["error"] == "insufficient_balance"
    assert len(adapter.executions) == 1
    row = ok(send(client, "/call/scan", user, "ambiguous", {"timeout": True}), 409)
    assert state.ledger.balance(user["org_id"])["held_micro"] == 101
    path = "/admin/api/calls/" + row["call_id"] + "/reconcile"
    confirmed = {
        "result": {
            "state": "completed",
            "payload": {"measurement": 2},
            "cost_micro": 77,
        },
        "reason": "Matched supplier receipt to original reference",
    }
    assert send(client, path, user, "forbidden", confirmed).status_code == 401
    ok(send(client, path, "operator", "confirm", confirmed))
    ok(send(client, path, "operator", "confirm", confirmed))
    bal = state.ledger.balance(user["org_id"])
    assert bal["held_micro"] == 0 and bal["spent_micro"] == 77
    assert ok(send(client, "/call/scan", user, "ambiguous", {"timeout": True})) == {
        "measurement": 2
    }


def test_campaign_commitment_recovers_exact_routed_cost(rig):
    state, _, client, user = rig
    state.ledger.credit_deposit(user["org_id"], 1000, "fund")
    model = {
        "type": "discrete",
        "distributions": {"a": {"x": 0.75, "y": 0.25}, "b": {"x": 0.25, "y": 0.75}},
    }
    campaign = state.campaigns.create_campaign(
        user["org_id"],
        "classify",
        {"a": 0.5, "b": 0.5},
        [{"id": "spectrum", "cost_micro": 200, "likelihood_model": model}],
        200,
        2,
        require_fresh_replicate=True,
    )
    cid = campaign["campaign_id"]
    response = send(
        client,
        "/call/toorus.scan",
        user,
        "step",
        {"reject": "scan"},
        **{"X-Toorus-Campaign": cid},
    )
    ok(response)
    actual = response.headers["X-Toorus-Call-Id"]
    info = state.campaigns.get(user["org_id"], cid)
    assert info["remaining_micro"] == 0 and info["next_measurement"] is None
    assert (
        send(
            client,
            "/call/toorus.scan",
            user,
            "overspend",
            {"reject": "scan"},
            **{"X-Toorus-Campaign": cid},
        ).status_code
        == 409
    )
    receipt = {
        "acquisition_id": actual,
        "measurement_id": "spectrum",
        "fresh": True,
        "observation": "x",
        "cost_micro": 200,
    }
    with pytest.raises(EngineError, match="receipt_cost_mismatch"):
        state.campaigns.advance_campaign(
            user["org_id"], cid, dict(receipt, cost_micro=0)
        )
    info = state.campaigns.advance_campaign(user["org_id"], cid, receipt)
    assert info["state"] == "budget_exhausted" and info["spent_micro"] == 200
    assert state.ledger.balance(user["org_id"])["held_micro"] == 0


def test_registration_and_mutation_conflict(rig):
    state, _, client, user = rig
    h = {"Idempotency-Key": "r" * 32}
    first = ok(client.post("/orgs", json={"name": "replayable"}, headers=h))
    assert ok(client.post("/orgs", json={"name": "replayable"}, headers=h)) == first
    assert (
        client.post("/orgs", json={"name": "different"}, headers=h).status_code == 409
    )
    ok(send(client, "/secrets", user, "same", {"name": "example", "value": "one"}))
    assert (
        send(
            client, "/secrets", user, "same", {"name": "example", "value": "two"}
        ).status_code
        == 409
    )
    assert (
        send(client, "/orgs/agents", user, "same", {"allowed_tools": []}).status_code
        == 409
    )
    assert not client.get("/secrets", headers=headers(user)).json()[0].get("value")
    with state.db.read() as conn:
        assert all(
            first["token"] not in r[0]
            for r in conn.execute("SELECT result_json FROM mutations")
        )


def test_subcent_connect_batch_lost_response_and_recovery(settings):
    settings.stripe_key = "sk_test_merchant"
    db = Database(settings)
    auth = Auth(db)
    org = auth.register("buyer")["org_id"]
    sup = auth.add_supplier("partner", [], "acct_partner")["supplier_id"]
    ledger = Ledger(db)
    ledger.credit_deposit(org, 100000, "fund")
    seen = []

    def provider(req):
        seen.append(req.headers["Idempotency-Key"])
        if len(seen) == 1:
            raise httpx.ReadTimeout("lost acknowledgement")
        return httpx.Response(
            200,
            json={
                "id": "tr_batch",
                "amount": 1,
                "currency": "usd",
                "destination": "acct_partner",
            },
        )

    stripe = StripeClient(db, transport=httpx.MockTransport(provider))
    for ref, amount in [("a", 9000), ("b", 1001)]:
        ledger.reserve_hold(org, amount, ref)
        ledger.settle_hold(org, ref, amount)
        ledger.record_supplier_payout(org, sup, ref, amount, amount)
        if ref == "a":
            assert stripe.transfer(ref)["pending_micro"] == 9000
    with pytest.raises(EngineError, match="stripe_unavailable"):
        stripe.transfer("b")
    assert stripe.transfer("a")["transfer_id"] == "tr_batch"
    assert len(seen) == 2 and seen[0] == seen[1]
    with db.read() as c:
        assert dict(c.execute("SELECT ref,paid_micro FROM payouts")) == {
            "a": 9000,
            "b": 1000,
        }
    assert stripe.transfer("b")["pending_micro"] == 1


def test_slot_no_sale_and_private_pool_compatibility(rig, monkeypatch):
    import engine.market as mod

    s, _, _, a = rig
    b = s.auth.register("b")
    sup = s.auth.add_supplier("s", [])["supplier_id"]
    clock = int(time.time())
    sid = s.market.create_slot(sup, 6, clock + 10, "assay", True)["slot_id"]
    for user, sample in [(a, "a"), (b, "b")]:
        s.ledger.credit_deposit(user["org_id"], 4, "fund")
        s.market.place_bid(
            user["org_id"], sid, 4, "shared", True, {"specimen_id": sample}
        )
    monkeypatch.setattr(mod, "now", lambda: clock + 10)
    receipt = s.market.clear_slot(sup, sid)
    assert receipt["state"] == "unfilled" and receipt["allocations"] == []
    for user in (a, b):
        assert s.ledger.balance(user["org_id"])["available_micro"] == 4


def test_rfq_safety_and_schema_qc(rig):
    s, _, c, user = rig
    sup = s.auth.add_supplier("L", [])
    path = "/rfqs"
    body = {
        "supplier_id": sup["supplier_id"],
        "request": {"description": "clinical review"},
    }
    gated = ok(send(c, path, user, "request", body), 202)
    assert ok(c.get("/supplier/api/rfqs", headers=headers(sup))) == []
    ok(
        send(
            c,
            "/admin/api/safety/" + gated["review_id"] + "/approve",
            "operator",
            "ok",
            {"reason": "approved ex vivo observation"},
        )
    )
    rfq = ok(send(c, path, user, "request", body))
    assert rfq["review_id"] == gated["review_id"]
    quote = {
        "request_hash": rfq["request_hash"],
        "price_micro": 0,
        "payout_micro": 0,
        "expires_at": int(time.time()) + 300,
        "sample_policy": "digital",
    }
    res = send(
        c,
        "/supplier/api/rfqs/" + rfq["rfq_id"] + "/quote",
        sup,
        "invalid",
        {
            **quote,
            "deliverables": {
                "format": "json",
                "schema": {"$ref": "https://example.test/schema"},
            },
        },
    )
    assert ok(res, 422)["error"] == "external_schema_reference"
    expected = {
        "format": "json",
        "schema": {
            "type": "object",
            "required": ["count"],
            "properties": {"count": {"type": "integer"}},
        },
    }
    with pytest.raises(EngineError, match="artifact_qc_failed"):
        s.orders._qc(b'{"count":"invalid"}', expected)
    s.orders._qc(b'{"count":2}', expected)


def test_checkout_to_qc_and_connect_through_asgi(settings):
    from urllib.parse import parse_qs

    settings.stripe_key = "sk_test_service"
    settings.stripe_webhook_secret = "whsec_test"
    upstream = []

    def transport(req):
        data = parse_qs(req.content.decode())
        upstream.append((req.url.path, data, req.headers["Idempotency-Key"]))
        if req.url.path.endswith("/transfers"):
            return httpx.Response(
                200,
                json={
                    "id": "tr_order",
                    "amount": 20,
                    "currency": "usd",
                    "destination": "acct_lab",
                },
            )
        return httpx.Response(
            200,
            json={
                "id": "cs_order",
                "url": "https://checkout.stripe.test/hosted",
                "livemode": False,
            },
        )

    app = create_app(settings, [], httpx.MockTransport(transport))
    with TestClient(app, base_url=settings.public_origin) as c:
        buyer = app.state.auth.register("buyer")
        supplier = app.state.auth.add_supplier("materials", ["optics"], "acct_lab")
        topup = ok(send(c, "/topup", buyer, "fund", {"amount_micro": 1000000}))
        assert ok(send(c, "/topup", buyer, "fund", {"amount_micro": 1000000})) == topup
        obj = {
            "client_reference_id": topup["funding_id"],
            "id": topup["session_id"],
            "mode": "payment",
            "amount_total": 100,
            "status": "complete",
            "payment_status": "paid",
            "currency": "usd",
            "livemode": False,
        }
        payload = json.dumps(
            {
                "type": "checkout.session.completed",
                "id": "evt_test",
                "data": {"object": obj},
            }
        ).encode()
        ts = str(int(time.time()))
        signature = (
            "t="
            + ts
            + ",v1="
            + hmac.digest(b"whsec_test", ts.encode() + b"." + payload, "sha256").hex()
        )
        for i in range(2):
            ok(
                c.post(
                    "/stripe/webhook",
                    content=payload,
                    headers={"Stripe-Signature": signature},
                )
            )
        rfq = ok(
            send(
                c,
                "/rfqs",
                buyer,
                "rfq",
                {
                    "supplier_id": supplier["supplier_id"],
                    "request": {"capability": "optics"},
                },
            )
        )
        quote = ok(
            send(
                c,
                "/supplier/api/rfqs/" + rfq["rfq_id"] + "/quote",
                supplier,
                "quote",
                {
                    "request_hash": rfq["request_hash"],
                    "price_micro": 250000,
                    "payout_micro": 200000,
                    "expires_at": int(time.time()) + 300,
                    "sample_policy": "digital",
                    "deliverables": {
                        "format": "json",
                        "schema": {"type": "object", "required": ["intensity"]},
                    },
                },
            )
        )
        order = ok(
            send(
                c,
                "/quotes/" + quote["quote_id"] + "/accept",
                buyer,
                "book",
                {"max_total_micro": 250000},
            )
        )
        path = "/supplier/api/orders/" + order["order_id"]
        for state in ("accepted", "running"):
            ok(send(c, path + "/state", supplier, state, {"state": state}))
        body = {
            "data_base64": base64.b64encode(b'{"intensity": 2}').decode(),
            "filename": "data.json",
        }
        delivery = ok(send(c, path + "/deliver", supplier, "delivery", body))
        assert delivery["payout"]["paid_micro"] == 200000
        assert delivery["payout"]["transfer"] == "tr_order"
        assert ok(send(c, path + "/deliver", supplier, "delivery", body)) == delivery
        assert (
            send(
                c,
                path + "/deliver",
                supplier,
                "delivery",
                dict(body, filename="different.json"),
            ).status_code
            == 409
        )
        assert [p for p, _, _ in upstream] == ["/v1/checkout/sessions", "/v1/transfers"]
        assert (
            ok(c.get("/balance", headers=headers(buyer)))["available_micro"] == 750000
        )
        assert delivery["acquisition"]["request_hash"] == quote["request_hash"]
        assert (
            ok(c.get("/admin/api/payouts", headers=headers("operator")))[0][
                "paid_micro"
            ]
            == 200000
        )


def test_competing_rfq_quotes_cannot_both_book(rig):
    s, _, _, user = rig
    org = user["org_id"]
    suppliers = [s.auth.add_supplier(n, ["xrd"])["supplier_id"] for n in ("s1", "s2")]
    request = s.orders.create_rfq(org, suppliers, {"capability": "xrd"})
    quotes = [
        s.orders.submit_quote(
            row["supplier_id"],
            row["rfq_id"],
            row["request_hash"],
            10,
            8,
            int(time.time()) + 30,
            {"format": "csv", "numeric_columns": ["intensity"]},
            "buyer_supplied",
        )
        for row in request["rfqs"]
    ]
    s.ledger.credit_deposit(org, 30, "fund")
    barrier = threading.Barrier(2)

    def submit(q):
        barrier.wait()
        try:
            return s.orders.place_order(org, q["quote_id"], 10)["order_id"]
        except EngineError as exc:
            assert exc.body["error"] == "rfq_already_booked"

    with ThreadPoolExecutor(2) as pool:
        assert len(list(filter(None, pool.map(submit, quotes)))) == 1
    assert s.ledger.balance(org)["held_micro"] == 10


def test_active_poll_lease_and_expired_artifact_url(rig, monkeypatch):
    from engine import catalog, orders

    s, adapter, c, user = rig
    org = user["org_id"]
    s.ledger.credit_deposit(org, 500, "fund")
    row = ok(send(c, "/call/async", user, "async"), 202)
    cid = row["call_id"]
    clock = int(time.time())
    with s.db.transaction() as conn:
        conn.execute("UPDATE calls SET state='polling' WHERE call_id=?", (cid,))
        conn.execute(
            "INSERT INTO poll_leases VALUES(?,?,?)",
            (cid, "interrupted-worker", clock + 5),
        )
    assert s.engine.poll_call(org, cid).status == 202 and not adapter.polls
    monkeypatch.setattr(catalog, "now", lambda: clock + 6)
    assert s.engine.poll_call(org, cid).status == 200 and len(adapter.polls) == 1
    signature = s.orders._signature(org, "example", "aa", clock + 1)
    monkeypatch.setattr(orders, "now", lambda: clock + 2)
    with pytest.raises(EngineError, match="invalid_artifact_signature"):
        s.orders.download("aa", org, "example", clock + 1, signature)


def test_private_evidence_and_max_age(rig, monkeypatch):
    from engine import catalog

    s, adapter, c, a = rig
    b = s.auth.register("other")
    moment = int(time.time())
    monkeypatch.setattr(catalog, "now", lambda: moment)
    first = send(c, "/call/archive", a, "one")
    foreign = send(
        c, "/call/archive", b, "other", **{"X-Toorus-Share-Evidence": "true"}
    )
    assert (
        first.content != foreign.content and foreign.headers["X-Toorus-Cache"] == "miss"
    )
    monkeypatch.setattr(catalog, "now", lambda: moment + 2)
    refetch = send(c, "/call/archive", a, "revalidate", **{"X-Toorus-Max-Age": "1"})
    assert refetch.headers["X-Toorus-Cache"] == "miss" and len(adapter.executions) == 3
    assert (
        ok(
            c.get(
                "/call/archive",
                headers=headers(a, "get"),
                params={"params": json.dumps({"count": 3})},
            )
        )["endpoint"]
        == "archive"
    )
    assert adapter.executions[-1][1] == {"count": 3}


def test_verbatim_provider_bytes_survive_store_replay_and_cache(settings):
    class Raw(Observatory):
        def execute(self, endpoint_id, params, context):
            self.executions.append(context.call_id)
            return AdapterResult(raw_json=b'{ "z": 2.5000,\n "a": [1, 2] }\r\n')

    adapter = Raw()
    app = create_app(settings, [adapter])
    with TestClient(app, base_url=settings.public_origin) as c:
        buyer = app.state.auth.register("receiver")
        responses = [
            send(c, "/call/archive", buyer, k) for k in ("first", "first", "cache")
        ]
        assert [r.content for r in responses] == [
            b'{ "z": 2.5000,\n "a": [1, 2] }\r\n'
        ] * 3
        assert (
            len(adapter.executions) == 1
            and responses[2].headers["X-Toorus-Cache"] == "hit"
        )
        cid = responses[0].headers["X-Toorus-Call-Id"]
        receipt = ok(c.get("/calls/" + cid, headers=headers(buyer)))
        assert (
            receipt["artifact_sha256"]
            == hashlib.sha256(responses[0].content).hexdigest()
        )


def test_archive_refetch_cannot_supply_an_independent_replicate(rig):
    _s, adapter, c, user = rig
    fresh = {"evidence_policy": "fresh_independent"}
    assert (
        ok(send(c, "/call/archive", user, "independent", fresh), 409)["error"]
        == "no_eligible_route"
    )
    assert not adapter.executions
    assert (
        ok(send(c, "/call/archive", user, "refetch", **{"Cache-Control": "no-cache"}))[
            "endpoint"
        ]
        == "archive"
    )


def test_rfq_link_outbox_quote_and_order_scope(settings, monkeypatch):
    from urllib.parse import parse_qs, urlsplit

    from engine import orders as order_module

    settings.resend_api_key = "test-never-send"
    settings.smtp_host = "test-never-connect"
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: pytest.fail("Resend called"))
    monkeypatch.setattr(
        order_module.smtplib, "SMTP", lambda *a, **kw: pytest.fail("SMTP called")
    )
    app = create_app(settings, [])
    s = app.state
    lab = s.auth.add_supplier("Lab", ["optics"], email="lab@example.org")
    buyer = s.auth.register("Buyer")
    other_lab = s.auth.add_supplier("Other lab", [])
    spec = {
        "capability": "optics",
        "protocol": "Measure the spectrum.",
        "target_deliverable": "Raw CSV.",
    }
    request = {"supplier_id": lab["supplier_id"], "request": spec}
    s.ledger.credit_deposit(buyer["org_id"], 100, "test")
    with TestClient(app) as c:
        rfq = ok(send(c, "/rfqs", buyer, "rfq", request))
        assert ok(send(c, "/rfqs", buyer, "rfq", request)) == rfq
        other = ok(send(c, "/rfqs", buyer, "other", request))
        assert (
            send(
                c,
                "/rfqs",
                buyer,
                "redirect",
                {**request, "lab_email": "wrong@example.org"},
            ).status_code
            == 422
        )

        def invitation(rid):
            with s.db.read() as conn:
                row = conn.execute(
                    "SELECT * FROM outbound_emails WHERE rfq_id=?", (rid,)
                ).fetchone()
            assert row["delivery_status"] == "queued_outbox"
            email = json.loads(row["email_json"])
            assert (
                email["to"] == ["lab@example.org"]
                and email["from"] == settings.mail_from
            )
            link = row["magic_link"]
            assert link.startswith(settings.public_origin + "/supplier?")
            assert all(
                x in email["text"]
                for x in [
                    link,
                    spec["protocol"],
                    spec["target_deliverable"],
                    rfq["request_hash"],
                ]
            )
            q = parse_qs(urlsplit(link).query)
            assert q["rfq"] == [rid]
            return q["token"][0]

        rid = rfq["rfq_id"]
        token = invitation(rid)
        other_token = invitation(other["rfq_id"])
        path = "/supplier/rfq/" + rid
        assert ok(c.get(path, headers=headers(token))) == {**rfq, "orders": []}
        assert ok(c.get(path, headers=headers(lab)))["request"] == spec
        for bad in (
            token[:-1] + ("0" if token[-1] != "0" else "1"),
            other_token,
            "rfq1.bad",
            "",
        ):
            assert c.get(path, headers=headers(bad)).status_code == 401
        assert c.get(path, headers=headers(other_lab)).status_code == 404
        assert c.get("/supplier/api/rfqs", headers=headers(token)).status_code == 401
        assert c.get("/supplier/api/orders", headers=headers(token)).status_code == 401
        terms = {
            "price_micro": 10,
            "payout_micro": 5,
            "sample_policy": "digital",
            "expires_at": int(time.time()) + 600,
            "deliverables": {"format": "json"},
            "request_hash": rfq["request_hash"],
        }
        assert send(c, path + "/quote", other_token, "quote", terms).status_code == 401
        quote = ok(send(c, path + "/quote", token, "quote", terms))
        order = ok(
            send(
                c,
                "/quotes/" + quote["quote_id"] + "/accept",
                buyer,
                "book",
                {"max_total_micro": 10},
            )
        )
        opath = "/supplier/api/orders/" + order["order_id"]
        assert (
            ok(c.get(path, headers=headers(token)))["orders"][0]["order_id"]
            == order["order_id"]
        )
        assert c.get(opath, headers=headers(other_token)).status_code == 401
        for suffix in ("state", "deliver", "decline"):
            assert (
                send(c, opath + "/" + suffix, other_token, "cross-scope").status_code
                == 401
            )
        for state in ("accepted", "running"):
            assert (
                ok(send(c, opath + "/state", token, state, {"state": state}))["state"]
                == state
            )
        delivered = ok(
            send(
                c,
                opath + "/deliver",
                token,
                "deliver",
                {"filename": "spectrum.json", "data_base64": "e30="},
            )
        )
        assert delivered["order"]["state"] == "settled"
        assert ok(c.get(opath, headers=headers(token)))["state"] == "settled"
        monkeypatch.setattr(order_module, "now", lambda: int(token.split(".")[1]))
        assert c.get(path, headers=headers(token)).status_code == 401
        assert send(c, path + "/quote", token, "quote", terms).status_code == 401


@pytest.mark.parametrize("provider", ["resend", "smtp"])
def test_live_rfq_email_commits_and_delivers_once(tmp_path, monkeypatch, provider):
    import ssl
    from unittest.mock import MagicMock

    from engine import orders as order_module

    monkeypatch.setenv("TOORUS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("TOORUS_BILLING_MODE", "live")
    monkeypatch.setenv("TOORUS_PUBLIC_ORIGIN", "https://engine.example")
    monkeypatch.setenv("TOORUS_MASTER_KEY", "k" * 32)
    monkeypatch.setenv("TOORUS_MAIL_FROM", "dispatch@example.org")
    monkeypatch.setenv(
        "TOORUS_RESEND_API_KEY", "dummy-key" if provider == "resend" else ""
    )
    for name, value in {
        "HOST": "smtp.example.org",
        "PORT": "2525",
        "USER": "dispatch",
        "PASS": "dummy-pass",
    }.items():
        monkeypatch.setenv("TOORUS_SMTP_" + name, value)
    settings = Settings.from_env()
    app = create_app(settings, [])
    s = app.state
    buyer = s.auth.register("Buyer")
    emails = []

    def resend(url, *, headers, json, timeout):
        assert url == "https://api.resend.com/emails"
        assert headers["Authorization"] == "Bearer dummy-key"
        with sqlite3.connect(s.db.path) as db:
            row = db.execute(
                "SELECT delivery_status FROM outbound_emails WHERE rfq_id=?",
                (headers["Idempotency-Key"],),
            ).fetchone()
            assert row == ("sending",)
        emails.append(json)
        return httpx.Response(
            200, request=httpx.Request("POST", url), json={"id": "fake"}
        )

    monkeypatch.setattr(httpx, "post", resend)
    smtp = MagicMock()
    monkeypatch.setattr(order_module.smtplib, "SMTP", smtp)
    with TestClient(app) as c:
        body = {
            "lab_email": "recipient@example.org",
            "request": {
                "description": "Measure a reference.",
                "deliverables": "A spectrum.",
            },
        }
        result = ok(send(c, "/rfqs", buyer, "mail", body))
        assert result == ok(send(c, "/rfqs", buyer, "mail", body))
        with s.db.read() as conn:
            (row,) = conn.execute("SELECT * FROM outbound_emails")
        assert row["delivery_status"] == "sent" and row["last_error"] is None
        wire = json.loads(row["email_json"])
        assert wire["from"] == "dispatch@example.org" and wire["to"] == [
            "recipient@example.org"
        ]
        if provider == "resend":
            assert emails == [wire]
            smtp.assert_not_called()
        else:
            assert not emails
            smtp.assert_called_once_with("smtp.example.org", 2525, timeout=15)
            connection = smtp.return_value.__enter__.return_value
            tls = connection.starttls.call_args.kwargs["context"]
            assert tls.check_hostname and tls.verify_mode == ssl.CERT_REQUIRED
            connection.login.assert_called_once_with("dispatch", "dummy-pass")
            (message,) = connection.send_message.call_args.args
            assert (
                message["To"] == wire["to"][0] and message["Subject"] == wire["subject"]
            )
            assert message.get_content().rstrip("\n") == wire["text"]


def test_rfq_upgrade_and_atomic_email_replay(tmp_path, monkeypatch):
    from engine.db import _SCHEMA

    settings = Settings(
        tmp_path,
        public_origin="https://test.example",
        master_key="k" * 32,
        billing_mode="live",
        admin_token="operator",
    )
    # Populate a pre-upgrade supplier using the original v1 schema.
    with sqlite3.connect(tmp_path / "toorus.sqlite") as c:
        c.executescript(_SCHEMA)
        c.execute("PRAGMA user_version=1")
        c.execute("INSERT INTO settings VALUES('billing_mode','live')")
        c.execute(
            "INSERT INTO suppliers VALUES('legacy','Existing lab',?,NULL,'[]',1)",
            (hashlib.sha256(b"legacy-token").hexdigest(),),
        )
    app = create_app(settings, [])
    s = app.state
    buyer = s.auth.register("Buyer")
    lab = s.auth.add_supplier("Lab", [], email="lab@example.org")
    assert s.auth.supplier("legacy-token") == "legacy"
    spec = {"description": "Calibrate a scale."}
    with TestClient(app) as c:
        # A nominated address cannot gain signing authority for a legacy lab.
        assert (
            send(
                c,
                "/rfqs",
                buyer,
                "redirect",
                {
                    "supplier_id": "legacy",
                    "lab_email": "unverified@example.org",
                    "request": spec,
                },
            ).status_code
            == 422
        )
        with pytest.raises(EngineError):
            s.orders.create_rfq(buyer["org_id"], [lab["supplier_id"], "missing"], spec)
        with s.db.read() as conn:
            assert not conn.execute("SELECT 1 FROM outbound_emails").fetchone()
        rfq = ok(
            send(
                c,
                "/rfqs",
                buyer,
                "matched",
                {"lab_email": "lab@example.org", "request": spec},
            )
        )
        assert rfq["supplier_id"] == lab["supplier_id"]
        rid = rfq["rfq_id"]

        def outbox():
            with s.db.read() as conn:
                return dict(
                    conn.execute(
                        "SELECT * FROM outbound_emails WHERE rfq_id=?", (rid,)
                    ).fetchone()
                )

        original = outbox()
        assert original["delivery_status"] == "queued_outbox"
        settings.resend_api_key = "dummy-key"
        submissions = []

        def upstream(url, **kwargs):
            submissions.append(kwargs)
            return httpx.Response(
                503 if len(submissions) == 1 else 200,
                request=httpx.Request("POST", url),
            )

        monkeypatch.setattr(httpx, "post", upstream)
        path = "/admin/api/outbound-emails/" + rid + "/retry"
        assert send(c, path, buyer, "forbidden").status_code == 401
        assert (
            ok(send(c, path, "operator", "retry-1"))["delivery_status"]
            == "queued_outbox"
        )
        assert outbox()["last_error"] == "HTTPStatusError"
        assert ok(send(c, path, "operator", "retry-2"))["delivery_status"] == "sent"
        assert ok(send(c, path, "operator", "retry-3"))["delivery_status"] == "sent"
        assert len(submissions) == 2 and submissions[0] == submissions[1]
        assert submissions[0]["json"] == json.loads(original["email_json"])
        assert outbox()["last_error"] is None
