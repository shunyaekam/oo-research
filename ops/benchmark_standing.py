"""Poll the published ranking once an hour and notify on entering the top 20."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys
from urllib.request import Request, urlopen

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
    for rank, row in enumerate(ranked, 1):
        if row["handle"].casefold() == HANDLE:
            return dict(rank=rank, points=row["points"], contributors=len(ranked))
    return dict(rank=None, points=0, contributors=len(ranked))


def refresh(service):
    path = service / "benchmark-standing.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    now = datetime.now(timezone.utc)
    if old and timedelta(0) <= now - datetime.fromisoformat(old["checked_at"]) < timedelta(hours=1):
        return
    with urlopen(Request(URL, headers={"Cache-Control": "no-cache"}), timeout=12) as response:
        board = json.load(response)
    state = standing(board)
    if (state["rank"] or 21) <= 20 < (old.get("rank") or 21) and sys.platform == "darwin":
        message = f'oo research reached #{state["rank"]} on Unsolved Science with {state["points"]} points.'
        subprocess.run(["osascript", "-e", f'display notification "{message}" with title "oo research"'],
                       check=True, timeout=5)
    write(path, dict(state, checked_at=now.isoformat(), board_updated=board["updated_at"], source=URL))
    print(state)


if __name__ == "__main__":
    refresh(ROOT.parent)
