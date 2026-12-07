"""Release workflows over the public ASGI boundary, with the shipped catalog."""

import base64
import csv
import hashlib
import hmac
import json
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs
from uuid import uuid4

import httpx
import pytest
from starlette.testclient import TestClient

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))

from engine import ExecutionContext, Settings, cli, create_app
from engine.adapters import provider
from test_engine_cli import SyncASGITransport

ADMIN = "test-operator"
RIGETTI = "braket.rigetti.run"
BELL = {"qubits": 2, "gates": ["h 0", "cx 0 1"], "shots": 128}
CSV = b"angle,intensity\n12.5,83\n13.0,7\n"
DELIVERABLES = {
    "format": "csv",
    "columns": ["angle", "intensity"],
    "numeric_columns": ["angle", "intensity"],
    "min_rows": 2,
}


def checked(response, status=200):
    assert response.status_code == status, response.text
    return response.json()


def post(client, path, token=None, data=None, *, key=None, headers=None):
    auth = {"X-Toorus-Token": token} if token else {}
    return client.post(
        path,
        json=data,
        headers={
            **auth,
            "Idempotency-Key": key or uuid4().hex,
            **(headers or {}),
        },
    )


def get(client, path, token):
    return checked(client.get(path, headers={"X-Toorus-Token": token}))


def register(client, name):
    return checked(post(client, "/orgs", data={"name": name}))


def fund(client, buyer, amount):
    """Deliver a signed Stripe test checkout twice, as on webhook redelivery."""
    session = checked(post(client, "/topup", buyer, {"amount_micro": amount}))
    obj = {
        "client_reference_id": session["funding_id"],
        "id": session["session_id"],
        "mode": "payment",
        "amount_total": amount // 10_000,
        "status": "complete",
        "payment_status": "paid",
        "currency": "usd",
        "livemode": False,
    }
    payload = json.dumps(
        {
            "id": "evt_" + uuid4().hex,
            "type": "checkout.session.completed",
            "data": {"object": obj},
        }
    ).encode()
    ts = str(int(time.time()))
    sig = hmac.digest(b"whsec_test", ts.encode() + b"." + payload, "sha256").hex()
    for _ in range(2):
        checked(
            client.post(
                "/stripe/webhook",
                content=payload,
                headers={"Stripe-Signature": f"t={ts},v1={sig}"},
            )
        )
    assert get(client, "/balance", buyer)["available_micro"] == amount


@pytest.fixture
def service(tmp_path, monkeypatch):
    def no_network(*args, **kwargs):
        pytest.fail("Unexpected external HTTP request")

    monkeypatch.setattr("socket.getaddrinfo", no_network)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", no_network)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", no_network)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    settings = Settings(
        tmp_path,
        public_origin="https://toorus.test",
        admin_token=ADMIN,
        stripe_key="sk_test_fixture",
        stripe_webhook_secret="whsec_test",
    )
    transfers = []

    def stripe(request):
        assert request.headers["authorization"] == "Bearer sk_test_fixture"
        assert request.headers["idempotency-key"]
        fields = parse_qs(request.content.decode())
        if request.url.path == "/v1/checkout/sessions":
            return httpx.Response(
                200,
                json={
                    "id": "cs_" + uuid4().hex,
                    "url": "https://checkout.stripe.test/session",
                    "livemode": False,
                },
            )
        assert request.url.path == "/v1/transfers"
        assert fields["currency"] == ["usd"] and fields["destination"] == ["acct_lab"]
        cents = int(fields["amount"][0])
        transfers.append(cents)
        return httpx.Response(
            200,
            json={
                "id": "tr_" + str(len(transfers)),
                "amount": cents,
                "currency": "usd",
                "destination": "acct_lab",
            },
        )

    app = create_app(settings, stripe_client=httpx.MockTransport(stripe))
    with TestClient(app, base_url=settings.public_origin) as client:
        yield client, transfers


def supplier(client):
    return checked(
        post(
            client,
            "/admin/api/suppliers",
            ADMIN,
            {
                "name": "Diffraction Lab",
                "capabilities": ["materials.xrd"],
                "stripe_account": "acct_lab",
            },
        )
    )


