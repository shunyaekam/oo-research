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


def standing(board):
    ranked = sorted((row for row in board["contributors"] if not row.get("reference")),
                    key=lambda row: -row["points"])
    if not ranked:
        raise ValueError("Empty leaderboard")
    cutoffs = {str(place): ranked[place-1]["points"] if len(ranked) >= place else None
               for place in (5, 10)}
    for rank, row in enumerate(ranked, 1):
        if row["handle"].casefold() == HANDLE:
            return dict(rank=rank, points=row["points"], contributors=len(ranked), cutoffs=cutoffs)
    return dict(rank=None, points=0, contributors=len(ranked), cutoffs=cutoffs)


def refresh(service):
    path = service / "benchmark-standing.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    now = datetime.now(timezone.utc)
    if old.get("cutoffs") and timedelta(0) <= now - datetime.fromisoformat(old["checked_at"]) < timedelta(hours=1):
        return
    response = subprocess.check_output(["curl", "-fsSL", "--max-time", "12", URL], timeout=15)
    board = json.loads(response)
    state = standing(board)
    crossed = any((state["rank"] or 21) <= place < (old.get("rank") or 21) for place in (5, 10, 20))
    if crossed and sys.platform == "darwin":
        message = f'oo research reached #{state["rank"]} on Unsolved Science with {state["points"]} points.'
        subprocess.run(["osascript", "-e", f'display notification "{message}" with title "oo research"'],
                       check=True, timeout=5)
    write(path, dict(state, checked_at=now.isoformat(), board_updated=board["updated_at"], source=URL))
    print(state)


if __name__ == "__main__":
    refresh(ROOT.parent)
