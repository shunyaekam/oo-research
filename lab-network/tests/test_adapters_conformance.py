"""Offline conformance for the default Toorus provider catalog."""

import sys
from pathlib import Path
from types import ModuleType

import httpx
import pytest
from jsonschema import Draft202012Validator
from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import Settings, create_app
from engine.adapters import build_default_adapters, provider
from engine.adapters import labs_and_hardware as hardware
from engine.catalog import ExecutionContext

FREE = {
    "data_networks.search",
    "data_networks.sources",
    "data_networks.record",
    "research_index.topics",
    "research_index.zenodo",
    "research_index.indicators",
    "science_fields.coverage",
    "field_checks.verify",
    "noaa.station",
    "noaa.tide",
    "landsat.calibration",
    "clock.reference",
    "fdsn.seismic",
    "lco.archive",
    "starrydata.curves",
    "htem.sample",
    "optimade.structures",
    "smithsonian.specimens",
    "directory.labs",
    "directory.facilities",
    "directory.measurements",
    "directory.provider_coverage",
    "ibm.quantum.reference",
}
HARDWARE = {
    "ibm.quantum.run",
    "braket.rigetti.run",
    "lco.telescope.observe",
    "skywatch.earth.search",
    "skywatch.earth.estimate",
    "skyfi.earth.task",
    "ecl.protocol.compile",
    "measurlabs.xrd.quote",
    "scientist.suppliers.search",
    "physicalvalidation.labs.search",
    "coda.quantum.inventory",
    "direct.mailin.catalog",
    "partner.inbox.rfq",
}
ROUTED = {
    "toorus." + suffix
    for suffix in (
        "data.search",
        "table.check",
        "earth.weather",
        "earth.tide",
        "earth.satellite",
        "astro.exposure",
        "materials.structure",
        "materials.xrd",
        "quantum.run",
        "lab.find",
        "specimen.order",
    )
}
BELL = {"qubits": 2, "gates": ["h 0", "cx 0 1"], "shots": 256}
EXPOSURE = {
    "target": "M 31",
    "ra_deg": 10.6847,
    "dec_deg": 41.269,
    "filter": "rp",
    "exposure_seconds": 30,
    "window_start": "2030-01-01T00:00:00Z",
    "window_end": "2030-01-01T04:00:00Z",
}
ECL = {
    "sample_id": "id:Sample1",
    "blank_id": "id:Blank1",
    "spectrophotometer_id": "id:Spectrometer1",
    "wavelength_nm": 600,
}
SKYFI = {
    "aoi": "POLYGON ((0 1, 1 1, 1 0, 0 1))",
    "window_start": "2030-01-01T00:00:00Z",
    "window_end": "2030-01-02T00:00:00Z",
    "product_type": "DAY",
    "resolution": "HIGH",
    "max_provider_cost_micro": 900_000,
}


def checked(response, code=200):
    assert response.status_code == code, response.text
    return response.json()


@pytest.fixture
def offline(monkeypatch):
    def unexpected(*_args, **_kwargs):
        pytest.fail("Adapter attempted an external call during an offline test")

    async def unexpected_async(*args, **kwargs):
        unexpected(*args, **kwargs)

    monkeypatch.setattr("socket.create_connection", unexpected)
    monkeypatch.setattr("socket.getaddrinfo", unexpected)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", unexpected)
    monkeypatch.setattr(
        httpx.AsyncHTTPTransport, "handle_async_request", unexpected_async
    )
    monkeypatch.setattr(hardware, "aws", unexpected)

    def registry_offline(_url):
        raise OSError("offline directory")

    registry = provider("registry")
    registry.catalog.cache_clear()
    monkeypatch.setattr(registry, "fetch", registry_offline)
    yield
    registry.catalog.cache_clear()


@pytest.fixture
def rig(tmp_path, offline):
    settings = Settings(tmp_path, signup_credit_micro=3_000_000)
    app = create_app(settings)
    with TestClient(app, base_url=settings.public_origin) as client:
        org = checked(
            client.post(
                "/orgs",
                json={"name": "Adapter conformance"},
                headers={"Idempotency-Key": "a" * 32},
            )
        )
        yield app, client, org


def post(client, org, path, body=None, *, key="intent", **headers):
    return client.post(
        path,
        json=body,
        headers={
            "Authorization": "Bearer " + org["token"],
            "Idempotency-Key": key,
            **headers,
        },
    )


