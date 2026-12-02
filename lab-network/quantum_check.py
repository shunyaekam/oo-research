"""Submit a predeclared circuit and return its evidence to the caller's original problem."""

import argparse
import asyncio
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

if __package__:
    from .physical_check import digest, store
else:
    from physical_check import digest, store


def validate(spec):
    required = {
        "problem",
        "replicate",
        "qubits",
        "gates",
        "shots",
        "outcome",
        "threshold",
    }
    if set(spec) != required or not all(
        isinstance(spec[k], str) and spec[k].strip() for k in ("problem", "replicate")
    ):
        raise ValueError(
            "Supply a problem, replicate identity and the documented circuit contract"
        )
    n = spec["qubits"]
    if (
        type(n) is not int
        or not 1 <= n <= 5
        or type(spec["shots"]) is not int
        or not 1 <= spec["shots"] <= 1024
    ):
        raise ValueError("Unsupported number of qubits or shots")
    if not isinstance(spec["gates"], list) or not 1 <= len(spec["gates"]) <= 64:
        raise ValueError("Expected 1 to 64 circuit gates")
    for gate in spec["gates"]:
        if not isinstance(gate, str) or not re.fullmatch(
            r"(?:(?:h|x|z) [0-4]|cx [0-4] [0-4])", gate
        ):
            raise ValueError("Invalid gate")
        wires = [int(v) for v in gate.split()[1:]]
        if max(wires) >= n or len(set(wires)) != len(wires):
            raise ValueError("Invalid circuit operands")
    if type(spec["threshold"]) not in (float, int) or not 0 <= spec["threshold"] <= 1:
        raise ValueError("Expected a probability between 0 and 1")
    if spec["outcome"] not in ("even_parity", "odd_parity") and not re.fullmatch(
        "[01]{%d}" % n, spec["outcome"]
    ):
        raise ValueError("Choose a bitstring, even_parity or odd_parity")
    return {k: spec[k] for k in ("qubits", "gates", "shots")}


def grade(spec, receipt, device, order_id):
    circuit = validate(spec)
    if (
        receipt.get("state") != "DONE"
        or receipt.get("provider") != "IBM Quantum"
        or not receipt.get("provider_job_id")
    ):
        raise ValueError("Expected a completed IBM hardware job")
    if (
        receipt.get("order_id") != order_id
        or receipt.get("device") != device
        or receipt.get("request") != {"device": device, **circuit}
    ):
        raise ValueError("Receipt belongs to a different experiment")
    raw = receipt["raw_shots"]
    if (
        len(raw) != spec["shots"]
        or any(not re.fullmatch("[01]{%d}" % spec["qubits"], b) for b in raw)
        or dict(Counter(raw)) != receipt["counts"]
        or receipt.get("bit_order") != "highest classical bit first"
    ):
        raise ValueError("Malformed hardware shots")
    if sha256(("\n".join(raw) + "\n").encode()).hexdigest() != receipt["raw_sha256"]:
        raise ValueError("Raw hardware shots failed their checksum")
    event = spec["outcome"]
    count = sum(
        (s.count("1") % 2 == int(event == "odd_parity"))
        if event.endswith("_parity")
        else s == event
        for s in raw
    )
    n = len(raw)
    p = count / n
    z = 1.95996398454
    center = (p + z * z / (2 * n)) / (1 + z * z / n)
    radius = z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5 / (1 + z * z / n)
    low = max(0, center - radius)
    high = min(1, center + radius)
    decision = (
        "above_threshold"
        if low > spec["threshold"]
        else "below_threshold"
        if high < spec["threshold"]
        else "inconclusive"
    )
    return dict(
        problem=spec["problem"],
        replicate=spec["replicate"],
        event=event,
        count=count,
        shots=n,
        threshold=spec["threshold"],
        wilson_95=[low, high],
        outcome=decision,
        interpretation="Single-basis outcome rate; interval assumes independent shots at a stable rate.",
        provider_job_id=receipt["provider_job_id"],
        device=device,
        raw_sha256=receipt["raw_sha256"],
    )


async def acquire(spec, state, client):
    async def call(name, args):
        response = await client.call_tool(name, args)
        if response.isError:
            raise ValueError(response.content[0].text)
        return response.structuredContent or json.loads(response.content[0].text)

    circuit = validate(spec)
    request_path = state / "request.json"
    order = "toorus-" + digest(spec)[:48]
    if not request_path.exists():
        offers = (await call("quantum_offers", circuit))["offers"]
        free = next(
            (
                o
                for o in offers
                if o["provider"] == "ibm"
                and o["qpu_usd"] == 0
                and o["submission"] == "allocation_required"
            ),
            None,
        )
        if free is None:
            return dict(
                state="blocked",
                problem=spec["problem"],
                reason="No eligible operator allocation",
            )
        store(
            request_path,
            dict(
                spec=spec,
                device=free["device"],
                order=order,
                committed_utc=datetime.now(timezone.utc).isoformat(),
            ),
        )
    req = json.loads(request_path.read_bytes())
    if req["spec"] != spec or req["order"] != order:
        raise ValueError("Use a new state directory for a different experiment")
    device = req["device"]
    raw_path = state / "hardware.json"
    if not raw_path.exists():
        await call(
            "submit_open_quantum", dict(order_id=order, device=device, **circuit)
        )
        for attempt in range(81):
            receipt = await call("quantum_result", {"order_id": order})
            if receipt["state"] == "DONE":
                grade(spec, receipt, device, order)
                store(raw_path, receipt)
                break
            if receipt["state"] in ("ERROR", "CANCELLED"):
                return dict(
                    state=receipt["state"], problem=spec["problem"], order_id=order
                )
            if attempt == 80:
                return dict(
                    state="pending",
                    problem=spec["problem"],
                    order_id=order,
                    resume="Repeat this invocation",
                )
            await asyncio.sleep(15)
    result = grade(spec, json.loads(raw_path.read_bytes()), device, order)
    store(state / "score.json", result)
    return result


async def remote(spec, state):
    if (state / "hardware.json").exists():
        return await acquire(spec, state, None)
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client

    url = os.environ.get("OO_MCP_URL", "")
    token = os.environ.get("OO_BUYER_TOKEN")
    addr = urlsplit(url)
    if not token or not (
        addr.scheme == "https"
        and addr.hostname
        or addr.scheme == "http"
        and addr.hostname in ("127.0.0.1", "localhost", "::1")
    ):
        return dict(
            state="blocked",
            problem=spec["problem"],
            reason="Requires an operator-provisioned quantum MCP URL and buyer credential",
        )
    async with (
        streamablehttp_client(url, headers={"Authorization": "Bearer " + token}) as (
            r,
            w,
            _,
        ),
        ClientSession(r, w) as client,
    ):
        await client.initialize()
        return await acquire(spec, state, client)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["run", "replay"])
    parser.add_argument("contract", type=Path)
    parser.add_argument(
        "path",
        type=Path,
        help="Run state directory, or an existing hardware receipt for replay",
    )
    args = parser.parse_args(argv)
    spec = json.loads(args.contract.read_bytes())
    validate(spec)
    if args.action == "replay":
        receipt = json.loads(args.path.read_bytes())
        result = grade(spec, receipt, receipt["device"], receipt["order_id"])
        result["acquisition"] = "prior run"
    else:
        result = asyncio.run(remote(spec, args.path))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
