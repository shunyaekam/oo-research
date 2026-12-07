"""Exercise the thin CLI, using the production ASGI routes without opening sockets."""

import io
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs

import httpx
import pytest
from anyio.from_thread import start_blocking_portal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import AdapterResult, Settings, cli, create_app


class Spectrometer:
    id = "observatory"

    def __init__(self):
        self.executions = []
        self.polls = []

    def catalog_entries(self):
        return [
            {
                "id": endpoint,
                "provider": self.id,
                "kind": kind,
                "mode": "metered" if price else "free",
                "capability": "spectrum",
                "price_micro": price,
                "input_schema": {
                    "type": "object",
                    "properties": {"band": {"type": "string"}},
                },
                "metadata": {"cache_ttl_seconds": 600, "routes": ["scan"]},
            }
            for endpoint, kind, price in (
                ("archive", "data", 0),
                ("scan", "instrument", 100),
                ("async", "instrument", 400),
                ("toorus.spectrum", "routed", 0),
            )
        ]

    def execute(self, endpoint_id, params, context):
        self.executions.append((endpoint_id, params, context))
        if context.secret == "expired":
            return AdapterResult(state="failed")
        if endpoint_id == "async":
            return AdapterResult(state="pending", provider_ref=params.get("job", "ok"))
        if params.get("band") == "raw":
            return AdapterResult(raw_json=b'{ "reading": 2.50 }')
        return AdapterResult({"params": params, "run": len(self.executions)})

    def poll(self, provider_ref, context):
        self.polls.append(provider_ref)
        if provider_ref == "failed":
            return AdapterResult(state="failed")
        if provider_ref == "retry" and self.polls.count(provider_ref) == 1:
            raise TimeoutError
        if provider_ref == "retry" and self.polls.count(provider_ref) == 2:
            return AdapterResult(state="pending", provider_ref=provider_ref)
        return AdapterResult({"reading": 2.5}, cost_micro=240)


class SyncASGITransport(httpx.BaseTransport):
    """Read ASGI responses on a persistent event loop for the synchronous CLI."""

    def __init__(self, portal, app):
        self.portal = portal
        self.transport = httpx.ASGITransport(app=app)
        self.requests = []

    def handle_request(self, request):
        self.requests.append(request)
        return self.portal.call(self.send, request)

    async def send(self, request):
        response = await self.transport.handle_async_request(request)
        try:
            return httpx.Response(
                response.status_code,
                headers=response.headers,
                content=await response.aread(),
            )
        finally:
            await response.aclose()


@pytest.fixture
def rig(tmp_path, monkeypatch, capsys):
    config_dir = tmp_path / "config"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config_dir))
    monkeypatch.delenv("TOORUS_URL", raising=False)
    monkeypatch.delenv("TOORUS_TOKEN", raising=False)
    settings = Settings(
        tmp_path / "db",
        public_origin="https://toorus.test",
        stripe_key="sk_test_fixture",
        admin_token="operator-fixture",
    )
    stripe_requests = []

    def stripe(request):
        stripe_requests.append(parse_qs(request.content.decode()))
        return httpx.Response(
            200,
            json={
                "id": "cs_fixture",
                "url": "https://checkout.stripe.test/session",
                "livemode": False,
            },
        )

    adapter = Spectrometer()
    app = create_app(settings, [adapter], httpx.MockTransport(stripe))
    with start_blocking_portal() as portal:
        transport = SyncASGITransport(portal, app)

        def factory(**kwargs):
            return httpx.Client(transport=transport, **kwargs)

        def invoke(*args, status=0, machine=True):
            argv = ["--json", *args] if machine else list(args)
            exit_code = cli.main(argv, client_factory=factory)
            stdout, stderr = capsys.readouterr()
            assert exit_code == status, (argv, stdout, stderr)
            if machine:
                assert stderr == ""
                assert len(stdout.splitlines()) == 1
                return json.loads(stdout)
            return stdout, stderr

        def send(method, path, **kwargs):
            with factory(base_url=settings.public_origin) as client:
                return client.request(method, path, **kwargs)

        config = config_dir / "toorus" / "config.json"
        invoke("config", "set-url", settings.public_origin + "/")
        yield SimpleNamespace(
            invoke=invoke,
            factory=factory,
            send=send,
            config=config,
            app=app,
            adapter=adapter,
            requests=transport.requests,
            stripe_requests=stripe_requests,
        )