def test_default_app_registers_valid_catalog(rig):
    app, client, _ = rig
    assert client.get("/health").status_code == 200
    entries = app.state.registry.entries
    assert FREE | HARDWARE | ROUTED <= entries.keys()
    for endpoint_id, item in entries.items():
        Draft202012Validator.check_schema(item["input_schema"])
        Draft202012Validator.check_schema(item["output_schema"])
        assert item["input_schema"]["$schema"].endswith("/2020-12/schema")
        assert item["kind"] in {"data", "instrument", "lab_api", "lab_inbox", "routed"}
        assert item["mode"] in {"free", "metered", "quote", "byok"}
        assert type(item["price_micro"]) is int and item["price_micro"] >= 0
        assert item["metadata"]["evidence_kind"]
        assert type(item["metadata"]["cache_ttl_seconds"]) is int
        if endpoint_id in FREE:
            assert item["mode"] == "free" and item["price_micro"] == 0
        if item["kind"] == "routed":
            assert item["metadata"]["routes"]
            for target_id in item["metadata"]["routes"]:
                target = entries[target_id]
                assert target["kind"] != "routed"
                assert target["capability"] == item["capability"]
        assert checked(client.get(f"/catalog/{endpoint_id}"))["id"] == endpoint_id
    rigetti = entries["braket.rigetti.run"]
    assert rigetti["price_micro"] == 300_000 + 1024 * 425
    assert rigetti["metadata"]["per_shot_micro"] == 425


def test_package_import_does_not_change_module_search_paths(
    tmp_path, monkeypatch, offline
):
    package = ModuleType("toorus")
    package.__path__ = [str(ROOT)]
    monkeypatch.setitem(sys.modules, "toorus", package)
    monkeypatch.delitem(sys.modules, "toorus.engine", raising=False)
    from toorus.engine import Settings as PackageSettings
    from toorus.engine import create_app as package_app

    original = sys.path.copy()
    result = package_app(PackageSettings(tmp_path))
    assert FREE | HARDWARE | ROUTED <= result.state.registry.entries.keys()
    assert sys.path == original


def test_offline_free_science(rig):
    _, client, org = rig
    for endpoint, params, expected in (
        ("directory.labs", {}, "labs"),
        ("directory.facilities", {"source": "jjm", "limit": 1}, "results"),
        (
            "directory.measurements",
            {
                "query": "powder XRD",
                "currency": "EUR",
                "unit": "sample",
                "view": "prices",
            },
            "rows",
        ),
        ("directory.provider_coverage", {}, "materials_federation"),
        ("data_networks.sources", {"network": "ghcn", "limit": 1}, "sources"),
        ("research_index.topics", {"limit": 1}, "topics"),
        ("research_index.indicators", {"limit": 1}, "series"),
        ("science_fields.coverage", {"limit": 42}, "fields"),
        ("direct.mailin.catalog", {"query": "lead"}, "products"),
    ):
        response = post(client, org, f"/call/{endpoint}", params, key=endpoint)
        body = checked(response)
        assert expected in body
        assert response.headers["X-Toorus-Cost-Micro"] == "0"
        if endpoint == "science_fields.coverage":
            assert len(body["fields"]) == 42
        if endpoint == "directory.provider_coverage":
            assert {"gbif", "cmr", "dataone", "dataverse", "datacite", "ghcn"} <= body[
                "public_data_sources"
            ]["by_network"].keys()
    previous = checked(
        post(
            client,
            org,
            "/call/ibm.quantum.reference",
            {"include_shots": True},
            key="reference",
        )
    )
    assert previous["verified"] and len(previous["receipt"]["raw_shots"]) == 256
    assert previous["receipt"]["device"] == "ibm_kingston"
    rejected = post(
        client,
        org,
        "/call/ibm.quantum.reference",
        {"evidence_policy": "fresh_independent"},
        key="fresh-reference",
    )
    assert checked(rejected, 409)["error"] == "no_eligible_route"


def test_table_route_and_cache(rig):
    _, client, org = rig
    table = {
        "questions": [
            {
                "question": "Did the reported value exceed 1.5 V?",
                "evidence": "recorded_value",
                "source": "https://example.org/observations.csv",
                "csv_text": "unit,voltage\ncell-a,2.50\n",
                "match": {"unit": "cell-a"},
                "column": "voltage",
                "unit": "V",
                "op": "gt",
                "threshold": 1.5,
            }
        ]
    }
    first = post(client, org, "/call/toorus.table.check", table, key="first")
    assert checked(first)["receipts"][0]["comparison_holds"] is True
    assert first.headers["X-Toorus-Served-By"] == "field_checks.verify"
    second = post(client, org, "/call/toorus.table.check", table, key="second")
    assert second.headers["X-Toorus-Cache"] == "hit" and second.content == first.content


