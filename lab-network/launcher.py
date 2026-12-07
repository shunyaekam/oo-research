"""Entry points for toorus agents."""

import argparse
import asyncio
import json
import sys
from hashlib import sha256
from pathlib import Path


def _path():
    sys.path.insert(0, str(Path(__file__).resolve().parent / "exchange"))


def digest(fields):
    payload = json.dumps(fields, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(payload.encode()).hexdigest()


async def execute(ns):
    from solver import run

    if ns.action == "resume":
        if ns.select or ns.problem:
            raise ValueError("resume takes only a checkpoint path or - for stdin")
        raw = sys.stdin.read() if ns.inputs == "-" else Path(ns.inputs).read_text()
        checkpoint = json.loads(raw)
        checksum = checkpoint.pop("digest")
        if (
            set(checkpoint) != {"v", "problem", "operation", "args", "select", "result"}
            or checkpoint["v"] != 1
            or digest(checkpoint) != checksum
        ):
            raise ValueError("Invalid checkpoint or checksum")
        action = checkpoint["operation"]
        args = checkpoint["args"]
        immutable = action == "replay_reference_quantum" or (
            action == "check_water_level" and args.get("use_snapshot") is True
        )
        if not immutable:
            checkpoint["result"] = await run(action, args, checkpoint["select"])
    else:
        args = json.loads(sys.stdin.read() if ns.inputs == "-" else ns.inputs)
        if not isinstance(args, dict):
            raise ValueError("Expected a JSON object")
        result = await run(ns.action, args, ns.select)
        if not ns.problem:
            return result
        checkpoint = {
            "v": 1,
            "problem": ns.problem,
            "operation": ns.action,
            "args": args,
            "select": ns.select,
            "result": result,
        }
    return {**checkpoint, "digest": digest(checkpoint)}


def main():
    if __package__:
        from .engine import cli
    else:
        from engine import cli
    if cli.is_platform_command(sys.argv[1:]):
        return cli.main(sys.argv[1:])

    if sys.argv[1:2] == ["problems"]:
        from .measured_problem import main as problems

        sys.exit(problems(sys.argv[2:]))
    if sys.argv[1:2] in (["check"], ["quantum-check"]):
        if sys.argv[1] == "check":
            from .physical_check import main as check
        else:
            from .quantum_check import main as check
        try:
            check(sys.argv[2:])
        except (ValueError, OSError, KeyError) as exc:
            print(json.dumps({"state": "error", "reason": str(exc)}), file=sys.stderr)
            sys.exit(1)
        return
    parser = argparse.ArgumentParser(
        prog="toorus",
        description=(
            "Toorus Physical Reality Execution Layer CLI. "
            "Platform commands: login, catalog, call, balance, topup, org, secret, tool, "
            "plan, campaign, rfq, order, slots, audit, review, feedback, serve, mcp. "
            "Legacy local commands: start, list, describe, resume, problems, check, quantum-check."
        ),
    )
    parser.add_argument(
        "action",
        nargs="?",
        default="start",
        help="start, list, describe, resume, mcp, or a domain operation",
    )
    parser.add_argument(
        "inputs",
        nargs="?",
        default="{}",
        help="JSON arguments, a checkpoint path for resume, or - for stdin",
    )
    parser.add_argument("--select", default="", help="Return one result path")
    parser.add_argument(
        "--problem", help="Return a resumable checkpoint for a problem URL or ID"
    )
    ns = parser.parse_args()
    _path()
    if ns.action == "mcp":
        from solver import compact

        compact.run()
        return
    try:
        print(
            json.dumps(asyncio.run(execute(ns)), separators=(",", ":"), allow_nan=False)
        )
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        sys.exit(1)


def server():
    if __package__:
        from .engine.server import serve
    else:
        from engine.server import serve
    serve()


def full():
    _path()
    from agent import server

    server.run()


def quantum():
    _path()
    from quantum_agent import server

    server.run()


def operator_wallet():
    _path()
    from quantum_http import serve

    serve()


def research_wallet():
    _path()
    from research_http import serve

    serve()