@pytest.fixture
def buyer(rig):
    return rig.invoke("login", "--register", "Optics group")["org_id"]


def file_arg(tmp_path, obj):
    target = tmp_path / "params.json"
    target.write_text(json.dumps(obj), encoding="utf-8")
    return "@" + str(target)


def test_login_config_identity_and_topup(rig, monkeypatch):
    run = rig.invoke
    assert run("config")["url"] == "https://toorus.test"
    assert run("whoami", status=1)["error"] == "unauthorized"

    owner = run(
        "login",
        "--register",
        "Optics group",
        "--email",
        "lab@example.test",
        "--password",
        "test-password-123",
    )
    saved = json.loads(rig.config.read_text())
    assert "token" not in owner and saved["token"]
    assert rig.config.stat().st_mode & 0o777 == 0o600
    assert run("whoami") == run("org", "me")
    assert run("org", "me")["org_id"] == owner["org_id"]
    assert rig.requests[-1].headers["X-Toorus-Token"] == saved["token"]

    monkeypatch.setenv("TOORUS_URL", "https://elsewhere.test")
    assert run("whoami", status=1)["error"] == "unauthorized"
    assert "X-Toorus-Token" not in rig.requests[-1].headers
    monkeypatch.delenv("TOORUS_URL")

    assert run("balance")["available_micro"] == 0
    checkout = run("topup", "1.25", "--idempotency-key", "checkout-fixture")
    assert checkout["checkout_url"] == "https://checkout.stripe.test/session"
    assert run("topup", "1.25", "--idempotency-key", "checkout-fixture") == checkout
    assert len(rig.stripe_requests) == 1
    assert rig.stripe_requests[0]["line_items[0][price_data][unit_amount]"] == ["125"]
    assert run("balance")["available_micro"] == 0

    assert run("logout")["logged_out"]
    assert run("balance", status=1)["error"] == "unauthorized"
    assert run("login", "--token", saved["token"])["org_id"] == owner["org_id"]
    run("logout")
    monkeypatch.setenv("TOORUS_TOKEN", saved["token"])
    assert run("config", "show")["token_source"] == "environment"
    assert run("logout")["environment_token_active"]
    assert run("whoami")["org_id"] == owner["org_id"]
    monkeypatch.delenv("TOORUS_TOKEN")
    signed_in = run(
        "login", "--email", "lab@example.test", "--password", "test-password-123"
    )
    assert signed_in["org_id"] == owner["org_id"]


def test_scoped_agents_and_rotation(rig, buyer, monkeypatch):
    run = rig.invoke
    agent = run(
        "org",
        "agent-new",
        "--tools",
        "me, archive, scan",
        "--daily-cap",
        "1.25",
        "--per-order-cap",
        "0.25",
    )
    (row,) = run("org", "agents")
    assert row["daily_cap_micro"] == 1_250_000
    assert row["per_order_cap_micro"] == 250_000
    assert row["allowed_tools"] == ["me", "archive", "scan"]
    token_id = agent["token_id"]
    rotated = run("org", "agent-rotate", token_id)
    with monkeypatch.context() as env:
        env.setenv("TOORUS_TOKEN", agent["token"])
        assert run("whoami", status=1)["error"] == "unauthorized"
        env.setenv("TOORUS_TOKEN", rotated["token"])
        assert run("whoami") == {
            "org_id": buyer,
            "kind": "agent",
            "token_id": rotated["token_id"],
        }
        assert run("call", "archive")["_toorus"]["status"] == 200
        result = run("call", "async", status=1)
        assert result["_toorus"]["status"] == 403
    run("org", "agent-rm", rotated["token_id"])
    monkeypatch.setenv("TOORUS_TOKEN", rotated["token"])
    assert run("whoami", status=1)["error"] == "unauthorized"


