"""Offline catalog, physical job lifecycle and wire conformance tests."""

import json
import sys
from pathlib import Path
from urllib.parse import parse_qs
from xml.etree import ElementTree

import httpx
import pytest
from jsonschema import Draft202012Validator
from starlette.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import Settings, create_app
from engine.adapters import DRAFT
from engine.adapters import global_instruments as instruments
from engine.catalog import ExecutionContext

UUID = "0a1b2c33-2e65-4265-a565-87aae7e61234"
START = "2030-01-01T00:00:00Z"
END = "2030-01-02T00:00:00Z"
WINDOW = {"window_start": START, "window_end": END}
CONFIRM = {"confirm_provider_charge": True}
CIRCUIT = {"qubits": 2, "gates": ["h 0", "cx 0 1"], "shots": 200}
DRIVE = {
    "sites": [[0, 0], [0.000006, 0]],
    "filling": [1, 1],
    "amplitude": [[0, 0], [0.000001, 0]],
    "phase": [[0, 0], [0.000001, 0]],
    "detuning": [[0, 0], [0.000001, 0]],
}
FORM = {
    "target": "Moon",
    "email": "buyer@example.org",
    "name": "Buyer",
    "confirm": True,
}
BYOK_INPUTS = {
    "ionq.cloud.run": {**CIRCUIT, "target": "qpu.forte-1"},
    "azure.quantum.run": {"target": "quantinuum.qpu.h2-1", "shots": 200},
    "iqm.resonance.run": {
        "device": "garnet",
        "shots": 200,
        "instructions": [{"name": "measure", "qubits": ["QB1"], "args": {"key": "m"}}],
    },
    "quantuminspire.qpu.run": {"backend_type_id": 1, "file_id": 123, "shots": 200},
    "dwave.leap.sample": {
        "solver": "Advantage_system6.4",
        "problem_type": "ising",
        "linear": [[0, -1]],
        "quadratic": [[0, 1, 0.25]],
        "num_reads": 20,
    },
    "quandela.perceval.run": {
        "platform": "qpu:belenos",
        "perceval_version": "1.1.0",
        "experiment": ":PCVL:Experiment:fixture",
        "shots": 500,
    },
    "xanadu.photonic.run": {"platform": "borealis"},
    "satnogs.observation.schedule": {
        "ground_station": 123,
        "transmitter_uuid": "abcdef",
        "center_frequency": 145_800_000,
        "start": START,
        "end": END,
    },
    "skynet.telescope.observe": {
        "owner_type": "users",
        "owner": "buyer",
        "target": "M51",
        "ra_deg": 202.47,
        "dec_deg": 47.19,
        "filter_id": "g",
        "grant_id": "grant",
        "instrument_id": "telescope",
        "exposure_seconds": 30,
    },
    "up42.satellite.task": {
        **WINDOW,
        "data_product_id": UUID,
        "workspace_id": UUID,
        "ring": [[0, 0], [2, 0], [2, 1], [0, 0]],
        "max_provider_credits": 1000,
    },
    "umbra.sar.task": {
        **WINDOW,
        **CONFIRM,
        "center": [1, 2],
        "resolution_m": 0.5,
        "polarization": "VV",
    },
    "planet.skysat.task": {**WINDOW, **CONFIRM, "center": [1, 2]},
    "strateos.run.submit": {"wavelength_nm": 600, **CONFIRM},
    "culture.bioreactor.run": {"service": "console_access"},
    "opentrons.protocol.submit": {"calibration": "water_dispense_check"},
    "litmus.experiment.submit": {"service": "platform_intake"},
    "twist.dna.order": {"service": "provider_intake"},
    "idt.oligo.order": {"service": "provider_intake"},
    "enamine.compound.order": {"service": "catalog_access"},
    "ripeatlas.measurement.run": {
        "type": "ping",
        "target": "ping.ripe.net",
        "probes": 2,
    },
    "labsland.experiment.run": {"experiment": "pendulum"},
    "visir.circuit.measure": {
        "experiment": "resistive_divider",
        "instrument": "multimeter",
    },
    "powder.rf.experiment": {"service": "testbed_access"},
    "ilab.core.request": {"core_id": 123, "method": "XRD"},
}
METERED = {
    "braket.ionq.run": {**CIRCUIT, "execute_live": True},
    "braket.iqm.run": CIRCUIT,
    "braket.quera.run": {"shots": 200, "drive": DRIVE, "execute_live": True},
    "braket.aqt.run": CIRCUIT,
}
TARIFFS = {
    "braket.ionq.run": 80_000,
    "braket.iqm.run": 1450,
    "braket.quera.run": 10_000,
    "braket.aqt.run": 23_500,
}
FREE_ASYNC = {
    "microobservatory.telescope.request": FORM,
    "kiwisdr.spectrum.capture": {
        "station": "station",
        "freq_khz": 10_000,
        "bandwidth_khz": 10,
    },
}
QUOTE = {
    "itelescope.session.plan",
    "telescopelive.observation.request",
    "arctoris.assay.submit",
    "plasmidsaurus.sequencing.order",
    "testxchange.rfq.submit",
    "aps11bm.xrd.mailin",
    "diamond.beamline.mailin",
}
PUBLIC = {
    "satnogs.stations.list",
    "satnogs.observations.list",
    "ripeatlas.probes.list",
    "kiwisdr.stations.list",
}


