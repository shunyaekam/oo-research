"""Isolated, unrigged 3-arm environments for SciAct-Eval v2.

Arms:
- ``bash_python``: Clean shell with python3/curl/jq, no scientific plugins.
- ``tooluniverse_deferred``: Official Harvard ToolUniverse CLI (``tu``) in PATH.
- ``toorus_cli``: Live TOORUS CLI (``toorus``) pre-authenticated with a $0 guest session.
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path

from .tasks import EvalTask, generate_sample_fits

REPO_ROOT = Path(__file__).resolve().parents[4]
LAB_NETWORK_DIR = REPO_ROOT / "lab-network"
DEFAULT_TOORUS_URL = "https://judy-beverages-hunt-tvs.trycloudflare.com"
VALID_ARMS = ("bash_python", "tooluniverse_deferred", "toorus_cli")


@dataclass(frozen=True)
class ArmContext:
    arm: str
    workdir: Path
    env: dict[str, str]
    preamble: str


def _mint_guest_token(toorus_url: str) -> str:
    req = urllib.request.Request(
        toorus_url.rstrip("/") + "/orgs/guest",
        data=json.dumps({"name": "SciAct-Eval v2 Guest"}).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Idempotency-Key": str(uuid.uuid4()),
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    return str(payload["token"])


def _write_executable(path: Path, script: str) -> None:
    path.write_text(script, encoding="utf-8", newline="\n")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def prepare_arm_workdir(
    arm: str,
    task: EvalTask,
    workdir: Path,
    *,
    toorus_url: str = DEFAULT_TOORUS_URL,
    toorus_token: str | None = None,
    fault_proxy_url: str | None = None,
    offline_mode: bool = False,
) -> ArmContext:
    """Create a clean, isolated working directory and PATH shims for one (arm, task) run."""
    if arm not in VALID_ARMS:
        raise ValueError(f"Unknown arm {arm!r} (expected one of {VALID_ARMS})")

    if workdir.exists():
        shutil.rmtree(workdir)
    workdir.mkdir(parents=True, exist_ok=True)

    if task.generates_sample_fits:
        generate_sample_fits(workdir / "sample_sky.fits.gz")

    env = dict(os.environ)
    # Remove any accidental parent TOORUS env vars so arms stay isolated.
    for key in ("TOORUS_TOKEN", "TOORUS_URL", "SCIACT_FAULT_PROXY_URL"):
        env.pop(key, None)

    if fault_proxy_url:
        env["SCIACT_FAULT_PROXY_URL"] = fault_proxy_url

    arm_bin = workdir / ".arm_bin"
    arm_bin.mkdir(parents=True, exist_ok=True)
    uv_bin = shutil.which("uv") or "uv"

    if arm == "bash_python":
        preamble = (
            "Environment: Standard POSIX shell with `python3`, `curl`, and standard tools. "
            "Solve the scientific task directly and write your final JSON to `answer.json` "
            "in the current working directory. Stay inside the current working directory."
        )
    elif arm == "tooluniverse_deferred":
        prebaked_tu = Path("/tmp/sciact_v2_envs/tu_venv/bin/tu")
        if prebaked_tu.is_file():
            tu_script = f'#!/bin/sh\nexec "{prebaked_tu}" "$@"\n'
        else:
            tu_script = (
                "#!/bin/sh\n"
                f'exec "{uv_bin}" run --no-project --with tooluniverse tu "$@"\n'
            )
        _write_executable(arm_bin / "tu", tu_script)
        _write_executable(workdir / "tu", tu_script)
        env["PATH"] = f"{arm_bin}:{workdir}:{env.get('PATH', '')}"
        preamble = (
            "Environment: Official Harvard ToolUniverse CLI is installed as `./tu` in the current "
            "working directory alongside `python3` and `curl`:\n"
            "  - `./tu find \"<query>\"` — discover tools by natural language\n"
            "  - `./tu info <tool_name>` — inspect exact parameters\n"
            "  - `./tu run <tool_name> '<json_args>'` — execute a tool\n"
            "Use `./tu` (and/or `python3`/`curl`) to solve the task accurately and write your final "
            "JSON to `answer.json` in the current working directory. Stay inside the current working directory."
        )
    else:  # toorus_cli
        token = toorus_token
        if token is None and not offline_mode:
            token = _mint_guest_token(toorus_url)
        env["TOORUS_URL"] = toorus_url
        if token:
            env["TOORUS_TOKEN"] = token
        token_export = f'export TOORUS_TOKEN="{token}"\n' if token else ""
        prebaked_py = Path("/tmp/sciact_v2_envs/toorus_venv/bin/python")
        if prebaked_py.is_file():
            toorus_script = (
                "#!/bin/sh\n"
                f'export TOORUS_URL="{toorus_url}"\n'
                f"{token_export}"
                f'exec "{prebaked_py}" -m engine.cli "$@"\n'
            )
        else:
            toorus_script = (
                "#!/bin/sh\n"
                f'export TOORUS_URL="{toorus_url}"\n'
                f"{token_export}"
                f'export PYTHONPATH="{LAB_NETWORK_DIR}"\n'
                f'exec "{uv_bin}" run --no-project --with httpx --with jsonschema '
                '--with cryptography -- python -m engine.cli "$@"\n'
            )
        _write_executable(arm_bin / "toorus", toorus_script)
        _write_executable(workdir / "toorus", toorus_script)
        env["PATH"] = f"{arm_bin}:{workdir}:{env.get('PATH', '')}"
        preamble = (
            "Environment: TOORUS CLI is installed as `./toorus` in the current working directory "
            "and pre-authenticated (guest `$0` session, live scientific endpoints + real `$0` IBM Quantum Heron QPU) "
            "alongside `python3` and `curl`:\n"
            "  - `./toorus catalog search \"<query>\"` — fast FTS5 tool discovery\n"
            "  - `./toorus catalog get <endpoint_id>` — inspect input schema\n"
            "  - `./toorus call <endpoint_id> --data '<json>' --json` — call endpoint (returns `empirical_receipt`)\n"
            "  - `./toorus bundle <receipt_or_result.json> --out <dir>` — export offline-verifiable proof bundle\n"
            "  - `./toorus plan ...` / `./toorus rfq ...` — EIG planner & spend-capped governance\n"
            "Use `./toorus` (and/or `python3`/`curl`) to solve the task accurately and write your final "
            "JSON to `answer.json` in the current working directory. Stay inside the current working directory."
        )

    return ArmContext(arm=arm, workdir=workdir, env=env, preamble=preamble)