def test_gate_1_install_auth_discovery_byok_and_payment(service, monkeypatch, capsys):
    c, _ = service
    for asset in ("start.txt", "llms.txt", "SKILL.md", "install.sh"):
        r = c.get("/" + asset)
        assert (
            r.status_code == 200
            and r.content == (LAB.parent / "toorus" / asset).read_bytes()
        )
    owner = register(c, "Buyer")["token"]
    endpoint = "coda.quantum.inventory"
    agent = checked(
        post(
            c,
            "/orgs/agents",
            owner,
            {
                "allowed_tools": [
                    endpoint,
                    RIGETTI,
                    "catalog_request",
                    "review",
                    "feedback",
                ],
                "daily_cap_micro": 2_000_000,
                "per_order_cap_micro": 1_000_000,
            },
        )
    )["token"]
    monkeypatch.setenv("TOORUS_URL", str(c.base_url))
    monkeypatch.setenv("TOORUS_TOKEN", agent)
    transport = SyncASGITransport(c.portal, c.app)

    def catalog(*args):
        assert (
            cli.main(
                ["--json", "catalog", *args],
                client_factory=lambda **kw: httpx.Client(transport=transport, **kw),
            )
            == 0
        )
        return json.loads(capsys.readouterr().out)

    hits = catalog("search", "quantum", "--limit", "20")["options"]
    assert {i["id"] for i in hits} >= {
        RIGETTI,
        "toorus.quantum.run",
        "ibm.quantum.reference",
    }
    assert catalog("get", RIGETTI)["price_micro"] == 735_200
    assert catalog("get", "data_networks.sources")["mode"] == "free"
    assert post(c, "/call/data_networks.sources", agent, {}).status_code == 403
    value = "org-private-credential"
    secret = checked(post(c, "/secrets", owner, {"name": "Coda", "value": value}))
    assert value not in json.dumps(get(c, "/secrets", owner))
    checked(
        post(
            c,
            "/tools",
            owner,
            {"endpoint_id": endpoint, "secret_id": secret["secret_id"]},
        )
    )
    upstream = provider("upstream")

    def inventory(provider):
        assert provider == "coda" and upstream.os.getenv("CODA_API_TOKEN") == value
        return {"devices": ["offline-device"]}

    monkeypatch.setattr(upstream, "upstream_quantum_devices", inventory)
    result = post(
        c, "/call/" + endpoint, agent, {}, headers={"X-Toorus-Route-Max-Cost": "0"}
    )
    assert checked(result) == {"devices": ["offline-device"]}
    assert result.headers["X-Toorus-Cost-Micro"] == "0"
    call_id = result.headers["X-Toorus-Call-Id"]
    assert catalog("get", endpoint)["works_pct"] == 100
    for headers, reason in [
        ({}, "insufficient_balance"),
        ({"X-Toorus-Route-Max-Cost": "1"}, "route_max_cost"),
    ]:
        error = checked(post(c, "/call/" + RIGETTI, agent, BELL, headers=headers), 402)
        assert error["error"] == reason and error["topup_url"].endswith("/pay")
    assert checked(
        post(c, "/catalog/requests", agent, {"query": "Raman spectroscopy"})
    )["request_id"]
    assert checked(post(c, f"/calls/{call_id}/review", agent, {"usefulness": True}))[
        "usefulness"
    ]
    assert checked(
        post(
            c,
            "/feedback",
            agent,
            {"category": "quality", "message": "Device found", "call_ids": [call_id]},
        )
    )["feedback_id"]


def test_gate_1_routed_byok_fallback_requires_consent(service, monkeypatch):
    c, _ = service
    owner = register(c, "Directory buyer")["token"]
    endpoint = "scientist.suppliers.search"
    secret = checked(
        post(c, "/secrets", owner, {"name": "directory", "value": "revoked"})
    )
    checked(
        post(
            c,
            "/tools",
            owner,
            {"endpoint_id": endpoint, "secret_id": secret["secret_id"]},
        )
    )

    async def rejected(client, url, *, headers, params):
        assert headers["Authorization"] == "Bearer revoked"
        return httpx.Response(401)

    monkeypatch.setattr(httpx.AsyncClient, "get", rejected)
    attempted = []

    def alternate(method):
        attempted.append(method)
        return {"companies": ["Lab B"]}

    monkeypatch.setattr(provider("upstream"), "upstream_material_labs", alternate)
    params = {"method": "X-ray diffraction"}
    route = "/call/toorus.lab.find"
    assert checked(post(c, route, owner, params), 502)["error"] == "provider_failed"
    assert not attempted
    result = post(
        c, route, owner, params, headers={"X-Toorus-Own-Key-Fallback": "true"}
    )
    assert checked(result) == {"companies": ["Lab B"]}
    assert result.headers["X-Toorus-Served-By"] == "physicalvalidation.labs.search"
    assert attempted == [params["method"]]