def test_secrets_tools_and_byok_fallback(rig, buyer, tmp_path):
    run = rig.invoke
    secret_path = tmp_path / "provider.txt"
    secret_path.write_text("fixture-private-value\n", encoding="utf-8")
    secret = run(
        "secret", "add", "lab-key", "--file", str(secret_path), "--kind", "secret_file"
    )
    secret_id = secret["secret_id"]
    assert run("secret", "ls") == [
        {"secret_id": secret_id, "name": "lab-key", "kind": "secret_file"}
    ]
    tool = run("tool", "add", "team.scan", "--secret", secret_id, "--target", "scan")
    assert run("tool", "ls")[0]["target_endpoint_id"] == "scan"
    assert run("catalog", "get", "team.scan")["mode"] == "byok"
    assert run("call", "team.scan")["_toorus"]["cost_micro"] == 0
    assert rig.adapter.executions[-1][2].secret == "fixture-private-value\n"
    run("tool", "rm", tool["tool_id"])
    run("secret", "rm", secret_id)
    assert run("tool", "ls") == run("secret", "ls") == []

    secret = run("secret", "add", "expired-key", "--value", "expired")
    run("tool", "add", "scan", "--secret", secret["secret_id"])
    rig.app.state.ledger.credit_deposit(buyer, 1000, "fixture")
    result = run("call", "scan", "--own-key-fallback", "--max-cost", "0.01")
    assert result["_toorus"]["cost_micro"] == 100
    assert [row[2].secret for row in rig.adapter.executions[-2:]] == ["expired", None]