def context(endpoint, *, test=False, secret=None, call="call_123", budget=100_000_000):
    return ExecutionContext(
        "org_test", call, endpoint, secret, budget, "test" if test else "live"
    )


def no_network(request):
    pytest.fail(f"Unexpected provider request to {request.url.host}")


@pytest.fixture
def adapter(tmp_path):
    return instruments.GlobalInstrumentsAdapter(
        tmp_path, transport=httpx.MockTransport(no_network)
    )


def test_default_app_catalog(tmp_path):
    app = create_app(Settings(tmp_path))
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
    entries = app.state.registry.entries
    assert len(entries) >= 100
    globals_ = {
        key
        for key, item in entries.items()
        if item["adapter_id"] == "global_instruments"
    }
    assert (
        globals_
        == BYOK_INPUTS.keys() | METERED.keys() | FREE_ASYNC.keys() | QUOTE | PUBLIC
    )
    for item in entries.values():
        for field in ("input_schema", "output_schema"):
            Draft202012Validator.check_schema(item[field])
        if item["kind"] == "routed":
            targets = item["metadata"]["routes"]
            assert targets
            assert all(
                entries[target]["kind"] != "routed"
                and entries[target]["capability"] == item["capability"]
                for target in targets
            )
    for endpoint in globals_:
        item = entries[endpoint]
        metadata = item["metadata"]
        assert item["input_schema"]["$schema"] == DRAFT
        assert type(item["price_micro"]) is int
        assert metadata["upstream_url"].startswith(("http://", "https://"))
        assert metadata["auth_fields"] or item["mode"] in {"free", "quote"}
        assert metadata["evidence_kind"]
        assert metadata["live_interface"] in {
            "rest_api",
            "aws_sdk",
            "websocket",
            "web_form_bridge",
            "mcp_bridge",
            "portal_rfq",
        }
    for endpoint, price in TARIFFS.items():
        item = entries[endpoint]
        assert (
            item["price_micro"] == 300_000 + price * item["metadata"]["maximum_shots"]
        )
        assert item["metadata"]["per_shot_micro"] == price
    ionq = entries["braket.ionq.run"]["metadata"]
    assert (
        ionq["device_arn"]
        == "arn:aws:braket:us-east-1::device/qpu/ionq/Forte-Enterprise-1"
    )
    assert ionq["qubits"] == 36
    assert ionq["maximum_shots"] == 5000
    rigetti = app.state.registry.entries["braket.rigetti.run"]["metadata"]
    assert rigetti["device_status"] == "PAUSED"
    assert (
        rigetti["device_arn"]
        == "arn:aws:braket:us-west-1::device/qpu/rigetti/Cepheus-1-108Q"
    )
    assert entries["lco.telescope.observe"]["capability"] == "astro.exposure"
    assert entries["skyfi.earth.task"]["capability"] == "earth.satellite"


@pytest.mark.parametrize("endpoint", sorted(BYOK_INPUTS.keys() | METERED.keys()))
def test_live_credentials_required(adapter, monkeypatch, endpoint):
    monkeypatch.delenv("OO_BRAKET_BUCKET", raising=False)
    params = (BYOK_INPUTS | METERED)[endpoint]
    result = adapter.execute(endpoint, params, context(endpoint))
    assert result.state == "failed"
    assert result.provider_ref is None
    assert result.payload["error"] in {
        "provider_credential_required",
        "braket_bucket_required",
        "provider_handoff_required",
    }


SANDBOX = (
    METERED
    | FREE_ASYNC
    | {
        key: value
        for key, value in BYOK_INPUTS.items()
        if key
        not in {
            "culture.bioreactor.run",
            "litmus.experiment.submit",
            "twist.dna.order",
            "idt.oligo.order",
            "enamine.compound.order",
            "powder.rf.experiment",
            "xanadu.photonic.run",
        }
    }
)


@pytest.mark.parametrize(("endpoint", "params"), sorted(SANDBOX.items()))
def test_fixture_submit_poll_restart_and_cancel(adapter, tmp_path, endpoint, params):
    ctx = context(endpoint, test=True)
    assert Draft202012Validator(adapter.entries[endpoint]["input_schema"]).is_valid(
        params
    )
    started = adapter.execute(endpoint, params, ctx)
    assert started.state == "pending"
    assert started.provider_ref.startswith("test-")
    reopened = instruments.GlobalInstrumentsAdapter(
        tmp_path, transport=adapter.transport
    )
    finished = reopened.poll(started.provider_ref, ctx)
    assert finished.state == "completed"
    assert finished.cost_micro == 0
    assert finished.payload["evidence_kind"] == "simulation"
    assert finished.payload["simulated"] is True
    assert finished.payload["request"] == params
    assert finished == reopened.poll(started.provider_ref, ctx)
    assert finished == reopened.cancel(started.provider_ref, ctx)

    cancel_ctx = context(endpoint, test=True, call="call_cancel")
    handle = adapter.execute(endpoint, params, cancel_ctx)
    assert reopened.cancel(handle.provider_ref, cancel_ctx).payload == {
        "error": "cancelled"
    }
    assert adapter.poll(handle.provider_ref, cancel_ctx).state == "failed"
    with pytest.raises(ValueError, match="Unknown provider job"):
        reopened.poll(
            handle.provider_ref, ExecutionContext("other", "call_cancel", endpoint)
        )