def test_gate_2_async_settlement_replay_cache_and_failure(service, monkeypatch):
    c, _ = service
    monkeypatch.setenv("TOORUS_TEST_RIGETTI_TARIFF", "1")
    a, b = (register(c, name) for name in ("producer", "consumer"))
    for account in (a, b):
        fund(c, account["token"], 2_000_000)
    shared = {"X-Toorus-Share-Evidence": "true"}
    path = "/call/" + RIGETTI
    pending = post(c, path, a["token"], BELL, key="run", headers=shared)
    job = checked(pending, 202)
    poll = json.loads(pending.headers["X-Toorus-Async"])["poll_url"]
    assert poll == "/calls/" + job["call_id"] + "/poll"
    replay = post(c, path, a["token"], BELL, key="run", headers=shared)
    assert checked(replay, 202) == job and replay.headers["X-Toorus-Cost-Micro"] == "0"
    balance = get(c, "/balance", a["token"])
    assert (balance["held_micro"], balance["spent_micro"]) == (735_200, 0)
    done = post(c, poll, a["token"])
    assert checked(done)["provider_job_id"] == job["provider_ref"]
    actual = 300_000 + 425 * BELL["shots"]
    assert int(done.headers["X-Toorus-Cost-Micro"]) == actual
    balance = get(c, "/balance", a["token"])
    assert (balance["held_micro"], balance["available_micro"]) == (
        0,
        2_000_000 - actual,
    )
    replay = post(c, path, a["token"], BELL, key="run", headers=shared)
    assert (
        replay.content == done.content and replay.headers["X-Toorus-Cost-Micro"] == "0"
    )
    hit = post(c, path, b["token"], BELL, headers=shared)
    assert hit.headers["X-Toorus-Cache"] == "hit" and hit.content == done.content
    assert int(hit.headers["X-Toorus-Cost-Micro"]) == 73_520
    before = get(c, "/balance", b["token"])
    fresh = post(
        c, path, b["token"], BELL, headers={**shared, "Cache-Control": "no-cache"}
    )
    new = checked(fresh, 202)
    assert (
        new["provider_ref"] != job["provider_ref"]
        and fresh.headers["X-Toorus-Cache"] == "miss"
    )
    assert get(c, "/balance", b["token"])["held_micro"] == 735_200
    # Cancel at the provider boundary, then observe the failure through the buyer API.
    adapter = c.app.state.registry.adapters["labs_and_hardware"]
    context = ExecutionContext(b["org_id"], new["call_id"], RIGETTI)
    assert adapter.cancel(new["provider_ref"], context).state == "failed"
    error = checked(post(c, "/calls/" + new["call_id"] + "/poll", b["token"]), 502)
    assert error["error"] == "provider_failed"
    assert get(c, "/balance", b["token"]) == before


def quote(c, lab, rfq, price, payout, policy):
    return checked(
        post(
            c,
            f"/supplier/api/rfqs/{rfq['rfq_id']}/quote",
            lab["token"],
            {
                "request_hash": rfq["request_hash"],
                "price_micro": price,
                "payout_micro": payout,
                "expires_at": int(time.time()) + 600,
                "sample_policy": policy,
                "deliverables": DELIVERABLES,
            },
        )
    )


def state(c, lab, order_id, target, **details):
    return checked(
        post(
            c,
            f"/supplier/api/orders/{order_id}/state",
            lab["token"],
            {"state": target, "details": details},
        )
    )


def upload(c, lab, order_id, raw=CSV, key=None):
    return post(
        c,
        f"/supplier/api/orders/{order_id}/deliver",
        lab["token"],
        {"filename": "scan.csv", "data_base64": base64.b64encode(raw).decode()},
        key=key,
    )


def artifact(c, buyer, oid, raw=CSV):
    result = get(c, f"/orders/{oid}/result", buyer)
    assert result["order"]["state"] == "settled"
    data = c.get(result["artifact"]["url"])
    assert data.status_code == 200 and data.content == raw
    assert hashlib.sha256(data.content).hexdigest() == result["artifact"]["sha256"]
    return result


