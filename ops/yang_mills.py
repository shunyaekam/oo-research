"""One flagship research assignment per UTC day, within the shared hosted quota."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
from urllib.parse import urlsplit

from lab import load, write
from ops.hosted import ResearchLimit, model_for
from ops.method_runs import measure

TARGET = "yang-mills-mass-gap"
DIR = Path("campaign/yang-mills")
RELEASE = "certificates/yang-mills-mass-gap/release.json"
NOTEBOOK = ("discovery/yang-mills.md", "checks/yang_mills/spectral-support.md",
            "checks/yang_mills/DenseProbe.lean", "checks/yang_mills/transfer_moments.py",
            "checks/yang_mills/hidden_mode.py")
FIELDS = ("claim", "evidence", "sources", "weakest_step", "next_test", "scope")


def due(root, day):
    return not (root / DIR / (day + ".json")).exists()


def run(root, ask, day):
    folder = root / DIR
    folder.mkdir(parents=True, exist_ok=True)
    history = sorted(folder.glob("????-??-??.json"))
    last = load(history[-1]) if history else None
    review = bool(last and last["stage"] == "solve" and last["result"]["scope"] != "obstruction")
    stage = "math_review" if review else "solve"
    prompt = ("Read discovery/yang-mills.md. State one exact claim, with an independently replayable "
              "derivation or counterexample, precise assumptions and source locations. Return sources "
              "as a JSON array of primary HTTPS links. Use scope obstruction, partial or full_candidate. "
              "Treat a finite or single-group case as partial. A claim of the full theorem needs the "
              "construction and common continuum bound for all required groups. Record missing evidence. ")
    if review:
        prompt += ("Independently reconstruct the statement and try to break the last solver's "
                   "argument below. Recompute from original sources. Identify the first unproved step. ")
    else:
        prompt += ("Attack the latest unresolved step. Use the current source trace of the continuum "
                   "observable family and its first missing physical estimate. If an earlier route stalled, try a "
                   "different concrete construction or bound and explain the difference. ")
    if last:
        prompt += json.dumps(last["result"], ensure_ascii=False)
        if len(history) > 1:
            prompt += "\nEarlier branches, to avoid cycling: " + json.dumps([
                load(path)["result"]["claim"][:450] for path in history[-7:-1]])
    else:
        prompt += json.dumps(load(folder / "start.json"), ensure_ascii=False)
    model, effort = model_for(TARGET, stage)
    try:
        with measure(root, TARGET, stage, "yang-mills-flagship", model=model, reasoning_effort=effort) as metrics:
            result = ask(prompt, FIELDS, problem_id=TARGET, stage=stage, sources=True, notebook=NOTEBOOK, metrics=metrics)
            sources = json.loads(result["sources"])
            if (result["scope"] not in {"obstruction", "partial", "full_candidate"} or
                not isinstance(sources, list) or not sources or
                not all(isinstance(s, str) and urlsplit(s).scheme == "https" and urlsplit(s).hostname for s in sources)):
                raise ValueError("Invalid scope or source list")
            path = folder / (day + ".json")
            write(path, dict(completed_at=datetime.now(timezone.utc).isoformat(), stage=stage,
                             previous=history[-1].name if history else None, result=result))
            metrics.update(outcome="unverified_" + result["scope"], evidence=str(path.relative_to(root)))
    except ResearchLimit:
        return False
    return True


def reviewed_release(payload):
    return (isinstance(payload, dict) and payload.get("target") == TARGET and
            payload.get("scope") == "full_clay_statement" and payload.get("status") == "verified" and
            all(isinstance(payload.get(k), str) and urlsplit(payload[k]).scheme == "https" and
                urlsplit(payload[k]).hostname for k in
                ("statement_audit", "independent_review", "clean_replay", "priority_review")))


def notify_release(root, service):
    """The trusted publication branch, never a research receipt, authorizes the notice."""
    result = subprocess.run(["git", "show", "origin/main:" + RELEASE], cwd=root, capture_output=True, timeout=10)
    if result.returncode:
        return False
    release = json.loads(result.stdout)
    marker = service / "yang-mills-notified.json"
    if not reviewed_release(release) or (marker.exists() and load(marker) == release):
        return False
    subprocess.run(["/usr/bin/osascript", "-e",
                    'display notification "The reviewed four-dimensional proof and evidence are on the lab publication branch." with title "oo research · Yang–Mills mass gap"'],
                   check=True, timeout=12)
    write(marker, release)
    return True