@pytest.mark.parametrize("endpoint", sorted(METERED))
def test_braket_test_tariff_and_program(adapter, monkeypatch, endpoint):
    monkeypatch.setenv(instruments.BRACKET_TEST_FLAG, "1")
    ctx = context(endpoint, test=True)
    started = adapter.execute(endpoint, METERED[endpoint], ctx)
    completed = adapter.poll(started.provider_ref, ctx)
    assert (
        completed.cost_micro == 300_000 + TARIFFS[endpoint] * METERED[endpoint]["shots"]
    )
    if endpoint == "braket.quera.run":
        action = instruments.braket_action(METERED[endpoint], analog=True)
        assert action["braketSchemaHeader"]["name"] == "braket.ir.ahs.program"
        assert action["setup"]["ahs_register"]["sites"] == DRIVE["sites"]
    else:
        assert completed.payload["counts"] == {"00": 100, "11": 100}


@pytest.mark.parametrize(
    ("endpoint", "path", "params"),
    [
        ("satnogs.observations.list", "/api/observations/", {"ground_station": 42}),
        ("satnogs.stations.list", "/api/stations/", {"page": 2}),
        ("ripeatlas.probes.list", "/api/v2/probes/", {"country_code": "CA"}),
    ],
)
def test_live_directory_reads(tmp_path, endpoint, path, params):
    raw = b' { "results": [ { "id" : 12 } ] } '

    def upstream(request):
        assert request.method == "GET"
        assert request.url.path == path
        assert dict(request.url.params) == {
            key: str(value) for key, value in params.items()
        }
        assert "authorization" not in request.headers
        return httpx.Response(200, content=raw)

    adapter = instruments.GlobalInstrumentsAdapter(
        tmp_path, transport=httpx.MockTransport(upstream)
    )
    result = adapter.execute(endpoint, params, context(endpoint))
    assert result.raw_json == raw
    assert result.cost_micro == 0


def test_ionq_live_submit_poll_result_and_cancel(tmp_path):
    endpoint = "ionq.cloud.run"
    raw = b'{ "0": 0.49, "3": 0.51 }'
    seen = []

    def upstream(request):
        assert request.url.host == "api.ionq.co"
        assert request.headers["Authorization"] == "apiKey ionq-test-key"
        seen.append(request.method)
        if request.method == "POST":
            assert request.url.path == "/v0.3/jobs"
            body = json.loads(request.content)
            assert body["input"]["circuit"] == [
                {"gate": "h", "target": 0},
                {"gate": "cnot", "control": 0, "target": 1},
            ]
            assert body["name"] == "call_123"
            return httpx.Response(201, json={"id": UUID})
        if request.method == "PUT":
            assert request.url.path.endswith("/status/cancel")
            return httpx.Response(200, json={"status": "canceled"})
        if request.url.path.endswith("/results"):
            return httpx.Response(200, content=raw)
        status = "canceled" if "PUT" in seen else "completed"
        return httpx.Response(200, json={"id": UUID, "status": status})

    adapter = instruments.GlobalInstrumentsAdapter(
        tmp_path, transport=httpx.MockTransport(upstream)
    )
    ctx = context(endpoint, secret="ionq-test-key")
    started = adapter.execute(endpoint, BYOK_INPUTS[endpoint], ctx)
    assert started.provider_ref == UUID
    assert adapter.poll(UUID, ctx).raw_json == raw
    assert adapter.cancel(UUID, ctx).state == "failed"
    assert seen == ["POST", "GET", "GET", "PUT", "GET"]


def test_dwave_live_solver_and_submit(tmp_path):
    endpoint = "dwave.leap.sample"

    def upstream(request):
        assert request.headers["X-Auth-Token"] == "sapi-test-key"
        if "/solvers/" in request.url.path:
            assert request.method == "GET"
            return httpx.Response(
                200,
                json={
                    "identity": {
                        "name": "Advantage_system6.4",
                        "version": {"graph_id": "abcdefgh"},
                    },
                    "properties": {
                        "category": "qpu",
                        "supported_problem_types": ["ising"],
                        "qubits": [0, 1, 2],
                        "couplers": [[0, 1], [1, 2]],
                    },
                },
            )
        if request.method == "POST":
            assert request.url.path == "/sapi/v2/problems/"
            (data,) = json.loads(request.content)
            assert data["solver"]["version"]["graph_id"] == "abcdefgh"
            assert data["data"]["format"] == "qp"
            assert data["params"] == {"num_reads": 20}
            assert data["label"] == "call_123"
            return httpx.Response(200, json=[{"id": UUID}])
        assert request.url.path.endswith(UUID)
        return httpx.Response(
            200, json={"status": "COMPLETED", "answer": {"format": "qp"}}
        )

    adapter = instruments.GlobalInstrumentsAdapter(
        tmp_path, transport=httpx.MockTransport(upstream)
    )
    ctx = context(endpoint, secret="sapi-test-key")
    assert adapter.execute(endpoint, BYOK_INPUTS[endpoint], ctx).provider_ref == UUID
    assert json.loads(adapter.poll(UUID, ctx).raw_json)["answer"] == {"format": "qp"}