@pytest.mark.parametrize(
    ("endpoint", "params"),
    [
        ("ibm.quantum.run", {**BELL, "execute_live": True}),
        ("braket.rigetti.run", BELL),
        ("lco.telescope.observe", EXPOSURE),
        ("ecl.protocol.compile", ECL),
        ("skyfi.earth.task", SKYFI),
    ],
)
def test_fixture_async_poll_cancel_and_restart(tmp_path, offline, endpoint, params):
    adapter = build_default_adapters(tmp_path)[1]
    ctx = ExecutionContext(
        "tenant", "call_fixture", endpoint, secret="unused-sandbox-key"
    )
    started = adapter.execute(endpoint, params, ctx)
    assert started.state == "pending" and started.provider_ref.startswith("test-")
    reopened = build_default_adapters(tmp_path)[1]
    finished = reopened.poll(started.provider_ref, ctx)
    assert finished.state == "completed" and finished.cost_micro == 0
    assert finished.payload["simulated"] is True
    assert adapter.cancel(started.provider_ref, ctx) == finished
    if endpoint in hardware.QUANTUM:
        assert finished.payload["counts"] == {"00": 128, "11": 128}
    if endpoint == "ecl.protocol.compile":
        assert (
            "HoldComplete[ExperimentAbsorbanceIntensity["
            in finished.payload["held_protocol"]
        )
    cancel_ctx = ExecutionContext("tenant", "call_cancel", endpoint)
    to_cancel = adapter.execute(endpoint, params, cancel_ctx)
    assert reopened.cancel(to_cancel.provider_ref, cancel_ctx).state == "failed"
    assert adapter.poll(to_cancel.provider_ref, cancel_ctx).payload == {
        "error": "cancelled"
    }
    other = ExecutionContext("another-tenant", "call_cancel", endpoint)
    with pytest.raises(ValueError, match="Unknown provider job"):
        reopened.poll(to_cancel.provider_ref, other)


@pytest.mark.parametrize(
    ("endpoint", "params"),
    [
        ("toorus.quantum.run", {**BELL, "execute_live": True}),
        ("braket.rigetti.run", BELL),
        ("toorus.astro.exposure", EXPOSURE),
    ],
)
def test_async_via_rest(rig, endpoint, params):
    _, client, org = rig
    submitted = post(client, org, f"/call/{endpoint}", params)
    body = checked(submitted, 202)
    route = f"/calls/{body['call_id']}/poll"
    assert route in submitted.headers["X-Toorus-Async"]
    replay = post(client, org, f"/call/{endpoint}", params)
    assert checked(replay, 202) == body
    finished = post(client, org, route)
    assert checked(finished)["billing_mode"] == "test"
    assert finished.headers["X-Toorus-Cost-Micro"] == "0"


def bind(client, org, endpoint, value):
    secret = checked(
        post(client, org, "/secrets", {"name": endpoint, "value": value}, key="secret")
    )
    checked(
        post(
            client,
            org,
            "/tools",
            {"endpoint_id": endpoint, "secret_id": secret["secret_id"]},
            key="binding",
        )
    )


