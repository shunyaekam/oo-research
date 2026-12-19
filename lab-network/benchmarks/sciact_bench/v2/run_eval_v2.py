"""Real frontier-LLM 3-arm runner and plain-metrics report generator for SciAct-Eval v2."""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "lab-network"))
    from benchmarks.sciact_bench.v2.arms import (
        DEFAULT_TOORUS_URL,
        VALID_ARMS,
        prepare_arm_workdir,
    )
    from benchmarks.sciact_bench.v2.fault_proxy import FaultProxy
    from benchmarks.sciact_bench.v2.tasks import TASKS, get_task, list_task_ids
    from benchmarks.sciact_bench.v2.verifiers import verify_task
else:
    from .arms import DEFAULT_TOORUS_URL, VALID_ARMS, prepare_arm_workdir
    from .fault_proxy import FaultProxy
    from .tasks import TASKS, get_task, list_task_ids
    from .verifiers import verify_task

DEFAULT_CODEX_MODEL = "gpt-5.6-luna"
# Reference per-1M token pricing snapshot (USD) for rough cost tracking; raw token counts are primary.
MODEL_PRICING_PER_1M: dict[str, tuple[float, float, float]] = {
    "gpt-5.6-luna": (2.50, 0.25, 10.00),  # (input, cached_input, output)
    "gpt-5.6-terra": (2.50, 0.25, 10.00),
    "gpt-6-luna": (5.00, 0.50, 15.00),
    "claude-sonnet": (3.00, 0.30, 15.00),
}


def parse_codex_jsonl(raw_stdout: str) -> dict[str, Any]:
    """Parse `codex exec --json` JSONL stream into exact usage & tool-call telemetry."""
    input_tokens = 0
    cached_input_tokens = 0
    output_tokens = 0
    reasoning_tokens = 0
    tool_calls = 0
    error_retries = 0
    final_message = ""
    errors: list[str] = []

    for line in raw_stdout.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        etype = event.get("type")
        if etype == "turn.completed":
            usage = event.get("usage") or {}
            input_tokens += int(usage.get("input_tokens") or 0)
            cached_input_tokens += int(usage.get("cached_input_tokens") or 0)
            output_tokens += int(usage.get("output_tokens") or 0)
            reasoning_tokens += int(usage.get("reasoning_output_tokens") or 0)
        elif etype == "item.completed":
            item = event.get("item") or {}
            itype = item.get("type")
            if itype == "command_execution":
                tool_calls += 1
                exit_code = item.get("exit_code")
                if isinstance(exit_code, int) and exit_code != 0:
                    error_retries += 1
            elif itype == "agent_message":
                text = item.get("text")
                if isinstance(text, str) and text.strip():
                    final_message = text.strip()
            elif itype == "error":
                msg = item.get("message")
                if msg:
                    errors.append(str(msg))
        elif etype in {"error", "turn.failed"}:
            msg = event.get("message") or (event.get("error") or {}).get("message")
            if msg:
                errors.append(str(msg))

    return {
        "input_tokens": input_tokens,
        "cached_input_tokens": cached_input_tokens,
        "output_tokens": output_tokens,
        "reasoning_output_tokens": reasoning_tokens,
        "tool_calls": tool_calls,
        "error_retries": error_retries,
        "final_message": final_message,
        "driver_errors": errors,
    }


def estimate_usd(
    model: str,
    input_tokens: int,
    cached_input_tokens: int,
    output_tokens: int,
) -> float:
    p_in, p_cache, p_out = MODEL_PRICING_PER_1M.get(model, (3.00, 0.30, 15.00))
    uncached = max(0, input_tokens - cached_input_tokens)
    return round(
        (uncached * p_in + cached_input_tokens * p_cache + output_tokens * p_out) / 1_000_000.0,
        5,
    )