@pytest.mark.parametrize("endpoint", ["up42.satellite.task", "umbra.sar.task"])
def test_satellite_live_submit_poll(tmp_path, endpoint):
    is_up42 = endpoint.startswith("up42")
    host = "api.up42.com" if is_up42 else "api.canopy.umbra.space"

    def upstream(request):
        assert request.url.host == host
        assert request.headers["Authorization"] == "Bearer provider-test-key"
        if request.url.path == "/v2/data-products":
            assert request.method == "GET"
            assert request.url.params["dataProductId"] == UUID
            return httpx.Response(
                200, json={"content": [{"id": UUID, "collection": {"type": "TASKING"}}]}
            )
        if request.method == "GET":
            assert request.url.path.endswith(UUID)
            return httpx.Response(
                200,
                json={"id": UUID, "status": "FULFILLED" if is_up42 else "DELIVERED"},
            )
        data = json.loads(request.content)
        if is_up42:
            assert (
                data["featureCollection"]["features"][0]["geometry"]["type"]
                == "Polygon"
            )
            assert data["params"]["acquisitionStart"] == START
            if request.url.path.endswith("/estimate"):
                return httpx.Response(
                    200, json={"summary": {"totalCredits": 900}, "errors": []}
                )
            assert request.url.path == "/v2/orders"
            assert request.url.params["workspaceId"] == UUID
        else:
            assert request.url.path == "/tasking/tasks"
            assert data["constraints"]["geometry"] == {
                "type": "Point",
                "coordinates": [1, 2],
            }
            assert data["userOrderId"] == "call_123"
        return httpx.Response(202, json={"id": UUID})

    adapter = instruments.GlobalInstrumentsAdapter(
        tmp_path, transport=httpx.MockTransport(upstream)
    )
    ctx = context(endpoint, secret="provider-test-key")
    assert adapter.execute(endpoint, BYOK_INPUTS[endpoint], ctx).provider_ref == UUID
    assert adapter.poll(UUID, ctx).payload["status"] == (
        "FULFILLED" if is_up42 else "DELIVERED"
    )
    if is_up42:
        low = {**BYOK_INPUTS[endpoint], "max_provider_credits": 800}
        assert adapter.execute(endpoint, low, ctx).payload == {
            "error": "up42_credit_estimate_exceeds_limit_or_invalid"
        }


def test_strateos_water_reference_live(tmp_path, monkeypatch):
    endpoint = "strateos.run.submit"
    monkeypatch.setenv("TOORUS_STRATEOS_WATER_PLATE", "ctreference123")

    def upstream(request):
        assert request.headers["X-User-Token"] == "strateos-test-key"
        assert request.url.host == "secure.transcriptic.com"
        if request.method == "POST":
            assert request.url.path == "/org/p123/runs"
            data = json.loads(request.content)
            assert data["test_mode"] is False
            assert data["protocol"]["refs"]["water"]["id"] == "ctreference123"
            instructions = data["protocol"]["instructions"]
            assert len(instructions) == 1
            assert instructions[0]["op"] == "absorbance"
            assert instructions[0]["wavelength"] == "600:nanometer"
            return httpx.Response(201, json={"id": "r123"})
        if request.url.path.endswith("/data"):
            return httpx.Response(200, json=[{"id": "d123"}])
        return httpx.Response(200, json={"status": "complete"})

    adapter = instruments.GlobalInstrumentsAdapter(
        tmp_path, transport=httpx.MockTransport(upstream)
    )
    ctx = context(
        endpoint,
        secret=json.dumps(
            {
                "organization": "org",
                "project_id": "p123",
                "email": "buyer@example.org",
                "token": "strateos-test-key",
            }
        ),
    )
    assert adapter.execute(endpoint, BYOK_INPUTS[endpoint], ctx).provider_ref == "r123"
    assert adapter.poll("r123", ctx).payload["datasets"] == [{"id": "d123"}]


def test_ilab_live_proposed_service_request(tmp_path):
    endpoint = "ilab.core.request"

    def upstream(request):
        assert request.headers["Authorization"] == "Bearer ilab-test-key"
        assert request.url.host == "api-eu.ilabsolutions.com"
        if request.method == "POST":
            assert request.url.path == "/v1/cores/123/service_requests.json"
            body = ElementTree.fromstring(request.content)
            assert body.findtext("state") == "proposed"
            assert body.findtext("owner_email") == "buyer@example.org"
            assert body.findtext("name") == "XRD materials characterization (call_123)"
            return httpx.Response(
                201, json={"ilab-response": {"service-request": {"id": 710}}}
            )
        assert request.url.path == "/v1/cores/123/service_requests/710.json"
        return httpx.Response(
            200,
            json={
                "ilab-response": {"service-request": {"id": 710, "state": "completed"}}
            },
        )

    adapter = instruments.GlobalInstrumentsAdapter(
        tmp_path, transport=httpx.MockTransport(upstream)
    )
    ctx = context(
        endpoint,
        secret=json.dumps(
            {
                "token": "ilab-test-key",
                "owner_email": "buyer@example.org",
                "region": "eu",
            }
        ),
    )
    assert adapter.execute(endpoint, BYOK_INPUTS[endpoint], ctx).provider_ref == "710"
    assert adapter.poll("710", ctx).state == "completed"