def test_byok_injects_secret_and_costs_zero(rig, monkeypatch):
    _, client, org = rig
    secret = "tenant-specific-scientist-key"
    monkeypatch.setenv("SCIENTIST_API_TOKEN", "operator-account")
    seen = []
    module = provider("supplier_access")

    async def fake_get(_self, url, *, headers, params):
        seen.append((url, headers, params))
        return httpx.Response(
            200,
            json={
                "provider_refs": [
                    {"id": "lab1", "name": "Example lab", "slug": "example"}
                ]
            },
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(module.httpx.AsyncClient, "get", fake_get)
    bind(client, org, "scientist.suppliers.search", secret)
    response = post(
        client,
        org,
        "/call/toorus.lab.find",
        {"method": "X-ray diffraction"},
        **{"X-Toorus-Route-Max-Cost": "0"},
    )
    assert checked(response)["suppliers"][0]["id"] == "lab1"
    assert response.headers["X-Toorus-Served-By"] == "scientist.suppliers.search"
    assert response.headers["X-Toorus-Cost-Micro"] == "0"
    assert seen == [
        (
            module.SCIENTIST,
            {"Authorization": "Bearer " + secret},
            {"q": "X-ray diffraction", "page": 1, "per_page": 5},
        )
    ]
    assert module.os.getenv("SCIENTIST_API_TOKEN") == "operator-account"
    assert secret not in response.text


def test_routed_waterfall_advances_after_definitive_read_failure(rig, monkeypatch):
    _, client, org = rig
    attempted = []

    def unavailable(**params):
        attempted.append(params)
        return {"results": [{"source_id": "gbif", "status": "unavailable"}]}

    monkeypatch.setattr(provider("data_networks"), "search_data_networks", unavailable)
    monkeypatch.setattr(
        provider("science"),
        "find_evidence",
        lambda query: {"query": query, "sources": ["offline fallback"]},
    )
    response = post(client, org, "/call/toorus.data.search", {"query": "temperature"})
    assert checked(response)["sources"] == ["offline fallback"]
    assert attempted == [{"query": "temperature"}]
    assert response.headers["X-Toorus-Served-By"] == "evidence.search"
    first = checked(client.get("/catalog/data_networks.search"))
    second = checked(client.get("/catalog/evidence.search"))
    assert (first["works_pct"], second["works_pct"]) == (0, 100)


def test_quote_endpoints_handoff_to_supplier_workflow(rig):
    app, client, org = rig
    supplier = app.state.auth.add_supplier("Example lab", ["materials.xrd"])
    request = {
        "supplier_id": supplier["supplier_id"],
        "request": {"method": "powder XRD"},
    }
    response = post(client, org, "/call/partner.inbox.rfq", request, key="inbox")
    assert checked(response, 409)["request_url"] == "/rfqs"
    assert (
        checked(client.get("/catalog/partner.inbox.rfq"))["metadata"]["rfq"][
            "supplier_portal"
        ]
        == "/supplier"
    )
    preview = checked(
        post(client, org, "/call/ecl.protocol.preview", ECL, key="preview")
    )
    assert preview["state"] == "quote_required" and preview["rfq"]["path"] == "/rfqs"
    rfq = checked(post(client, org, preview["rfq"]["path"], request, key="send-rfq"))
    inbox = checked(
        client.get("/supplier/api/rfqs", headers={"X-Toorus-Token": supplier["token"]})
    )
    assert [item["rfq_id"] for item in inbox] == [rfq["rfq_id"]]


def test_live_hardware_rejects_missing_configuration(tmp_path, offline, monkeypatch):
    for key in (
        "TOORUS_IBM_TOKEN",
        "TOORUS_IBM_HOUSE_ENABLED",
        "QISKIT_IBM_TOKEN",
        "OO_BRAKET_BUCKET",
        "TOORUS_LCO_PROPOSAL",
        "TOORUS_SKYFI_API_KEY",
    ):
        monkeypatch.delenv(key, raising=False)
    adapter = build_default_adapters(tmp_path)[1]
    for endpoint, params in (
        ("ibm.quantum.run", {**BELL, "execute_live": True}),
        ("braket.rigetti.run", BELL),
        ("lco.telescope.observe", EXPOSURE),
        ("skyfi.earth.task", SKYFI),
    ):
        context = ExecutionContext("org", "live-call", endpoint, billing_mode="live")
        assert adapter.execute(endpoint, params, context).state == "failed"
    assert not (tmp_path / "provider-jobs.sqlite").exists()


def test_live_lco_byok_uses_request_local_credentials(tmp_path, offline, monkeypatch):
    import json
    from datetime import UTC, datetime

    adapter = build_default_adapters(tmp_path)[1]
    module = provider("lco_orders")
    monkeypatch.setattr(module, "_now", lambda: datetime(2029, 12, 30, tzinfo=UTC))
    monkeypatch.setenv("TOORUS_LCO_OBSERVE_TOKEN", "operator-lco")
    packets = []

    def portal(host, path, *, token, body=None):
        assert host == module.OBSERVE
        assert token == "buyer-observe-token"
        if body:
            assert path == module.GROUPS and body["proposal"] == "BUYER-01"
            group = {**body, "id": 123, "state": "PENDING"}
            group["requests"][0].update(id=456, state="PENDING")
            packets.append(group)
        else:
            assert path == module.GROUPS + "123/"
        return json.dumps(packets[0]).encode()

    monkeypatch.setattr(module, "_read", portal)
    credential = json.dumps(
        {
            "proposal": "BUYER-01",
            "observe_token": "buyer-observe-token",
            "archive_token": "buyer-archive-token",
        }
    )
    ctx = ExecutionContext(
        "org",
        "lco-byok-live",
        "lco.telescope.observe",
        secret=credential,
        billing_mode="live",
    )
    submitted = adapter.execute(ctx.endpoint_id, EXPOSURE, ctx)
    assert submitted.state == "pending" and submitted.provider_ref == "123"
    assert adapter.poll(submitted.provider_ref, ctx).state == "pending"
    assert module.os.getenv("TOORUS_LCO_OBSERVE_TOKEN") == "operator-lco"
    assert packets[0]["name"].startswith("Toorus-")


def test_live_skyfi_uses_validation_price_before_order(tmp_path, offline, monkeypatch):
    adapter = build_default_adapters(tmp_path)[1]
    ctx = ExecutionContext(
        "org",
        "skyfi-live",
        "skyfi.earth.task",
        secret="buyer-skyfi-key",
        billing_mode="live",
    )
    requests = []
    order_id = "c9748368-ac2b-4f83-a891-234567890abc"

    def skyfi(method, url, *, headers, **kwargs):
        assert headers == {"X-Skyfi-Api-Key": "buyer-skyfi-key"}
        assert url.startswith(hardware.SKYFI)
        requests.append((method, url.removeprefix(hardware.SKYFI)))
        path = requests[-1][1]
        if path == "/order-tasking/validate":
            result = {"estimatedCostCents": 85, "provider": "SATELLOGIC"}
        elif path == "/order-tasking":
            assert kwargs["json"]["requiredProvider"] == "SATELLOGIC"
            assert kwargs["json"]["metadata"] == {"toorus_call_id": ctx.call_id}
            result = {"id": order_id, "orderCost": 85}
        else:
            assert path == f"/orders/{order_id}"
            result = {"id": order_id, "status": "DELIVERY_COMPLETED"}
        return httpx.Response(200, json=result, request=httpx.Request(method, url))

    monkeypatch.setattr(hardware.httpx, "request", skyfi)
    rejected = adapter.execute(
        ctx.endpoint_id, {**SKYFI, "max_provider_cost_micro": 800_000}, ctx
    )
    assert rejected.state == "failed"
    assert requests == [("POST", "/order-tasking/validate")]
    submitted = adapter.execute(ctx.endpoint_id, SKYFI, ctx)
    assert submitted.state == "pending" and submitted.provider_ref == order_id
    completed = adapter.poll(submitted.provider_ref, ctx)
    assert completed.state == "completed" and completed.cost_micro == 0
    assert completed.payload["provider_price_micro"] == 850_000


def test_live_braket_dispatch_checks_tariff_and_delivers_verified_shots(
    tmp_path, offline, monkeypatch
):
    import json

    adapter = build_default_adapters(tmp_path)[1]
    ctx = ExecutionContext(
        "org",
        "braket-live",
        "braket.rigetti.run",
        max_cost_micro=735_200,
        billing_mode="live",
    )
    bucket = "amazon-braket-test-bucket"
    arn = "arn:aws:braket:us-west-1:123456789012:quantum-task/fixture"
    submitted = []
    monkeypatch.setenv("OO_BRAKET_BUCKET", bucket)
    monkeypatch.setattr(hardware.shutil, "which", lambda name: "/mock/" + name)
    monkeypatch.setattr(hardware, "rigetti_tariff", lambda _minute: (300_000, 425))

    def aws(config, service, operation, *args):
        assert config[2] == bucket
        if operation == "get-device":
            result = {
                "deviceStatus": "ONLINE",
                "deviceCapabilities": json.dumps(
                    {
                        "service": {"shotsRange": [1, 1024]},
                        "action": {
                            "braket.ir.openqasm.program": {
                                "supportedOperations": ["h", "cnot"]
                            }
                        },
                        "paradigm": {"qubitCount": 108},
                    }
                ),
            }
        elif operation == "create-quantum-task":
            packet = json.loads(args[1])
            submitted.append(packet)
            assert packet["clientToken"] == ctx.call_id
            assert "cnot q[0], q[1];" in json.loads(packet["action"])["source"]
            result = {"quantumTaskArn": arn}
        elif operation == "get-quantum-task":
            assert args[-1] == arn
            result = {
                "status": "COMPLETED",
                "outputS3Bucket": bucket,
                "outputS3Directory": f"toorus/{ctx.call_id}/fixture",
            }
        else:
            assert (service, operation) == ("s3", "cp")
            assert args[0].endswith("/fixture/results.json")
            result = {
                "taskMetadata": {"id": arn, "deviceId": hardware.RIGETTI_ARN},
                "measuredQubits": [0, 1],
                "measurements": [[0, 0], [1, 1]] * 128,
            }
        return json.dumps(result).encode()

    monkeypatch.setattr(hardware, "aws", aws)
    job = adapter.execute(ctx.endpoint_id, BELL, ctx)
    assert len(submitted) == 1 and job.provider_ref == arn
    receipt = adapter.poll(job.provider_ref, ctx)
    assert receipt.cost_micro == 300_000 + 256 * 425
    assert receipt.payload["counts"] == {"00": 128, "11": 128}
    assert len(receipt.payload["raw_sha256"]) == 64


@pytest.mark.parametrize("source", ["operator_token", "saved_account", "byok"])
def test_ibm_explicit_live_house_and_byok(tmp_path, offline, monkeypatch, source):
    from unittest.mock import Mock

    for name in (
        "TOORUS_IBM_TOKEN",
        "TOORUS_IBM_HOUSE_ENABLED",
        "QISKIT_IBM_TOKEN",
        "QISKIT_IBM_INSTANCE",
        "QISKIT_IBM_RUNTIME_MCP_INSTANCE",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    runtime = ModuleType("qiskit_ibm_runtime")
    runtime.QiskitRuntimeService = Mock()
    runtime.SamplerV2 = Mock()
    runtime.SamplerV2.return_value.run.return_value.job_id.return_value = "offline-job"
    monkeypatch.setitem(sys.modules, "qiskit_ibm_runtime", runtime)
    qiskit = ModuleType("qiskit")
    qiskit.QuantumCircuit = Mock()
    qiskit.transpile = Mock()
    monkeypatch.setitem(sys.modules, "qiskit", qiskit)
    service = runtime.QiskitRuntimeService.return_value
    service.instances.return_value = [
        {"crn": "paid1", "plan": "paid"},
        {"crn": "open1", "plan": "open"},
    ]
    service.active_account.return_value = {"instance": "open1"}
    device = service.least_busy.return_value
    device.configuration.return_value.simulator = False
    device.num_qubits = 8
    device.status.return_value.operational = True
    device.name = "ibm_fixture"
    endpoint = "ibm.quantum.run"
    ctx = ExecutionContext(
        "org",
        "live-call",
        endpoint,
        secret='{"token":"tenant","instance":"paid1"}' if source == "byok" else None,
        billing_mode="live",
    )
    adapter = build_default_adapters(tmp_path)[1]
    approved = {**BELL, "execute_live": True}
    if source == "saved_account":
        account = tmp_path / ".qiskit" / "qiskit-ibm.json"
        account.parent.mkdir()
        account.write_text("{}")
        assert adapter.execute(endpoint, approved, ctx).state == "failed"
        monkeypatch.setenv("TOORUS_IBM_HOUSE_ENABLED", "1")
        options = {"filename": str(account)}
    else:
        monkeypatch.setenv("TOORUS_IBM_TOKEN", "house")
        options = {"channel": "ibm_quantum_platform", "token": "house"}
        if source == "byok":
            options.update(token="tenant", instance="paid1")
    for params in (BELL, {**BELL, "execute_live": False}):
        assert (
            adapter.execute(endpoint, params, ctx).payload["execution_mode"]
            == "dry_run"
        )
    fixture = adapter.execute(
        endpoint, approved, ExecutionContext("org", "test", endpoint)
    )
    assert fixture.provider_ref.startswith("test-")
    runtime.QiskitRuntimeService.assert_not_called()
    assert adapter.execute(endpoint, approved, ctx).provider_ref == "offline-job"
    runtime.QiskitRuntimeService.assert_called_once_with(**options)
    assert service.least_busy.call_args.kwargs["instance"] == (
        "paid1" if source == "byok" else "open1"
    )
    runtime.SamplerV2.return_value.run.assert_called_once()
    if source != "byok":
        service.instances.return_value = [{"crn": "paid1", "plan": "paid"}]
        assert (
            adapter.execute(endpoint, approved, ctx).payload["error"]
            == "ibm_open_plan_required"
        )
        runtime.SamplerV2.return_value.run.assert_called_once()
