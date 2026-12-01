# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp==1.30.0", "qiskit==2.6.2", "qiskit-ibm-runtime==0.52.1", "quickjs==1.19.4"]
# ///
"""Local, single-buyer quantum connector. The operator owns the provider accounts."""
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from contextvars import ContextVar
from datetime import datetime, timezone
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from time import monotonic
from typing import Literal

import httpx
from pydantic import validate_call
from qiskit import QuantumCircuit, transpile
from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2
from agent import search_measurements, server
from research_wallet import WALLET_TOOLS

for wallet_tool in WALLET_TOOLS:
    server.tool()(wallet_tool)

IBM_PRICING = "https://quantum.cloud.ibm.com/docs/en/guides/plans-overview"
AWS_PRICING = "https://aws.amazon.com/braket/pricing/"
AWS_RATE_SHEET = "https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonBraket/current/us-west-1/index.json"
RIGETTI = "arn:aws:braket:us-west-1::device/qpu/rigetti/Cepheus-1-108Q"
buyer_account = ContextVar("quantum_buyer_account", default=None)


def account():
    bound = buyer_account.get()
    if bound is not None:
        return bound
    return os.getenv("OO_QUANTUM_DB"), int(os.getenv("OO_QUANTUM_ORDER_LIMIT", "1"))


def now():
    return datetime.now(timezone.utc).isoformat()


def circuit_for(qubits, gates, shots):
    if not 1 <= qubits <= 5 or not 1 <= shots <= 1024 or not 1 <= len(gates) <= 64:
        raise ValueError("Use 1–5 qubits, 1–64 gates, and 1–1024 shots.")
    circuit = QuantumCircuit(qubits)
    for entry in gates:
        parts = entry.lower().split()
        if not parts or parts[0] not in {"x", "h", "z", "cx"}:
            raise ValueError("Supported gate examples: 'h 0', 'x 0', 'z 0', 'cx 0 1'.")
        op = parts[0]
        indices = [int(i) for i in parts[1:]]
        if (len(indices) != (2 if op == "cx" else 1) or len(set(indices)) != len(indices)
                or any(i < 0 or i >= qubits for i in indices)):
            raise ValueError("Invalid gate operands")
        getattr(circuit, op)(*indices)
    circuit.measure_all()
    return circuit


def open_instance():
    service = QiskitRuntimeService()
    crn = (service.active_account() or {}).get("instance")
    if not crn or not any(row.get("crn") == crn and row.get("plan") == "open"
                          for row in service.instances()):
        raise ValueError("The host must pin an IBM Open Plan instance.")
    return service, crn


def ibm_backend(service, crn, qubits, name=None):
    if name:
        device = service.backend(name, instance=crn)
    else:
        device = service.least_busy(instance=crn, min_num_qubits=qubits, simulator=False, operational=True)
    if (device.configuration().simulator or device.num_qubits < qubits or not device.status().operational
            or device._instance != crn):
        raise ValueError("An operational physical device on the pinned Open Plan is required.")
    return device


@lru_cache(maxsize=1)
def rigetti_rates(minute):
    response = httpx.get(AWS_RATE_SHEET, timeout=10)
    response.raise_for_status()
    sheet = response.json()
    rates = {}
    for sku, product in sheet["products"].items():
        attrs = product["attributes"]
        if attrs.get("devicename") != "Cepheus-1-108Q" or attrs.get("operation") not in {"Task", "CompleteTask"}:
            continue
        for term in sheet["terms"]["OnDemand"][sku].values():
            for price in term["priceDimensions"].values():
                unit = price["unit"]
                if unit in rates or price["beginRange"] != "0" or price["endRange"] != "Inf":
                    raise ValueError("Unexpected tiered or ambiguous Braket tariff")
                rates[unit] = Decimal(price["pricePerUnit"]["USD"])
    return rates["Quantum-Task"], rates["Quantum-Shot"], sheet["publicationDate"]


