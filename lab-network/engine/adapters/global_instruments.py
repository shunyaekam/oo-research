"""Physical instrument routes, provider handoffs and isolated test fixtures."""

import json
import math
import os
import re
from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from hmac import compare_digest
from html.parser import HTMLParser
from itertools import combinations, pairwise
from pathlib import Path
from statistics import median
from time import monotonic, time
from urllib.parse import urljoin, urlsplit
from uuid import NAMESPACE_URL, uuid5
from xml.etree import ElementTree

import httpx
from jsonschema import Draft202012Validator

from ..catalog import AdapterResult, ExecutionContext
from ..verify_receipt import build_receipt
from . import choices, entry, integer, obj, provider_params, string
from .labs_and_hardware import (
    AWS_PRICE,
    CIRCUIT,
    CIRCUIT_REQUIRED,
    RFQ,
    TASK_MICRO,
    Job,
    Jobs,
    Rejected,
    failed,
    fixture_counts,
    parse_gates,
    pending,
    secret_object,
    text_credential,
)

BRACKET_DOCS = (
    "https://docs.aws.amazon.com/braket/latest/developerguide/braket-devices.html"
)
IONQ = "https://api.ionq.co/v0.3/jobs"
DWAVE = "https://cloud.dwavesys.com/sapi/v2/problems/"
SATNOGS = "https://network.satnogs.org/api/"
ATLAS = "https://atlas.ripe.net/api/v2/"
UP42 = "https://api.up42.com/v2/orders"
UP42_PRODUCTS = "https://api.up42.com/v2/data-products"
UMBRA = "https://api.canopy.umbra.space/tasking/tasks"
PLANET = "https://api.planet.com/tasking/v2/orders/"
KIWI = "http://kiwisdr.com/public/"
KIWI_DIRECTORY_SCRIPT = "http://rx.linkfanel.net/kiwisdr_com.js"
MICRO = "https://mo-www.cfa.harvard.edu/cgi-bin/OWN/Own.pl"
STRATEOS = "https://secure.transcriptic.com/"
ILAB = "https://api.ilabsolutions.com"
SKYNET = "https://api.skynetgo.org/"
IQM = "https://cocos.resonance.meetiqm.com/"
QI = "https://api.quantum-inspire.com/"
UUID = string(36, pattern=r"^[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}$")
ID = string(128, pattern=r"^[a-zA-Z0-9_-]{1,128}$")
EMAIL = string(254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
DATE = string(35, pattern=r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z$")
BRACKET_TEST_FLAG = "TOORUS_TEST_BRAKET_TARIFF"
CONFIRMED = {"const": True}
TEXT = string(160, minimum=1)

# Mutations with an ambiguous outcome must retain the engine's reservation.
REJECTED_HTTP = {400, 401, 403, 404, 405, 413, 415, 422, 429}


def array(items, minimum, maximum):
    return {"type": "array", "items": items, "minItems": minimum, "maxItems": maximum}


def number(minimum, maximum):
    return {"type": "number", "minimum": minimum, "maximum": maximum}


def required(**fields):
    return obj(fields, fields)


def auth(context, scheme="Bearer", header="Authorization"):
    token = context.secret
    if (
        not text_credential(token)
        or not token.isascii()
        or any(c.isspace() for c in token)
    ):
        raise Rejected("provider_credential_required")
    return {header: f"{scheme} {token}" if scheme else token}


def config(context, fields):
    secret = context.secret
    if not secret:
        raise Rejected("provider_credential_required")
    values = secret_object(secret)
    if not all(
        text_credential(values.get(key)) and values[key].isascii() for key in fields
    ):
        raise Rejected("invalid_credential_configuration")
    return values


def identifier(value):
    if type(value) is int and value > 0:
        return str(value)
    if isinstance(value, str) and re.fullmatch(ID["pattern"], value):
        return value
    raise ValueError("Provider did not return a usable job ID.")


def check_window(params, start="window_start", end="window_end"):
    try:
        if datetime.fromisoformat(params[start]) < datetime.fromisoformat(params[end]):
            return
    except ValueError:
        pass
    raise Rejected("invalid_observation_window")


def scrub(value, credentials):
    """Keep connection credentials and Azure job SAS fields out of receipts."""
    if isinstance(value, dict):
        return {
            key: scrub(item, credentials)
            for key, item in value.items()
            if key.lower()
            not in {
                "token",
                "authorization",
                "apikey",
                "api_key",
                "inputdatauri",
                "outputdatauri",
                "containeruri",
            }
        }
    if isinstance(value, list):
        return [scrub(item, credentials) for item in value]
    if isinstance(value, str) and any(
        secret in value for secret in credentials if secret
    ):
        raise ValueError("Provider response included a credential.")
    return value


def settled(job, status, payload, *, success, failure, cost=0):
    if str(status).lower() in success:
        return AdapterResult(payload, cost_micro=cost)
    if str(status).lower() in failure:
        return failed("provider_job_failed")
    return pending(job.ref)


FAILED = {"failed", "canceled", "cancelled", "error", "rejected"}


@dataclass(frozen=True)
class LiveJob:
    submit: Callable[["GlobalInstrumentsAdapter", dict, ExecutionContext], Job]
    poll: Callable[["GlobalInstrumentsAdapter", Job, ExecutionContext], AdapterResult]
    cancel: (
        Callable[["GlobalInstrumentsAdapter", Job, ExecutionContext], AdapterResult]
        | None
    ) = None


class GlobalInstrumentsAdapter:
    id = "global_instruments"

    def __init__(self, data_dir=None, *, transport=None):
        self.jobs = Jobs(
            Path(
                data_dir
                if data_dir is not None
                else os.getenv("TOORUS_DATA_DIR", ".toorus")
            )
        )
        self.transport = transport
        self.entries, self.handlers = build_entries()

    def catalog_entries(self):
        return deepcopy(list(self.entries.values()))

    def request(self, method, url, *, submit=False, **kwargs):
        with httpx.Client(
            transport=self.transport,
            timeout=20,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            response = client.request(method, url, **kwargs)
        if submit and response.status_code in REJECTED_HTTP:
            raise Rejected("upstream_request_rejected")
        response.raise_for_status()
        return response

    def execute(self, endpoint_id, params, context):
        item = self.entries[endpoint_id]
        handler = self.handlers[endpoint_id]
        try:
            if context.endpoint_id != endpoint_id:
                raise Rejected("instrument_context_mismatch")
            if not Draft202012Validator(item["input_schema"]).is_valid(params):
                raise Rejected("invalid_instrument_input")
            params = provider_params(params)
            if item["mode"] == "quote":
                raise Rejected("quote_required")
            if item["metadata"]["live_status"] == "provider_handoff":
                raise Rejected("provider_handoff_required")
            if (
                endpoint_id in (AQUILA, FORTE)
                and params.get("execute_live") is not True
            ):
                braket_action(params, analog=endpoint_id == AQUILA)
                target, _, tariff, _ = BRAKET[endpoint_id]
                return AdapterResult(
                    {
                        "execution_mode": "dry_run",
                        "validated": True,
                        "device_arn": "arn:aws:braket:" + target,
                        "shots": params["shots"],
                        "estimated_cost_micro": TASK_MICRO + tariff * params["shots"],
                        "currency": "USD",
                    },
                    cost_micro=0,
                )
            if context.billing_mode == "test":
                return self.fixture(endpoint_id, params, context)
            if context.billing_mode != "live":
                raise Rejected("unsupported_billing_mode")
            if item["mode"] == "byok" and not text_credential(context.secret):
                raise Rejected("provider_credential_required")
            if handler is None:
                raise Rejected("live_integration_unavailable")
            if isinstance(handler, LiveJob):
                job = handler.submit(self, params, context)
                self.jobs.save(context, job)
                return pending(job.ref)
            return handler(self, params, context)
        except Rejected as exc:
            return failed(str(exc))

    def fixture(self, endpoint, params, context):
        if endpoint == AQUILA:
            braket_action(params, analog=True)
        fixture = {
            "endpoint_id": endpoint,
            "request": params,
            "simulated": True,
            "billing_mode": "test",
            "evidence_kind": "simulation",
        }
        if "async_descriptor" not in self.entries[endpoint]:
            return AdapterResult({**fixture, "results": []}, cost_micro=0)
        ref = (
            "test-"
            + sha256(
                f"{context.org_id}\0{context.call_id}\0{endpoint}".encode()
            ).hexdigest()[:32]
        )
        if endpoint == FORTE and params["qubits"] > 5:
            # The small ideal-state fixture allocates 2**qubits amplitudes.
            fixture["fixture_kind"] = "compiled_program"
            fixture["program"] = braket_action(params, analog=False)
        elif "gates" in params:
            fixture["counts"] = fixture_counts(
                params["qubits"], parse_gates(params), params["shots"]
            )
        if endpoint == "kiwisdr.spectrum.capture":
            center = params["freq_khz"]
            step = params["bandwidth_khz"] / 4
            fixture["spectrum"] = {
                "bins_khz_dbm": [
                    [center - step, -110],
                    [center, -85],
                    [center + step, -110],
                ],
                "peak_to_median_db": 25,
            }
        cost = 0
        if (
            endpoint in BRAKET
            and not context.secret
            and os.getenv(BRACKET_TEST_FLAG) == "1"
        ):
            cost = TASK_MICRO + BRAKET[endpoint][2] * params["shots"]
        fixture.update({"provider_job_id": ref, "status": "completed"})
        self.jobs.save(context, Job(ref, {"fixture": fixture, "cost": cost}))
        return pending(ref)

    def poll(self, provider_ref, context):
        if context.billing_mode == "test":
            return self.jobs.finish_fixture(context, provider_ref, "completed")
        job = self.jobs.get(context, provider_ref)
        return self.handlers[context.endpoint_id].poll(self, job, context)

    def cancel(self, provider_ref, context):
        if context.billing_mode == "test":
            return self.jobs.finish_fixture(context, provider_ref, "cancelled")
        job = self.jobs.get(context, provider_ref)
        cancel = self.handlers[context.endpoint_id].cancel
        return cancel(self, job, context) if cancel else pending(job.ref)


AQUILA = "braket.quera.run"
FORTE = "braket.ionq.run"
# Device, supported Toorus shot interval, and published USD tariff in micro-USD.
BRAKET = {
    FORTE: (
        "us-east-1::device/qpu/ionq/Forte-Enterprise-1",
        (100, 5000),
        80_000,
        "IonQ Forte Enterprise 1 trapped-ion",
    ),
    "braket.iqm.run": (
        "eu-north-1::device/qpu/iqm/Garnet",
        (1, 1024),
        1_450,
        "IQM Garnet superconducting",
    ),
    AQUILA: (
        "us-east-1::device/qpu/quera/Aquila",
        (1, 1000),
        10_000,
        "QuEra Aquila neutral-atom",
    ),
    "braket.aqt.run": (
        "eu-north-1::device/qpu/aqt/Ibex-Q1",
        (1, 2000),
        23_500,
        "AQT IBEX-Q1 trapped-ion",
    ),
}
POSITION = {
    "type": "array",
    "prefixItems": [number(-180, 180), number(-90, 90)],
    "minItems": 2,
    "items": False,
}
COORDINATE = array(number(-0.001, 0.001), 2, 2)
# SI units. Toorus uses a 4 us, global-drive-only subset of Aquila's capabilities.
AQUILA_LIMITS = {
    "number_sites_max": 256,
    "width_m": 7.5e-5,
    "height_m": 7.6e-5,
    "spacing_radial_min_m": 4e-6,
    "spacing_vertical_min_m": 4e-6,
    "position_resolution_m": 1e-8,
    "time_max_s": 4e-6,
    "time_resolution_s": 1e-9,
    "time_delta_min_s": 5e-8,
    "detuning_scope": "global",
    "shifting_field_supported": False,
}
AQUILA_FIELDS = {
    # Minimum and maximum, value resolution, maximum slew rate in SI units.
    "amplitude": (0, 15_800_000, 400, 4e14),
    "phase": (-99, 99, 5e-7, None),
    "detuning": (-125_000_000, 125_000_000, 0.2, 6e15),
}


def aquila_series(bounds):
    point = {
        "type": "array",
        "prefixItems": [number(0, AQUILA_LIMITS["time_max_s"]), number(*bounds[:2])],
        "minItems": 2,
        "items": False,
    }
    return array(point, 2, 1000)


DRIVE = required(
    sites=array(COORDINATE, 1, AQUILA_LIMITS["number_sites_max"]),
    filling=array(choices(0, 1), 1, AQUILA_LIMITS["number_sites_max"]),
    **{name: aquila_series(bounds) for name, bounds in AQUILA_FIELDS.items()},
)


def braket_client(context, service, region):
    try:
        import boto3
        from botocore.config import Config
    except ImportError as exc:
        raise Rejected("boto3_required") from exc
    options = {}
    if context.secret:
        values = config(context, ("access_key_id", "secret_access_key", "bucket"))
        options = {
            "aws_access_key_id": values["access_key_id"],
            "aws_secret_access_key": values["secret_access_key"],
            "aws_session_token": values.get("session_token"),
        }
    session = boto3.Session(region_name=region, **options)
    if session.get_credentials() is None:
        raise Rejected("aws_credentials_required")
    return session.client(
        service,
        config=Config(
            connect_timeout=5, read_timeout=25, retries={"total_max_attempts": 1}
        ),
    )


def aquila_action(drive):
    if len(drive["sites"]) != len(drive["filling"]) or not any(drive["filling"]):
        raise Rejected("invalid_atom_arrangement")
    # Decimal arithmetic keeps limits inclusive even for translated registers.
    limits = {
        key: Decimal(str(value))
        for key, value in AQUILA_LIMITS.items()
        if type(value) in (int, float)
    }
    sites = [tuple(Decimal(str(value)) for value in site) for site in drive["sites"]]
    if any(
        not coord.is_finite() or coord % limits["position_resolution_m"]
        for site in sites
        for coord in site
    ):
        raise Rejected("invalid_ahs_position_resolution")
    xs, ys = zip(*sites)
    if max(xs) - min(xs) > limits["width_m"] or max(ys) - min(ys) > limits["height_m"]:
        raise Rejected("invalid_ahs_bounding_box")
    if any(
        (ax - bx) ** 2 + (ay - by) ** 2 < limits["spacing_radial_min_m"] ** 2
        for (ax, ay), (bx, by) in combinations(sites, 2)
    ):
        raise Rejected("invalid_ahs_radial_spacing")
    if any(
        b - a < limits["spacing_vertical_min_m"] for a, b in pairwise(sorted(set(ys)))
    ):
        raise Rejected("invalid_ahs_vertical_spacing")

    fields = {}
    durations = set()
    for name, (_, _, resolution, slew) in AQUILA_FIELDS.items():
        times, values = zip(*drive[name])
        ts = [Decimal(str(value)) for value in times]
        vs = [Decimal(str(value)) for value in values]
        if (
            any(not t.is_finite() or t % limits["time_resolution_s"] for t in ts)
            or ts[0] != 0
            or any(b - a < limits["time_delta_min_s"] for a, b in pairwise(ts))
        ):
            raise Rejected("invalid_ahs_time_series")
        if any(not v.is_finite() or v % Decimal(str(resolution)) for v in vs):
            raise Rejected("invalid_ahs_field_resolution")
        if name == "amplitude" and (vs[0] or vs[-1]):
            raise Rejected("invalid_ahs_amplitude_endpoints")
        if slew is not None and any(
            abs(b - a) > Decimal(str(slew)) * (end - start)
            for (a, b), (start, end) in zip(pairwise(vs), pairwise(ts))
        ):
            raise Rejected("invalid_ahs_field_slew")
        durations.add(ts[-1])
        fields[name] = {
            "time_series": {"times": list(times), "values": list(values)},
            "pattern": "uniform",
        }
    if len(durations) != 1:
        raise Rejected("invalid_ahs_duration")
    return {
        "braketSchemaHeader": {"name": "braket.ir.ahs.program", "version": "1"},
        "setup": {
            "ahs_register": {"sites": drive["sites"], "filling": drive["filling"]}
        },
        "hamiltonian": {"drivingFields": [fields], "localDetuning": []},
    }


def braket_action(params, analog):
    if analog:
        return aquila_action(params["drive"])

    qubits = params["qubits"]
    lines = ["OPENQASM 3.0;", f"qubit[{qubits}] q;", f"bit[{qubits}] c;"]
    for gate, operands in parse_gates(params):
        if gate == "cx":
            gate = "cnot"
        lines.append(f"{gate} " + ", ".join(f"q[{i}]" for i in operands) + ";")
    lines.extend(f"c[{i}] = measure q[{i}];" for i in range(qubits))
    return {
        "braketSchemaHeader": {"name": "braket.ir.openqasm.program", "version": "1"},
        "source": "\n".join(lines),
        "inputs": {},
    }


def braket_submit(_adapter, params, context):
    target, _, tariff, _ = BRAKET[context.endpoint_id]
    action = braket_action(params, context.endpoint_id == AQUILA)
    region = target.split(":")[0]
    device = "arn:aws:braket:" + target
    shots = params["shots"]
    cost = TASK_MICRO + tariff * shots
    if not context.secret and cost > context.max_cost_micro:
        raise Rejected("braket_tariff_exceeds_reservation")
    bucket = (
        config(context, ("bucket",))["bucket"]
        if context.secret
        else os.getenv("OO_BRAKET_BUCKET", "")
    )
    if not re.fullmatch(r"amazon-braket-[a-z0-9][a-z0-9-]{0,47}", bucket):
        raise Rejected("braket_bucket_required")
    client = braket_client(context, "braket", region)
    from botocore.exceptions import BotoCoreError, ClientError

    try:
        selected = client.get_device(deviceArn=device)
        service = json.loads(selected["deviceCapabilities"])["service"]
        low, high = service["shotsRange"]
    except (BotoCoreError, ClientError, KeyError, ValueError) as exc:
        raise Rejected("braket_device_unavailable") from exc
    if selected["deviceStatus"] != "ONLINE" or not low <= shots <= high:
        raise Rejected("braket_device_cannot_run_task")
    device_cost = service.get("deviceCost", {})
    if not context.secret and (
        device_cost.get("unit") != "shot"
        or device_cost.get("price") != tariff / 1_000_000
    ):
        raise Rejected("braket_tariff_unverified")
    prefix = "toorus/" + context.call_id
    try:
        response = client.create_quantum_task(
            clientToken=context.call_id,
            deviceArn=device,
            shots=shots,
            outputS3Bucket=bucket,
            outputS3KeyPrefix=prefix,
            action=json.dumps(action, allow_nan=False),
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] in {
            "AccessDeniedException",
            "ValidationException",
            "ResourceNotFoundException",
            "ServiceQuotaExceededException",
        }:
            raise Rejected("aws_request_rejected") from exc
        raise
    return Job(
        response["quantumTaskArn"],
        {
            "bucket": bucket,
            "prefix": prefix,
            "region": region,
            "device": device,
            "shots": shots,
            "cost": 0 if context.secret else cost,
        },
    )


def braket_poll(_adapter, job, context):
    info = job.info
    client = braket_client(context, "braket", info["region"])
    task = client.get_quantum_task(quantumTaskArn=job.ref)
    if task["status"] != "COMPLETED":
        return settled(job, task["status"], None, success=set(), failure=FAILED)
    folder = task["outputS3Directory"].rstrip("/")
    if task["outputS3Bucket"] != info["bucket"] or not re.fullmatch(
        re.escape(info["prefix"]) + r"(?:/[a-zA-Z0-9_-]+)*", folder
    ):
        raise ValueError("Unexpected Braket output location.")
    s3 = braket_client(context, "s3", info["region"])
    stream = s3.get_object(Bucket=info["bucket"], Key=folder + "/results.json")["Body"]
    try:
        raw = stream.read(32 * 1024 * 1024 + 1)
    finally:
        stream.close()
    if len(raw) > 32 * 1024 * 1024:
        raise ValueError("Braket result exceeds size limit.")
    data = json.loads(raw)
    meta = data["taskMetadata"]
    if (meta["id"], meta["deviceId"], meta["shots"]) != (
        job.ref,
        info["device"],
        info["shots"],
    ):
        raise ValueError("Braket artifact did not match the submitted task.")
    return AdapterResult(raw_json=raw, cost_micro=info["cost"])


def braket_cancel(adapter, job, context):
    client = braket_client(context, "braket", job.info["region"])
    client.cancel_quantum_task(quantumTaskArn=job.ref, clientToken=context.call_id)
    return braket_poll(adapter, job, context)


def ionq_submit(adapter, params, context):
    headers = auth(context, "apiKey")
    gates = [
        {"gate": "cnot", "control": operands[0], "target": operands[1]}
        if op == "cx"
        else {"gate": op, "target": operands[0]}
        for op, operands in parse_gates(params)
    ]
    packet = {
        "target": params["target"],
        "shots": params["shots"],
        "name": context.call_id,
        "input": {
            "format": "ionq.circuit.v0",
            "gateset": "qis",
            "qubits": params["qubits"],
            "circuit": gates,
        },
    }
    data = adapter.request(
        "POST", IONQ, submit=True, headers=headers, json=packet
    ).json()
    return Job(identifier(data["id"]), {})


def ionq_poll(adapter, job, context):
    headers = auth(context, "apiKey")
    url = f"{IONQ}/{job.ref}"
    data = adapter.request("GET", url, headers=headers).json()
    if data["status"] == "completed":
        raw = adapter.request("GET", url + "/results", headers=headers)
        return AdapterResult(raw_json=raw.content, cost_micro=0)
    return settled(job, data["status"], None, success=set(), failure=FAILED)


def ionq_cancel(adapter, job, context):
    adapter.request(
        "PUT", f"{IONQ}/{job.ref}/status/cancel", headers=auth(context, "apiKey")
    )
    return ionq_poll(adapter, job, context)


def dwave_headers(context, resource):
    return {
        **auth(context, "", "X-Auth-Token"),
        "Accept": f"application/vnd.dwave.sapi.{resource}+json; version=3.0.0",
    }


def dwave_submit(adapter, params, context):
    headers = dwave_headers(context, "problems")
    solver = params["solver"]
    base = DWAVE.removesuffix("problems/")
    definition = adapter.request(
        "GET",
        base + "solvers/remote/" + solver,
        headers=dwave_headers(context, "solver-definition"),
        submit=True,
    ).json()
    identity = definition["identity"]
    if (
        definition["properties"]["category"] != "qpu"
        or params["problem_type"]
        not in definition["properties"]["supported_problem_types"]
        or identity["name"] != solver
        or not identity["version"]["graph_id"]
    ):
        raise Rejected("dwave_qpu_required")
    # QP encodes coefficients in solver-provided qubit and coupler order.
    from base64 import b64encode
    from struct import pack

    linear = dict(params["linear"])
    quadratic = {tuple(sorted((a, b))): value for a, b, value in params["quadratic"]}
    qubits = definition["properties"]["qubits"]
    couplers = definition["properties"]["couplers"]
    active = set(linear) | {q for pair in quadratic for q in pair}
    if (
        len(linear) != len(params["linear"])
        or len(quadratic) != len(params["quadratic"])
        or not active <= set(qubits)
        or not quadratic.keys() <= {tuple(sorted(edge)) for edge in couplers}
    ):
        raise Rejected("invalid_dwave_topology")
    lin = [linear.get(q, 0) if q in active else math.nan for q in qubits]
    quad = [
        quadratic.get(tuple(sorted((a, b))), 0)
        for a, b in couplers
        if a in active and b in active
    ]
    packet = {
        "solver": identity,
        "type": params["problem_type"],
        "data": {
            "format": "qp",
            "lin": b64encode(pack(f"<{len(lin)}d", *lin)).decode(),
            "quad": b64encode(pack(f"<{len(quad)}d", *quad)).decode(),
            "offset": 0,
        },
        "params": {"num_reads": params["num_reads"]},
        "label": context.call_id,
    }
    (response,) = adapter.request(
        "POST", DWAVE, submit=True, headers=headers, json=[packet]
    ).json()
    if response.get("error_code") in REJECTED_HTTP:
        raise Rejected("dwave_problem_rejected")
    return Job(identifier(response["id"]), {})


def dwave_poll(adapter, job, context):
    raw = adapter.request(
        "GET", DWAVE + job.ref, headers=dwave_headers(context, "problem")
    )
    data = raw.json()
    if data["status"] == "COMPLETED":
        if "answer" not in data:
            raw = adapter.request(
                "GET",
                f"{DWAVE}{job.ref}/answer",
                headers=dwave_headers(context, "problem-answer"),
            )
        if not raw.json().get("answer"):
            raise ValueError("D-Wave did not return its answer.")
        return AdapterResult(raw_json=raw.content, cost_micro=0)
    return settled(job, data["status"], None, success=set(), failure=FAILED)


def dwave_cancel(adapter, job, context):
    adapter.request(
        "DELETE", DWAVE + job.ref, headers=dwave_headers(context, "problem")
    )
    return dwave_poll(adapter, job, context)


def public_list(url):
    def read(adapter, params, _context):
        response = adapter.request("GET", url, params=params)
        data = response.json()
        if not isinstance(data, (list, dict)):
            raise TypeError("Unexpected provider list.")
        return AdapterResult(raw_json=response.content, cost_micro=0)

    return read


def atlas_submit(adapter, params, context):
    headers = auth(context, "Key")
    measurement = {
        "type": params["type"],
        "af": 4,
        "target": params["target"],
        "description": context.call_id,
    }
    if params["type"] == "dns":
        measurement.update(
            query_argument="ripe.net.", query_class="IN", query_type="SOA"
        )
    scopes = {
        "type": "area",
        "value": params.get("area", "WW"),
        "requested": params["probes"],
    }
    response = adapter.request(
        "POST",
        ATLAS + "measurements/",
        headers=headers,
        submit=True,
        json={"definitions": [measurement], "probes": [scopes], "is_oneoff": True},
    ).json()
    (reference,) = response["measurements"]
    return Job(identifier(reference), {})


def atlas_poll(adapter, job, context):
    url = f"{ATLAS}measurements/{job.ref}/"
    headers = auth(context, "Key")
    data = adapter.request("GET", url, headers=headers).json()
    status = data["status"]["id"]
    if status in {5, 6, 7}:
        return failed("atlas_measurement_failed")
    if status not in {4, 8}:
        return pending(job.ref)
    result = adapter.request("GET", url + "results/", headers=headers)
    if not result.json():
        return failed("atlas_measurement_has_no_results")
    return AdapterResult(raw_json=result.content, cost_micro=0)


def atlas_cancel(adapter, job, context):
    response = adapter.request(
        "DELETE", f"{ATLAS}measurements/{job.ref}/", headers=auth(context, "Key")
    )
    return (
        failed("cancelled")
        if response.status_code == 204
        else atlas_poll(adapter, job, context)
    )


def satnogs_submit(adapter, params, context):
    headers = auth(context, "Token")
    check_window(params, "start", "end")
    packet = {
        key: params[key]
        for key in (
            "ground_station",
            "transmitter_uuid",
            "start",
            "end",
            "center_frequency",
        )
    }
    response = adapter.request(
        "POST", SATNOGS + "observations/", submit=True, headers=headers, json=packet
    ).json()
    if isinstance(response, list):
        (response,) = response
    return Job(identifier(response["id"]), {})


def satnogs_poll(adapter, job, context):
    response = adapter.request(
        "GET", f"{SATNOGS}observations/{job.ref}/", headers=auth(context, "Token")
    )
    data = response.json()
    if data.get("status") in {"failed", "cancelled"}:
        return failed("observation_failed")
    if data.get("waterfall") or data.get("demoddata") or data.get("payload"):
        return AdapterResult(raw_json=response.content, cost_micro=0)
    return pending(job.ref)


def skynet_submit(adapter, params, context):
    headers = auth(context)
    target = {
        "name": params["target"],
        "position": {
            "positionType": "fixed",
            "coordinates": {
                "coordinateType": "equatorial",
                "raDeg": params["ra_deg"],
                "decDeg": params["dec_deg"],
            },
        },
    }
    if "duration_seconds" in params:
        configuration = {"radioTrackingConfiguration": {}}
        request = {
            "requestType": "radio_tracking",
            "durationSec": params["duration_seconds"],
        }
    else:
        configuration = {
            "opticalImagingConfiguration": {
                "trackingMode": "sidereal",
                "ditherStrategy": "none",
                "temporalOffsetSec": 0,
                "maxTiles": 1,
                "tileOverlap": 0,
            }
        }
        request = {
            "requestType": "optical_imaging",
            "filterSpecifierIds": [params["filter_id"]],
            "exposureTimeSec": params["exposure_seconds"],
        }
    packet = {
        "name": context.call_id,
        "target": target,
        **configuration,
        "requests": [{**request, "order": 0, "sampleCount": 1}],
        "observingGrantUids": [params["grant_id"]],
        "instrumentMode": "include",
        "instrumentUids": [params["instrument_id"]],
    }
    location = SKYNET + f"v1/{params['owner_type']}/{params['owner']}/observations"
    response = adapter.request(
        "POST", location, submit=True, headers=headers, json=packet
    ).json()
    return Job(identifier(response["uid"]), {})


def skynet_poll(adapter, job, context):
    headers = auth(context)
    url = SKYNET + f"v1/observations/{job.ref}"
    data = adapter.request("GET", url, headers=headers).json()
    if data["status"] == "completed":
        assets = adapter.request("GET", url + "/assets", headers=headers).json()
        return AdapterResult(
            {"observation_id": job.ref, "assets": assets}, cost_micro=0
        )
    return settled(job, data["status"], None, success=set(), failure=FAILED)


def skynet_cancel(adapter, job, context):
    adapter.request(
        "PATCH",
        SKYNET + f"v1/observations/{job.ref}",
        headers=auth(context),
        json={"status": "canceled"},
    )
    return skynet_poll(adapter, job, context)


def up42_submit(adapter, params, context):
    headers = auth(context)
    check_window(params)
    ring = params["ring"]
    if ring[0] != ring[-1] or len({tuple(position) for position in ring}) < 3:
        raise Rejected("invalid_geojson_ring")
    products = adapter.request(
        "GET",
        UP42_PRODUCTS,
        params={"dataProductId": params["data_product_id"]},
        headers=headers,
        submit=True,
    ).json()["content"]
    if not any(
        product["id"].lower() == params["data_product_id"].lower()
        and product["collection"]["type"] == "TASKING"
        for product in products
    ):
        raise Rejected("up42_quoted_tasking_product_required")
    geometry = {"type": "Polygon", "coordinates": [ring]}
    packet = {
        "dataProduct": params["data_product_id"],
        "displayName": context.call_id,
        "featureCollection": {
            "type": "FeatureCollection",
            "features": [{"type": "Feature", "geometry": geometry, "properties": {}}],
        },
        "params": {
            "acquisitionStart": params["window_start"],
            "acquisitionEnd": params["window_end"],
        },
    }
    if "budget_id" in params:
        packet["budgetId"] = params["budget_id"]
    estimate = adapter.request(
        "POST", UP42 + "/estimate", submit=True, headers=headers, json=packet
    ).json()
    credits = estimate["summary"]["totalCredits"]
    if (
        estimate.get("errors")
        or type(credits) is not int
        or not 0 <= credits <= params["max_provider_credits"]
    ):
        raise Rejected("up42_credit_estimate_exceeds_limit_or_invalid")
    receipt = adapter.request(
        "POST",
        UP42,
        submit=True,
        headers=headers,
        params={"workspaceId": params["workspace_id"]},
        json=packet,
    ).json()
    return Job(identifier(receipt["id"]), {})


def up42_poll(adapter, job, context):
    data = adapter.request("GET", f"{UP42}/{job.ref}", headers=auth(context)).json()
    if data.get("orderDetails", {}).get("subStatus") == "QUOTATION_REJECTED":
        return failed("up42_quotation_rejected")
    return settled(
        job,
        data["status"],
        scrub(data, [context.secret]),
        success={"fulfilled"},
        failure=FAILED | {"failed_permanently"},
    )


def up42_cancel(adapter, job, context):
    adapter.request("POST", f"{UP42}/{job.ref}/cancellation", headers=auth(context))
    return up42_poll(adapter, job, context)


def umbra_submit(adapter, params, context):
    headers = auth(context)
    check_window(params)
    packet = {
        "taskName": context.call_id,
        "userOrderId": context.call_id,
        "windowStartAt": params["window_start"],
        "windowEndAt": params["window_end"],
        "constraints": {
            "imagingMode": "SPOTLIGHT",
            "geometry": {"type": "Point", "coordinates": params["center"]},
            "polarization": params["polarization"],
            "rangeResolutionMinMeters": params["resolution_m"],
        },
    }
    data = adapter.request(
        "POST", UMBRA, submit=True, headers=headers, json=packet
    ).json()
    return Job(identifier(data["id"]), {})


def umbra_poll(adapter, job, context):
    data = adapter.request("GET", f"{UMBRA}/{job.ref}", headers=auth(context)).json()
    return settled(
        job,
        data["status"],
        scrub(data, [context.secret]),
        success={"delivered"},
        failure=FAILED | {"anomaly"},
    )


def umbra_cancel(adapter, job, context):
    adapter.request("PATCH", f"{UMBRA}/{job.ref}/cancel", headers=auth(context))
    return umbra_poll(adapter, job, context)


def planet_submit(adapter, params, context):
    headers = auth(context, "api-key")
    check_window(params)
    packet = {
        "name": context.call_id,
        "geometry": {"type": "Point", "coordinates": params["center"]},
        "start_time": params["window_start"],
        "end_time": params["window_end"],
    }
    data = adapter.request(
        "POST", PLANET, submit=True, headers=headers, json=packet
    ).json()
    return Job(identifier(data["id"]), {})


def planet_poll(adapter, job, context):
    data = adapter.request(
        "GET", PLANET + job.ref, headers=auth(context, "api-key")
    ).json()
    return settled(
        job,
        data["status"],
        scrub(data, [context.secret]),
        success={"fulfilled"},
        failure=FAILED | {"expired"},
    )


def planet_cancel(adapter, job, context):
    response = adapter.request(
        "DELETE", PLANET + job.ref, headers=auth(context, "api-key")
    )
    return (
        failed("cancelled")
        if response.status_code == 204
        else planet_poll(adapter, job, context)
    )


def strateos_connection(context):
    values = config(context, ("organization", "project_id", "email", "token"))
    parts = (values["organization"], values["project_id"])
    if not all(re.fullmatch(ID["pattern"], part) for part in parts):
        raise Rejected("invalid_strateos_project")
    headers = {
        "X-User-Email": values["email"],
        "X-User-Token": values["token"],
        "X-Organization-Id": values["organization"],
        "Accept": "application/json",
    }
    return STRATEOS + "/".join(parts) + "/runs", headers


def strateos_submit(adapter, params, context):
    url, headers = strateos_connection(context)
    # A dedicated, operator-provisioned water reference. The caller cannot
    # supply materials, container IDs, instructions, or uploaded protocols.
    reference = os.getenv("TOORUS_STRATEOS_WATER_PLATE")
    if not reference or not re.fullmatch(r"ct[a-z0-9]+", reference):
        raise Rejected("strateos_water_reference_required")
    protocol = {
        "refs": {"water": {"id": reference, "store": {"where": "ambient"}}},
        "instructions": [
            {
                "op": "absorbance",
                "object": "water",
                "wells": ["A1"],
                "wavelength": f"{params['wavelength_nm']}:nanometer",
                "num_flashes": 1,
                "dataref": "water_blank",
            }
        ],
    }
    data = adapter.request(
        "POST",
        url,
        submit=True,
        headers=headers,
        json={"title": context.call_id, "protocol": protocol, "test_mode": False},
    ).json()
    return Job(identifier(data["id"]), {})


def strateos_poll(adapter, job, context):
    url, headers = strateos_connection(context)
    payload = adapter.request("GET", f"{url}/{job.ref}.json", headers=headers).json()
    if payload["status"] == "complete":
        dataset = adapter.request(
            "GET", f"{url}/{job.ref}/data", headers=headers
        ).json()
        return AdapterResult(
            {"run_id": job.ref, "datasets": scrub(dataset, [headers["X-User-Token"]])},
            cost_micro=0,
        )
    return settled(
        job, payload["status"], None, success=set(), failure=FAILED | {"aborted"}
    )


def opentrons_connection(context, robot):
    # Robot-side protocol review and deck setup are part of provisioning a
    # water calibration station. The caller cannot supply a URL or protocol ID.
    try:
        station = json.loads(os.getenv("TOORUS_OPENTRONS_WATER_STATIONS", "{}"))[robot]
        parsed = urlsplit(station["url"])
        protocol = station["protocol_id"]
        token_hash = station["token_sha256"]
        if (
            parsed.scheme not in {"https", "http"}
            or not parsed.hostname
            or parsed.username
            or parsed.query
            or parsed.fragment
            or parsed.path not in {"", "/"}
            or not isinstance(protocol, str)
            or not re.fullmatch(ID["pattern"], protocol)
            or not isinstance(token_hash, str)
            or not re.fullmatch("[0-9a-f]{64}", token_hash)
            or not context.secret
            or not compare_digest(
                sha256(context.secret.encode()).hexdigest(), token_hash
            )
        ):
            raise ValueError
    except (KeyError, TypeError, ValueError) as exc:
        raise Rejected("opentrons_water_station_credential_required") from exc
    return f"{parsed.scheme}://{parsed.netloc}", protocol


OPENTRONS_HEADERS = {"opentrons-version": "2"}


def opentrons_submit(adapter, params, context):
    robot = params.get("robot", "default")
    base, protocol = opentrons_connection(context, robot)
    run = adapter.request(
        "POST",
        base + "/runs",
        headers=OPENTRONS_HEADERS,
        submit=True,
        json={"data": {"protocolId": protocol}},
    ).json()["data"]
    ref = identifier(run["id"])
    adapter.request(
        "POST",
        f"{base}/runs/{ref}/actions",
        headers=OPENTRONS_HEADERS,
        json={"data": {"actionType": "play"}},
    )
    return Job(ref, {"robot": robot, "base": base, "protocol": protocol})


def opentrons_job_url(job, context):
    base, protocol = opentrons_connection(context, job.info["robot"])
    if (base, protocol) != (job.info["base"], job.info["protocol"]):
        raise ValueError("Opentrons station changed during the job.")
    return f"{base}/runs/{job.ref}"


def opentrons_poll(adapter, job, context):
    raw = adapter.request(
        "GET", opentrons_job_url(job, context), headers=OPENTRONS_HEADERS
    )
    status = raw.json()["data"]["status"]
    if status == "succeeded":
        return AdapterResult(raw_json=raw.content, cost_micro=0)
    return settled(job, status, None, success=set(), failure=FAILED | {"stopped"})


def opentrons_cancel(adapter, job, context):
    adapter.request(
        "POST",
        opentrons_job_url(job, context) + "/actions",
        headers=OPENTRONS_HEADERS,
        json={"data": {"actionType": "stop"}},
    )
    return opentrons_poll(adapter, job, context)


def ilab_connection(context):
    values = config(context, ("token", "owner_email"))
    region = values.get("region", "us")
    hosts = {
        "us": ILAB,
        "eu": "https://api-eu.ilabsolutions.com",
        "au": "https://au-api.ilab.agilent.com",
        "stanford": "https://stanford-api.ilabsolutions.com",
    }
    if (
        region not in hosts
        or not re.fullmatch(EMAIL["pattern"], values["owner_email"])
        or any(c.isspace() for c in values["token"])
    ):
        raise Rejected("invalid_ilab_credentials")
    return hosts[region], values


def ilab_submit(adapter, params, context):
    base, values = ilab_connection(context)
    core = params["core_id"]
    root = ElementTree.Element("service_request")
    for key, value in {
        "owner_email": values["owner_email"],
        "name": f"{params['method']} materials characterization ({context.call_id})",
        "state": "proposed",
    }.items():
        ElementTree.SubElement(root, key).text = value
    data = adapter.request(
        "POST",
        f"{base}/v1/cores/{core}/service_requests.json",
        submit=True,
        headers={
            "Authorization": f"Bearer {values['token']}",
            "Content-Type": "application/xml",
        },
        content=ElementTree.tostring(root, encoding="utf-8"),
    ).json()
    record = data.get("ilab-response", data)
    record = record.get("service-request", record)
    return Job(identifier(record["id"]), {"core_id": core, "base": base})


def ilab_poll(adapter, job, context):
    base, values = ilab_connection(context)
    if base != job.info["base"]:
        raise ValueError("The iLab region changed during the request.")
    raw = adapter.request(
        "GET",
        f"{base}/v1/cores/{job.info['core_id']}/service_requests/{job.ref}.json",
        headers={"Authorization": f"Bearer {values['token']}"},
    )
    data = raw.json()
    record = data.get("ilab-response", data)
    record = record.get("service-request", record)
    return settled(
        job,
        record["state"],
        scrub(data, [values["token"]]),
        success={"completed"},
        failure=FAILED | {"financials_rejected"},
    )


def iqm_submit(adapter, params, context):
    headers = auth(context)
    device = params["device"]
    packet = {
        "shots": params["shots"],
        "circuits": [
            {
                "name": context.call_id,
                "instructions": params["instructions"],
            }
        ],
    }
    data = adapter.request(
        "POST", IQM + device + "/jobs", headers=headers, submit=True, json=packet
    ).json()
    return Job(identifier(data["id"]), {"device": device})


def iqm_poll(adapter, job, context):
    response = adapter.request(
        "GET", f"{IQM}{job.info['device']}/jobs/{job.ref}", headers=auth(context)
    )
    payload = response.json()
    if payload["status"] == "ready" and payload.get("measurements"):
        return AdapterResult(raw_json=response.content, cost_micro=0)
    return settled(
        job,
        payload["status"],
        None,
        success=set(),
        failure=FAILED | {"aborted", "deleted"},
    )


def iqm_cancel(adapter, job, context):
    adapter.request(
        "POST", f"{IQM}{job.info['device']}/jobs/{job.ref}/abort", headers=auth(context)
    )
    return iqm_poll(adapter, job, context)


def qi_submit(adapter, params, context):
    headers = auth(context)
    backend_id = params["backend_type_id"]
    backend = adapter.request(
        "GET", QI + f"backend_types/{backend_id}", headers=headers, submit=True
    ).json()
    hardware = {"spin-2", "spin-2+", "starmon-7", "tuna-5", "tuna-9", "tuna-17"}
    if backend["name"].lower() not in hardware:
        raise Rejected("quantum_inspire_physical_backend_required")
    file_id = params["file_id"]
    source = adapter.request(
        "GET", QI + f"files/{file_id}", headers=headers, submit=True
    ).json()
    languages = adapter.request(
        "GET", QI + "languages", headers=headers, submit=True
    ).json()["items"]
    if not any(
        language["id"] == source["language_id"]
        and language["name"].lower().startswith("cqasm")
        for language in languages
    ):
        raise Rejected("quantum_inspire_cqasm_file_required")
    batch = adapter.request(
        "POST",
        QI + "batch_jobs",
        headers=headers,
        submit=True,
        json={"backend_type_id": backend_id},
    ).json()
    batch_id = identifier(batch["id"])
    data = adapter.request(
        "POST",
        QI + "jobs",
        headers=headers,
        submit=True,
        json={
            "file_id": file_id,
            "batch_job_id": int(batch_id),
            "number_of_shots": params["shots"],
        },
    ).json()
    ref = identifier(data["id"])
    adapter.request(
        "PATCH", QI + f"batch_jobs/{batch_id}/enqueue", headers=headers, submit=True
    )
    return Job(ref, {})


def qi_poll(adapter, job, context):
    headers = auth(context)
    data = adapter.request("GET", QI + f"jobs/{job.ref}", headers=headers).json()
    if data["status"].lower() == "completed":
        raw = adapter.request(
            "GET", QI + f"final_results/job/{job.ref}", headers=headers
        )
        if not raw.json():
            raise ValueError("Quantum Inspire did not return results.")
        return AdapterResult(raw_json=raw.content, cost_micro=0)
    return settled(job, data["status"], None, success=set(), failure=FAILED)


def qi_cancel(adapter, job, context):
    headers = auth(context)
    url = QI + f"jobs/{job.ref}"
    current = adapter.request("GET", url, headers=headers).json()
    if current["status"].lower() == "planned":
        adapter.request(
            "PATCH",
            url,
            headers=headers,
            json={"status": "CANCELLED", "message": "Cancelled by the user."},
        )
    return qi_poll(adapter, job, context)


QUANDELA = "https://api.cloud.quandela.com"


def quandela_submit(adapter, params, context):
    packet = {
        "platform_name": params["platform"],
        "pcvl_version": params["perceval_version"],
        "job_name": context.call_id,
        "payload": {
            "command": "sample_count",
            "experiment": params["experiment"],
            "max_shots": params["shots"],
        },
    }
    data = adapter.request(
        "POST", QUANDELA + "/api/job", headers=auth(context), submit=True, json=packet
    ).json()
    return Job(identifier(data["job_id"]), {})


def quandela_poll(adapter, job, context):
    headers = auth(context)
    data = adapter.request(
        "GET", f"{QUANDELA}/api/job/status/{job.ref}", headers=headers
    ).json()
    if data["status"].lower() == "success":
        raw = adapter.request(
            "GET", f"{QUANDELA}/api/job/result/{job.ref}", headers=headers
        )
        if not raw.json().get("results"):
            raise ValueError("Quandela did not return its samples.")
        return AdapterResult(raw_json=raw.content, cost_micro=0)
    return settled(job, data["status"], None, success=set(), failure=FAILED)


def quandela_cancel(adapter, job, context):
    adapter.request(
        "POST", f"{QUANDELA}/api/job/cancel/{job.ref}", headers=auth(context)
    )
    return quandela_poll(adapter, job, context)


AZURE_VERSION = {"api-version": "2026-01-15-preview"}
AZURE_TARGETS = {
    "ionq.qpu.forte-1": ("ionq", "ionq.circuit.v1", "ionq.quantum-results.v1"),
    "quantinuum.qpu.h2-1": (
        "quantinuum",
        "honeywell.openqasm.v1",
        "honeywell.quantum-results.v1",
    ),
    "pasqal.qpu.fresnel": ("pasqal", "pasqal.pulser.v1", "pasqal.pulser-results.v1"),
}


def azure_connection(context):
    values = config(
        context, ("token", "region", "subscription", "resource_group", "workspace")
    )
    if (
        not re.fullmatch(r"[a-z0-9]{2,30}", values["region"])
        or not re.fullmatch(UUID["pattern"], values["subscription"])
        or not re.fullmatch(r"[a-zA-Z][\w.\-]{0,89}", values["resource_group"])
        or not re.fullmatch(r"[a-zA-Z][\w-]{1,49}", values["workspace"])
        or any(c.isspace() for c in values["token"])
    ):
        raise Rejected("invalid_azure_workspace")
    url = (
        f"https://{values['region']}.quantum.azure.com/subscriptions/{values['subscription']}"
        f"/resourceGroups/{values['resource_group']}/providers/Microsoft.Quantum"
        f"/workspaces/{values['workspace']}/jobs/"
    )
    return url, {"Authorization": f"Bearer {values['token']}"}, values


def azure_blob(value):
    if not isinstance(value, str):
        raise Rejected("azure_staged_blob_required")
    match = re.fullmatch(
        r"https://[a-z0-9]{3,24}\.blob\.core\.windows\.net/[^?#\s]+\?[^#\s]+", value
    )
    if match is None:
        raise Rejected("azure_staged_blob_required")
    url = urlsplit(value)
    if ".." in url.path or "%" in url.path:
        raise Rejected("invalid_azure_blob_path")
    return url


def azure_submit(adapter, params, context):
    base, headers, values = azure_connection(context)
    container = azure_blob(values.get("container_sas"))
    staged = azure_blob(values.get("input_sas"))
    if staged.netloc != container.netloc or not staged.path.startswith(
        container.path.rstrip("/") + "/"
    ):
        raise Rejected("azure_input_outside_container")
    ref = str(uuid5(NAMESPACE_URL, f"toorus:{context.org_id}:{context.call_id}"))
    provider, input_format, output_format = AZURE_TARGETS[params["target"]]
    data = adapter.request(
        "PUT",
        base + ref,
        headers=headers,
        params=AZURE_VERSION,
        submit=True,
        json={
            "name": context.call_id,
            "itemType": "Job",
            "jobType": "QuantumComputing",
            "containerUri": values["container_sas"],
            "inputDataUri": values["input_sas"],
            "providerId": provider,
            "target": params["target"],
            "inputDataFormat": input_format,
            "outputDataFormat": output_format,
            "inputParams": {"shots": params["shots"]},
        },
    ).json()
    if data["id"] != ref:
        raise ValueError("Azure returned a different job ID.")
    return Job(ref, {"workspace": base})


def azure_poll(adapter, job, context):
    base, headers, values = azure_connection(context)
    if base != job.info["workspace"]:
        raise ValueError("Azure workspace changed during the job.")
    data = adapter.request(
        "GET", base + job.ref, headers=headers, params=AZURE_VERSION
    ).json()
    if data["status"].lower() == "succeeded":
        output = azure_blob(data["outputDataUri"])
        container = azure_blob(values.get("container_sas"))
        if output.netloc != container.netloc or not output.path.startswith(
            container.path.rstrip("/") + "/"
        ):
            raise ValueError("Azure result is outside the staged container.")
        raw = adapter.request("GET", output.geturl())
        return AdapterResult(raw_json=raw.content, cost_micro=0)
    return settled(job, data["status"], None, success=set(), failure=FAILED)


def azure_cancel(adapter, job, context):
    base, headers, _ = azure_connection(context)
    if base != job.info["workspace"]:
        raise ValueError("Azure workspace changed during the job.")
    adapter.request("DELETE", base + job.ref, headers=headers, params=AZURE_VERSION)
    return azure_poll(adapter, job, context)


class StationLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = {}

    def handle_starttag(self, tag, attrs):
        href = dict(attrs).get("href")
        if tag == "a" and href:
            self.add_link(href)

    def add_link(self, href):
        try:
            url = urlsplit(href)
            if (
                url.scheme in {"http", "https"}
                and url.hostname
                and (url.port in {8073, 8074, 8075, 8076} or "kiwisdr" in url.hostname)
                and url.hostname != "kiwisdr.com"
                and not url.username
            ):
                self.links[url.netloc] = url.scheme + "://" + url.netloc
        except ValueError:
            pass


def kiwi_list(adapter, params, _context):
    page = StationLinks()
    source = KIWI
    try:
        page.feed(adapter.request("GET", source).text)
    except httpx.HTTPError:
        pass
    if not page.links:
        source = KIWI_DIRECTORY_SCRIPT
        script = adapter.request("GET", source).text
        for link in re.findall(r"https?://[a-zA-Z0-9.\-]+(?::[0-9]+)?", script):
            page.add_link(link)
    if not page.links:
        raise ValueError("No receiver links found in the KiwiSDR directory.")
    stations = [
        {"station": host, "url": url} for host, url in sorted(page.links.items())
    ]
    return AdapterResult(
        {"stations": stations[: params.get("limit", 100)], "source": source},
        cost_micro=0,
    )


def kiwi_connect():
    try:
        from websockets.sync.client import connect
    except ImportError as exc:
        raise Rejected("websockets_required") from exc
    return connect


def _kiwi_public_candidates(adapter, requested: str, context) -> list[dict]:
    """Resolve verified public KiwiSDR receiver(s) from the live KiwiSDR directory."""
    listing = kiwi_list(adapter, {"limit": 500}, context)
    stations = (listing.payload or {}).get("stations") or []
    if not stations:
        raise Rejected("kiwi_public_directory_unavailable")

    def _to_ws(row: dict) -> dict | None:
        parsed = urlsplit(row["url"])
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return None
        ws_scheme = "wss" if parsed.scheme == "https" else "ws"
        return {
            "station": row["station"],
            "url": f"{ws_scheme}://{parsed.netloc}",
            "ceiling": 30_000.0,
            "correction": -13.0,
            "offset": 0.0,
            "max_zoom": 14,
        }

    if requested.lower() != "auto":
        req_low = requested.lower()
        for row in stations:
            if row["station"].lower() == req_low or row["station"].split(":")[0].lower() == req_low:
                cand = _to_ws(row)
                if cand:
                    return [cand]
        raise Rejected("kiwi_station_not_found_in_public_directory")

    # Prefer direct :8073 IP/host receivers first (fast handshake), then proxy.kiwisdr.com.
    ranked = sorted(
        stations,
        key=lambda r: (
            0 if r["station"].endswith(":8073") else (1 if "proxy.kiwisdr.com" in r["station"] else 2),
            r["station"],
        ),
    )
    candidates = []
    for row in ranked:
        cand = _to_ws(row)
        if cand:
            candidates.append(cand)
        if len(candidates) >= 10:
            break
    if not candidates:
        raise Rejected("kiwi_public_directory_unavailable")
    return candidates


def kiwi_submit(adapter, params, context):
    kiwi_connect()
    configured = json.loads(os.getenv("TOORUS_KIWI_STATIONS", "{}"))
    if params["station"] in configured:
        try:
            settings = configured[params["station"]]
            url = urlsplit(settings["url"])
            ceiling = float(settings["max_freq_khz"])
            correction = float(settings["calibration_db"])
            offset = float(settings.get("offset_khz", 0))
            max_zoom = settings.get("max_zoom", 14)
            if (
                url.scheme not in {"ws", "wss"}
                or not url.hostname
                or url.username
                or url.query
                or url.fragment
                or url.path not in {"", "/"}
                or not all(math.isfinite(value) for value in (ceiling, correction, offset))
                or not 1_000 <= ceiling <= 40_000
                or type(max_zoom) is not int
                or not 1 <= max_zoom <= 14
            ):
                raise ValueError
        except (ValueError, KeyError, TypeError) as exc:
            raise Rejected("kiwi_receiver_requires_operator_configuration") from exc
        center = params["freq_khz"] - offset
        bandwidth = params["bandwidth_khz"]
        if center - bandwidth / 2 < 0 or center + bandwidth / 2 > ceiling:
            raise Rejected("kiwi_band_outside_receiver_range")
        return Job(
            "kiwi-" + context.call_id,
            {
                "url": f"{url.scheme}://{url.netloc}",
                "ceiling": ceiling,
                "correction": correction,
                "offset": offset,
                "max_zoom": max_zoom,
                "station": params["station"],
                "frequency": center,
                "bandwidth": bandwidth,
            },
        )

    if os.getenv("TOORUS_KIWI_PUBLIC_ENABLED") != "1":
        raise Rejected("kiwi_receiver_requires_operator_configuration")

    center = float(params["freq_khz"])
    bandwidth = float(params["bandwidth_khz"])
    if center - bandwidth / 2 < 0 or center + bandwidth / 2 > 30_000.0:
        raise Rejected("kiwi_band_outside_receiver_range")
    candidates = _kiwi_public_candidates(adapter, params["station"], context)
    primary = candidates[0]
    return Job(
        "kiwi-" + context.call_id,
        {
            **primary,
            "candidates": candidates,
            "requested_station": params["station"],
            "frequency": center,
            "bandwidth": bandwidth,
        },
    )


def _kiwi_capture_single(conn, info: dict, *, per_station_deadline_s: float) -> AdapterResult | None:
    from struct import unpack_from

    base = info["ceiling"]
    center, bandwidth = info["frequency"], info["bandwidth"]
    zoom = min(info["max_zoom"], max(0, math.floor(math.log2(base / bandwidth))))
    span = base / 2**zoom
    start = max(0, min(center - span / 2, base - span))
    unit = base / (1024 * 2 ** info["max_zoom"])
    step = 1 << max(0, info["max_zoom"] - zoom)
    counter = (round(start / unit) // step) * step
    deadline = monotonic() + per_station_deadline_s
    target = info["url"] + f"/kiwi/{int(time())}/W/F"
    with conn(
        target, open_timeout=min(5, per_station_deadline_s), close_timeout=2, max_size=2_097_152, proxy=None
    ) as socket:
        socket.send("SET auth t=kiwi p=")
        setup = False
        while monotonic() < deadline:
            message = socket.recv(timeout=max(0.01, deadline - monotonic()))
            if not isinstance(message, bytes):
                continue
            if message.startswith(b"MSG"):
                if re.search(rb"\bbadp=[1-9]|\btoo_busy=", message):
                    return failed("kiwi_receiver_unavailable")
                if not setup and (b"wf_setup" in message or b"wf_fft_size" in message):
                    for command in (
                        f"SET zoom={zoom} start={counter}",
                        "SET maxdb=-10 mindb=-110",
                        "SET wf_comp=0",
                        "SET wf_speed=1",
                        "SET keepalive",
                    ):
                        socket.send(command)
                    setup = True
            if not setup or not message.startswith(b"W/F") or len(message) != 1040:
                continue
            first_bin, zoom_flags, sequence = unpack_from("<III", message, 4)
            if abs(first_bin - counter) > step or (zoom_flags & 0xFFFF) != zoom:
                continue
            spacing = span / 1024
            bins = []
            for index, sample in enumerate(message[16:]):
                freq = first_bin * unit + spacing * index
                if abs(freq - center) <= bandwidth / 2 and sample > 65:
                    bins.append(
                        [freq + info["offset"], sample - 255 + info["correction"]]
                    )
            if len(bins) < 3:
                continue
            levels = [level for _, level in bins]
            noise = median(levels)
            peak_bin = max(bins, key=lambda pair: pair[1])
            peak_to_median = peak_bin[1] - noise
            summary = {
                "station": info["station"],
                "freq_khz": round(center + info["offset"], 4),
                "bandwidth_khz": bandwidth,
                "bin_count": len(bins),
                "median_bin_dbm": noise,
                "peak_freq_khz": round(peak_bin[0], 4),
                "peak_dbm": peak_bin[1],
                "peak_to_median_db": peak_to_median,
                "waterfall_sequence": sequence,
            }
            receipt = build_receipt(
                endpoint_id="kiwisdr.spectrum.capture",
                claim_scope="live_rf_spectrum_measurement",
                inputs={
                    "station": info.get("requested_station", info["station"]),
                    "freq_khz": center + info["offset"],
                    "bandwidth_khz": bandwidth,
                },
                outputs=summary,
                evidence_kind="instrument",
                claim_boundary={
                    "verified": f"Live physical HF RF waterfall capture from KiwiSDR station {info['station']} ({len(bins)} bins, peak {peak_bin[1]} dBm at {peak_bin[0]:.2f} kHz).",
                    "unestablished": "Uncalibrated local antenna gain/ionospheric propagation path effects beyond receiver calibration offset.",
                },
                provider_refs=[
                    {
                        "name": "KiwiSDR",
                        "station": info["station"],
                        "url": info["url"],
                    }
                ],
                negative_controls=[
                    {
                        "name": "nonzero_waterfall_bins",
                        "passed": len(bins) >= 3,
                        "detail": f"Captured {len(bins)} valid spectrum bins above floor.",
                    }
                ],
            )
            return AdapterResult(
                {
                    "execution_mode": "live_hardware",
                    "station": info["station"],
                    "station_url": info["url"],
                    "waterfall_sequence": sequence,
                    "bin_width_khz": spacing,
                    "bins_khz_dbm": bins,
                    "calibration_db": info["correction"],
                    "median_bin_dbm": noise,
                    "peak_freq_khz": round(peak_bin[0], 4),
                    "peak_dbm": peak_bin[1],
                    "peak_to_median_db": peak_to_median,
                    "empirical_receipt": receipt,
                },
                cost_micro=0,
            )
    return None


def kiwi_poll(_adapter, job, _context):
    info = job.info
    conn = kiwi_connect()
    candidates = info.get("candidates")
    if not candidates:
        res = _kiwi_capture_single(conn, info, per_station_deadline_s=16.0)
        if res is not None:
            return res
        raise TimeoutError("No matching KiwiSDR waterfall frame arrived.")

    last_err = None
    for cand in candidates:
        attempt = {
            **cand,
            "requested_station": info.get("requested_station", cand["station"]),
            "frequency": info["frequency"],
            "bandwidth": info["bandwidth"],
        }
        try:
            res = _kiwi_capture_single(conn, attempt, per_station_deadline_s=6.0)
            if res is not None and res.state == "completed":
                return res
        except Exception as exc:
            last_err = exc
            continue
    return failed(f"kiwi_public_receivers_busy_or_unreachable: {type(last_err).__name__ if last_err else 'timeout'}")


class RequestForms(HTMLParser):
    def __init__(self):
        super().__init__()
        self.forms = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "form":
            self.current = (fields, {}, set())
        if (
            self.current
            and tag in {"input", "select", "textarea"}
            and fields.get("name")
        ):
            self.current[2].add(fields["name"])
            if tag == "input" and fields.get("type", "").lower() == "hidden":
                self.current[1][fields["name"]] = fields.get("value", "")

    def handle_endtag(self, tag):
        if tag == "form" and self.current:
            self.forms.append(self.current)
            self.current = None


def micro_url(base, href):
    url = urlsplit(urljoin(base, href))
    if (
        url.scheme != "https"
        or url.netloc != "mo-www.cfa.harvard.edu"
        or not url.path.startswith(("/cgi-bin/OWN/", "/OWN/"))
        or url.fragment
    ):
        raise Rejected("microobservatory_form_origin_invalid")
    return url.geturl()


def micro_request(adapter, params, _context):
    # Pin a reviewed final-stage form so site changes cannot silently alter
    # the request. The target selection is resolved by an operator-owned map.
    try:
        settings = json.loads(os.getenv("TOORUS_MICROOBSERVATORY_FORMS", "{}"))[
            params["target"]
        ]
        page = micro_url(MICRO, settings["url"])
        email = settings["email_field"]
        name = settings["name_field"]
        marker = settings["success_text"]
        defaults = settings.get("fields", {})
        if (
            not isinstance(marker, str)
            or len(marker) < 12
            or not isinstance(defaults, dict)
            or not all(isinstance(v, str) for v in defaults.values())
            or not isinstance(email, str)
            or not isinstance(name, str)
            or email == name
        ):
            raise ValueError
    except (KeyError, TypeError, ValueError) as exc:
        raise Rejected("microobservatory_reviewed_form_required") from exc

    with httpx.Client(
        transport=adapter.transport, timeout=20, follow_redirects=False, trust_env=False
    ) as client:
        response = client.get(page)
        response.raise_for_status()
        parser = RequestForms()
        parser.feed(response.text)
        fields = {**defaults, email: params["email"], name: params["name"]}
        matching = [
            (attrs, hidden)
            for attrs, hidden, names in parser.forms
            if attrs.get("method", "").lower() == "post"
            and fields.keys() <= names
            and not fields.keys() & hidden.keys()
        ]
        if len(matching) != 1 or marker.casefold() in response.text.casefold():
            raise Rejected("microobservatory_form_changed")
        attrs, hidden = matching[0]
        action = micro_url(page, attrs.get("action") or page)
        receipt = client.post(action, data={**hidden, **fields})
        receipt.raise_for_status()
        if marker.casefold() not in receipt.text.casefold():
            raise RuntimeError("MicroObservatory did not confirm the request.")
    return AdapterResult(
        {
            "target": params["target"],
            "status": "submitted",
            "delivery": "provider_email",
            "receipt_sha256": sha256(receipt.content).hexdigest(),
        },
        cost_micro=0,
    )


def build_entries():
    entries = {}
    handlers = {}

    def add(
        endpoint,
        provider,
        capability,
        schema,
        description,
        url,
        *,
        mode="byok",
        kind="instrument",
        interface="rest_api",
        handler=None,
        auth_fields=(),
        docs=None,
        evidence="instrument",
        price=0,
        async_job=None,
        live_status=None,
        metadata=None,
    ):
        if live_status is None:
            live_status = "integrated" if handler else "provider_handoff"
        details = {
            "upstream_url": url,
            "live_interface": interface,
            "live_status": live_status,
            "auth_fields": list(auth_fields),
            "byok": mode == "byok",
            "price_basis": {
                "free": "no_charge",
                "byok": "provider_account",
                "quote": "supplier_terms",
                "metered": "published_tariff",
            }[mode],
            **(metadata or {}),
        }
        if mode == "quote":
            details["rfq"] = RFQ
        if docs:
            details["documentation_url"] = docs
        entries[endpoint] = entry(
            endpoint,
            provider,
            capability,
            schema,
            description,
            kind=kind,
            mode=mode,
            price=price,
            evidence=evidence,
            asynchronous=isinstance(handler, LiveJob)
            if async_job is None
            else async_job,
            metadata=details,
        )
        handlers[endpoint] = handler

    for endpoint, (target, (minimum, maximum), per_shot, name) in BRAKET.items():
        shots = integer(minimum, maximum)
        schema = obj({**CIRCUIT, "shots": shots}, CIRCUIT_REQUIRED)
        description = f"Run a physical task on {name}; reserve the maximum tariff and settle per submitted shot."
        device_metadata = {}
        if endpoint == AQUILA:
            schema = obj(
                {"shots": shots, "drive": DRIVE, "execute_live": {"type": "boolean"}},
                ("shots", "drive"),
            )
            description = (
                "Validate and quote a global-drive Aquila program in SI units. "
                "Set execute_live=true on a live Toorus instance to submit it."
            )
            device_metadata = {
                "device_status": "ONLINE",
                "atoms": AQUILA_LIMITS["number_sites_max"],
                "live_approval_param": "execute_live",
                "ahs_limits": {
                    **AQUILA_LIMITS,
                    "rabi_range_rad_s": list(AQUILA_FIELDS["amplitude"][:2]),
                    "detuning_range_rad_s": list(AQUILA_FIELDS["detuning"][:2]),
                },
            }
        if endpoint == FORTE:
            operand = r"(?:[0-9]|[12][0-9]|3[0-5])"
            schema = obj(
                {
                    **CIRCUIT,
                    "shots": shots,
                    "qubits": integer(1, 36),
                    "gates": {
                        **CIRCUIT["gates"],
                        "items": string(
                            32,
                            pattern=rf"^\s*(?:[HhXxZz]\s+{operand}|[Cc][Xx]\s+{operand}\s+{operand})\s*$",
                        ),
                    },
                    "execute_live": {"type": "boolean"},
                },
                CIRCUIT_REQUIRED,
            )
            description = "Validate and quote a circuit of up to 36 qubits. Set execute_live=true on a live instance to submit it."
            device_metadata = {
                "device_status": "ONLINE",
                "qubits": 36,
                "live_approval_param": "execute_live",
            }
        add(
            endpoint,
            "AWS Braket " + name,
            "quantum.run",
            schema,
            description,
            "https://braket." + target.split(":")[0] + ".amazonaws.com/",
            mode="metered",
            interface="aws_sdk",
            docs=BRACKET_DOCS,
            price=TASK_MICRO + per_shot * maximum,
            handler=LiveJob(braket_submit, braket_poll, braket_cancel),
            auth_fields=("access_key_id", "secret_access_key", "bucket"),
            metadata={
                "byok": True,
                "currency": "USD",
                "device_arn": "arn:aws:braket:" + target,
                "price_source": AWS_PRICE,
                "per_task_micro": TASK_MICRO,
                "per_shot_micro": per_shot,
                "maximum_shots": maximum,
                "byok_json_fields": ["access_key_id", "secret_access_key", "bucket"],
                "byok_optional_fields": ["session_token"],
                "operator_bucket_env": "OO_BRAKET_BUCKET",
                "live_dependency": "boto3",
                **device_metadata,
            },
        )

    add(
        "ionq.cloud.run",
        "IonQ Cloud",
        "quantum.run",
        required(**CIRCUIT, target=choices("qpu.forte-1", "qpu.forte-enterprise-1")),
        "Execute a small gate circuit on an IonQ Forte QPU using an IonQ Cloud API key.",
        IONQ,
        docs="https://docs.ionq.com/guides/direct-api-submission",
        auth_fields=("api_key",),
        handler=LiveJob(ionq_submit, ionq_poll, ionq_cancel),
    )
    azure_auth = (
        "token",
        "region",
        "subscription",
        "resource_group",
        "workspace",
        "container_sas",
        "input_sas",
    )
    add(
        "azure.quantum.run",
        "Azure Quantum",
        "quantum.run",
        required(target=choices(*AZURE_TARGETS), shots=integer(1, 10_000)),
        "Run a staged provider-format job on the workspace's Quantinuum, IonQ or PASQAL hardware target.",
        "https://quantum.azure.com/",
        docs="https://learn.microsoft.com/en-us/rest/api/azurequantum/dataplane/jobs/create",
        auth_fields=azure_auth,
        metadata={"byok_json_fields": list(azure_auth)},
        handler=LiveJob(azure_submit, azure_poll, azure_cancel),
    )
    qubit = string(12, pattern=r"^QB[1-9][0-9]*$")
    instruction = {
        "anyOf": [
            required(
                name=choices("prx"),
                qubits=array(qubit, 1, 1),
                args=required(angle_t=number(-1, 1), phase_t=number(-1, 1)),
            ),
            required(name=choices("cz"), qubits=array(qubit, 2, 2), args=obj()),
            required(
                name=choices("measure"),
                qubits=array(qubit, 1, 20),
                args=required(key=ID),
            ),
        ]
    }
    add(
        "iqm.resonance.run",
        "IQM Resonance",
        "quantum.run",
        required(
            device=choices("garnet", "emerald"),
            instructions=array(instruction, 1, 256),
            shots=integer(1, 10_000),
        ),
        "Submit transpiled native instructions to a physical IQM Resonance processor.",
        IQM,
        auth_fields=("access_token",),
        handler=LiveJob(iqm_submit, iqm_poll, iqm_cancel),
        docs="https://github.com/iqm-finland/iqm-client/blob/main/INTEGRATION_GUIDE.rst",
    )
    add(
        "quantuminspire.qpu.run",
        "Quantum Inspire",
        "quantum.run",
        required(
            backend_type_id=integer(1), file_id=integer(1), shots=integer(1, 4096)
        ),
        "Run a staged cQASM file on a QuTech spin-qubit or superconducting processor.",
        QI,
        docs="https://api.quantum-inspire.com/docs",
        auth_fields=("access_token",),
        handler=LiveJob(qi_submit, qi_poll, qi_cancel),
    )
    index = integer(0, 8191)
    bias = number(-10_000, 10_000)

    def coefficients(*items):
        return {
            "type": "array",
            "prefixItems": list(items),
            "minItems": len(items),
            "items": False,
        }

    add(
        "dwave.leap.sample",
        "D-Wave Leap",
        "quantum.anneal",
        required(
            solver=string(128, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]*$"),
            problem_type=choices("ising", "qubo"),
            num_reads=integer(1, 10_000),
            linear=array(coefficients(index, bias), 1, 8192),
            quadratic=array(coefficients(index, index, bias), 0, 32_768),
        ),
        "Sample an Ising or QUBO problem on a D-Wave Leap hardware solver using its native graph.",
        DWAVE,
        auth_fields=("sapi_token",),
        handler=LiveJob(dwave_submit, dwave_poll, dwave_cancel),
        docs="https://github.com/dwavesystems/dwave-cloud-client",
    )
    add(
        "quandela.perceval.run",
        "Quandela Cloud",
        "quantum.photonic",
        required(
            platform=string(80, pattern=r"^qpu:[a-zA-Z0-9_-]+$"),
            perceval_version=string(32, pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$"),
            experiment=string(2_000_000, minimum=1),
            shots=integer(1, 1_000_000),
        ),
        "Request photon sample counts on a Quandela QPU using a Perceval-serialized experiment.",
        QUANDELA + "/",
        auth_fields=("access_token",),
        docs="https://perceval.quandela.net/docs/v1.1/reference/runtime/remote_processor.html",
        handler=LiveJob(quandela_submit, quandela_poll, quandela_cancel),
    )
    add(
        "xanadu.photonic.run",
        "Xanadu",
        "quantum.photonic",
        required(platform=choices("borealis", "X8_01")),
        "Find Xanadu photonic hardware access information. The public Xanadu Quantum Cloud was retired.",
        "https://platform.xanadu.ai/api/",
        docs="https://github.com/XanaduAI/xanadu-cloud-client",
        auth_fields=("historical_refresh_token",),
        metadata={"live_status": "provider_handoff", "retired": True},
    )

    add(
        "satnogs.stations.list",
        "SatNOGS",
        "radio.observe",
        obj({"id": integer(1), "page": integer(1, 10_000)}),
        "Read the public SatNOGS ground station directory.",
        SATNOGS + "stations/",
        handler=public_list(SATNOGS + "stations/"),
        mode="free",
        kind="data",
        evidence="existing",
        docs="https://docs.satnogs.org/projects/satnogs-network/en/stable/api.html",
    )
    add(
        "satnogs.observations.list",
        "SatNOGS",
        "radio.observe",
        obj(
            {
                "ground_station": integer(1),
                "satellite__norad_cat_id": integer(1),
                "cursor": string(512, minimum=1),
            }
        ),
        "Read public SatNOGS observations, including available radio waterfall metadata.",
        SATNOGS + "observations/",
        handler=public_list(SATNOGS + "observations/"),
        mode="free",
        kind="data",
        evidence="archive",
        docs="https://docs.satnogs.org/projects/satnogs-network/en/stable/api.html",
    )
    add(
        "satnogs.observation.schedule",
        "SatNOGS",
        "radio.observe",
        required(
            ground_station=integer(1),
            transmitter_uuid=ID,
            center_frequency=integer(1, 100_000_000_000),
            start=DATE,
            end=DATE,
        ),
        "Schedule a receive-only satellite observation with a SatNOGS account token.",
        SATNOGS + "observations/",
        auth_fields=("api_token",),
        docs="https://docs.satnogs.org/projects/satnogs-network/en/stable/api.html",
        handler=LiveJob(satnogs_submit, satnogs_poll),
    )
    skynet_fields = {
        "owner_type": choices("users", "organizations"),
        "owner": ID,
        "target": TEXT,
        "ra_deg": {"type": "number", "minimum": 0, "exclusiveMaximum": 360},
        "dec_deg": number(-90, 90),
        "grant_id": ID,
        "instrument_id": ID,
    }
    add(
        "skynet.telescope.observe",
        "Skynet Global Observatory",
        "astro.observe",
        {
            "anyOf": [
                required(
                    **skynet_fields, filter_id=ID, exposure_seconds=number(1, 180)
                ),
                required(**skynet_fields, duration_seconds=number(1, 1800)),
            ]
        },
        "Schedule a fixed-target optical exposure or a radio integration against a Skynet observing grant.",
        SKYNET,
        auth_fields=("access_token",),
        handler=LiveJob(skynet_submit, skynet_poll, skynet_cancel),
        docs="https://docs.skynetgo.org/developers/getting-started/quickstart-curl/",
    )
    add(
        "microobservatory.telescope.request",
        "Harvard–Smithsonian MicroObservatory",
        "astro.observe",
        required(target=TEXT, email=EMAIL, name=TEXT, confirm=CONFIRMED),
        "Submit an explicitly confirmed image request through a reviewed MicroObservatory form. Images arrive by email.",
        "https://mo-www.cfa.harvard.edu/OWN/",
        mode="free",
        interface="web_form_bridge",
        handler=micro_request,
        async_job=True,
        docs=MICRO,
        metadata={
            "operator_form_env": "TOORUS_MICROOBSERVATORY_FORMS",
            "operator_form_fields": [
                "url",
                "email_field",
                "name_field",
                "success_text",
                "fields",
            ],
            "consent_field": "confirm",
        },
    )
    observing_quote = required(target_name=TEXT, exposure_minutes=integer(1, 480))
    add(
        "itelescope.session.plan",
        "iTelescope",
        "astro.observe",
        observing_quote,
        "Request a plan for robotic telescope time under iTelescope's time-based terms.",
        "https://www.itelescope.net/",
        mode="quote",
        kind="lab_inbox",
        interface="portal_rfq",
    )
    add(
        "telescopelive.observation.request",
        "Telescope Live",
        "astro.observe",
        observing_quote,
        "Request a quote for a Telescope Live robotic imaging session.",
        "https://telescope.live/",
        mode="quote",
        kind="lab_inbox",
        interface="portal_rfq",
    )

    add(
        "up42.satellite.task",
        "UP42",
        "earth.task",
        obj(
            {
                "data_product_id": UUID,
                "workspace_id": UUID,
                "budget_id": UUID,
                "ring": array(POSITION, 4, 100),
                "window_start": DATE,
                "window_end": DATE,
                "max_provider_credits": integer(0),
            },
            (
                "data_product_id",
                "workspace_id",
                "ring",
                "window_start",
                "window_end",
                "max_provider_credits",
            ),
        ),
        "Estimate and submit a UP42 tasking request for a supported Airbus or SAR data product. Accept the final quote in UP42.",
        UP42,
        docs="https://docs.up42.com/developers/api-tasking",
        auth_fields=("access_token",),
        handler=LiveJob(up42_submit, up42_poll, up42_cancel),
    )
    add(
        "umbra.sar.task",
        "Umbra Canopy",
        "earth.task",
        required(
            center=POSITION,
            window_start=DATE,
            window_end=DATE,
            resolution_m=choices(0.25, 0.35, 0.5, 1, 2),
            polarization=choices("HH", "VV"),
            confirm_provider_charge=CONFIRMED,
        ),
        "Submit a confirmed Spotlight SAR capture against an existing Umbra contract.",
        UMBRA,
        docs="https://docs.canopy.umbra.space/reference/create_task",
        auth_fields=("access_token",),
        handler=LiveJob(umbra_submit, umbra_poll, umbra_cancel),
    )
    add(
        "planet.skysat.task",
        "Planet",
        "earth.task",
        required(
            center=POSITION,
            window_start=DATE,
            window_end=DATE,
            confirm_provider_charge=CONFIRMED,
        ),
        "Submit a flexible point task under a Planet SkySat or Pelican contract.",
        PLANET,
        docs="https://docs.planet.com/develop/apis/tasking/",
        auth_fields=("api_key",),
        handler=LiveJob(planet_submit, planet_poll, planet_cancel),
    )

    add(
        "strateos.run.submit",
        "Strateos",
        "wetlab.run",
        required(wavelength_nm=integer(400, 700), confirm_provider_charge=CONFIRMED),
        "Acquire a visible absorbance blank from an operator-provisioned water plate.",
        STRATEOS,
        kind="lab_api",
        docs="https://github.com/strateos/transcriptic",
        auth_fields=("organization", "project_id", "email", "token"),
        metadata={
            "byok_json_fields": ["organization", "project_id", "email", "token"],
            "operator_plate_env": "TOORUS_STRATEOS_WATER_PLATE",
        },
        handler=LiveJob(strateos_submit, strateos_poll),
    )
    add(
        "culture.bioreactor.run",
        "Culture Biosciences",
        "wetlab.run",
        required(service=choices("console_access")),
        "Find Culture Console access and provider-managed bioreactor service information.",
        "https://www.culturebiosciences.com/console",
        kind="lab_api",
        auth_fields=("provider_account",),
        docs="https://www.culturebiosciences.com/ai",
    )
    add(
        "arctoris.assay.submit",
        "Arctoris",
        "wetlab.run",
        required(service=choices("assay_capability_consultation")),
        "Request a provider-reviewed consultation about the Ulysses assay platform.",
        "https://www.arctoris.com/",
        mode="quote",
        kind="lab_inbox",
        interface="portal_rfq",
    )
    add(
        "opentrons.protocol.submit",
        "Opentrons",
        "wetlab.run",
        obj(
            {"calibration": choices("water_dispense_check"), "robot": ID},
            ("calibration",),
        ),
        "Run a preloaded water-only dispensing check on an operator-configured OT-2 or Flex.",
        "https://docs.opentrons.com/http/api_reference.html",
        kind="lab_api",
        auth_fields=("water_station_token",),
        handler=LiveJob(opentrons_submit, opentrons_poll, opentrons_cancel),
        metadata={
            "operator_station_env": "TOORUS_OPENTRONS_WATER_STATIONS",
            "operator_station_fields": ["url", "protocol_id", "token_sha256"],
        },
    )
    add(
        "litmus.experiment.submit",
        "Litmus Science",
        "wetlab.run",
        required(service=choices("platform_intake")),
        "Find provider-managed Litmus Science automated lab intake.",
        "https://api.litmus.science/",
        kind="lab_api",
        interface="mcp_bridge",
        auth_fields=("provider_account",),
        docs="https://docs.litmus.science/api-reference/cloud-labs",
    )
    add(
        "twist.dna.order",
        "Twist Bioscience",
        "bio.synthesize",
        required(service=choices("provider_intake")),
        "Find Twist Bioscience's provider-managed synthesis intake.",
        "https://api.twistbioscience.com/",
        kind="lab_api",
        auth_fields=("provider_account",),
        evidence="existing",
    )
    add(
        "idt.oligo.order",
        "Integrated DNA Technologies",
        "bio.synthesize",
        required(service=choices("provider_intake")),
        "Find IDT's provider-managed oligo and gene services.",
        "https://www.idtdna.com/",
        kind="lab_api",
        auth_fields=("provider_account",),
        evidence="existing",
    )
    add(
        "plasmidsaurus.sequencing.order",
        "Plasmidsaurus",
        "bio.synthesize",
        required(
            service=choices(
                "whole_plasmid_sequencing_consultation",
                "pcr_amplicon_sequencing_consultation",
            )
        ),
        "Request a provider-reviewed consultation about Nanopore sequencing.",
        "https://plasmidsaurus.com/",
        mode="quote",
        kind="lab_inbox",
        interface="portal_rfq",
    )
    add(
        "enamine.compound.order",
        "Enamine / Chemspace",
        "chem.synthesize",
        required(service=choices("catalog_access", "synthesis_consultation")),
        "Find provider-managed REAL building block and custom synthesis services.",
        "https://chem-space.com/",
        kind="lab_api",
        auth_fields=("provider_account",),
        docs="https://chem-space.com/purchasing-saas/chemspace-api",
        evidence="existing",
    )

    add(
        "ripeatlas.probes.list",
        "RIPE Atlas",
        "physics.hardware",
        obj(
            {
                "id": integer(1),
                "country_code": string(2, pattern=r"^[A-Z]{2}$"),
                "status": integer(0, 3),
                "page": integer(1, 10_000),
            }
        ),
        "Read live inventory and connectivity status for RIPE Atlas probes.",
        ATLAS + "probes/",
        mode="free",
        kind="data",
        evidence="existing",
        handler=public_list(ATLAS + "probes/"),
        docs="https://atlas.ripe.net/docs/apis/rest-api-reference/",
    )
    measurement = {
        "anyOf": [
            obj(
                {
                    "type": types,
                    "target": targets,
                    "probes": integer(1, 5),
                    "area": choices(
                        "WW",
                        "West",
                        "North-Central",
                        "South-Central",
                        "North-East",
                        "South-East",
                    ),
                },
                ("type", "target", "probes"),
            )
            for types, targets in (
                (
                    choices("ping", "traceroute"),
                    choices("ping.ripe.net", "k.root-servers.net"),
                ),
                (choices("dns"), choices("k.root-servers.net")),
                (choices("sslcert"), choices("atlas.ripe.net")),
                (choices("ntp"), choices("ntp.ripe.net")),
            )
        ]
    }
    add(
        "ripeatlas.measurement.run",
        "RIPE Atlas",
        "physics.hardware",
        measurement,
        "Run a bounded one-off measurement against a fixed public infrastructure target using RIPE Atlas credits.",
        ATLAS + "measurements/",
        auth_fields=("api_key",),
        docs="https://atlas.ripe.net/docs/apis/rest-api-reference/measurements/measurements_create/",
        handler=LiveJob(atlas_submit, atlas_poll, atlas_cancel),
    )
    add(
        "kiwisdr.stations.list",
        "KiwiSDR",
        "radio.observe",
        obj({"limit": integer(1, 500)}),
        "Read public KiwiSDR receiver links from the station directory.",
        KIWI,
        mode="free",
        kind="data",
        evidence="existing",
        interface="web_form_bridge",
        handler=kiwi_list,
    )
    add(
        "kiwisdr.spectrum.capture",
        "KiwiSDR",
        "radio.observe",
        required(
            station=string(128, pattern=r"^[a-zA-Z0-9._:-]{1,128}$"),
            freq_khz=number(10, 30_000),
            bandwidth_khz=number(0.5, 10_000),
        ),
        "Capture live HF radio spectrum waterfall bins (10-30000 kHz) and peak-to-median SNR from a real physical KiwiSDR antenna (pass station='auto' for automatic live receiver selection, or a station from kiwisdr.stations.list).",
        KIWI,
        mode="free",
        interface="websocket",
        handler=LiveJob(kiwi_submit, kiwi_poll),
        docs="https://github.com/jks-prv/kiwiclient",
        metadata={
            "live_hardware": True,
            "operator_stations_env": "TOORUS_KIWI_STATIONS",
            "public_auto_env": "TOORUS_KIWI_PUBLIC_ENABLED",
            "live_dependency": "websockets>=14",
            "operator_station_fields": [
                "url",
                "calibration_db",
                "max_freq_khz",
                "offset_khz",
                "max_zoom",
            ],
        },
    )
    add(
        "labsland.experiment.run",
        "LabsLand",
        "physics.hardware",
        required(
            experiment=choices(
                "pendulum", "optics", "basic_electronics", "fpga", "radiation"
            )
        ),
        "Preview a LabsLand remote teaching experiment. Live sessions require institution-specific access.",
        "https://labsland.com/",
        auth_fields=("institution_session",),
        evidence="simulation",
        live_status="sandbox_only",
        async_job=True,
    )
    add(
        "visir.circuit.measure",
        "VISIR",
        "physics.hardware",
        required(
            experiment=choices("resistive_divider", "rc_filter"),
            instrument=choices("oscilloscope", "multimeter"),
        ),
        "Preview a basic low-voltage circuit measurement on a VISIR-style remote breadboard.",
        "https://labsland.com/pub/docs/experiments/electronics/en/use_this_laboratory.html",
        auth_fields=("institution_session",),
        evidence="simulation",
        live_status="sandbox_only",
        async_job=True,
    )
    add(
        "powder.rf.experiment",
        "POWDER",
        "physics.hardware",
        required(service=choices("testbed_access")),
        "Find the NSF POWDER testbed portal for provider-reviewed RF and 5G access.",
        "https://www.powderwireless.net/",
        auth_fields=("portal_account",),
        interface="portal_rfq",
    )

    add(
        "ilab.core.request",
        "Agilent iLab",
        "corefacility.request",
        required(core_id=integer(1), method=choices("NMR", "SEM", "TEM", "XRD", "XPS")),
        "Create a proposed materials characterization request at an iLab core and track its state.",
        ILAB,
        kind="lab_api",
        auth_fields=("token", "owner_email", "region"),
        docs="https://help.ilab.agilent.com/ilab-api.html",
        metadata={
            "byok_json_fields": ["token", "owner_email"],
            "byok_optional_fields": ["region"],
        },
        handler=LiveJob(ilab_submit, ilab_poll),
    )
    add(
        "testxchange.rfq.submit",
        "testxchange",
        "corefacility.request",
        required(
            method=choices("NMR", "SEM", "TEM", "XRD", "XPS"),
            specimen_count=integer(1, 100),
        ),
        "Prepare a materials testing RFQ for a lab in the testxchange marketplace.",
        "https://www.testxchange.com/",
        mode="quote",
        kind="lab_inbox",
        interface="portal_rfq",
    )
    add(
        "aps11bm.xrd.mailin",
        "Argonne APS 11-BM",
        "corefacility.request",
        required(proposal_id=ID, sample_count=integer(1, 8)),
        "Prepare a mail-in powder XRD request. APS reviews proposals and waives fees for non-proprietary users.",
        "https://11bm.xray.aps.anl.gov/srsmailin/",
        mode="quote",
        kind="lab_inbox",
        interface="portal_rfq",
        docs="https://11bm.xray.aps.anl.gov/users",
    )
    add(
        "diamond.beamline.mailin",
        "Diamond Light Source",
        "corefacility.request",
        required(
            visit_id=ID,
            technique=choices("powder_xrd", "crystallography"),
            sample_count=integer(1, 100),
        ),
        "Prepare a Diamond mail-in beamline request for an approved visit.",
        "https://www.diamond.ac.uk/Users.html",
        mode="quote",
        kind="lab_inbox",
        interface="portal_rfq",
    )
    return entries, handlers
