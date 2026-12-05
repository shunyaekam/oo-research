"""Poll the published ranking once an hour and track the top-ten cutoff and notify on crossing a target."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lab import write

URL = "https://unsolvedscience.org/data/leaderboard.json"
HANDLE = "shunyaekam"
POINT_TARGET = 250


def standing(board):
    ranked = sorted((row for row in board["contributors"] if not row.get("reference")),
                    key=lambda row: -row["points"])
    if not ranked:
        raise ValueError("Empty leaderboard")
    cutoffs = {str(place): ranked[place-1]["points"] if len(ranked) >= place else None
               for place in (5, 10)}
    for rank, row in enumerate(ranked, 1):
        if row["handle"].casefold() == HANDLE:
            return dict(rank=rank, points=row["points"], contributors=len(ranked), cutoffs=cutoffs,
                        full_solutions=row["solved_count"], credited_by_type={
                            key: row.get(key) for key in ("spec_audits", "reductions_created",
                                "dead_ends_logged", "milestones_verified", "wet_lab_predictions", "lab_confirmations")})
    return dict(rank=None, points=0, contributors=len(ranked), cutoffs=cutoffs, full_solutions=0, credited_by_type={})


def refresh(service):
    path = service / "benchmark-standing.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    now = datetime.now(timezone.utc)
    if (old.get("point_target") == POINT_TARGET and "full_solutions" in old and old.get("cutoffs")
            and timedelta(0) <= now - datetime.fromisoformat(old["checked_at"]) < timedelta(hours=1)):
        return old
    response = subprocess.check_output(["curl", "-fsSL", "--max-time", "12", URL], timeout=15)
    board = json.loads(response)
    state = standing(board)
    crossed = any((state["rank"] or 21) <= place < (old.get("rank") or 21) for place in (5, 10, 20))
    state["point_target"] = POINT_TARGET
    state["points_remaining"] = max(POINT_TARGET - state["points"], 0)
    reached_points = state["points"] >= POINT_TARGET and old.get("points", 0) < POINT_TARGET
    if (crossed or reached_points) and sys.platform == "darwin":
        message = f'oo research reached #{state["rank"]} on Unsolved Science with {state["points"]} points.'
        subprocess.run(["osascript", "-e", f'display notification "{message}" with title "oo research"'],
                       check=True, timeout=5)
    state.update(checked_at=now.isoformat(), board_updated=board["updated_at"], source=URL)
    write(path, state)
    print(state)
    return state


if __name__ == "__main__":
    from ops.method_report import cost
    from ops.unsolved_science import QUEUE
    state = refresh(ROOT.parent)
    queue = json.loads((ROOT / QUEUE).read_text())
    ids = {r["id"] for r in queue.get("screening", []) + queue["targets"]}
    rows = [json.loads(p.read_text()) for p in (ROOT / "campaign/method-runs").glob("*.json")]
    observed = [r for r in rows if r["problem_id"] in ids]
    seconds, tokens, coverage = cost(observed)
    complete = [r["usage"] for r in observed if r.get("model") and r.get("hosted_invoked", True)
                and r.get("usage_complete") and r.get("usage")]
    totals = {key: sum(u[key] for u in complete) if complete and all(isinstance(u.get(key), int) for u in complete) else None
              for key in ("input_tokens", "cached_input_tokens", "output_tokens")}
    report = dict(board=state, measured_worker=dict(recorded_runs=len(observed), job_seconds=seconds,
                  input_output_tokens=tokens, complete_usage_totals=totals, hosted_token_coverage=coverage,
                  scope="Scheduled worker receipts for current physics catalogue IDs. Input tokens include cached inputs. Interactive work and cash cost are unmeasured."))
    write(ROOT / "campaign/unsolved-science/scorecard.json", report)