def test_gate_3_materials_rfq_to_connect_and_verified_download(service):
    c, transfers = service
    buyer = register(c, "Materials buyer")["token"]
    fund(c, buyer, 1_000_000)
    lab = supplier(c)
    request = {
        "supplier_id": lab["supplier_id"],
        "request": {"sample": "restricted pathogen: variola"},
    }
    assert checked(post(c, "/rfqs", buyer, request), 403)["error"] == "safety_block"
    request["request"] = {
        "method": "XRD",
        "sample": "sealed ceramic coupon",
        "hazard_review": True,
    }
    review = checked(post(c, "/rfqs", buyer, request, key="rfq"), 202)
    assert review["error"] == "safety_require_approval"
    assert get(c, "/supplier/api/rfqs", lab["token"]) == []
    checked(
        post(
            c,
            f"/admin/api/safety/{review['review_id']}/approve",
            ADMIN,
            {"reason": "Reviewed sealed ceramic coupon for XRD"},
        )
    )
    rfq = checked(post(c, "/rfqs", buyer, request, key="rfq"))
    assert rfq["review_id"] == review["review_id"]
    assert get(c, "/supplier/api/rfqs", lab["token"])[0]["rfq_id"] == rfq["rfq_id"]
    q = quote(c, lab, rfq, 500_000, 400_000, "stocked")
    accept = f"/quotes/{q['quote_id']}/accept"
    mandate = {"max_total_micro": 500_000}
    booking_review = checked(post(c, accept, buyer, mandate, key="book"), 202)
    assert booking_review["review_id"] != review["review_id"]
    assert get(c, "/balance", buyer)["held_micro"] == 0
    checked(
        post(
            c,
            f"/admin/api/safety/{booking_review['review_id']}/approve",
            ADMIN,
            {"reason": "Binding terms match the approved sealed sample and method"},
        )
    )
    order = checked(post(c, accept, buyer, mandate, key="book"))
    oid = order["order_id"]
    assert get(c, "/balance", buyer)["held_micro"] == 500_000
    for target, details in [
        ("accepted", {}),
        ("sourcing_sample", {}),
        ("in_transit", {"tracking_number": "T123"}),
        ("received", {"lot_id": "lot-23"}),
        ("running", {}),
    ]:
        state(c, lab, oid, target, **details)
    assert (
        checked(upload(c, lab, oid, b"angle,intensity\n12,nan\n"), 422)["error"]
        == "artifact_qc_failed"
    )
    assert transfers == [] and get(c, "/balance", buyer)["spent_micro"] == 0
    delivered = checked(upload(c, lab, oid, key="deliver"))
    assert checked(upload(c, lab, oid, key="deliver")) == delivered
    result = artifact(c, buyer, oid)
    events = result["order"]["events"]
    assert [e["state"] for e in events] == [
        "quoted",
        "reserved",
        "dispatching",
        "accepted",
        "sourcing_sample",
        "in_transit",
        "received",
        "running",
        "delivered",
        "qc_passed",
        "settled",
    ]
    assert (
        events[5]["details"]["tracking_number"] == "T123"
        and events[6]["details"]["lot_id"] == "lot-23"
    )
    assert c.get(result["artifact"]["url"] + "x").status_code == 403
    assert result["payout"]["paid_micro"] == 400_000 and transfers == [40]
    balance = get(c, "/balance", buyer)
    assert (
        balance["held_micro"],
        balance["spent_micro"],
        balance["available_micro"],
    ) == (0, 500_000, 500_000)


def test_gate_4_planner_and_routed_fallback(service, monkeypatch):
    c, _ = service
    buyer = register(c, "Planner")["token"]
    priors = {"a": 0.25, "b": 0.25, "c": 0.5}
    full = {h: {h: 1} for h in priors}
    binary = {"a": {"ab": 1}, "b": {"ab": 1}, "c": {"c": 1}}
    blank = {h: {"same": 1} for h in priors}
    measurements = [
        {
            "id": name,
            "cost_micro": price,
            "evidence_kind": "archive" if price == 0 else "instrument",
            "likelihood_model": {"type": "discrete", "distributions": model},
        }
        for name, price, model in [
            ("full", 500_000, full),
            ("archive", 0, binary),
            ("slow_full", 2_000_000, full),
            ("blank", 500_000, blank),
        ]
    ]
    result = checked(
        post(
            c,
            "/plan",
            buyer,
            {
                "hypotheses": priors,
                "measurements": measurements,
                "decision_utilities": {
                    h: {k: int(k == h) for k in priors} for h in priors
                },
            },
        )
    )
    assert result["next_measurement"] == "archive" and result["missing_inputs"] == []
    metrics = [
        (r["id"], r["eig_bits"], r["eig_bits_per_usd"], r["evsi"], r["evsi_per_usd"])
        for r in result["ranked"]
    ]
    assert metrics == [
        ("archive", 1, None, 0.25, None),
        ("full", 1.5, 3, 0.5, 1),
        ("slow_full", 1.5, 0.75, 0.5, 0.25),
        ("blank", 0, 0, 0, 0),
    ]
    attempted = []

    def outage(**kwargs):
        attempted.append(kwargs)
        raise OSError("upstream directory unavailable")

    monkeypatch.setattr(provider("data_networks"), "search_data_networks", outage)
    monkeypatch.setattr(
        provider("science"),
        "find_evidence",
        lambda query: {"source": "archive", "query": query},
    )
    r = post(c, "/call/toorus.data.search", buyer, {"query": "diffraction"})
    assert checked(r)["source"] == "archive" and attempted == [{"query": "diffraction"}]
    assert r.headers["X-Toorus-Served-By"] == "evidence.search"
    assert get(c, "/catalog/data_networks.search", buyer)["works_pct"] == 0
    assert get(c, "/catalog/evidence.search", buyer)["works_pct"] == 100