@pytest.mark.parametrize("endpoint", ["twist.dna.order", "idt.oligo.order"])
def test_synthesis_entries_are_intake_only(adapter, endpoint):
    params = BYOK_INPUTS[endpoint]
    for test in (True, False):
        ctx = context(endpoint, test=test, secret="test-token")
        assert adapter.execute(endpoint, params, ctx).payload == {
            "error": "provider_handoff_required"
        }
        assert adapter.execute(
            endpoint, {**params, "sequence": "ACGT"}, ctx
        ).payload == {"error": "invalid_instrument_input"}


def test_ripe_atlas_live_measurement_is_bounded(tmp_path):
    endpoint = "ripeatlas.measurement.run"

    def upstream(request):
        assert request.headers["Authorization"] == "Key atlas-test-key"
        if request.method == "POST":
            assert request.url.path == "/api/v2/measurements/"
            packet = json.loads(request.content)
            assert packet["is_oneoff"]
            assert packet["definitions"][0]["target"] == "ping.ripe.net"
            assert packet["probes"][0]["requested"] == 2
            return httpx.Response(201, json={"measurements": [321]})
        if request.url.path.endswith("/results/"):
            return httpx.Response(200, json=[{"rtt": 10.1}])
        return httpx.Response(200, json={"status": {"id": 4}})

    adapter = instruments.GlobalInstrumentsAdapter(
        tmp_path, transport=httpx.MockTransport(upstream)
    )
    ctx = context(endpoint, secret="atlas-test-key")
    params = BYOK_INPUTS[endpoint]
    assert (
        adapter.execute(
            endpoint, {**params, "target": "outside.example.org"}, ctx
        ).state
        == "failed"
    )
    assert adapter.execute(endpoint, params, ctx).provider_ref == "321"
    assert json.loads(adapter.poll("321", ctx).raw_json) == [{"rtt": 10.1}]


def test_microobservatory_requires_confirmation_and_known_form(tmp_path, monkeypatch):
    endpoint = "microobservatory.telescope.request"
    ctx = context(endpoint)
    monkeypatch.setenv(
        "TOORUS_MICROOBSERVATORY_FORMS",
        json.dumps(
            {
                "Moon": {
                    "url": instruments.MICRO + "?target=Moon",
                    "email_field": "email",
                    "name_field": "name",
                    "success_text": "Your image request was accepted.",
                }
            }
        ),
    )

    def upstream(request):
        assert request.url.host == "mo-www.cfa.harvard.edu"
        if request.method == "GET":
            return httpx.Response(
                200,
                text=(
                    '<form method="post" action="Own.pl"><input type="hidden" name="target" value="Moon">'
                    '<input name="email"><input name="name"></form>'
                ),
                headers={"Set-Cookie": "session=example; Path=/cgi-bin/OWN/"},
            )
        assert request.headers["Cookie"] == "session=example"
        assert parse_qs(request.content.decode()) == {
            "target": ["Moon"],
            "email": ["buyer@example.org"],
            "name": ["Buyer"],
        }
        return httpx.Response(200, text="Your image request was accepted.")

    adapter = instruments.GlobalInstrumentsAdapter(
        tmp_path, transport=httpx.MockTransport(upstream)
    )
    assert adapter.execute(endpoint, {**FORM, "confirm": False}, ctx).state == "failed"
    assert adapter.execute(endpoint, FORM, ctx).payload["status"] == "submitted"


@pytest.mark.parametrize("status", [401, 503])
def test_submit_distinguishes_rejection_from_unknown_outcome(tmp_path, status):
    endpoint = "ionq.cloud.run"
    transport = httpx.MockTransport(lambda request: httpx.Response(status))
    adapter = instruments.GlobalInstrumentsAdapter(tmp_path, transport=transport)
    ctx = context(endpoint, secret="provider-key-in-vault")
    if status == 401:
        assert adapter.execute(endpoint, BYOK_INPUTS[endpoint], ctx).state == "failed"
    else:
        with pytest.raises(httpx.HTTPStatusError):
            adapter.execute(endpoint, BYOK_INPUTS[endpoint], ctx)


def test_live_satnogs_scheduling_wire_contract(tmp_path):
    endpoint = "satnogs.observation.schedule"
    values = BYOK_INPUTS[endpoint]

    def upstream(request):
        assert request.url.host == "network.satnogs.org"
        assert request.headers["Authorization"] == "Token satnogs-test-key"
        if request.method == "POST":
            assert request.url.path == "/api/observations/"
            assert json.loads(request.content) == values
            return httpx.Response(201, json=[{"id": 331}])
        assert request.url.path == "/api/observations/331/"
        return httpx.Response(200, json={"id": 331, "waterfall": "waterfall.png"})

    adapter = instruments.GlobalInstrumentsAdapter(
        tmp_path, transport=httpx.MockTransport(upstream)
    )
    ctx = context(endpoint, secret="satnogs-test-key")
    assert adapter.execute(endpoint, values, ctx).provider_ref == "331"
    assert json.loads(adapter.poll("331", ctx).raw_json)["waterfall"] == "waterfall.png"


