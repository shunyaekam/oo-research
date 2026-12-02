"""Time-box the board lane and record official score separately from open submissions."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lab import load, write

CONFIG = Path("discovery/sprints/2026-12-02.json")
REPORT = Path("campaign/unsolved-science/sprint-dec02.json")
REPO = "Okidoki9903/unsolved-science"


def active(config, now, points):
    return (datetime.fromisoformat(config["starts_at"]) <= now < datetime.fromisoformat(config["ends_at"])
            and points < config["baseline_points"] + config["target_gain"])


def live(root, now):
    cfg = root / CONFIG
    if not cfg.is_file():
        return False
    config = load(cfg)
    report = root / REPORT
    if report.is_file() and load(report).get("closed"):
        return False
    standing = root / "campaign/unsolved-science/scorecard.json"
    points = load(standing)["board"]["points"] if standing.exists() else config["baseline_points"]
    return active(config, now, points)


def states(numbers):
    if not numbers:
        return {}
    fields = " ".join(f'p{int(n)}:pullRequest(number:{int(n)}){{state}}' for n in numbers)
    query = '{repository(owner:"Okidoki9903", name:"unsolved-science"){' + fields + '}}'
    raw = subprocess.check_output(["gh","api","graphql","-f","query="+query], timeout=15)
    repo = json.loads(raw)["data"]["repository"]
    return {n: repo.get("p"+str(n),{}).get("state","UNKNOWN") for n in numbers}


def refresh(root, now):
    config = load(root / CONFIG)
    out = root / REPORT
    old = load(out) if out.exists() else {}
    end = datetime.fromisoformat(config["ends_at"])
    if old.get("closed"):
        return
    board = load(root / "campaign/unsolved-science/scorecard.json")["board"]
    observed = datetime.fromisoformat(board["checked_at"])
    # Preserve the last in-window observation; a later snapshot cannot establish when points arrived.
    if datetime.fromisoformat(config["starts_at"]) <= observed <= end:
        score = dict(points=board["points"], at=board["checked_at"])
    else:
        score = old.get("score",dict(points=config["baseline_points"], at=config["starts_at"]))
    entries = config["submissions"]
    cached = old.get("states", {})
    checked = old.get("pr_checked_at")
    if not checked or set(cached) != set(entries) or now-datetime.fromisoformat(checked)>=timedelta(minutes=30):
        try:
            cached = states(list(entries))
            checked = now.isoformat()
        except (ValueError, KeyError, OSError, subprocess.SubprocessError, AttributeError):
            pass
    gained = score["points"]-config["baseline_points"]
    potential = sum(item["base_points"] for n,item in entries.items() if cached.get(n)=="OPEN")
    closed = now >= end or gained >= config["target_gain"]
    state = dict(score=score,gained=gained,remaining=max(0,config["target_gain"]-gained),closed=closed,
                 open_base_points=potential,pr_checked_at=checked,states=cached)
    write(out,state)
    lines = ["# 48-hour Unsolved Science sprint", "",
             "2 December 02:15 to 4 December 02:15 Toronto time. Target: gain 1,000 credited points from a baseline of 160.",
             "", f"**Official points: {score['points']} · Change: {gained:+d} · Remaining: {state['remaining']}**",
             "", f"Score observed {score['at']}. Open submissions at listed base rates: {potential} potential points. "
             "Only the official score counts. A merge can precede board publication. "
             "PR states are from the most recent successful check: " + str(checked or "unavailable") + ".",
             "", "| Submission | Category | Listed points | PR state |", "|---|---|---:|---|"]
    for number,item in sorted(entries.items(),key=lambda pair:int(pair[0])):
        lines.append(f"| [#{number} {item['problem']}](https://github.com/{REPO}/pull/{number}) | "
                     f"{item['kind']} | {item['base_points']} | {cached.get(number,'UNKNOWN')} |")
    if closed:
        lines.extend(["","Sprint closed. Final score shown is the last official observation within the window."])
    lines.extend(["","[Official leaderboard](https://unsolvedscience.org/data/leaderboard.json) · "
                  "[Scoring rules](https://github.com/Okidoki9903/unsolved-science/blob/main/CONTRIBUTING.md)",""])
    out.with_suffix(".md").write_text("\n".join(lines))


if __name__ == "__main__":
    refresh(ROOT, datetime.now(timezone.utc))