def test_gate_5_two_independent_receipts_close_campaign(service):
    c, _ = service
    buyer = register(c, "Campaign buyer")["token"]
    lab = supplier(c)
    fund(c, buyer, 1_000_000)
    measurement = {
        "id": "diffraction",
        "cost_micro": 250_000,
        "evidence_kind": "instrument",
        "likelihood_model": {
            "type": "discrete",
            "distributions": {
                "alpha": {"peak": 0.85, "none": 0.15},
                "beta": {"peak": 0.15, "none": 0.85},
            },
        },
    }
    campaign = checked(
        post(
            c,
            "/campaigns",
            buyer,
            {
                "source_problem": "Identify the crystalline phase",
                "hypotheses": {"alpha": 0.5, "beta": 0.5},
                "measurements": [measurement],
                "budget_cap_micro": 600_000,
                "max_runs": 3,
                "stopping_rule": {"posterior_threshold": 0.95},
                "require_fresh_replicate": True,
            },
        )
    )
    cid = campaign["campaign_id"]
    step = campaign
    for run in (1, 2):
        assert step["next_measurement"] == "diffraction"
        rfq = checked(
            post(
                c,
                "/rfqs",
                buyer,
                {
                    "supplier_id": lab["supplier_id"],
                    "request": {
                        "method": step["next_measurement"],
                        "sample": f"coupon-{run}",
                    },
                },
            )
        )
        q = quote(c, lab, rfq, 250_000, 200_000, "stocked")
        oid = checked(
            post(
                c,
                f"/quotes/{q['quote_id']}/accept",
                buyer,
                {"max_total_micro": 250_000, "campaign_id": cid},
            )
        )["order_id"]
        state(c, lab, oid, "accepted")
        state(c, lab, oid, "sourcing_sample")
        state(c, lab, oid, "received", lot_id=f"lot-{run}")
        state(c, lab, oid, "running")
        raw = f"angle,intensity\n12.5,{80 + run}\n13.0,7\n".encode()
        checked(upload(c, lab, oid, raw))
        result = artifact(c, buyer, oid, raw)
        # The verified CSV contains the intensity at the diagnostic angle.
        intensity = {
            row["angle"]: float(row["intensity"])
            for row in csv.DictReader(raw.decode().splitlines())
        }
        observation = {
            "measurement_id": step["next_measurement"],
            "acquisition_id": oid,
            "observation": "peak"
            if intensity["12.5"] > 2 * intensity["13.0"]
            else "none",
            "fresh": True,
            "cost_micro": result["order"]["price_micro"],
        }
        advance = f"/campaigns/{cid}/advance"
        if run == 2:
            denied = post(
                c,
                advance,
                buyer,
                {"receipt_or_observation": {**observation, "cache_hit": True}},
            )
            assert checked(denied, 409)["error"] == "fresh_replicate_required"
        step = checked(post(c, advance, buyer, {"receipt_or_observation": observation}))
        assert step["spent_micro"] == run * 250_000
        if run == 1:
            assert step["hypotheses"]["alpha"] == pytest.approx(0.85)
            assert (
                step["state"] == "active" and step["next_measurement"] == "diffraction"
            )
    assert step["hypotheses"]["alpha"] == pytest.approx(289 / 298)
    assert step["state"] == "converged" and step["next_measurement"] is None
    assert len(step["steps"]) == 2 and step["remaining_micro"] == 100_000
    assert get(c, f"/campaigns/{cid}", buyer) == step


