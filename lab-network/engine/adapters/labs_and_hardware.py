"""Hardware acquisition, upstream service discovery and supplier quote handoffs."""

import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from time import monotonic
from typing import get_args

import httpx

from ..catalog import AdapterResult, ExecutionContext
from ..verify_receipt import build_receipt
from . import (
    ROOT,
    ProviderAdapter,
    choices,
    entry,
    integer,
    invoke,
    obj,
    provider,
    provider_env,
    provider_params,
    string,
)
from .free_science import DATE_TIME, public_read, read

RIGETTI_ARN = "arn:aws:braket:us-west-1::device/qpu/rigetti/Cepheus-1-108Q"
AWS_TARIFF = "https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonBraket/current/us-west-1/index.json"
AWS_PRICE = "https://aws.amazon.com/braket/pricing/"
TASK_MICRO = 300_000
SHOT_MICRO = 425
MAX_SHOTS = 1024
SKYFI = "https://app.skyfi.com/platform-api"
ECL_DOCS = "https://www.emeraldcloudlab.com/helpfiles/experimentabsorbancespectroscopy"
RFQ = {"method": "POST", "path": "/rfqs", "supplier_portal": "/supplier"}

CIRCUIT = {
    "qubits": integer(1, 5),
    "shots": integer(1, MAX_SHOTS),
    "gates": {
        "type": "array",
        "minItems": 1,
        "maxItems": 64,
        "items": string(
            32, pattern=r"^\s*(?:(?:[HhXxZz])\s+[0-4]|[Cc][Xx]\s+[0-4]\s+[0-4])\s*$"
        ),
    },
}
CIRCUIT_REQUIRED = tuple(CIRCUIT)
LCO_FIELDS = {
    "target": string(60, pattern=r"^[A-Za-z0-9][A-Za-z0-9 +_.()-]{0,59}$"),
    "ra_deg": {"type": "number", "minimum": 0, "exclusiveMaximum": 360},
    "dec_deg": {"type": "number", "minimum": -90, "maximum": 90},
    "filter": string(pattern=r"^[GgRrIi][Pp]$"),
    "exposure_seconds": {"type": "number", "minimum": 1, "maximum": 180},
    "window_start": {**DATE_TIME, "pattern": r"(?:Z|\+00:00)$"},
    "window_end": {**DATE_TIME, "pattern": r"(?:Z|\+00:00)$"},
}
ECL_FIELDS = {
    "sample_id": string(100, pattern=r"^id:[A-Za-z0-9]+$"),
    "blank_id": string(100, pattern=r"^id:[A-Za-z0-9]+$"),
    "spectrophotometer_id": string(100, pattern=r"^id:[A-Za-z0-9]+$"),
    "wavelength_nm": {"type": "number", "minimum": 380, "maximum": 750},
    "start_wavelength_nm": {"type": "number", "minimum": 380, "maximum": 750},
    "end_wavelength_nm": {"type": "number", "minimum": 380, "maximum": 750},
    "replicates": integer(1, 10),
}
ECL_SCHEMA = {
    **obj(ECL_FIELDS, ("sample_id", "blank_id", "spectrophotometer_id")),
    "oneOf": [
        {
            "required": ["wavelength_nm"],
            "not": {
                "anyOf": [
                    {"required": ["start_wavelength_nm"]},
                    {"required": ["end_wavelength_nm"]},
                ]
            },
        },
        {
            "required": ["start_wavelength_nm", "end_wavelength_nm"],
            "not": {"required": ["wavelength_nm"]},
        },
    ],
}
SKYFI_FIELDS = {
    "aoi": string(10_000, pattern=r"^POLYGON\s*\("),
    "window_start": DATE_TIME,
    "window_end": DATE_TIME,
    "product_type": choices(
        "DAY", "MULTISPECTRAL", "SAR", "STEREO", "NIGHT", "HYPERSPECTRAL"
    ),
    "resolution": choices(
        "LOW", "MEDIUM", "HIGH", "VERY HIGH", "SUPER HIGH", "ULTRA HIGH"
    ),
    "required_provider": string(80, pattern=r"^[A-Z0-9_]+$"),
    "option_id": string(100, minimum=1),
    "max_provider_cost_micro": integer(0),
}


class Rejected(ValueError):
    """A job was refused locally or explicitly rejected by its provider."""


@dataclass(frozen=True)
class Job:
    ref: str
    info: dict
    fixture_state: str = "pending"


