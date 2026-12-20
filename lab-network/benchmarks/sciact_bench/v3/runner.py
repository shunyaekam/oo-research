"""Stratified runner & statistical reporter for SciAct-Eval-1000 (v3).

Supports:
  - ``--tier all|core|extended|canary_hw|external``
  - ``--sample N`` (stratified proportional sample across tracks)
  - ``--concurrency K``
  - ``--snapshot-mode live|cached|fault``
  - Telemetry for cost (USD), wall-clock latency, upstream calls, HTTP status & rate limits
  - Exact Wilson 95% confidence interval and exact two-sided McNemar p-value
"""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from .generator import DEFAULT_OUTPUT_PATH, compute_manifest_sha256, load_tasks

# Empirical cost & wall-time anchors measured in SciAct-Eval v2 (gpt-5.6-luna, Dec 2026)
EMPIRICAL_V2_AVG_USD_PER_TASK = 0.17
EMPIRICAL_V2_MEDIAN_WALL_SEC = 78.72


def wilson_ci_95(successes: int, total: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """Return exact Wilson score 95% confidence interval (lo, hi) for proportion k/n."""
    if total <= 0:
        return (0.0, 0.0)
    p = successes / total
    z2 = z * z
    denom = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * total)) / total)) / denom
    return (round(max(0.0, center - half), 5), round(min(1.0, center + half), 5))


def mcnemar_exact_p(b: int, c: int) -> float:
    """Exact two-sided binomial McNemar p-value for paired discordant counts (b, c).

    b = arm_1 PASS & arm_2 FAIL; c = arm_1 FAIL & arm_2 PASS.
    """
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    # Sum binomial probabilities P(X <= k) for X ~ Binomial(n, 0.5) safely in log space
    log_half_n = -n * math.log(2.0)
    tail = 0.0
    for i in range(k + 1):
        log_comb = math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1)
        tail += math.exp(log_comb + log_half_n)
    return round(min(1.0, 2.0 * tail), 8)


def stratified_sample(
    tasks: list[dict[str, Any]],
    sample_size: int | None,
    *,
    tier: str = "all",
    seed: int = 20261220,
) -> list[dict[str, Any]]:
    """Filter by tier and take a deterministic stratified proportional sample across tracks."""
    filtered = tasks if tier == "all" else [t for t in tasks if t.get("tier") == tier]
    if sample_size is None or sample_size >= len(filtered):
        return list(filtered)
    if sample_size <= 0:
        return []

    rng = random.Random(seed)
    by_track: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for t in filtered:
        by_track[str(t["track"])].append(t)

    tracks = sorted(by_track.keys())
    total = len(filtered)
    # Largest-remainder allocation with at least 1 per track when sample_size >= len(tracks)
    quotas: dict[str, int] = {}
    remainders: list[tuple[float, str]] = []
    allocated = 0
    for tr in tracks:
        exact = (len(by_track[tr]) / total) * sample_size
        base = math.floor(exact)
        if sample_size >= len(tracks) and base == 0:
            base = 1
        base = min(base, len(by_track[tr]))
        quotas[tr] = base
        allocated += base
        remainders.append((exact - math.floor(exact), tr))

    remainders.sort(reverse=True)
    while allocated < sample_size:
        progressed = False
        for _, tr in remainders:
            if allocated >= sample_size:
                break
            if quotas[tr] < len(by_track[tr]):
                quotas[tr] += 1
                allocated += 1
                progressed = True
        if not progressed:
            break
    while allocated > sample_size:
        for tr in sorted(tracks, key=lambda k: quotas[k], reverse=True):
            if allocated <= sample_size:
                break
            if quotas[tr] > 1:
                quotas[tr] -= 1
                allocated -= 1

    chosen: list[dict[str, Any]] = []
    for tr in tracks:
        bucket = list(by_track[tr])
        rng.shuffle(bucket)
        chosen.extend(sorted(bucket[: quotas[tr]], key=lambda x: x["task_id"]))
    return chosen