def test_kiwi_live_capture_uses_matching_calibrated_waterfall(adapter, monkeypatch):
    from struct import pack
    from unittest.mock import MagicMock

    endpoint = "kiwisdr.spectrum.capture"
    params = FREE_ASYNC[endpoint]
    monkeypatch.setenv(
        "TOORUS_KIWI_STATIONS",
        json.dumps(
            {
                "station": {
                    "url": "wss://antenna.example.org",
                    "max_freq_khz": 30000,
                    "calibration_db": -13,
                }
            }
        ),
    )
    socket = MagicMock()
    connection = MagicMock()
    connection.return_value.__enter__.return_value = socket
    monkeypatch.setattr(instruments, "kiwi_connect", lambda: connection)

    def frames(*, timeout):
        assert timeout > 0
        if not socket.send.call_args_list or socket.send.call_args_list[-1].args == (
            "SET auth t=kiwi p=",
        ):
            return b"MSG wf_setup=1"
        command = next(
            entry.args[0]
            for entry in socket.send.call_args_list
            if entry.args[0].startswith("SET zoom=")
        )
        zoom, counter = (int(part.split("=")[1]) for part in command.split()[1:])
        return b"W/F " + pack("<III", counter, zoom, 10) + bytes([168] * 1024)

    socket.recv.side_effect = frames
    ctx = context(endpoint)
    started = adapter.execute(endpoint, params, ctx)
    result = adapter.poll(started.provider_ref, ctx)
    assert result.payload["waterfall_sequence"] == 10
    assert result.payload["median_bin_dbm"] == -100
    assert result.payload["peak_to_median_db"] == 0
    assert connection.call_args.args[0].startswith("wss://antenna.example.org/kiwi/")
    assert connection.call_args.args[0].endswith("/W/F")


def test_opentrons_only_runs_pinned_water_protocol(tmp_path, monkeypatch):
    from hashlib import sha256

    endpoint = "opentrons.protocol.submit"
    token = "water-station-test-key"
    monkeypatch.setenv(
        "TOORUS_OPENTRONS_WATER_STATIONS",
        json.dumps(
            {
                "default": {
                    "url": "http://robot.example.org:31950",
                    "protocol_id": "water-calibration",
                    "token_sha256": sha256(token.encode()).hexdigest(),
                }
            }
        ),
    )
    seen = []

    def upstream(request):
        assert request.url.host == "robot.example.org"
        assert request.headers["opentrons-version"] == "2"
        seen.append(request.url.path)
        if request.url.path == "/runs":
            assert json.loads(request.content) == {
                "data": {"protocolId": "water-calibration"}
            }
            return httpx.Response(201, json={"data": {"id": UUID}})
        if request.method == "POST":
            assert json.loads(request.content) == {"data": {"actionType": "play"}}
            return httpx.Response(201, json={"data": {"id": "action"}})
        return httpx.Response(200, json={"data": {"status": "succeeded"}})

    adapter = instruments.GlobalInstrumentsAdapter(
        tmp_path, transport=httpx.MockTransport(upstream)
    )
    params = BYOK_INPUTS[endpoint]
    assert (
        adapter.execute(endpoint, params, context(endpoint, secret="wrong-key")).state
        == "failed"
    )
    assert (
        adapter.execute(
            endpoint,
            {**params, "protocol_id": "other"},
            context(endpoint, secret=token),
        ).state
        == "failed"
    )
    assert seen == []
    ctx = context(endpoint, secret=token)
    assert adapter.execute(endpoint, params, ctx).provider_ref == UUID
    assert adapter.poll(UUID, ctx).state == "completed"
    assert seen == ["/runs", f"/runs/{UUID}/actions", f"/runs/{UUID}"]


def test_routed_analog_job_through_default_app(tmp_path):
    app = create_app(Settings(tmp_path, signup_credit_micro=20_000_000))
    with TestClient(app) as client:
        registration = client.post(
            "/orgs",
            json={"name": "Analog sandbox"},
            headers={"Idempotency-Key": "a" * 32},
        )
        assert registration.status_code in (200, 201), registration.text
        headers = {
            "Authorization": "Bearer " + registration.json()["token"],
            "Idempotency-Key": "analog-1",
        }
        response = client.post(
            "/call/toorus.quantum.run",
            headers=headers,
            json=METERED["braket.quera.run"],
        )
        assert response.status_code == 202, response.text
        assert response.headers["X-Toorus-Served-By"] == "braket.quera.run"
        result = client.post(
            f"/calls/{response.json()['call_id']}/poll", headers=headers
        )
        assert result.status_code == 200, result.text
        assert result.json()["simulated"]
        assert result.headers["X-Toorus-Cost-Micro"] == "0"