class Jobs:
    """Persist provider handles and request dimensions across server restarts."""

    def __init__(self, data_dir):
        self.path = data_dir / "provider-jobs.sqlite"

    def _connect(self):
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.close(os.open(self.path, os.O_CREAT | os.O_WRONLY, 0o600))
        return closing(sqlite3.connect(self.path, timeout=10))

    @staticmethod
    def _key(context):
        return (
            context.org_id,
            context.call_id,
            context.endpoint_id,
            context.billing_mode,
        )

    def save(self, context, job):
        with self._connect() as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS jobs (
                    org TEXT, call TEXT, endpoint TEXT, mode TEXT, ref TEXT, info TEXT,
                    fixture_state TEXT NOT NULL DEFAULT 'pending',
                    PRIMARY KEY (org, call, endpoint, mode)
                )
            """)
            db.execute(
                "INSERT INTO jobs VALUES (?, ?, ?, ?, ?, ?, 'pending')",
                (*self._key(context), job.ref, json.dumps(job.info, allow_nan=False)),
            )

    def get(self, context, ref):
        with self._connect() as db:
            row = db.execute(
                """
                SELECT info, fixture_state FROM jobs
                WHERE org=? AND call=? AND endpoint=? AND mode=? AND ref=?
            """,
                (*self._key(context), ref),
            ).fetchone()
        if row is None:
            raise ValueError("Unknown provider job for this call.")
        return Job(ref, json.loads(row[0]), row[1])

    def finish_fixture(self, context, ref, state):
        # The first terminal outcome wins a concurrent poll/cancel race.
        with self._connect() as db, db:
            db.execute(
                """
                UPDATE jobs SET fixture_state=?
                WHERE org=? AND call=? AND endpoint=? AND mode=? AND ref=?
                AND fixture_state='pending'
            """,
                (state, *self._key(context), ref),
            )
        job = self.get(context, ref)
        if job.fixture_state == "completed":
            return AdapterResult(
                job.info["fixture"], cost_micro=job.info.get("cost", 0)
            )
        return failed("cancelled")


def pending(ref):
    return AdapterResult(state="pending", provider_ref=ref)


def failed(reason=None):
    return AdapterResult(state="failed", payload={"error": reason} if reason else None)


def parse_gates(params):
    gates = []
    for line in params["gates"]:
        op, *args = line.lower().split()
        operands = [int(arg) for arg in args]
        if (
            op not in {"x", "h", "z", "cx"}
            or len(set(operands)) != (2 if op == "cx" else 1)
            or len(set(operands)) != len(operands)
            or any(i < 0 or i >= params["qubits"] for i in operands)
        ):
            raise Rejected("invalid_circuit")
        gates.append((op, operands))
    return gates


def fixture_counts(qubits, gates, shots):
    """Evaluate the supported ideal gates and sample at deterministic quantiles."""
    amplitudes = [1.0] + [0.0] * ((1 << qubits) - 1)
    for gate, operands in gates:
        bit = 1 << operands[0]
        for index in range(len(amplitudes)):
            if gate == "z" and index & bit:
                amplitudes[index] *= -1
            if gate == "h" and not index & bit:
                a, b = amplitudes[index], amplitudes[index | bit]
                amplitudes[index], amplitudes[index | bit] = (
                    (a + b) / math.sqrt(2),
                    (a - b) / math.sqrt(2),
                )
            if gate == "x" and not index & bit:
                amplitudes[index], amplitudes[index | bit] = (
                    amplitudes[index | bit],
                    amplitudes[index],
                )
            if gate == "cx" and index & bit:
                target = 1 << operands[1]
                if not index & target:
                    amplitudes[index], amplitudes[index | target] = (
                        amplitudes[index | target],
                        amplitudes[index],
                    )
    counts = {}
    total = math.fsum(a * a for a in amplitudes)
    cumulative = 0.0
    allocated = 0
    for index, amplitude in enumerate(amplitudes):
        cumulative += amplitude * amplitude / total
        end = min(shots, math.floor(cumulative * shots + 0.5))
        if end > allocated:
            counts[format(index, f"0{qubits}b")] = end - allocated
        allocated = end
    return counts


def compile_ecl(params, _context=None):
    sample, blank, instrument = (
        params[key] for key in ("sample_id", "blank_id", "spectrophotometer_id")
    )
    if sample == blank or not all(
        re.fullmatch(r"id:[A-Za-z0-9]+", value) for value in (sample, blank, instrument)
    ):
        raise Rejected("invalid_sample_blank_or_instrument")
    if "wavelength_nm" in params:
        method = "AbsorbanceIntensity"
        wavelength = f"Wavelength -> {params['wavelength_nm']} Nanometer"
        span = [params["wavelength_nm"]]
    else:
        start, end = params["start_wavelength_nm"], params["end_wavelength_nm"]
        if start >= end:
            raise Rejected("invalid_wavelength_range")
        method = "AbsorbanceSpectroscopy"
        wavelength = f"Wavelength -> Span[{start} Nanometer, {end} Nanometer]"
        span = [start, end]
    replicates = params.get("replicates", 3)
    if not all(type(value) in (int, float) and 380 <= value <= 750 for value in span):
        raise Rejected("invalid_wavelength")
    if type(replicates) is not int or not 1 <= replicates <= 10:
        raise Rejected("invalid_replicate_count")
    args = (
        f'Object[Sample, "{sample}"], {wavelength}, BlankAbsorbance -> True, '
        f'Blanks -> Object[Sample, "{blank}"], '
        f'Instrument -> Object[Instrument, Spectrophotometer, "{instrument}"], '
        f"NumberOfReplicates -> {replicates}"
    )
    return {
        "provider": "Emerald Cloud Lab",
        "state": "quote_required",
        "method": method,
        "validation": f"ValidExperiment{method}Q[{args}]",
        "held_protocol": f"HoldComplete[Experiment{method}[{args}]]",
        "rfq": RFQ,
        "source": ECL_DOCS,
    }


def secret_object(secret):
    try:
        value = json.loads(secret)
    except ValueError as exc:
        raise Rejected("invalid_credential_configuration") from exc
    if not isinstance(value, dict):
        raise Rejected("invalid_credential_configuration")
    return value


def text_credential(value):
    return (
        isinstance(value, str)
        and bool(value.strip())
        and "\n" not in value
        and "\r" not in value
    )


def ibm_runtime(context):
    house = context.secret is None
    token = (
        context.secret
        if not house
        else os.getenv("TOORUS_IBM_TOKEN") or os.getenv("QISKIT_IBM_TOKEN")
    )
    instance = os.environ.get("QISKIT_IBM_RUNTIME_MCP_INSTANCE") or os.environ.get(
        "QISKIT_IBM_INSTANCE"
    )
    if token and token.lstrip().startswith("{"):
        values = secret_object(token)
        token, instance = values.get("token"), values.get("instance", instance)
    options = {"channel": "ibm_quantum_platform"}
    if text_credential(token):
        options["token"] = token
    elif house and token is None and os.getenv("TOORUS_IBM_HOUSE_ENABLED") == "1":
        account = Path.home() / ".qiskit" / "qiskit-ibm.json"
        if not account.is_file():
            raise Rejected("ibm_saved_account_missing")
        options = {"filename": str(account)}
    else:
        raise Rejected("ibm_token_and_instance_required")
    if instance is not None:
        if not text_credential(instance):
            raise Rejected("ibm_token_and_instance_required")
        options["instance"] = instance
    elif not house:
        raise Rejected("ibm_token_and_instance_required")
    try:
        from qiskit_ibm_runtime import QiskitRuntimeService
    except ImportError as exc:
        raise Rejected("qiskit_runtime_required") from exc
    service = QiskitRuntimeService(**options)
    if "filename" in options:
        instance = (service.active_account() or {}).get("instance") or instance
    return service, instance


def ibm_submit(params, context):
    service, instance = ibm_runtime(context)
    # The operator's zero-price route is limited to a verified Open Plan instance.
    if context.secret is None:
        instance = next(
            (
                row["crn"]
                for row in service.instances()
                if row.get("crn")
                and str(row.get("plan")).lower() == "open"
                and (instance in (None, "auto") or row["crn"] == instance)
            ),
            None,
        )
        if not instance:
            raise Rejected("ibm_open_plan_required")
    from qiskit import QuantumCircuit, transpile
    from qiskit_ibm_runtime import SamplerV2

    device = (
        service.backend(params["device"], instance=instance)
        if params.get("device")
        else service.least_busy(
            instance=instance,
            min_num_qubits=params["qubits"],
            simulator=False,
            operational=True,
        )
    )
    if (
        device.configuration().simulator
        or device.num_qubits < params["qubits"]
        or not device.status().operational
    ):
        raise Rejected("ibm_backend_unavailable")
    circuit = QuantumCircuit(params["qubits"])
    for op, operands in parse_gates(params):
        getattr(circuit, op)(*operands)
    circuit.measure_all()
    compiled = transpile(circuit, device, optimization_level=1, seed_transpiler=7)
    sampler = SamplerV2(
        mode=device, options={"environment": {"job_tags": [context.call_id]}}
    )
    job = sampler.run([compiled], shots=params["shots"])
    return Job(job.job_id(), {"request": params, "device": device.name})


def _quantum_summary(counts: dict[str, int], shots: int, qubits: int) -> dict:
    """Compact measurement summary so agents avoid dumping thousands of raw shots into context."""
    total = max(int(shots), 1)
    probs = [c / total for c in counts.values() if c > 0]
    entropy = -sum(p * math.log2(p) for p in probs)
    even = sum(c for b, c in counts.items() if b.count("1") % 2 == 0)
    parity = (2 * even - total) / total
    space = 1 << max(int(qubits), 0)
    uniform_p = 1.0 / space if space > 0 else 0.0
    observed_mass_diff = sum(abs((c / total) - uniform_p) for c in counts.values())
    unobserved_mass = max(space - len(counts), 0) * uniform_p
    tvd = 0.5 * (observed_mass_diff + unobserved_mass)
    top_counts = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:16]
    return {
        "shots": int(shots),
        "qubits": int(qubits),
        "unique_bitstrings": len(counts),
        "shannon_entropy_bits": round(entropy, 6),
        "parity_expectation": round(parity, 6),
        "tvd_from_uniform": round(tvd, 6),
        "top_counts": [{"bitstring": b, "count": c} for b, c in top_counts],
    }


def ibm_poll(job, context):
    service, _ = ibm_runtime(context)
    remote = service.job(job.ref)
    status = remote.status()
    if status in ("ERROR", "CANCELLED"):
        return failed()
    if status != "DONE":
        return pending(job.ref)
    bits = remote.result()[0].data.meas.get_bitstrings()
    request = job.info["request"]
    if len(bits) != request["shots"] or any(
        not re.fullmatch(f"[01]{{{request['qubits']}}}", bit) for bit in bits
    ):
        raise ValueError("IBM job measurements differ from the requested dimensions.")
    if remote.backend().name != job.info["device"]:
        raise ValueError("IBM job backend differs from submission.")
    counts = dict(Counter(bits))
    raw_digest = sha256(("\n".join(bits) + "\n").encode()).hexdigest()
    summary = _quantum_summary(counts, request["shots"], request["qubits"])
    receipt = build_receipt(
        endpoint_id="ibm.quantum.run",
        claim_scope="hardware_qpu_measurement",
        inputs=request,
        outputs=summary,
        evidence_kind="instrument",
        claim_boundary={
            "verified": f"Physical SamplerV2 execution on IBM QPU {job.info['device']} ({request['qubits']} qubits, {request['shots']} shots, raw_sha256={raw_digest}).",
            "unverified": "Fault-tolerant error-corrected expectation without readout/gate error mitigation.",
        },
        provider_refs=[
            {
                "name": "IBM Quantum Runtime",
                "url": "https://quantum.cloud.ibm.com/",
                "job_id": job.ref,
                "device": job.info["device"],
                "raw_sha256": raw_digest,
            }
        ],
        negative_controls=[
            {
                "name": "shot_count_exact_match",
                "passed": len(bits) == request["shots"],
                "detail": f"Received {len(bits)}/{request['shots']} shots.",
            },
            {
                "name": "backend_identity_match",
                "passed": remote.backend().name == job.info["device"],
                "detail": f"Backend {remote.backend().name} matched submitted {job.info['device']}.",
            },
        ],
    )
    return AdapterResult(
        {
            "provider": "IBM Quantum",
            "request": request,
            "provider_job_id": job.ref,
            "device": job.info["device"],
            "raw_shots": bits,
            "counts": counts,
            "summary": summary,
            "bit_order": "highest classical bit first",
            "raw_sha256": raw_digest,
            "empirical_receipt": receipt,
        },
        cost_micro=0,
    )


def ibm_cancel(job, context):
    service, _ = ibm_runtime(context)
    service.job(job.ref).cancel()
    return ibm_poll(job, context)


@lru_cache(maxsize=1)
def rigetti_tariff(_minute):
    response = httpx.get(AWS_TARIFF, timeout=15)
    response.raise_for_status()
    sheet = response.json()
    amounts = {}
    for sku, product in sheet["products"].items():
        attrs = product["attributes"]
        if attrs.get("devicename") != "Cepheus-1-108Q" or attrs.get(
            "operation"
        ) not in {"Task", "CompleteTask"}:
            continue
        for term in sheet["terms"]["OnDemand"][sku].values():
            for dimension in term["priceDimensions"].values():
                unit = dimension["unit"]
                if (
                    unit in amounts
                    or dimension["beginRange"] != "0"
                    or dimension["endRange"] != "Inf"
                ):
                    raise ValueError("Unrecognized Rigetti tariff.")
                scaled = Decimal(dimension["pricePerUnit"]["USD"]) * 1_000_000
                if (
                    not scaled.is_finite()
                    or scaled < 0
                    or scaled != scaled.to_integral_value()
                ):
                    raise ValueError(
                        "Rigetti tariff cannot be represented in micro-USD."
                    )
                amounts[unit] = int(scaled)
    return amounts["Quantum-Task"], amounts["Quantum-Shot"]


def braket_config(context):
    executable = shutil.which("aws")
    env = {**os.environ, "AWS_MAX_ATTEMPTS": "1", "AWS_PAGER": ""}
    bucket = os.environ.get("OO_BRAKET_BUCKET")
    if context.secret:
        values = secret_object(context.secret)
        required = {
            "AWS_ACCESS_KEY_ID": "access_key_id",
            "AWS_SECRET_ACCESS_KEY": "secret_access_key",
        }
        if not all(text_credential(values.get(key)) for key in required.values()):
            raise Rejected("invalid_aws_credentials")
        env.pop("AWS_PROFILE", None)
        env.pop("AWS_DEFAULT_PROFILE", None)
        env.pop("AWS_SESSION_TOKEN", None)
        env.update({variable: values[key] for variable, key in required.items()})
        if text_credential(values.get("session_token")):
            env["AWS_SESSION_TOKEN"] = values["session_token"]
        bucket = values.get("bucket")
    if (
        not executable
        or not isinstance(bucket, str)
        or not re.fullmatch(r"amazon-braket-[a-z0-9][a-z0-9-]{0,47}", bucket)
    ):
        raise Rejected("aws_cli_and_braket_bucket_required")
    return executable, env, bucket


def aws(config, *args):
    executable, env, _bucket = config
    result = subprocess.run(
        [
            executable,
            *args,
            "--region",
            "us-west-1",
            "--no-cli-pager",
            "--output",
            "json",
        ],
        env=env,
        capture_output=True,
        timeout=35,
        check=False,
    )
    if result.returncode:
        if re.search(
            rb"\((?:AccessDenied(?:Exception)?|UnrecognizedClientException|ExpiredTokenException|ValidationException|ResourceNotFoundException|ServiceQuotaExceededException)\)",
            result.stderr,
        ):
            raise Rejected("aws_request_rejected")
        raise RuntimeError("AWS did not confirm the request.")
    return result.stdout


def braket_submit(params, context):
    config = braket_config(context)
    bucket = config[2]
    shots, qubits = params["shots"], params["qubits"]
    gates = parse_gates(params)
    try:
        per_task, per_shot = rigetti_tariff(int(monotonic() // 60))
        device = json.loads(
            aws(config, "braket", "get-device", "--device-arn", RIGETTI_ARN)
        )
        caps = json.loads(device["deviceCapabilities"])
        minimum, maximum = caps["service"]["shotsRange"]
        ops = caps["action"]["braket.ir.openqasm.program"]["supportedOperations"]
        supported = {op.lower() for op in ops}
    except (
        ValueError,
        KeyError,
        OSError,
        RuntimeError,
        subprocess.SubprocessError,
        httpx.HTTPError,
    ) as exc:
        raise Rejected("braket_pricing_or_device_unavailable") from exc
    cost = per_task + per_shot * shots
    if context.secret is None and cost > context.max_cost_micro:
        raise Rejected("braket_tariff_exceeds_reservation")
    if (
        device["deviceStatus"] != "ONLINE"
        or not minimum <= shots <= maximum
        or qubits > caps["paradigm"]["qubitCount"]
        or not {"cnot" if op == "cx" else op for op, _ in gates} <= supported
    ):
        raise Rejected("braket_device_cannot_run_circuit")
    program = ["OPENQASM 3.0;", f"qubit[{qubits}] q;", f"bit[{qubits}] c;"]
    for op, operands in gates:
        gate = "cnot" if op == "cx" else op
        program.append(gate + " " + ", ".join(f"q[{q}]" for q in operands) + ";")
    program.extend(f"c[{q}] = measure q[{q}];" for q in range(qubits))
    prefix = "toorus/" + context.call_id
    packet = {
        "clientToken": context.call_id,
        "deviceArn": RIGETTI_ARN,
        "shots": shots,
        "outputS3Bucket": bucket,
        "outputS3KeyPrefix": prefix,
        "action": json.dumps(
            {
                "braketSchemaHeader": {
                    "name": "braket.ir.openqasm.program",
                    "version": "1",
                },
                "source": "\n".join(program),
                "inputs": {},
            }
        ),
    }
    result = json.loads(
        aws(
            config,
            "braket",
            "create-quantum-task",
            "--cli-input-json",
            json.dumps(packet),
        )
    )
    return Job(
        result["quantumTaskArn"],
        {
            "bucket": bucket,
            "prefix": prefix,
            "shots": shots,
            "qubits": qubits,
            "cost": cost,
        },
    )


def braket_poll(job, context):
    config = braket_config(context)
    task = json.loads(
        aws(config, "braket", "get-quantum-task", "--quantum-task-arn", job.ref)
    )
    status = task["status"]
    if status in ("FAILED", "CANCELLED"):
        return failed()
    if status != "COMPLETED":
        return pending(job.ref)
    folder = task["outputS3Directory"].rstrip("/")
    bucket, prefix = job.info["bucket"], job.info["prefix"]
    if (
        task["outputS3Bucket"] != bucket
        or not folder.startswith(prefix + "/")
        or not re.fullmatch(r"[A-Za-z0-9_/-]+", folder)
    ):
        raise ValueError("Unexpected Braket artifact location.")
    key = folder + "/results.json"
    raw = aws(config, "s3", "cp", f"s3://{bucket}/{key}", "-", "--only-show-errors")
    data = json.loads(raw)
    metadata, readings, qubits = (
        data["taskMetadata"],
        data["measurements"],
        data["measuredQubits"],
    )
    if (
        metadata["id"] != job.ref
        or metadata["deviceId"] != RIGETTI_ARN
        or sorted(qubits) != list(range(job.info["qubits"]))
        or len(readings) != job.info["shots"]
        or any(
            len(row) != len(qubits)
            or any(type(bit) is not int or bit not in (0, 1) for bit in row)
            for row in readings
        )
    ):
        raise ValueError("Braket artifact does not match the hardware job.")
    counts = dict(Counter("".join(map(str, row)) for row in readings))
    raw_digest = sha256(raw).hexdigest()
    summary = _quantum_summary(counts, job.info["shots"], job.info["qubits"])
    cost_micro = 0 if context.secret else job.info["cost"]
    receipt = build_receipt(
        endpoint_id="braket.rigetti.run",
        claim_scope="hardware_qpu_measurement",
        inputs={"qubits": job.info["qubits"], "shots": job.info["shots"], "device": RIGETTI_ARN},
        outputs=summary,
        evidence_kind="instrument",
        claim_boundary={
            "verified": f"Physical AWS Braket QPU execution on {RIGETTI_ARN} ({job.info['qubits']} qubits, {job.info['shots']} shots, raw_sha256={raw_digest}).",
            "unverified": "Fault-tolerant expectation value without hardware noise characterization.",
        },
        provider_refs=[
            {
                "name": "AWS Braket",
                "url": f"s3://{bucket}/{key}",
                "job_id": job.ref,
                "device": RIGETTI_ARN,
                "raw_sha256": raw_digest,
            }
        ],
        negative_controls=[
            {
                "name": "task_arn_and_device_match",
                "passed": metadata["id"] == job.ref and metadata["deviceId"] == RIGETTI_ARN,
                "detail": f"Verified ARN {job.ref} on {RIGETTI_ARN}.",
            },
            {
                "name": "shot_and_qubit_dimensions_match",
                "passed": len(readings) == job.info["shots"] and sorted(qubits) == list(range(job.info["qubits"])),
                "detail": f"Verified {len(readings)} shots over {len(qubits)} qubits.",
            },
        ],
    )
    return AdapterResult(
        {
            "provider": "AWS Braket",
            "provider_job_id": job.ref,
            "device": RIGETTI_ARN,
            "measurements": readings,
            "measured_qubits": qubits,
            "counts": counts,
            "summary": summary,
            "raw_sha256": raw_digest,
            "s3_key": key,
            "provider_price_micro": job.info["cost"],
            "empirical_receipt": receipt,
        },
        cost_micro=cost_micro,
    )


def braket_cancel(job, context):
    aws(
        braket_config(context),
        "braket",
        "cancel-quantum-task",
        "--quantum-task-arn",
        job.ref,
        "--client-token",
        context.call_id,
    )
    return braket_poll(job, context)


def lco_credentials(context):
    module = provider("lco_orders")
    if context.secret is None:
        if not module._config():
            raise Rejected("lco_operator_allocation_required")
        return {}
    values = (
        secret_object(context.secret)
        if context.secret.lstrip().startswith("{")
        else {"observe_token": context.secret, "archive_token": context.secret}
    )
    proposal = values.get("proposal", os.environ.get("TOORUS_LCO_PROPOSAL", ""))
    observe, archive = values.get("observe_token"), values.get("archive_token")
    if (
        not isinstance(proposal, str)
        or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", proposal)
        or not text_credential(observe)
        or not text_credential(archive)
    ):
        raise Rejected("lco_proposal_and_tokens_required")
    return {
        "TOORUS_LCO_PRICE_CENTS": "0",
        "TOORUS_LCO_TERMS_APPROVED": "1",
        "TOORUS_LCO_PROPOSAL": proposal,
        "TOORUS_LCO_OBSERVE_TOKEN": observe,
        "TOORUS_LCO_ARCHIVE_TOKEN": archive,
    }


def lco_submit(params, context):
    module = provider("lco_orders")
    with provider_env(lco_credentials(context)):
        config = module._config()
        if config is None or config[1] * 10_000 > context.max_cost_micro:
            raise Rejected("lco_price_or_allocation_unavailable")
        try:
            handle = module.submit(params, context.call_id)
        except module.SubmissionRejected as exc:
            raise Rejected("lco_request_rejected") from exc
    return Job(
        str(handle["group_id"]),
        {"request": params, "handle": handle, "cost": config[1] * 10_000},
    )


def lco_poll(job, context):
    with provider_env(lco_credentials(context)):
        result = provider("lco_orders").poll(
            job.info["request"], context.call_id, job.info["handle"]
        )
    if result["state"] == "failed":
        return failed()
    if result["state"] == "completed":
        payload = dict(result["result"]) if isinstance(result.get("result"), dict) else {"result": result.get("result")}
        payload["empirical_receipt"] = build_receipt(
            endpoint_id="lco.telescope.observe",
            claim_scope="robotic_telescope_observation",
            inputs=job.info["request"],
            outputs={
                "group_id": job.ref,
                "frame_count": len(payload.get("frames", [])) if isinstance(payload.get("frames"), list) else None,
            },
            evidence_kind="instrument",
            claim_boundary={
                "verified": f"Robotic optical telescope observation completed on Las Cumbres Observatory (group_id={job.ref}).",
                "unverified": "Astrophysical classification without photometric/spectroscopic reduction.",
            },
            provider_refs=[
                {
                    "name": "Las Cumbres Observatory",
                    "url": "https://observe.lco.global/",
                    "group_id": job.ref,
                }
            ],
            negative_controls=[
                {
                    "name": "lco_group_completed",
                    "passed": True,
                    "detail": f"LCO request group {job.ref} reached COMPLETED state.",
                }
            ],
        )
        return AdapterResult(payload, cost_micro=job.info["cost"])
    return pending(job.ref)


def lco_cancel(job, context):
    module = provider("lco_orders")
    with provider_env(lco_credentials(context)):
        token = module.os.environ["TOORUS_LCO_OBSERVE_TOKEN"]
        response = httpx.post(
            f"https://{module.OBSERVE}{module.GROUPS}{int(job.ref)}/cancel/",
            headers={"Authorization": "Token " + token},
            timeout=25,
        )
        response.raise_for_status()
        outcome = response.json()
    if outcome.get("id") == int(job.ref) and outcome.get("state") == "CANCELED":
        return failed()
    return pending(job.ref)


def skyfi_request(method, path, context, **kwargs):
    key = context.secret or os.environ.get("TOORUS_SKYFI_API_KEY")
    if not text_credential(key):
        raise Rejected("skyfi_api_key_required")
    response = httpx.request(
        method,
        SKYFI + path,
        headers={"X-Skyfi-Api-Key": key},
        timeout=25,
        follow_redirects=False,
        **kwargs,
    )
    if response.status_code in (400, 401, 402, 403, 422):
        raise Rejected("skyfi_request_rejected")
    response.raise_for_status()
    return response.json()


def skyfi_submit(params, context):
    aliases = {
        "window_start": "windowStart",
        "window_end": "windowEnd",
        "product_type": "productType",
        "required_provider": "requiredProvider",
        "option_id": "optionId",
    }
    request = {
        aliases.get(key, key): value
        for key, value in params.items()
        if key != "max_provider_cost_micro"
    }
    request.update(
        orderLabel=context.call_id, metadata={"toorus_call_id": context.call_id}
    )
    try:
        estimate = skyfi_request(
            "POST", "/order-tasking/validate", context, json=request
        )
    except (ValueError, httpx.HTTPError) as exc:
        raise Rejected("skyfi_validation_unavailable_or_rejected") from exc
    cents = estimate.get("estimatedCostCents")
    supplier = estimate.get("provider")
    if type(cents) is not int or cents < 0 or not text_credential(supplier):
        raise Rejected("skyfi_missing_price_or_provider")
    cost = cents * 10_000
    if cost > params["max_provider_cost_micro"] or (
        context.secret is None and cost > context.max_cost_micro
    ):
        raise Rejected("skyfi_estimate_exceeds_budget")
    request["requiredProvider"] = supplier
    result = skyfi_request("POST", "/order-tasking", context, json=request)
    charged_cents = result["orderCost"]
    if type(charged_cents) is not int or not 0 <= charged_cents <= cents:
        raise ValueError("SkyFi order charge differs from the validated estimate.")
    ref = result["id"]
    if not isinstance(ref, str) or not re.fullmatch(r"[a-fA-F0-9-]{36}", ref):
        raise ValueError("Missing SkyFi order identifier.")
    return Job(ref, {"cost": charged_cents * 10_000})


def skyfi_poll(job, context):
    result = skyfi_request("GET", "/orders/" + job.ref, context)
    if result.get("id") != job.ref:
        raise ValueError("Unexpected SkyFi order identity.")
    status = result["status"]
    if status in (
        "PAYMENT_FAILED",
        "PLATFORM_FAILED",
        "PROVIDER_FAILED",
        "PROCESSING_FAILED",
    ):
        return failed()
    if status != "DELIVERY_COMPLETED":
        return pending(job.ref)
    return AdapterResult(
        {
            "provider": "SkyFi",
            "provider_job_id": job.ref,
            "status": status,
            "delivery_api": SKYFI + "/orders/" + job.ref,
            "provider_price_micro": job.info["cost"],
        },
        cost_micro=0 if context.secret else job.info["cost"],
    )


def supplier_search(params, context):
    token = context.secret or os.environ.get("SCIENTIST_API_TOKEN")
    if not text_credential(token):
        raise ValueError("Bind a Scientist.com bearer token.")
    with provider_env({"SCIENTIST_API_TOKEN": token}):
        result = invoke(
            provider("supplier_access").scientist_material_suppliers, **params
        )
    if result.get("status") != "ok":
        raise ValueError("Scientist.com supplier directory unavailable")
    return result


def coda_inventory(_params, context):
    token = context.secret or os.environ.get("CODA_API_TOKEN")
    if not text_credential(token):
        raise ValueError("Bind a Coda API token.")
    with provider_env({"CODA_API_TOKEN": token}):
        return invoke(provider("upstream").upstream_quantum_devices, provider="coda")


def skywatch_schema(operation):
    schema = provider("upstream").read_catalogue()["skywatch"][operation]
    area = ["location_query", "coordinates", "bbox"]
    rules = []
    if operation == "search_archive_imagery":
        area.append("geojson")
    else:
        # An explicit pricing option distinguishes estimates from archive
        # searches when both accept the same area and dates.
        rules.append(
            {
                "anyOf": [
                    {"required": [field]}
                    for field in ("tasking", "resolution", "interval")
                ]
            }
        )
    rules.append({"anyOf": [{"required": [field]} for field in area]})
    return {**schema, "allOf": rules}


def skywatch(operation):
    def acquire(params, _context):
        return invoke(provider("upstream").upstream_read, "skywatch", operation, params)

    return acquire


def mailin(params, _context):
    catalogue = json.loads((ROOT / "registry" / "supplier-direct.json").read_bytes())
    words = params.get("query", "").casefold().split()
    matches = [
        row
        for row in catalogue["products"]
        if all(word in json.dumps(row).casefold() for word in words)
    ]
    return {**catalogue, "products": matches[: params.get("limit", 15)]}


def xrd_quote(params, _context):
    service = params.get(
        "service_id", "measurlabs/powder-xrd-measurement-qualitative-analysis"
    )
    result = invoke(provider("supplier_access").live_material_offer, service)
    if result["status"] != "ok":
        raise ValueError("Measurlabs price unavailable.")
    return result


def inbox(params, _context):
    return AdapterResult(
        {
            "state": "quote_required",
            "rfq": RFQ,
            "suppliers_url": "/suppliers",
            "hint": "Run 'toorus rfq suppliers' to list valid supplier_id values, then 'toorus rfq create --supplier <SUPPLIER_ID> --data ...'.",
            "request": params,
        },
        cost_micro=0,
    )


def env_micro(name):
    cents = os.environ.get(name, "")
    return int(cents) * 10_000 if re.fullmatch(r"0|[1-9][0-9]{0,7}", cents) else 0


QUANTUM = {"ibm.quantum.run", "braket.rigetti.run"}
SUBMIT = {
    "ibm.quantum.run": ibm_submit,
    "braket.rigetti.run": braket_submit,
    "lco.telescope.observe": lco_submit,
    "skyfi.earth.task": skyfi_submit,
}
POLL = {
    "ibm.quantum.run": ibm_poll,
    "braket.rigetti.run": braket_poll,
    "lco.telescope.observe": lco_poll,
    "skyfi.earth.task": skyfi_poll,
}
CANCEL = {
    "ibm.quantum.run": ibm_cancel,
    "braket.rigetti.run": braket_cancel,
    "lco.telescope.observe": lco_cancel,
}
ECL = "ecl.protocol.compile"


class LabsAndHardware(ProviderAdapter):
    def __init__(self, operations, data_dir):
        super().__init__("labs_and_hardware", operations)
        self.jobs = Jobs(data_dir)

    def execute(
        self, endpoint_id: str, params: dict, context: ExecutionContext
    ) -> AdapterResult:
        if endpoint_id not in SUBMIT and endpoint_id != ECL:
            return super().execute(endpoint_id, params, context)
        params = provider_params(params)
        try:
            if endpoint_id in QUANTUM:
                parse_gates(params)
            if (
                endpoint_id == "ibm.quantum.run"
                and params.get("execute_live") is not True
            ):
                return AdapterResult(
                    {
                        "execution_mode": "dry_run",
                        "validated": True,
                        "qubits": params["qubits"],
                        "shots": params["shots"],
                    },
                    cost_micro=0,
                )
            ibm_live_free = (
                endpoint_id == "ibm.quantum.run"
                and os.getenv("TOORUS_IBM_HOUSE_ENABLED") == "1"
                and os.getenv("TOORUS_IBM_HOUSE_LIVE_FREE") == "1"
            )
            if context.billing_mode == "test" and not ibm_live_free:
                job = self._fixture(endpoint_id, params, context)
            elif endpoint_id == ECL:
                return AdapterResult(compile_ecl(params), cost_micro=0)
            elif context.billing_mode == "live" or ibm_live_free:
                job = SUBMIT[endpoint_id](params, context)
            else:
                raise Rejected("unsupported_billing_mode")
        except Rejected as exc:
            return failed(str(exc))
        self.jobs.save(context, job)
        return pending(job.ref)

    def _fixture(self, endpoint, params, context):
        if endpoint in QUANTUM:
            counts = fixture_counts(
                params["qubits"], parse_gates(params), params["shots"]
            )
            output = {"request": params, "counts": counts, "shots": params["shots"]}
        elif endpoint == "lco.telescope.observe":
            try:
                clean = provider("lco_orders")._parameters(params)
            except ValueError as exc:
                raise Rejected("invalid_lco_request") from exc
            output = {
                "request": clean,
                "frame": {"filter": clean["filter"], "synthetic": True},
            }
        elif endpoint == ECL:
            output = compile_ecl(params)
        else:
            output = {"request": params, "status": "DELIVERY_COMPLETED"}
        cost = 0
        if (
            endpoint == "braket.rigetti.run"
            and context.secret is None
            and os.getenv("TOORUS_TEST_RIGETTI_TARIFF") == "1"
        ):
            cost = TASK_MICRO + SHOT_MICRO * params["shots"]
        key = f"{context.org_id}\0{context.call_id}\0{endpoint}"
        ref = "test-" + sha256(key.encode()).hexdigest()[:32]
        return Job(
            ref,
            {
                "cost": cost,
                "fixture": {
                    **output,
                    "endpoint_id": endpoint,
                    "provider_job_id": ref,
                    "billing_mode": "test",
                    "simulated": True,
                    "evidence_kind": "simulation",
                },
            },
        )

    def poll(self, provider_ref: str, context: ExecutionContext) -> AdapterResult:
        ibm_live_free = (
            context.endpoint_id == "ibm.quantum.run"
            and os.getenv("TOORUS_IBM_HOUSE_ENABLED") == "1"
            and os.getenv("TOORUS_IBM_HOUSE_LIVE_FREE") == "1"
            and not provider_ref.startswith("test-")
        )
        if context.billing_mode == "test" and not ibm_live_free:
            return self.jobs.finish_fixture(context, provider_ref, "completed")
        return POLL[context.endpoint_id](self.jobs.get(context, provider_ref), context)

    def cancel(self, provider_ref: str, context: ExecutionContext) -> AdapterResult:
        ibm_live_free = (
            context.endpoint_id == "ibm.quantum.run"
            and os.getenv("TOORUS_IBM_HOUSE_ENABLED") == "1"
            and os.getenv("TOORUS_IBM_HOUSE_LIVE_FREE") == "1"
            and not provider_ref.startswith("test-")
        )
        if context.billing_mode == "test" and not ibm_live_free:
            return self.jobs.finish_fixture(context, provider_ref, "cancelled")
        job = self.jobs.get(context, provider_ref)
        cancel = CANCEL.get(context.endpoint_id)
        # SkyFi's API does not expose cancellation. Keep polling the original order.
        return cancel(job, context) if cancel else pending(job.ref)


def build_labs_and_hardware(data_dir: Path):
    operations = []

    def add(
        endpoint, supplier, capability, schema, description, handler=None, **metadata
    ):
        operations.append(
            (
                entry(endpoint, supplier, capability, schema, description, **metadata),
                handler,
            )
        )

    add(
        "ibm.quantum.run",
        "IBM Quantum",
        "quantum.run",
        obj(
            {
                **CIRCUIT,
                "device": string(100, pattern=r"^ibm_[a-z0-9_]+$"),
                "execute_live": {"type": "boolean"},
            },
            CIRCUIT_REQUIRED,
        ),
        "Validate an IBM circuit. Set execute_live=true on a live instance to submit a Sampler job with your key or an operator Open Plan instance.",
        kind="instrument",
        mode="metered",
        evidence="instrument",
        asynchronous=True,
        metadata={
            "operator_plan": "Open",
            "byok": True,
            "credential_env": "TOORUS_IBM_TOKEN",
            "saved_account_opt_in_env": "TOORUS_IBM_HOUSE_ENABLED",
            "live_approval_param": "execute_live",
            "instance_env": "QISKIT_IBM_INSTANCE",
            "byok_json_fields": ["token", "instance"],
            "live_dependency": "qiskit-ibm-runtime",
        },
    )
    add(
        "braket.rigetti.run",
        "AWS Braket Rigetti Cepheus-1-108Q",
        "quantum.run",
        obj(CIRCUIT, CIRCUIT_REQUIRED),
        "Run an OpenQASM circuit on Rigetti Cepheus-1-108Q when online. The last reported device status is PAUSED.",
        kind="instrument",
        mode="metered",
        evidence="instrument",
        asynchronous=True,
        price=TASK_MICRO + SHOT_MICRO * MAX_SHOTS,
        ttl=3600,
        metadata={
            "byok": True,
            "currency": "USD",
            "price_source": AWS_PRICE,
            "per_task_micro": TASK_MICRO,
            "per_shot_micro": SHOT_MICRO,
            "maximum_shots": MAX_SHOTS,
            "device_arn": RIGETTI_ARN,
            "device_status": "PAUSED",
            "qubits": 108,
            "byok_json_fields": ["access_key_id", "secret_access_key", "bucket"],
            "byok_optional_fields": ["session_token"],
            "operator_bucket_env": "OO_BRAKET_BUCKET",
            "live_dependency": "AWS CLI",
        },
    )
    add(
        "ibm.quantum.reference",
        "IBM Quantum",
        "quantum.reference",
        obj({"include_shots": {"type": "boolean"}}),
        "Verify and replay the recorded 256-shot IBM Kingston experiment.",
        public_read(read("measurement_plan", "replay_reference_quantum")),
        legacy="replay_reference_quantum",
        ttl=86_400,
    )
    add(
        "lco.telescope.observe",
        "Las Cumbres Observatory",
        "astro.exposure",
        obj(LCO_FIELDS, LCO_FIELDS),
        "Schedule one fresh LCO exposure and poll for its reduced FITS data.",
        kind="instrument",
        mode="metered",
        price=env_micro("TOORUS_LCO_PRICE_CENTS"),
        evidence="instrument",
        asynchronous=True,
        metadata={
            "byok": True,
            "price_source": "https://lco.global/observatory/sales/networktime/",
            "byok_json_fields": ["proposal", "observe_token", "archive_token"],
            "operator_price_env": "TOORUS_LCO_PRICE_CENTS",
        },
    )
    upstream = provider("upstream")
    for suffix, operation, description in (
        (
            "search",
            "search_archive_imagery",
            "Search public SkyWatch imagery offers for an area.",
        ),
        (
            "estimate",
            "calculate_pricing",
            "Estimate SkyWatch archive or tasking prices for an area.",
        ),
    ):
        add(
            "skywatch.earth." + suffix,
            "SkyWatch",
            "earth.satellite",
            skywatch_schema(operation),
            description,
            public_read(skywatch(operation)),
            ttl=300,
            evidence="archive" if suffix == "search" else "existing",
            metadata={"source": upstream.ENDPOINTS["skywatch"], "operation": operation},
        )
    skyfi_price = env_micro("TOORUS_SKYFI_MAX_PRICE_CENTS")
    add(
        "skyfi.earth.task",
        "SkyFi",
        "earth.satellite",
        obj(
            SKYFI_FIELDS,
            (
                "aoi",
                "window_start",
                "window_end",
                "product_type",
                "resolution",
                "max_provider_cost_micro",
            ),
        ),
        "Validate a SkyFi quote, then task a new satellite capture under the caller's provider budget.",
        kind="instrument",
        mode="metered" if skyfi_price else "byok",
        price=skyfi_price,
        evidence="instrument",
        asynchronous=True,
        metadata={
            "byok": True,
            "price_source": SKYFI + "/docs",
            "credential_env": "TOORUS_SKYFI_API_KEY",
        },
    )
    add(
        ECL,
        "Emerald Cloud Lab",
        "lab.absorbance",
        ECL_SCHEMA,
        "Compile a held visible-absorbance protocol for supplier validation and quote.",
        kind="lab_api",
        mode="quote",
        evidence="instrument",
        asynchronous=True,
        metadata={
            "rfq": RFQ,
            "preview_endpoint": "ecl.protocol.preview",
            "safety": {"decision": "require_approval"},
        },
    )
    add(
        "ecl.protocol.preview",
        "Emerald Cloud Lab",
        "lab.protocol",
        ECL_SCHEMA,
        "Preview a held visible-absorbance protocol for inclusion in an RFQ.",
        public_read(compile_ecl),
        kind="lab_api",
        evidence="model",
    )
    add(
        "measurlabs.xrd.quote",
        "Measurlabs",
        "materials.xrd",
        obj(
            {
                "service_id": choices(
                    "measurlabs/powder-xrd-measurement-qualitative-analysis",
                    "measurlabs/powder-xrd",
                    "measurlabs/gixrd-thin-film",
                    "measurlabs/synchrotron-powder-xrd-measurement-quantitative-analysis",
                )
            }
        ),
        "Read Measurlabs' live XRD price estimates and supplier quote terms.",
        public_read(xrd_quote),
        ttl=300,
        evidence="existing",
        metadata={"rfq": RFQ},
    )
    measurement_records = json.loads(
        (ROOT / "registry" / "measurements.json").read_bytes()
    )
    measurlabs_ids = [
        row["id"]
        for row in measurement_records["measurements"]
        if row["provider"] == "measurlabs"
    ]
    add(
        "measurlabs.live_offer",
        "Measurlabs",
        "materials.service_quote",
        obj({"service_id": choices(*measurlabs_ids)}, ("service_id",)),
        "Read live price estimates for a registered Measurlabs service.",
        public_read(xrd_quote),
        ttl=300,
        legacy="live_material_offer",
        evidence="existing",
        metadata={"rfq": RFQ},
    )
    methods = choices(*get_args(upstream.MaterialMethod))
    add(
        "scientist.suppliers.search",
        "Scientist.com",
        "lab.find",
        obj(
            {"method": methods, "page": integer(1, 1000), "limit": integer(1, 20)},
            ("method",),
        ),
        "Search Scientist.com's materials suppliers using a buyer or operator token.",
        public_read(supplier_search),
        evidence="existing",
        mode="metered" if os.environ.get("SCIENTIST_API_TOKEN") else "byok",
        legacy="scientist_material_suppliers",
        metadata={"credential_env": "SCIENTIST_API_TOKEN", "byok": True},
    )
    add(
        "physicalvalidation.labs.search",
        "Physical Validation",
        "lab.find",
        obj(
            {"method": methods, "limit": integer(1, 20), "cursor": string(2048)},
            ("method",),
        ),
        "Search the live Physical Validation materials service directory.",
        public_read(read("upstream", "upstream_material_labs")),
        legacy="upstream_material_labs",
        evidence="existing",
        ttl=300,
    )
    add(
        "coda.quantum.inventory",
        "Coda",
        "quantum.inventory",
        obj(),
        "Read the live Coda quantum device inventory with a buyer or operator token.",
        public_read(coda_inventory),
        evidence="existing",
        mode="metered" if os.environ.get("CODA_API_TOKEN") else "byok",
        metadata={"credential_env": "CODA_API_TOKEN", "byok": True},
    )
    add(
        "direct.mailin.catalog",
        "Direct mail-in suppliers",
        "specimen.order",
        obj({"query": string(200), "limit": integer(1, 50)}),
        "Find supplier checkout links for consumer soil, water and lead-testing kits.",
        public_read(mailin),
        ttl=86_400,
        metadata={"checkout": "supplier_product_url", "unattended": False},
    )
    add(
        "partner.inbox.rfq",
        "Toorus Supplier Portal",
        "specimen.order",
        obj(
            {
                "supplier_id": {
                    "anyOf": [
                        string(200, minimum=1),
                        {
                            "type": "array",
                            "items": string(200, minimum=1),
                            "minItems": 1,
                            "maxItems": 100,
                            "uniqueItems": True,
                        },
                    ]
                },
                "request": {"type": "object", "minProperties": 1},
            },
            ("supplier_id", "request"),
        ),
        "Request a binding quote and route the request to the selected supplier inbox.",
        inbox,
        kind="lab_inbox",
        mode="quote",
        evidence="instrument",
        metadata={
            "rfq": RFQ,
            "safety": {"decision": "allow", "screening": "supplier_request"},
        },
    )
    add(
        "stock_optics.catalog",
        "Toorus stocked optics",
        "lab.find",
        obj({"material": string(100)}),
        "List supported optics from the operator's stocked inventory.",
        public_read(read("stock_optics", "list_stocked_optics")),
        legacy="list_stocked_optics",
        evidence="existing",
    )
    return LabsAndHardware(operations, data_dir)