def rigetti_offer(qubits, gates, shots):
    proc = subprocess.run(["aws", "braket", "get-device", "--region", "us-west-1",
                           "--device-arn", RIGETTI, "--output", "json", "--no-cli-pager"],
                          capture_output=True, timeout=15, check=True)
    device = json.loads(proc.stdout)
    caps = json.loads(device["deviceCapabilities"])
    minimum, maximum = caps["service"]["shotsRange"]
    operations = caps["action"]["braket.ir.openqasm.program"]["supportedOperations"]
    required = {g.lower().split()[0] for g in gates}
    if "cx" in required:
        required.remove("cx")
        required.add("cnot")
    if (device["deviceStatus"] != "ONLINE" or not minimum <= shots <= maximum
            or qubits > caps["paradigm"]["qubitCount"] or not required.issubset(operations)):
        return None
    per_task, per_shot, published = rigetti_rates(int(monotonic() // 60))
    return dict(provider="rigetti", device=device["deviceName"], arn=RIGETTI,
                qpu_usd=float(per_task + shots * per_shot), offer_type="tariff_estimate",
                tariff_published_at=published, price_source=AWS_RATE_SHEET,
                terms="On-demand QPU fee only. Ancillary charges and taxes depend on the account.",
                submission="operator_approved_prepaid" if os.getenv("OO_BILLING_MODE") == "live" else "quote_only")


def ibm_offer(qubits, allocation_configured):
    service, crn = open_instance()
    device = ibm_backend(service, crn, qubits)
    return dict(provider="ibm", device=device.name, qpu_usd=0, offer_type="free_allocation",
                price_source=IBM_PRICING, terms="Uses the host's limited Open Plan quota.",
                submission="allocation_required" if allocation_configured else "disabled")


@server.tool()
def quantum_offers(qubits: int, gates: list[str], shots: int) -> dict:
    """Compare eligible IBM Open and Rigetti Braket hardware for a small measured circuit, lowest QPU fee first."""
    circuit_for(qubits, gates, shots)
    offers, unavailable = [], []
    with ThreadPoolExecutor(max_workers=2) as pool:
        checks = {"ibm": pool.submit(ibm_offer, qubits, bool(account()[0])),
                  "rigetti": pool.submit(rigetti_offer, qubits, gates, shots)}
        for provider, check in checks.items():
            try:
                offer = check.result()
            except Exception as error:
                unavailable.append(dict(provider=provider, reason=type(error).__name__))
                continue
            if offer:
                offers.append(offer)
            else:
                unavailable.append(dict(provider=provider, reason="offline_or_incompatible"))
    return dict(checked_at=now(), currency="USD", offers=sorted(offers, key=lambda x:x["qpu_usd"]),
                unavailable=unavailable)


@server.tool()
def prepare_rigetti_order(qubits: int, gates: list[str], shots: int) -> dict:
    """Check the current Rigetti device and prepare a priced OpenQASM request for operator review."""
    circuit_for(qubits, gates, shots)
    offer = rigetti_offer(qubits, gates, shots)
    if offer is None:
        raise ValueError("The Rigetti device is offline or incompatible with this request")
    lines = ["OPENQASM 3.0;", f"qubit[{qubits}] q;", f"bit[{qubits}] b;"]
    for gate in gates:
        name, *args = gate.lower().split()
        name = "cnot" if name == "cx" else name
        lines.append(name + " " + ", ".join(f"q[{int(i)}]" for i in args) + ";")
    lines.extend(f"b[{i}] = measure q[{i}];" for i in range(qubits))
    program = {"braketSchemaHeader": {"name": "braket.ir.openqasm.program", "version": "1"},
               "source": "\n".join(lines), "inputs": {}}
    packet = dict(deviceArn=RIGETTI, shots=shots, action=json.dumps(program, sort_keys=True))
    digest = hashlib.sha256(json.dumps(packet, sort_keys=True).encode()).hexdigest()
    return dict(state="prepared", prepared_at=now(), qpu_usd=offer["qpu_usd"], packet=packet,
                packet_sha256=digest, price_source=offer["price_source"], terms=offer["terms"])


def orders():
    path, _ = account()
    if not path:
        raise ValueError("The operator must configure a private order database to enable this tool.")
    conn = sqlite3.connect(path, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE IF NOT EXISTS orders (
        id TEXT PRIMARY KEY, request TEXT NOT NULL, tag TEXT NOT NULL, job TEXT, receipt TEXT)""")
    return conn


def existing(conn, order_id):
    return conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()


def status_of(row):
    return dict(order_id=row["id"], provider_job_id=row["job"],
                state="submitted" if row["job"] else "awaiting_provider_job_id")


@server.tool()
def submit_open_quantum(order_id: str, device: str, qubits: int, gates: list[str], shots: int) -> dict:
    """Submit to a named IBM Open Plan QPU only. Reuse the same order_id on retries. All output bits are measured."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", order_id):
        raise ValueError("Use a short alphanumeric order ID; dashes and underscores are allowed.")
    circuit = circuit_for(qubits, gates, shots)
    request = json.dumps(dict(device=device, qubits=qubits, gates=gates, shots=shots), sort_keys=True)
    with closing(orders()) as conn:
        row = existing(conn, order_id)
        if row:
            if row["request"] != request:
                raise ValueError("The order ID already refers to a different experiment.")
            return status_of(row)
        service, crn = open_instance()
        backend = ibm_backend(service, crn, qubits, device)
        compiled = transpile(circuit, backend, optimization_level=1, seed_transpiler=7)
        tag = "oo-" + uuid.uuid4().hex
        sampler = SamplerV2(mode=backend, options={"environment": {"job_tags": [tag]}})
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            prior = existing(conn, order_id)
            if prior:
                if prior["request"] != request:
                    raise ValueError("The order ID already refers to a different experiment.")
                return status_of(prior)
            if conn.execute("SELECT count(*) FROM orders").fetchone()[0] >= account()[1]:
                raise ValueError("This buyer has used its operator-granted order allowance.")
            conn.execute("INSERT INTO orders(id,request,tag) VALUES(?,?,?)", (order_id, request, tag))
        # Persist intent before contacting IBM. Reconcile a lost response by its unique tag.
        job = sampler.run([compiled], shots=shots)
        with conn:
            conn.execute("UPDATE orders SET job=? WHERE id=?", (job.job_id(), order_id))
        return status_of(existing(conn, order_id))


@server.tool()
def quantum_result(order_id: str, include_shots: bool = True) -> dict:
    """Get the provider status or completed receipt. Set include_shots=false for counts and provenance only."""
    receipt = _quantum_result(order_id)
    if not include_shots:
        receipt.pop("raw_shots", None)
    return receipt


def _quantum_result(order_id):
    with closing(orders()) as conn:
        row = existing(conn, order_id)
        if not row:
            raise ValueError("Unknown order")
        if row["receipt"]:
            return json.loads(row["receipt"])
        service, crn = open_instance()
        job_id = row["job"]
        if not job_id:
            jobs = service.jobs(instance=crn, job_tags=[row["tag"]], limit=2)
            if len(jobs) != 1:
                return status_of(row)
            job_id = jobs[0].job_id()
            with conn:
                conn.execute("UPDATE orders SET job=? WHERE id=?", (job_id, order_id))
        job = service.job(job_id)
        state = job.status()
        receipt = dict(order_id=order_id, provider_job_id=job_id, state=state)
        if state == "DONE":
            request = json.loads(row["request"])
            bits = job.result()[0].data.meas
            raw = bits.get_bitstrings()
            if len(raw) != request["shots"] or any(not re.fullmatch("[01]{%d}" % request["qubits"], x) for x in raw):
                raise ValueError("Provider result does not match requested measurement dimensions")
            receipt.update(provider="IBM Quantum", device=job.backend().name, request=request, qpu_usd=0,
                           billing_basis="IBM Open Plan allocation", retrieved_at=now(),
                           bit_order="highest classical bit first", raw_shots=raw, counts=bits.get_counts(),
                           raw_sha256=hashlib.sha256(("\n".join(raw)+"\n").encode()).hexdigest())
            # Result retrieval time can be much later than physical acquisition.
            try:
                receipt["finished_at"] = job.metrics()["timestamps"]["finished"]
            except (KeyError, TypeError, RuntimeError):
                pass
            with conn:
                conn.execute("UPDATE orders SET receipt=COALESCE(receipt,?) WHERE id=?", (json.dumps(receipt), order_id))
            return json.loads(existing(conn, order_id)["receipt"])
        return receipt


def normalized_gates(gates):
    result = []
    for gate in gates:
        op, *indices = gate.lower().split()
        result.append([op, *map(int, indices)])
    return result


def prior_quantum(device: str, qubits: int, gates: list[str], min_shots: int,
                  since_utc: str | None = None) -> dict:
    """Find this buyer's latest matching completed circuit, with at least the requested shots."""
    circuit_for(qubits, gates, min_shots)
    cutoff = datetime.fromisoformat(since_utc) if since_utc else None
    if cutoff is not None and cutoff.utcoffset() is None:
        raise ValueError("since_utc requires a timezone")
    expected = normalized_gates(gates)
    best_key = None
    best = None
    with closing(orders()) as conn:
        conn.execute("""CREATE INDEX IF NOT EXISTS circuit_lookup ON orders(
            json_extract(request,'$.device'),json_extract(request,'$.qubits'))
            WHERE receipt IS NOT NULL""")
        for row in conn.execute("""SELECT request,receipt FROM orders WHERE receipt IS NOT NULL
                AND json_extract(request,'$.device')=? AND json_extract(request,'$.qubits')=?
                AND json_extract(request,'$.shots')>=?""", (device, qubits, min_shots)):
            if normalized_gates(json.loads(row["request"])["gates"]) != expected:
                continue
            receipt = json.loads(row["receipt"])
            value = receipt.get("finished_at")
            finished = datetime.fromisoformat(value) if value else None
            if finished is not None and finished.utcoffset() is None:
                finished = None
            if cutoff is not None and (finished is None or finished < cutoff):
                continue
            key = (finished.timestamp() if finished else float("-inf"), receipt["order_id"])
            if best_key is None or key > best_key:
                best_key = key
                best = {k: receipt[k] for k in ("order_id", "provider_job_id", "device", "counts",
                                                "raw_sha256", "bit_order")}
                best.update(finished_at=value if finished else None, shots=receipt["request"]["shots"])
    return dict(match=best, new_hardware_orders=0)


READS = {fn.__name__: validate_call(fn) for fn in (search_measurements, prior_quantum, quantum_result)}


@server.tool()
def run(source: Literal["search_measurements", "prior_quantum", "quantum_result"],
        args: dict, select: str = "") -> dict:
    """Read a lab search or receipt and optionally return a JS expression over 'data'. prior_quantum takes device, qubits, gates, min_shots and optional ISO since_utc. No orders. Use quantum_result(order_id) for raw shots."""
    if len(select.encode()) > 2048:
        raise ValueError("Projection exceeds 2048 bytes")
    data = READS[source](**args)
    if not select:
        return data
    # A projection of a plain JSON property has the same value without a JS process.
    field = re.fullmatch(r"data\.([A-Za-z_][A-Za-z0-9_]*)", select.strip())
    if field and field[1] in data:
        value = data[field[1]]
        if len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()) > 8192:
            raise ValueError("Projection exceeds 8192 bytes")
        return dict(value=value)
    proc = subprocess.run([sys.executable, "-I", str(Path(__file__).with_name("project_result.py"))],
                          input=json.dumps(dict(data=data, select=select)), text=True, capture_output=True,
                          env={}, cwd="/", timeout=2)
    if proc.returncode:
        raise ValueError("Projection failed or exceeded the execution or output limit")
    return dict(value=json.loads(proc.stdout))


if __name__ == "__main__":
    sys.modules["quantum_agent"] = sys.modules[__name__]
    server.run()