@pytest.mark.parametrize(
    ("field", "value", "error"),
    [
        ("sites", [[0, 0], [3.99e-6, 0]], "invalid_ahs_radial_spacing"),
        ("sites", [[0, 0], [4e-6, 3.99e-6]], "invalid_ahs_vertical_spacing"),
        ("sites", [[0, 0], [75.01e-6, 0]], "invalid_ahs_bounding_box"),
        ("sites", [[0, 0], [0, 76.01e-6]], "invalid_ahs_bounding_box"),
        ("sites", [[0, 0], [4.001e-6, 0]], "invalid_ahs_position_resolution"),
        ("sites", [[0, 0], [0, 0]], "invalid_ahs_radial_spacing"),
        ("filling", [1], "invalid_atom_arrangement"),
        ("amplitude", [[0, 0], [1e-6, 15_800_400]], "invalid_instrument_input"),
        ("phase", [[0, 0], [4.001e-6, 0]], "invalid_instrument_input"),
        ("detuning", [[0, 125_000_000.2], [1e-6, 0]], "invalid_instrument_input"),
        ("detuning", [[0, 0], [49e-9, 0], [1e-6, 0]], "invalid_ahs_time_series"),
        ("detuning", [[0, 0], [51.5e-9, 0], [1e-6, 0]], "invalid_ahs_time_series"),
        ("detuning", [[0, 0.1], [1e-6, 0]], "invalid_ahs_field_resolution"),
        ("detuning", [[0, 0], [2e-6, 0]], "invalid_ahs_duration"),
        ("detuning", [[0, float("nan")], [1e-6, 0]], "invalid_ahs_field_resolution"),
        ("shiftingField", {}, "invalid_instrument_input"),
        ("localDetuning", [], "invalid_instrument_input"),
    ],
)
def test_aquila_rejects_invalid_program_before_aws(
    adapter, monkeypatch, field, value, error
):
    monkeypatch.setattr(
        instruments, "braket_client", lambda *_: pytest.fail("AWS called")
    )
    endpoint = instruments.AQUILA
    for approved in (False, True):
        result = adapter.execute(
            endpoint,
            {"shots": 1, "drive": {**DRIVE, field: value}, "execute_live": approved},
            context(endpoint),
        )
        assert result.state == "failed"
        assert result.payload["error"] == error


def test_aquila_inclusive_limits_and_quotes_without_funds(tmp_path, monkeypatch):
    monkeypatch.setattr(
        instruments, "braket_client", lambda *_: pytest.fail("AWS called")
    )
    settings = Settings(
        tmp_path,
        billing_mode="live",
        public_origin="https://toorus.example",
        master_key="a" * 32,
    )
    app = create_app(settings)
    params = {
        "shots": 1000,
        "drive": {
            "sites": [[-1e-6, -2e-6], [3e-6, -2e-6], [74e-6, 74e-6]],
            "filling": [1, 0, 1],
            "amplitude": [[0, 0], [50e-9, 15_800_000], [4e-6, 0]],
            "phase": [[0, 0], [4e-6, 0]],
            "detuning": [[0, -125_000_000], [4e-6, 125_000_000]],
        },
    }
    with TestClient(app, base_url=settings.public_origin) as client:
        registration = client.post(
            "/orgs",
            json={"name": "Analog dry run"},
            headers={"Idempotency-Key": "a" * 32},
        )
        for i, approval in enumerate(({}, {"execute_live": False})):
            response = client.post(
                "/call/toorus.quantum.run",
                headers={
                    "Authorization": "Bearer " + registration.json()["token"],
                    "Idempotency-Key": f"aquila-dry-{i}",
                    "X-Toorus-Route-Max-Cost": "0",
                },
                json={**params, **approval},
            )
            assert response.status_code == 200, response.text
            assert response.headers["X-Toorus-Cost-Micro"] == "0"
            assert response.json()["execution_mode"] == "dry_run"
            assert response.json()["estimated_cost_micro"] == 10_300_000
            assert response.json()["validated"]
            assert "provider_ref" not in response.json()
        balance = app.state.ledger.balance(registration.json()["org_id"])
        assert balance["spent_micro"] == balance["held_micro"] == 0
        fresh = client.post(
            "/call/toorus.quantum.run",
            headers={
                "Authorization": "Bearer " + registration.json()["token"],
                "Idempotency-Key": "fresh-acquisition",
            },
            json={**params, "evidence_policy": "fresh_independent"},
        )
        assert fresh.status_code == 409, fresh.text
        assert fresh.json()["error"] == "no_eligible_route"


def test_aquila_live_submission_requires_both_gates(adapter, monkeypatch):
    from types import ModuleType
    from unittest.mock import Mock

    exceptions = ModuleType("botocore.exceptions")
    exceptions.BotoCoreError = type("BotoCoreError", (Exception,), {})
    exceptions.ClientError = type("ClientError", (Exception,), {})
    monkeypatch.setitem(sys.modules, "botocore.exceptions", exceptions)
    monkeypatch.setenv("OO_BRAKET_BUCKET", "amazon-braket-toorus-test")
    client = Mock()
    client.get_device.return_value = {
        "deviceStatus": "ONLINE",
        "deviceCapabilities": json.dumps(
            {
                "service": {
                    "shotsRange": [1, 1000],
                    "deviceCost": {"unit": "shot", "price": 0.01},
                }
            }
        ),
    }
    client.create_quantum_task.return_value = {"quantumTaskArn": "test-aws-task-arn"}
    open_client = Mock(return_value=client)
    monkeypatch.setattr(instruments, "braket_client", open_client)
    endpoint = instruments.AQUILA
    approved = METERED[endpoint]
    dry = adapter.execute(
        endpoint, {**approved, "execute_live": False}, context(endpoint)
    )
    assert dry.payload["execution_mode"] == "dry_run"
    simulated = adapter.execute(endpoint, approved, context(endpoint, test=True))
    assert simulated.provider_ref.startswith("test-")
    open_client.assert_not_called()

    result = adapter.execute(endpoint, approved, context(endpoint))
    assert result.state == "pending"
    assert result.provider_ref == "test-aws-task-arn"
    open_client.assert_called_once_with(context(endpoint), "braket", "us-east-1")
    assert client.create_quantum_task.call_count == 1
    submission = client.create_quantum_task.call_args.kwargs
    assert submission["clientToken"] == "call_123"
    assert (
        submission["deviceArn"] == "arn:aws:braket:us-east-1::device/qpu/quera/Aquila"
    )
    assert submission["shots"] == 200
    action = json.loads(submission["action"])
    assert action["setup"]["ahs_register"] == {
        "sites": DRIVE["sites"],
        "filling": DRIVE["filling"],
    }
    assert action["hamiltonian"]["localDetuning"] == []
    assert action["hamiltonian"]["drivingFields"][0]["detuning"]["pattern"] == "uniform"