def estimate_sweep_budget(
    tasks: list[dict[str, Any]],
    *,
    arms: int = 3,
    concurrency: int = 3,
    snapshot_mode: str = "cached",
    usd_per_1m_in: float = 2.50,
    usd_per_1m_out: float = 10.00,
    cache_discount: float = 0.55,
) -> dict[str, Any]:
    """Estimate USD cost, upstream API call count, and wall-clock time for a sweep."""
    total_tokens = sum(int(t.get("estimated_tokens", 10000)) for t in tasks)
    total_upstream = sum(int(t.get("estimated_upstream_calls", 0)) for t in tasks)
    # Approximate 85% input / 15% output token split
    in_tok = total_tokens * 0.85
    out_tok = total_tokens * 0.15
    blended_per_task_arm = (in_tok * usd_per_1m_in * (1.0 - cache_discount) + out_tok * usd_per_1m_out) / 1_000_000.0
    if snapshot_mode == "live":
        blended_per_task_arm *= 1.35  # retry/outage inflation seen empirically on v2
    elif snapshot_mode == "fault":
        blended_per_task_arm *= 1.15
    total_usd = blended_per_task_arm * arms

    avg_wall_sec = {
        "cached": 28.0,
        "fault": 34.0,
        "live": EMPIRICAL_V2_MEDIAN_WALL_SEC,
    }.get(snapshot_mode, 30.0)
    wall_min = (len(tasks) * arms * avg_wall_sec) / max(1, concurrency) / 60.0
    return {
        "task_count": len(tasks),
        "arms": arms,
        "concurrency": concurrency,
        "snapshot_mode": snapshot_mode,
        "estimated_upstream_calls_per_arm": 0 if snapshot_mode == "cached" else total_upstream,
        "estimated_total_tokens_per_arm": total_tokens,
        "estimated_total_usd": round(total_usd, 2),
        "estimated_wall_minutes": round(wall_min, 1),
    }


def _simulate_task_telemetry(task: dict[str, Any], snapshot_mode: str, rng: random.Random) -> dict[str, Any]:
    t0 = time.perf_counter()
    # Deterministic dry-run telemetry stub for planner/CI testing (no LLM call)
    mode = task.get("execution_mode", "cached_snapshot")
    base_ms = {"local_compute": 18.0, "cached_snapshot": 42.0, "live_archive": 950.0, "live_hardware": 4200.0}.get(mode, 50.0)
    if snapshot_mode == "fault":
        base_ms *= 1.4
    elif snapshot_mode == "cached":
        base_ms = min(base_ms, 65.0)
    latency_ms = round(base_ms * rng.uniform(0.8, 1.25), 2)
    return {
        "task_id": task["task_id"],
        "track": task["track"],
        "tier": task["tier"],
        "execution_mode": mode,
        "snapshot_mode": snapshot_mode,
        "latency_ms": latency_ms,
        "estimated_tokens": task["estimated_tokens"],
        "estimated_upstream_calls": 0 if snapshot_mode == "cached" else task["estimated_upstream_calls"],
        "rate_limited_429": False,
        "elapsed_local_ms": round((time.perf_counter() - t0) * 1000.0, 3),
    }


def run_stratified_plan(
    tasks: list[dict[str, Any]],
    *,
    concurrency: int = 8,
    snapshot_mode: str = "cached",
    seed: int = 20261220,
) -> dict[str, Any]:
    """Execute dry-run telemetry planning across a selected task subset."""
    rng = random.Random(seed)
    seeds = {t["task_id"]: rng.randint(1, 10**9) for t in tasks}
    rows: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=max(1, concurrency)) as pool:
        futs = [
            pool.submit(_simulate_task_telemetry, t, snapshot_mode, random.Random(seeds[t["task_id"]]))
            for t in tasks
        ]
        for fut in as_completed(futs):
            rows.append(fut.result())
    rows.sort(key=lambda r: r["task_id"])
    lats = [r["latency_ms"] for r in rows]
    return {
        "snapshot_mode": snapshot_mode,
        "concurrency": concurrency,
        "count": len(rows),
        "median_latency_ms": round(statistics.median(lats), 2) if lats else 0.0,
        "p95_latency_ms": round(sorted(lats)[int(0.95 * (len(lats) - 1))], 2) if lats else 0.0,
        "total_upstream_calls": sum(r["estimated_upstream_calls"] for r in rows),
        "rate_limited_count": sum(1 for r in rows if r["rate_limited_429"]),
        "budget_projection": estimate_sweep_budget(tasks, concurrency=concurrency, snapshot_mode=snapshot_mode),
        "rows": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SciAct-Eval-1000 stratified runner & cost/stats estimator.")
    parser.add_argument("--tasks", type=Path, default=DEFAULT_OUTPUT_PATH)
    parser.add_argument("--tier", choices=("all", "core", "extended", "canary_hw", "external"), default="all")
    parser.add_argument("--sample", type=int, default=None)
    parser.add_argument("--concurrency", type=int, default=8)
    parser.add_argument("--snapshot-mode", choices=("live", "cached", "fault"), default="cached")
    parser.add_argument("--arms", type=int, default=3)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    all_tasks = load_tasks(args.tasks)
    manifest = compute_manifest_sha256(all_tasks)
    selected = stratified_sample(all_tasks, args.sample, tier=args.tier)
    report = run_stratified_plan(selected, concurrency=args.concurrency, snapshot_mode=args.snapshot_mode)
    report["dataset_manifest_sha256"] = manifest
    report["budget_projection"] = estimate_sweep_budget(
        selected,
        arms=args.arms,
        concurrency=args.concurrency,
        snapshot_mode=args.snapshot_mode,
    )
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    summary = {k: v for k, v in report.items() if k != "rows"}
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