def test_catalog_output_and_request(rig, buyer, capsys):
    run = rig.invoke
    assert (
        run(
            "catalog",
            "search",
            "spectrum",
            "--kind",
            "instrument",
            "--mode",
            "metered",
            "--provider",
            "observatory",
            "--capability",
            "spectrum",
            "--limit",
            "1",
        )["options"][0]["id"]
        == "scan"
    )
    assert run("catalog", "search", "unavailable-xyz")["verdict"] == "none"
    stdout, stderr = run("catalog", "search", "spectrum", machine=False)
    assert "WORKS %" in stdout and "PROVIDER" in stdout and stderr == ""
    run("call", "archive")
    stdout, stderr = run("catalog", "get", "archive", machine=False)
    for expected in (
        "Parameters",
        '"band"',
        "$0.00 (0 micro-USD)",
        "100%",
        "Median latency (ms)",
        "Last OK (UTC)",
        "Alternatives",
        "toorus call archive",
    ):
        assert expected in stdout
    assert stderr == ""
    assert (
        cli.main(
            ["catalog", "get", "archive", "--json"],
            client_factory=rig.factory,
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["id"] == "archive"
    assert run("catalog", "request", "Water level", "--details", "10-minute series")[
        "request_id"
    ]


def test_sync_call_json_raw_inputs_cache_and_idempotency(
    rig, buyer, tmp_path, monkeypatch
):
    run = rig.invoke
    args = (
        "call",
        "archive",
        "--query",
        "band=blue",
        "--idempotency-key",
        "same-intent",
    )
    first = run(*args)
    assert first["result"]["params"] == {"band": "blue"}
    assert first["_toorus"] == {
        "status": 200,
        "call_id": first["_toorus"]["call_id"],
        "cost_micro": 0,
        "served_by": "archive",
        "cache": "miss",
    }
    assert run(*args) == first
    assert len(rig.adapter.executions) == 1
    assert (
        run(*args, "--no-cache", status=1)["result"]["error"] == "idempotency_conflict"
    )

    cached = run("call", "archive", "--query", "band=blue")
    generated = rig.requests[-1].headers["Idempotency-Key"]
    assert re.fullmatch(r"[A-Za-z0-9_-]{32,200}", generated)
    assert cached["_toorus"]["cache"] == "hit" and len(rig.adapter.executions) == 1
    fresh = run(
        "call",
        "archive",
        "--query",
        "band=blue",
        "--no-cache",
        "--max-age",
        "60",
        "--share-evidence",
    )
    assert fresh["result"]["run"] == 2
    request = rig.requests[-1]
    assert request.method == "GET"
    assert request.headers["Cache-Control"] == "no-cache"
    assert request.headers["X-Toorus-Max-Age"] == "60"
    assert request.headers["X-Toorus-Share-Evidence"] == "true"
    assert request.headers["Idempotency-Key"] != generated

    source = file_arg(tmp_path, {"band": "raw"})
    out, err = run("call", "archive", "--data", source, machine=False)
    assert out == '{ "reading": 2.50 }\n'
    assert "cache miss" in err
    monkeypatch.setattr(sys, "stdin", io.StringIO('{"number":42}'))
    piped = run("call", "archive", "--data", "@-", "--query", "band=red")
    assert piped["result"]["params"] == {"band": "red", "number": 42}
    assert run("call", "archive", "--query", "params=literal")["result"]["params"] == {
        "params": "literal"
    }


def test_payment_errors_and_price_cap(rig, buyer):
    run = rig.invoke
    result = run("call", "scan", status=4)
    assert result["_toorus"]["status"] == 402
    assert result["result"]["error"] == "insufficient_balance"
    assert result["result"]["topup_url"].startswith("https://toorus.test/pay")
    stdout, stderr = run("call", "scan", status=4, machine=False)
    assert (
        stdout == ""
        and "toorus balance" in stderr
        and "https://toorus.test/pay" in stderr
    )

    rig.app.state.ledger.credit_deposit(buyer, 1000, "fixture")
    result = run("call", "toorus.spectrum", "--max-cost", "99", status=4)
    assert result["result"]["error"] == "route_max_cost"
    stdout, stderr = run(
        "call", "toorus.spectrum", "--max-cost", "99", status=4, machine=False
    )
    assert stdout == "" and "cost cap" in stderr
    assert rig.requests[-1].headers["X-Toorus-Route-Max-Cost"] == "99"
    paid = run("call", "toorus.spectrum", "--max-cost", "$0.000100")
    assert (
        paid["_toorus"]["served_by"] == "scan" and paid["_toorus"]["cost_micro"] == 100
    )


def test_async_resumption_completion_failure_and_timeout(rig, buyer):
    run = rig.invoke
    rig.app.state.ledger.credit_deposit(buyer, 5000, "fixture")
    pending = run("call", "async", "--data", '{"job":"ok"}')
    call_id = pending["_toorus"]["call_id"]
    assert (
        pending["result"]["state"] == "pending" and pending["_toorus"]["status"] == 202
    )
    assert run("balance")["held_micro"] == 400
    complete = run("calls", "poll", call_id)
    assert complete["result"] == {"reading": 2.5}
    assert complete["_toorus"]["cost_micro"] == 240
    final = run(
        "call", "async", "--data", '{"job":"retry"}', "--await", "--poll-interval", "0"
    )
    assert final["_toorus"]["status"] == 200 and final["result"] == {"reading": 2.5}
    assert rig.adapter.polls == ["ok", "retry", "retry", "retry"]

    failed = run(
        "call",
        "async",
        "--data",
        '{"job":"failed"}',
        "--await",
        "--poll-interval",
        "0",
        status=2,
    )
    assert (
        failed["result"]["error"] == "provider_failed"
        and failed["_toorus"]["status"] == 502
    )
    assert run("balance")["held_micro"] == 0
    stdout, stderr = run(
        "call",
        "async",
        "--data",
        '{"job":"later"}',
        "--await",
        "--timeout",
        "0",
        status=3,
        machine=False,
    )
    later = json.loads(stdout)["call_id"]
    assert f"toorus calls poll {later} --await" in stderr and "timed out" in stderr
    assert (
        run("calls", "poll", later, "--await", "--poll-interval", "0")["_toorus"][
            "status"
        ]
        == 200
    )
    timeout = run(
        "call",
        "async",
        "--data",
        '{"job":"later2"}',
        "--await",
        "--timeout",
        "0",
        status=3,
    )
    assert timeout["_toorus"]["status"] == 202
    assert rig.adapter.polls.count("later2") == 0


def test_safety_approval_is_not_an_async_job(rig, buyer):
    run = rig.invoke
    args = (
        "call",
        "archive",
        "--data",
        '{"sample":"human tissue"}',
        "--idempotency-key",
        "gate",
    )
    pending = run(*args, "--await", "--timeout", "0", status=1)
    assert pending["_toorus"]["status"] == 202
    assert pending["result"]["error"] == "safety_require_approval"
    assert pending["result"]["idempotency_key"] == "gate"
    review_id = pending["result"]["review_id"]
    out, err = run(*args, status=1, machine=False)
    assert out == "" and review_id in err and "--idempotency-key gate" in err
    assert not rig.adapter.executions and not rig.adapter.polls
    response = rig.send(
        "POST",
        f"/admin/api/safety/{review_id}/approve",
        headers={
            "X-Toorus-Token": "operator-fixture",
            "Idempotency-Key": "approve-fixture",
        },
        json={"reason": "Fixture signoff"},
    )
    assert response.status_code == 200
    assert run(*args)["_toorus"]["status"] == 200


def test_plan_and_campaign_advance(rig, buyer, tmp_path):
    run = rig.invoke
    model = {
        "hypotheses": {"A": 0.5, "B": 0.5},
        "measurements": [
            {
                "id": "scan",
                "cost_micro": 100,
                "evidence_kind": "instrument",
                "likelihood_model": {
                    "type": "discrete",
                    "distributions": {
                        "A": {"bright": 0.8, "dim": 0.2},
                        "B": {"bright": 0.1, "dim": 0.9},
                    },
                },
            }
        ],
    }
    assert (
        run("plan", "--data", file_arg(tmp_path, model))["next_measurement"] == "scan"
    )
    campaign = run(
        "campaign",
        "create",
        "--data",
        file_arg(
            tmp_path,
            {
                **model,
                "source_problem": "Identify phase",
                "budget_cap_micro": 2000,
                "max_runs": 2,
                "require_fresh_replicate": True,
                "stopping_rule": {"posterior_threshold": 0.85},
            },
        ),
    )
    campaign_id = campaign["campaign_id"]
    assert run("campaign", "ls")[0]["campaign_id"] == campaign_id
    assert run("campaign", "get", campaign_id)["next_measurement"] == "scan"
    rig.app.state.ledger.credit_deposit(buyer, 1000, "fixture")
    raw = run("call", "scan", "--campaign", campaign_id, "--no-cache")
    acquisition_id = raw["_toorus"]["call_id"]
    assert rig.requests[-1].headers["X-Toorus-Campaign"] == campaign_id
    advanced = run(
        "campaign",
        "advance",
        campaign_id,
        "--data",
        file_arg(
            tmp_path,
            {
                "receipt_or_observation": {
                    "acquisition_id": acquisition_id,
                    "measurement_id": "scan",
                    "observation": "bright",
                    "cost_micro": 100,
                    "fresh": True,
                },
            },
        ),
    )
    assert advanced["hypotheses"]["A"] == pytest.approx(8 / 9)
    assert advanced["state"] == "converged"


def test_rfq_orders_deliver_cancel_and_slots(rig, buyer, tmp_path):
    run = rig.invoke
    state = rig.app.state
    supplier_id = state.auth.add_supplier("Optics supplier", ["spectrum"])[
        "supplier_id"
    ]
    state.ledger.credit_deposit(buyer, 5_000_000, "fixture")

    def book():
        rfq = run(
            "rfq",
            "create",
            "--supplier",
            supplier_id,
            "--data",
            file_arg(tmp_path, {"method": "optical spectrum"}),
        )
        assert any(row["rfq_id"] == rfq["rfq_id"] for row in run("rfq", "ls"))
        quote = state.orders.submit_quote(
            supplier_id,
            rfq["rfq_id"],
            rfq["request_hash"],
            100_000,
            80_000,
            int(time.time()) + 300,
            {"format": "json"},
            "digital",
        )
        return run("order", "accept", quote["quote_id"], "--max-total", "0.10")[
            "order_id"
        ]

    done = book()
    assert run("order", "get", done)["state"] == "dispatching"
    state.orders.advance_order_state(supplier_id, done, "accepted")
    state.orders.advance_order_state(supplier_id, done, "running")
    raw = b'{ "wavelength_nm": 532 }'
    state.orders.deliver_order(supplier_id, done, raw, "scan.json")
    artifact = run("order", "result", done)["artifact"]
    download = rig.send("GET", artifact["url"])
    assert download.status_code == 200 and download.content == raw

    other = book()
    assert (
        run("order", "cancel", other, "--reason", "Changed sample")["state"]
        == "cancelled"
    )
    assert {row["state"] for row in run("order", "ls")} == {"settled", "cancelled"}

    slot = state.market.create_slot(
        supplier_id, 500_000, int(time.time()) + 300, "spectrum", True
    )
    slot_id = slot["slot_id"]
    assert run("slots", "ls")[0]["slot_id"] == slot_id
    rejected = run(
        "slots",
        "bid",
        slot_id,
        "--cap",
        "0.60",
        "--pool-key",
        "same-specimen",
        status=1,
    )
    assert rejected["error"] == "pooling_consent_required"
    bid = run(
        "slots",
        "bid",
        slot_id,
        "--cap",
        "0.60",
        "--pool-key",
        "same-specimen",
        "--allow-sharing",
    )
    assert bid["slot_id"] == slot_id and run("balance")["held_micro"] == 600_000


def test_calls_audit_review_and_feedback(rig, buyer):
    run = rig.invoke
    result = run("call", "archive", "--data", '{"band":"raw"}')
    call_id = result["_toorus"]["call_id"]
    assert run("audit") == run("audit", "list") == run("calls") == run("calls", "list")
    assert run("calls", "get", call_id)["state"] == "completed"
    assert run("calls", "result", call_id) == result
    for rating, vote in (
        ("useful", True),
        ("not_useful", False),
        ("partly", True),
        ("not_sure", False),
    ):
        args = (
            "review",
            call_id,
            rating,
            "--reason",
            "Reviewed the spectrum",
            "--idempotency-key",
            f"review-{rating}",
        )
        recorded = run(*args)
        assert recorded["call_id"] == call_id
        assert recorded["usefulness"] is vote
        assert run(*args) == recorded
        reason = json.loads(rig.requests[-1].content)["reason"]
        if rating in {"partly", "not_sure"}:
            assert reason == f"[{rating}] Reviewed the spectrum"
    assert run(
        "feedback", "quality", "Add calibrated error bars", "--call-id", call_id
    )["feedback_id"]


def test_platform_dispatch_and_installer_syntax():
    for command in cli.PLATFORM_COMMANDS:
        assert cli.is_platform_command([command])
        assert cli.is_platform_command(["--json", command])
    for command in (
        "start",
        "list",
        "describe",
        "resume",
        "problems",
        "check",
        "quantum-check",
        "domain_action",
    ):
        assert not cli.is_platform_command([command, "--json"])
        assert not cli.is_platform_command(["--json", command])
    assert not cli.is_platform_command([])
    installer = ROOT.parent / "toorus" / "install.sh"
    subprocess.run(["bash", "-n", str(installer)], check=True)
    subprocess.run(["sh", "-n", str(installer)], check=True)