def test_metered_braket_uses_task_token_and_validates_s3_artifact(adapter, monkeypatch):
    from io import BytesIO
    from types import ModuleType
    from unittest.mock import Mock

    exceptions = ModuleType("botocore.exceptions")
    exceptions.BotoCoreError = type("BotoCoreError", (Exception,), {})
    exceptions.ClientError = type("ClientError", (Exception,), {})
    monkeypatch.setitem(sys.modules, "botocore.exceptions", exceptions)
    monkeypatch.setenv("OO_BRAKET_BUCKET", "amazon-braket-toorus-test")

    endpoint = "braket.iqm.run"
    device = "arn:aws:braket:eu-north-1::device/qpu/iqm/Garnet"
    ref = "arn:aws:braket:eu-north-1:123456789012:quantum-task/" + UUID
    raw = json.dumps(
        {
            "taskMetadata": {"id": ref, "deviceId": device, "shots": 200},
            "measurements": [[0, 0]] * 200,
        }
    ).encode()
    client = Mock()
    storage = Mock()
    client.get_device.return_value = {
        "deviceStatus": "ONLINE",
        "deviceCapabilities": json.dumps(
            {
                "service": {
                    "shotsRange": [1, 20000],
                    "deviceCost": {"unit": "shot", "price": 0.00145},
                }
            }
        ),
    }
    client.create_quantum_task.return_value = {"quantumTaskArn": ref}
    directory = "toorus/call_123/" + UUID
    client.get_quantum_task.return_value = {
        "status": "COMPLETED",
        "outputS3Bucket": "amazon-braket-toorus-test",
        "outputS3Directory": directory,
    }
    storage.get_object.return_value = {"Body": BytesIO(raw)}
    monkeypatch.setattr(
        instruments,
        "braket_client",
        lambda _ctx, service, _region: client if service == "braket" else storage,
    )

    params = METERED[endpoint]
    price = 300_000 + 1450 * params["shots"]
    ctx = context(endpoint, budget=price)
    assert adapter.execute(
        endpoint, params, context(endpoint, budget=price - 1)
    ).payload == {
        "error": "braket_tariff_exceeds_reservation",
    }
    client.create_quantum_task.assert_not_called()
    assert adapter.execute(endpoint, params, ctx).provider_ref == ref
    packet = client.create_quantum_task.call_args.kwargs
    assert packet["deviceArn"] == device
    assert packet["clientToken"] == "call_123"
    assert "cnot q[0], q[1];" in json.loads(packet["action"])["source"]
    result = adapter.poll(ref, ctx)
    assert result.raw_json == raw
    assert result.cost_micro == price
    storage.get_object.assert_called_once_with(
        Bucket="amazon-braket-toorus-test", Key=directory + "/results.json"
    )


def test_forte_wide_circuit_and_billing_gates(adapter, monkeypatch):
    from unittest.mock import Mock

    from engine.adapters.labs_and_hardware import Job

    endpoint = instruments.FORTE
    params = {"qubits": 36, "shots": 100, "gates": ["h 35", "cx 35 10", "z 0"]}
    submit = Mock(return_value=Job("mock-aws", {}))
    monkeypatch.setitem(
        adapter.handlers, endpoint, instruments.LiveJob(submit, None, None)
    )
    for test in (True, False):
        ctx = context(endpoint, test=test)
        for option in ({}, {"execute_live": False}):
            quote = adapter.execute(endpoint, {**params, **option}, ctx)
            assert quote.cost_micro == 0 and quote.provider_ref is None
            assert quote.payload["execution_mode"] == "dry_run"
            assert quote.payload["estimated_cost_micro"] == 8_300_000
        for bad in (
            {"qubits": 37},
            {"gates": ["x 36"]},
            {"qubits": 35},
            {"gates": ["cx 35 35"]},
            {"execute_live": 1},
        ):
            assert adapter.execute(endpoint, {**params, **bad}, ctx).state == "failed"
    approved = {**params, "execute_live": True}
    ctx = context(endpoint, test=True)
    fixture = adapter.execute(endpoint, approved, ctx)
    source = adapter.poll(fixture.provider_ref, ctx).payload["program"]["source"]
    assert "qubit[36]" in source and "cnot q[35], q[10]" in source
    submit.assert_not_called()
    assert (
        adapter.execute(endpoint, approved, context(endpoint)).provider_ref
        == "mock-aws"
    )
    submit.assert_called_once_with(adapter, approved, context(endpoint))
