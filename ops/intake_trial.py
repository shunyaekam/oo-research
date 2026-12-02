"""Prospective comparison of web-only intake and intake with a computation notebook."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

ROOT = Path(__file__).resolve().parents[1]
NAME = "intake-computation-v1"
START = datetime(2026, 12, 2, 7, tzinfo=timezone.utc)
END = START + timedelta(days=14)
ARMS = ("web-only", "compute")


def assignment(problem, at):
    if START <= at < END:
        return ARMS[sha256((NAME + "/" + problem).encode()).digest()[0] % 2]
    return None


def report(root, at):
    campaign = root / "campaign"
    groups = {arm: [] for arm in ARMS}
    for path in (campaign / "method-runs").glob("*.json"):
        row = json.loads(path.read_bytes())
        if row.get("trial") == NAME and row.get("hosted_invoked") is True:
            groups[row["trial_arm"]].append(row)
    lines = ["# Quantum and physics intake experiment", "",
             "Enrollment runs from 2 December at 07:00 UTC through 16 December at 07:00 UTC (exclusive). "
             "Each problem ID keeps the same assignment across retries. "
             "The computation arm gets a sandboxed Python notebook. Both arms use the same model routing and checks.",
             "", "| Arm | Distinct problems | Starts | Finished | Timed out | Median finished seconds | Fully metered starts | Measured input + output tokens |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for arm, rows in groups.items():
        times = [r["elapsed_seconds"] for r in rows if r["status"] == "completed"]
        usage = [r["usage"] for r in rows if r.get("usage_complete") and r.get("usage")]
        tokens = sum(u["input_tokens"] + u["output_tokens"] for u in usage)
        latency = f"{median(times):.1f}" if times else "—"
        token_display = f"{tokens:,}" if usage else "—"
        lines.append(f"| {arm} | {len({r['problem_id'] for r in rows})} | {len(rows)} | {len(times)} | "
                     f"{sum(r['status']=='timeout' for r in rows)} | {latency} | {len(usage)} | {token_display} |")
    lines += ["", "## Seven-day outcomes", "",
              "Grade one outcome per problem, including failed starts. The primary endpoint is a new scoped result "
              "independently reproduced against the source with a linked replay, by seven days after first dispatch. "
              "Formal or exact scope is recorded by the adjudicator. Known results and controls receive zero for this endpoint. "
              "Missing judgments stay visible. Rankings and literature corrections are separate outcomes.",
              "", "| Arm | Still within seven days | Mature, awaiting judgment | Reproduced | Judged without reproduction | Mature yield if all missing fail |",
              "|---|---:|---:|---:|---:|---:|"]
    judgments = json.loads((root / "discovery/solver-methods/intake-judgments.json").read_bytes())
    for arm, rows in groups.items():
        first = {}
        for row in rows:
            start = datetime.fromisoformat(row["started_at"])
            pid = row["problem_id"]
            first[pid] = min(start, first.get(pid, start))
        counts = [0, 0, 0, 0]
        for pid, start in first.items():
            cutoff = start + timedelta(days=7)
            if at < cutoff:
                counts[0] += 1
            elif pid not in judgments:
                counts[1] += 1
            else:
                j = judgments[pid]
                if j["outcome"] not in {"reproduced", "no_reproduction"} or not j.get("source") or not j.get("review"):
                    raise ValueError("Incomplete trial judgment: " + pid)
                if j["outcome"] == "reproduced" and not (j.get("replay") and j.get("reproduced_at")):
                    raise ValueError("Missing replay for " + pid)
                success = (j["outcome"] == "reproduced" and
                           start <= datetime.fromisoformat(j["reproduced_at"]) <= cutoff)
                counts[2 if success else 3] += 1
        mature = sum(counts[1:])
        rate = f"{counts[2]}/{mature}" if mature else "—"
        lines.append(f"| {arm} | " + " | ".join(map(str, counts)) + f" | {rate} |")
    lines.extend(["", "### Adjudication queue", ""])
    for arm, rows in groups.items():
        for pid in sorted({r["problem_id"] for r in rows}):
            attempts = sorted((r for r in rows if r["problem_id"] == pid), key=lambda r: r["started_at"])
            links = ", ".join(f"[{r['status']}](method-runs/{r['run_id']}.json)" for r in attempts)
            lines.append(f"- {pid} · {arm} · {links}")
    if not any(groups.values()):
        lines.append("No eligible hosted intakes have started in the enrollment window.")
    lines.extend(["", "Compare arms after the last follow-up on 23 December. Give absolute differences, "
                  "sample size, missing judgments, token coverage, and the result with every missing judgment counted as a failure. "
                  "The same problem appearing on different source lists can correlate observations. Small samples cannot establish a speedup.", ""])
    return "\n".join(lines)


if __name__ == "__main__":
    path = ROOT / "campaign/intake-trial.md"
    path.write_text(report(ROOT, datetime.now(timezone.utc)))
