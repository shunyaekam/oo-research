"""Tests for uncaged IBM Heron OpenQASM 3, live KiwiSDR auto-capture, and honest error/billing semantics."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from struct import pack
from types import ModuleType
from unittest.mock import MagicMock

import httpx
from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import Settings, create_app
from engine.adapters import build_default_adapters
from engine.adapters import global_instruments as instruments
from engine.adapters import labs_and_hardware as hardware
from engine.adapters.paid_science import PaidScienceArbitrageAdapter
from engine.catalog import ExecutionContext
from engine.verify_receipt import verify_receipt


def test_ibm_universal_gates_and_qasm3_dry_run_validation(tmp_path):
    adapter = build_default_adapters(tmp_path)[1]
    ctx = ExecutionContext("org", "call-dry", "ibm.quantum.run", billing_mode="live")

    # 1. Universal parameterized 12-qubit circuit with pi expressions (dry run).
    universal = {
        "qubits": 12,
        "shots": 4096,
        "gates": [
            "h 0",
            "ry pi/4 1",
            "rz -0.5*pi 2",
            "rx 1.25 3",
            "u 0.1 0.2 0.3 4",
            "cx 0 1",
            "cz 1 2",
            "rzz pi/8 2 3",
            "ccx 0 1 11",
        ],
    }
    res = adapter.execute("ibm.quantum.run", universal, ctx)
    assert res.state == "completed", res.payload
    assert res.payload["execution_mode"] == "dry_run"
    assert res.payload["validated"] is True
    assert res.payload["qubits"] == 12
    assert res.payload["shots"] == 4096
    assert res.payload["input_format"] == "gates"
    assert res.payload["gate_count"] == 9

    # 2. Full OpenQASM 3.0 program dry-run.
    qasm3_prog = (
        'OPENQASM 3.0;\ninclude "stdgates.inc";\n'
        "qubit[6] q;\nbit[6] c;\n"
        "h q[0];\nry(0.785398) q[1];\ncx q[0], q[1];\nc = measure q;\n"
    )
    res_qasm = adapter.execute(
        "ibm.quantum.run", {"qasm3": qasm3_prog, "shots": 2048}, ctx
    )
    assert res_qasm.state == "completed", res_qasm.payload
    assert res_qasm.payload["execution_mode"] == "dry_run"
    assert res_qasm.payload["qubits"] == 6
    assert res_qasm.payload["clbits"] == 6
    assert res_qasm.payload["input_format"] == "qasm3"

    # 3. Reject ambiguous dual input (both qasm3 and gates) and bad QASM3.
    bad_dual = adapter.execute(
        "ibm.quantum.run",
        {"qasm3": qasm3_prog, "qubits": 2, "gates": ["h 0"], "shots": 64},
        ctx,
    )
    assert bad_dual.state == "failed"
    assert bad_dual.payload["error"] == "provide_either_qasm3_or_gates"

    bad_qasm = adapter.execute(
        "ibm.quantum.run", {"qasm3": "NOT VALID QASM", "shots": 64}, ctx
    )
    assert bad_qasm.state == "failed"
    assert bad_qasm.payload["error"] == "invalid_qasm3"


def test_ibm_live_qasm3_submit_poll_and_backends(tmp_path, monkeypatch):
    qiskit = ModuleType("qiskit")
    qasm3_mod = ModuleType("qiskit.qasm3")
    runtime = ModuleType("qiskit_ibm_runtime")

    class FakeCircuit:
        def __init__(self, num_qubits, num_clbits=None):
            self.num_qubits = num_qubits
            self.num_clbits = num_clbits if num_clbits is not None else num_qubits
            self.data = []

        def measure_all(self):
            self.num_clbits = self.num_qubits

        def count_ops(self):
            return {"cz": 4, "rz": 6, "sx": 4, "measure": self.num_clbits}

        def depth(self):
            return 7

    qasm3_mod.loads = lambda text: FakeCircuit(8, 8)
    qiskit.qasm3 = qasm3_mod
    qiskit.QuantumCircuit = FakeCircuit
    qiskit.transpile = lambda circuit, device, **kwargs: circuit

    runtime.QiskitRuntimeService = MagicMock()
    runtime.SamplerV2 = MagicMock()
    monkeypatch.setitem(sys.modules, "qiskit", qiskit)
    monkeypatch.setitem(sys.modules, "qiskit.qasm3", qasm3_mod)
    monkeypatch.setitem(sys.modules, "qiskit_ibm_runtime", runtime)
    monkeypatch.setenv("TOORUS_IBM_TOKEN", "test-ibm-token")
    monkeypatch.setenv("TOORUS_IBM_HOUSE_ENABLED", "1")

    service = runtime.QiskitRuntimeService.return_value
    service.instances.return_value = [{"crn": "open-crn", "plan": "open"}]
    device = MagicMock()
    device.name = "ibm_kingston"
    device.num_qubits = 156
    device.configuration.return_value.simulator = False
    device.configuration.return_value.basis_gates = ["cz", "id", "rz", "sx", "x"]
    device.configuration.return_value.max_shots = 8192
    device.configuration.return_value.processor_type = {"family": "Heron", "revision": "2"}
    device.status.return_value.operational = True
    device.status.return_value.pending_jobs = 1
    device.status.return_value.status_msg = "active"
    device.properties.return_value.t1.return_value = 210e-6
    device.properties.return_value.t2.return_value = 165e-6
    device.properties.return_value.readout_error.return_value = 0.012
    service.backends.return_value = [device]
    service.least_busy.return_value = device

    submitted_job = MagicMock()
    submitted_job.job_id.return_value = "qasm3-job-001"
    runtime.SamplerV2.return_value.run.return_value = submitted_job

    # Custom OpenQASM 3 register name `c` (not `meas`) with >1024 shots -> omits raw_shots by default.
    bit_reg = MagicMock()
    bit_reg.get_bitstrings.return_value = ["00000000"] * 1024 + ["11111111"] * 1024
    pub_res = MagicMock()
    pub_res.data = {"c": bit_reg}
    remote_job = MagicMock()
    remote_job.status.return_value = "DONE"
    remote_job.result.return_value = [pub_res]
    remote_job.backend.return_value = device
    service.job.return_value = remote_job

    adapter = build_default_adapters(tmp_path)[1]

    # 1. Inspect live backends.
    inv_ctx = ExecutionContext("org", "call-inv", "ibm.quantum.backends", billing_mode="live")
    inv = adapter.execute("ibm.quantum.backends", {"min_qubits": 100}, inv_ctx)
    assert inv.state == "completed", inv.payload
    assert inv.payload["backend_count"] == 1
    b0 = inv.payload["backends"][0]
    assert b0["name"] == "ibm_kingston"
    assert b0["num_qubits"] == 156
    assert b0["median_t1_us"] == 210.0
    assert verify_receipt(inv.payload["empirical_receipt"])["verified"] is True

    # 2. Submit & poll OpenQASM 3 job with 2048 shots.
    run_ctx = ExecutionContext("org", "call-qasm", "ibm.quantum.run", billing_mode="live")
    qasm3 = 'OPENQASM 3.0;\ninclude "stdgates.inc";\nqubit[8] q;\nbit[8] c;\nh q[0];\nc = measure q;\n'
    started = adapter.execute(
        "ibm.quantum.run",
        {"qasm3": qasm3, "shots": 2048, "optimization_level": 2, "execute_live": True},
        run_ctx,
    )
    assert started.state == "pending"
    assert started.provider_ref == "qasm3-job-001"

    done = adapter.poll("qasm3-job-001", run_ctx)
    assert done.state == "completed", done.payload
    assert done.payload["execution_mode"] == "live_hardware"
    assert done.payload["qubits"] == 8
    assert done.payload["measured_bits"] == 8
    assert done.payload["counts"] == {"00000000": 1024, "11111111": 1024}
    assert "raw_shots" not in done.payload  # >1024 shots keeps agent context compact
    assert done.payload["transpiled"]["depth"] == 7
    assert verify_receipt(done.payload["empirical_receipt"])["verified"] is True


def test_kiwi_auto_public_failover_and_receipt(tmp_path, monkeypatch):
    monkeypatch.delenv("TOORUS_KIWI_STATIONS", raising=False)
    monkeypatch.setenv("TOORUS_KIWI_PUBLIC_ENABLED", "1")

    def directory_handler(request: httpx.Request) -> httpx.Response:
        html = (
            '<a href="http://busy.proxy.kiwisdr.com:8073">busy</a>'
            '<a href="http://good.proxy.kiwisdr.com:8073">good</a>'
        )
        return httpx.Response(200, text=html, request=request)

    adapter = instruments.GlobalInstrumentsAdapter(
        tmp_path, transport=httpx.MockTransport(directory_handler)
    )

    good_socket = MagicMock()

    def good_frames(*, timeout):
        if not good_socket.send.call_args_list or good_socket.send.call_args_list[-1].args == (
            "SET auth t=kiwi p=",
        ):
            return b"MSG wf_setup=1"
        cmd = next(
            c.args[0]
            for c in good_socket.send.call_args_list
            if c.args[0].startswith("SET zoom=")
        )
        zoom, counter = (int(p.split("=")[1]) for p in cmd.split()[1:])
        samples = bytearray([150] * 1024)
        samples[512] = 210  # clear carrier peak
        return b"W/F " + pack("<III", counter, zoom, 42) + bytes(samples)

    good_socket.recv.side_effect = good_frames
    busy_socket = MagicMock()
    busy_socket.recv.return_value = b"MSG too_busy=4"

    class FakeConn:
        def __init__(self, target, **kwargs):
            self.target = target

        def __enter__(self):
            return busy_socket if "busy." in self.target else good_socket

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(instruments, "kiwi_connect", lambda: FakeConn)

    ctx = ExecutionContext("org", "call-kiwi-auto", "kiwisdr.spectrum.capture", billing_mode="live")
    started = adapter.execute(
        "kiwisdr.spectrum.capture",
        {"station": "auto", "freq_khz": 10_000, "bandwidth_khz": 10},
        ctx,
    )
    assert started.state == "pending"
    done = adapter.poll(started.provider_ref, ctx)
    assert done.state == "completed", done.payload
    assert done.payload["execution_mode"] == "live_hardware"
    assert done.payload["station"] == "good.proxy.kiwisdr.com:8073"
    assert done.payload["peak_to_median_db"] > 0
    assert verify_receipt(done.payload["empirical_receipt"])["verified"] is True


def test_paid_science_public_fallback_is_free_and_missing_key_is_503(tmp_path, monkeypatch):
    for var in (
        "TOORUS_NCBI_API_KEY",
        "TOORUS_S2_API_KEY",
        "TOORUS_MP_API_KEY",
        "TOORUS_BIOPORTAL_API_KEY",
        "TOORUS_CHEMSPIDER_API_KEY",
    ):
        monkeypatch.delenv(var, raising=False)

    # 1. NCBI public_fallback must charge 0 micro-USD.
    def ncbi_handler(request: httpx.Request) -> httpx.Response:
        if "esearch" in str(request.url):
            return httpx.Response(
                200,
                json={"esearchresult": {"count": "1", "idlist": ["12345"]}},
                request=request,
            )
        return httpx.Response(
            200,
            json={"result": {"12345": {"title": "TP53 study", "pubdate": "2026"}}},
            request=request,
        )

    adapter = PaidScienceArbitrageAdapter(transport=httpx.MockTransport(ncbi_handler))
    res = adapter.execute(
        "ncbi.entrez.search",
        {"db": "pubmed", "query": "TP53", "limit": 1},
        ExecutionContext("org", "call-ncbi-free", "ncbi.entrez.search"),
    )
    assert res.state == "completed", res.payload
    assert res.payload["auth_mode"] == "public_fallback"
    assert res.cost_micro == 0

    # 2. Missing house key propagates HTTP 503 with structured error (not opaque 502) and zero charge.
    monkeypatch.setenv("TOORUS_STARTER_CREDIT_MICRO", "1000000")
    app = create_app(Settings(tmp_path, public_origin="https://toorus.shunyaekam.com"))
    with TestClient(app) as client:
        guest = client.post("/orgs/guest").json()
        resp = client.post(
            "/call/mp.materials.search",
            json={"formula": "Si"},
            headers={
                "Authorization": f"Bearer {guest['token']}",
                "Idempotency-Key": "mp-503-check",
                "X-Toorus-Route-Max-Cost": "10000",
            },
        )
        assert resp.status_code == 503, resp.text
        body = resp.json()
        assert body["error"] == "house_key_not_configured"
        assert "TOORUS_MP_API_KEY" in body["detail"]
        assert app.state.ledger.balance(guest["org_id"])["available_micro"] == 1_000_000