def _run_codex(
    prompt: str,
    workdir: Path,
    env: dict[str, str],
    *,
    model: str,
    timeout_sec: int,
) -> tuple[str, str, int, float, bool]:
    cmd = [
        "codex",
        "exec",
        "--json",
        "-m",
        model,
        "-c",
        'approval_policy="never"',
        "-c",
        "sandbox_workspace_write.network_access=true",
        "--sandbox",
        "workspace-write",
        "--skip-git-repo-check",
        "--cd",
        str(workdir),
        prompt,
    ]
    t0 = time.perf_counter()
    timed_out = False
    try:
        proc = subprocess.run(
            cmd,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
        stdout, stderr, rc = proc.stdout, proc.stderr, proc.returncode
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        stdout = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        rc = 124
    wall_sec = round(time.perf_counter() - t0, 2)
    return stdout, stderr, rc, wall_sec, timed_out


def _run_claude(
    prompt: str,
    workdir: Path,
    env: dict[str, str],
    *,
    model: str,
    timeout_sec: int,
) -> tuple[str, str, int, float, bool]:
    cmd = [
        "claude",
        "-p",
        prompt,
        "--output-format",
        "json",
        "--permission-mode",
        "bypassPermissions",
        "--max-turns",
        "25",
    ]
    if model and model != "default":
        cmd.extend(["--model", model])
    t0 = time.perf_counter()
    timed_out = False
    try:
        proc = subprocess.run(
            cmd,
            cwd=workdir,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
        stdout, stderr, rc = proc.stdout, proc.stderr, proc.returncode
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        stdout = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        rc = 124
    wall_sec = round(time.perf_counter() - t0, 2)
    return stdout, stderr, rc, wall_sec, timed_out


def run_single(
    arm: str,
    task_id: str,
    *,
    driver: str,
    model: str,
    toorus_url: str,
    out_dir: Path,
    timeout_override: int | None = None,
) -> dict[str, Any]:
    """Execute one (arm, task_id) pair in an isolated directory and grade deterministically."""
    task = get_task(task_id)
    timeout_sec = timeout_override or task.timeout_sec
    trace_dir = out_dir / "traces" / arm
    trace_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix=f"sciact_v2_{arm}_{task_id}_") as tmp:
        workdir = Path(tmp) / "work"
        fault_ctx = FaultProxy() if task.requires_fault_proxy else None
        proxy_url: str | None = None
        if fault_ctx is not None:
            fault_ctx.__enter__()
            proxy_url = fault_ctx.base_url

        try:
            arm_ctx = prepare_arm_workdir(
                arm,
                task,
                workdir,
                toorus_url=toorus_url,
                fault_proxy_url=proxy_url,
                offline_mode=(driver == "dry-run"),
            )
            full_prompt = f"{arm_ctx.preamble}\n\n--- TASK ({task.id}: {task.title}) ---\n{task.prompt}\n"

            if driver == "dry-run":
                stdout = json.dumps({"type": "dry_run", "task": task.id, "arm": arm})
                stderr = ""
                rc = 0
                wall_sec = 0.0
                timed_out = False
                telemetry = {
                    "input_tokens": 0,
                    "cached_input_tokens": 0,
                    "output_tokens": 0,
                    "reasoning_output_tokens": 0,
                    "tool_calls": 0,
                    "error_retries": 0,
                    "final_message": "dry-run",
                    "driver_errors": [],
                }
            elif driver == "codex":
                stdout, stderr, rc, wall_sec, timed_out = _run_codex(
                    full_prompt, workdir, arm_ctx.env, model=model, timeout_sec=timeout_sec
                )
                telemetry = parse_codex_jsonl(stdout)
            elif driver == "claude":
                stdout, stderr, rc, wall_sec, timed_out = _run_claude(
                    full_prompt, workdir, arm_ctx.env, model=model, timeout_sec=timeout_sec
                )
                try:
                    cobj = json.loads(stdout)
                    usage = cobj.get("usage") or {}
                    telemetry = {
                        "input_tokens": int(usage.get("input_tokens") or 0),
                        "cached_input_tokens": int(usage.get("cache_read_input_tokens") or 0),
                        "output_tokens": int(usage.get("output_tokens") or 0),
                        "reasoning_output_tokens": 0,
                        "tool_calls": int(cobj.get("num_turns") or 0),
                        "error_retries": 0,
                        "final_message": str(cobj.get("result") or ""),
                        "driver_errors": [str(cobj.get("result"))] if cobj.get("is_error") else [],
                    }
                except json.JSONDecodeError:
                    telemetry = parse_codex_jsonl(stdout)
            else:
                raise ValueError(f"Unsupported driver: {driver!r}")

            ans_path = workdir / "answer.json"
            answer_obj: dict[str, Any] | None = None
            if ans_path.is_file():
                try:
                    parsed = json.loads(ans_path.read_text(encoding="utf-8"))
                    if isinstance(parsed, dict):
                        answer_obj = parsed
                except (OSError, ValueError):
                    answer_obj = None

            verdict = verify_task(task.id, workdir, answer_obj)
        finally:
            if fault_ctx is not None:
                fault_ctx.__exit__(None, None, None)

    raw_sha = hashlib.sha256(stdout.encode("utf-8", errors="replace")).hexdigest()
    usd_cost = estimate_usd(
        model,
        telemetry["input_tokens"],
        telemetry["cached_input_tokens"],
        telemetry["output_tokens"],
    )
    record: dict[str, Any] = {
        "arm": arm,
        "task_id": task.id,
        "tier": task.tier,
        "title": task.title,
        "driver": driver,
        "model": model,
        "pass": 1 if verdict["passed"] else 0,
        "bundle_verified": 1 if verdict["bundle_verified"] else 0,
        "wall_sec": wall_sec,
        "timed_out": timed_out,
        "exit_code": rc,
        "input_tokens": telemetry["input_tokens"],
        "cached_input_tokens": telemetry["cached_input_tokens"],
        "output_tokens": telemetry["output_tokens"],
        "reasoning_output_tokens": telemetry["reasoning_output_tokens"],
        "usd_cost": usd_cost,
        "tool_calls": telemetry["tool_calls"],
        "error_retries": telemetry["error_retries"],
        "raw_trace_sha256": raw_sha,
        "checks": verdict["checks"],
        "answer": answer_obj,
        "driver_errors": telemetry["driver_errors"],
    }

    (trace_dir / f"{task.id}.json").write_text(
        json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (trace_dir / f"{task.id}.stdout.log").write_text(stdout, encoding="utf-8")
    if stderr:
        (trace_dir / f"{task.id}.stderr.log").write_text(stderr, encoding="utf-8")
    return record


def render_report(summary: dict[str, Any]) -> str:
    """Render an honest, plain-metrics Markdown report (zero Dirichlet / rigged weights)."""
    records: list[dict[str, Any]] = summary["records"]
    arms: list[str] = summary["arms"]
    tasks: list[str] = summary["tasks"]

    lines = [
        "# SciAct-Eval v2 — Real-LLM 3-Arm Head-to-Head Report",
        "",
        f"- **Run UTC:** `{summary['run_utc']}`",
        f"- **Driver / Model:** `{summary['driver']}` / `{summary['model']}`",
        f"- **Tasks Run:** `{len(tasks)}` ({', '.join(tasks)})",
        f"- **TOORUS URL:** `{summary['toorus_url']}`",
        "",
        "## Headline Scoreboard (Plain Metrics — Zero Rigged Weights)",
        "",
        "| Arm | Pass Rate | Median Wall Sec | Total Est USD | Total Tool Calls | Error Retries | Bundles Verified |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]

    for arm in arms:
        arm_rows = [r for r in records if r["arm"] == arm]
        n = len(arm_rows)
        passes = sum(r["pass"] for r in arm_rows)
        pct = (100.0 * passes / n) if n else 0.0
        med_wall = statistics.median([r["wall_sec"] for r in arm_rows]) if arm_rows else 0.0
        tot_usd = sum(r["usd_cost"] for r in arm_rows)
        tot_tools = sum(r["tool_calls"] for r in arm_rows)
        tot_err = sum(r["error_retries"] for r in arm_rows)
        bundles = sum(r["bundle_verified"] for r in arm_rows)
        lines.append(
            f"| `{arm}` | **{passes}/{n} ({pct:.0f}%)** | `{med_wall:.1f}s` | `${tot_usd:.4f}` | `{tot_tools}` | `{tot_err}` | `{bundles}` |"
        )

    lines.extend(
        [
            "",
            "## Per-Task Breakdown (All Rows Verbatim)",
            "",
            "| Task | Tier | " + " | ".join(f"`{a}`" for a in arms) + " |",
            "| :--- | :---: | " + " | ".join(":---:" for _ in arms) + " |",
        ]
    )

    by_key = {(r["arm"], r["task_id"]): r for r in records}
    for tid in tasks:
        t = TASKS[tid]
        cells = []
        for arm in arms:
            r = by_key.get((arm, tid))
            if r is None:
                cells.append("—")
            else:
                icon = "PASS" if r["pass"] else "FAIL"
                cells.append(f"**{icon}** ({r['wall_sec']:.0f}s · {r['tool_calls']}cmd · {r['error_retries']}err)")
        lines.append(f"| **{tid}** {t.title} | T{t.tier} | " + " | ".join(cells) + " |")

    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run SciAct-Eval v2 unrigged 3-arm benchmark.")
    parser.add_argument("--driver", choices=["codex", "claude", "dry-run"], default="codex")
    parser.add_argument("--model", default=DEFAULT_CODEX_MODEL)
    parser.add_argument("--arms", default=",".join(VALID_ARMS))
    parser.add_argument("--tasks", default="all")
    parser.add_argument("--toorus-url", default=DEFAULT_TOORUS_URL)
    parser.add_argument("--out-dir", default="")
    parser.add_argument("--timeout-override", type=int, default=None)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args(argv)

    arms = [a.strip() for a in args.arms.split(",") if a.strip()]
    for a in arms:
        if a not in VALID_ARMS:
            raise SystemExit(f"Invalid arm {a!r}; choose from {VALID_ARMS}")
    tasks = list_task_ids() if args.tasks == "all" else [t.strip() for t in args.tasks.split(",") if t.strip()]
    for tid in tasks:
        get_task(tid)

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = (
        Path(args.out_dir)
        if args.out_dir
        else Path(__file__).resolve().parent / "runs" / ts
    )
    out_dir.mkdir(parents=True, exist_ok=True)

    jobs = [(tid, arm) for tid in tasks for arm in arms]
    records_by_key: dict[tuple[str, str], dict[str, Any]] = {}

    def _run_pair(tid: str, arm: str) -> dict[str, Any]:
        print(f"[SciAct-Eval v2] Running {tid} on {arm} ({args.driver}/{args.model})...", flush=True)
        rec = run_single(
            arm,
            tid,
            driver=args.driver,
            model=args.model,
            toorus_url=args.toorus_url,
            out_dir=out_dir,
            timeout_override=args.timeout_override,
        )
        status = "PASS" if rec["pass"] else "FAIL"
        print(
            f"  -> [{tid} / {arm}] {status} | wall={rec['wall_sec']:.1f}s | cmds={rec['tool_calls']} "
            f"| errs={rec['error_retries']} | in_tok={rec['input_tokens']} out_tok={rec['output_tokens']}",
            flush=True,
        )
        return rec

    max_workers = max(1, int(args.workers))
    if max_workers == 1:
        for tid, arm in jobs:
            records_by_key[(tid, arm)] = _run_pair(tid, arm)
    else:
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futs = {pool.submit(_run_pair, tid, arm): (tid, arm) for tid, arm in jobs}
            for fut in as_completed(futs):
                tid, arm = futs[fut]
                records_by_key[(tid, arm)] = fut.result()

    records = [records_by_key[(tid, arm)] for tid, arm in jobs]

    summary = {
        "schema_version": "sciact_eval.v2",
        "run_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "driver": args.driver,
        "model": args.model,
        "toorus_url": args.toorus_url,
        "arms": arms,
        "tasks": tasks,
        "records": records,
    }
    (out_dir / "results_v2.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    report_md = render_report(summary)
    (out_dir / "REPORT_V2.md").write_text(report_md, encoding="utf-8")
    print(f"\nSaved results -> {out_dir / 'results_v2.json'}")
    print(f"Saved report  -> {out_dir / 'REPORT_V2.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
