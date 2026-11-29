"""Throughput from research runs with both token and time records."""
from collections import defaultdict
import math


def hosted_rates(rows):
    """Aggregate output and time over the exact same completed hosted calls."""
    totals = defaultdict(lambda: {"samples": 0, "output_tokens": 0, "hosted_seconds": 0.0})
    for row in rows:
        if row.get("model") is None or row.get("hosted_invoked") is not True or row.get("usage_complete") is not True:
            continue
        seconds = row.get("hosted_elapsed_seconds")
        output = (row.get("usage") or {}).get("output_tokens")
        if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds <= 0:
            continue
        if type(output) is not int or output < 0:
            continue
        group = totals[row["problem_id"]]
        group["samples"] += 1
        group["output_tokens"] += output
        group["hosted_seconds"] += seconds
    return {
        problem: {**group, "hosted_seconds": round(group["hosted_seconds"], 6)}
        for problem, group in sorted(totals.items())
    }