def test_gate_6_pooled_bids_shared_delivery_and_cent_batch(service, monkeypatch):
    c, transfers = service
    lab = supplier(c)
    caps = [5_000_000, 4_000_000]
    buyers = [register(c, name)["token"] for name in ("A", "B")]
    deadline = int(time.time()) + 300
    slot = checked(
        post(
            c,
            "/supplier/api/slots",
            lab["token"],
            {
                "method": "diffraction",
                "reserve_micro": 6_000_000,
                "closes_at": deadline,
                "allow_pooling": True,
                "deliverables": DELIVERABLES,
            },
        )
    )
    sid = slot["slot_id"]
    bids = []
    for buyer, cap in zip(buyers, caps, strict=True):
        fund(c, buyer, cap)
        bid = checked(
            post(
                c,
                f"/slots/{sid}/bids",
                buyer,
                {
                    "cap_micro": cap,
                    "pool_key": "reference",
                    "allow_sharing": True,
                    "requirements": {"scan": "XRD"},
                },
            )
        )
        bids.append(bid["bid_id"])
        assert get(c, "/balance", buyer)["held_micro"] == cap
    monkeypatch.setattr("engine.market.now", lambda: deadline)
    clear = f"/supplier/api/slots/{sid}/clear"
    receipt = checked(post(c, clear, lab["token"], key="clear"))
    assert checked(post(c, clear, lab["token"], key="clear")) == receipt
    assert receipt["clearing_micro"] == 6_000_000
    rows = {r["bid_id"]: r for r in receipt["allocations"]}
    assert set(rows) == set(bids)
    # 6M * (5/9, 4/9): the second buyer gets the remaining micro-dollar.
    charges = [3_333_333, 2_666_667]
    for buyer, cap, bid_id, charged in zip(buyers, caps, bids, charges, strict=True):
        assert rows[bid_id]["charged_micro"] == charged
        balance = get(c, "/balance", buyer)
        assert (
            balance["held_micro"],
            balance["spent_micro"],
            balance["available_micro"],
        ) == (0, charged, cap - charged)
    oid = rows[bids[0]]["order_id"]
    state(c, lab, oid, "accepted")
    state(c, lab, oid, "running")
    checked(upload(c, lab, oid))
    for buyer, bid_id, charged in zip(buyers, bids, charges, strict=True):
        result = artifact(c, buyer, rows[bid_id]["order_id"])
        assert result["order"]["acquisition_id"] == sid
        assert (
            result["payout"]["paid_micro"] == charged
            and result["payout"]["pending_micro"] == 0
        )
        assert get(c, "/balance", buyer)["spent_micro"] == charged
    assert transfers == [600]


def test_streamable_mcp_handshake_across_lifespans(service):
    client, _ = service
    owner = register(client, "MCP buyer")["token"]
    headers = {
        "Authorization": "Bearer " + owner,
        "Accept": "application/json, text/event-stream",
    }

    def rpc(c, method, params, seq):
        return checked(
            c.post(
                "/mcp/",
                headers=headers,
                json={
                    "jsonrpc": "2.0",
                    "id": seq,
                    "method": method,
                    "params": params,
                },
            )
        )["result"]

    # Re-enter the same app, exercising the production transport and host checks.
    with TestClient(client.app, base_url=str(client.base_url)) as second:
        for c in (client, second):
            hello = rpc(
                c,
                "initialize",
                {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "solver", "version": "1"},
                },
                1,
            )
            assert hello["serverInfo"]["name"] == "toorus"
            headers["MCP-Protocol-Version"] = hello["protocolVersion"]
            initialized = c.post(
                "/mcp/",
                headers=headers,
                json={
                    "jsonrpc": "2.0",
                    "method": "notifications/initialized",
                },
            )
            assert initialized.status_code == 202
            listing = rpc(c, "tools/list", {}, 2)
            assert {"catalog_get", "call", "balance"} <= {
                t["name"] for t in listing["tools"]
            }
            result = rpc(
                c,
                "tools/call",
                {
                    "name": "call",
                    "arguments": {
                        "endpoint_id": "ibm.quantum.reference",
                        "params": {},
                        "idempotency_key": uuid4().hex,
                    },
                },
                3,
            )
            assert not result["isError"]
            receipt = json.loads(result["content"][0]["text"])
            assert receipt["status"] == 200 and receipt["result"]["verified"]
