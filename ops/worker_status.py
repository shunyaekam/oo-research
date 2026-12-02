"""Publish a sampled, public-safe heartbeat separately from scientific evidence."""
import base64
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
from threading import Event, Thread

ENDPOINT = "repos/shunyaekam/oo-research/contents/worker.json"
BRANCH = "worker-status"
TASKS = {
    "mean_check.py": ("Checking the 54-touch quantum-code bound", "codes"),
    "golay43.py": ("Searching for a 43-gate Golay circuit", "codes"),
    "checks/golay/advance.py": ("Rewriting Golay circuits to remove a gate", "codes"),
    "pair_search.py": ("Testing Schmidt bases for quantum magic", "magic"),
    "bmv_search.py": ("Testing a quantum trace bound", "trace"),
    "continuous.py": ("Running the Werner, optical and sphere searches", "notebook"),
    "proof_flow.py": ("Checking the next hosted research assignment", "notebook"),
    "unsolved_science.py": ("Refreshing the Unsolved Science physics queue", "notebook"),
    "excited_pairs.py": ("Bounding optical states with two photon counts", "optics"),
    "coherent_band_search.py": ("Testing optical superpositions", "optics"),
    "three_level_search.py": ("Searching three-level optical states", "optics"),
    "finite_spins.py": ("Checking finite spin chains", "statistical"),
    "literature.py": ("Checking the literature for open problems", "notebook"),
    "git": ("Synchronizing research records", "notebook"),
}


TITLES = {
    "ARXP-30034": "Quantum-walk rank",
    "PHYS-21473": "Quantum gravity: check the scalar mass correction",
    "PHYS-20227": "Quantum zero-return cycles",
    "PHYS-0001": "Quantum error correction",
    "golay43": "Golay circuit search",
    "yang-mills-mass-gap": "Yang–Mills mass gap",
}
STAGES = {
    "independent-benchmark-challenge": "Independent review",
    "reviewed-section-solve": "Proof attempt",
    "benchmark-physics-notebook": "Proof attempt",
    "benchmark-paper-intake": "Read source paper",
    "math_review": "Independent review",
    "priority_review": "Check prior work",
    "solve": "Proof attempt",
}


def title(problem, fallback=None):
    return TITLES.get(problem) or fallback or problem


def next_benchmark(root):
    from ops.scout import benchmark_job
    job = benchmark_job(root)
    if not job:
        return None
    lead, _ = job
    stage = ("Independent review" if "prior_attempt" in lead else
             "Read source paper" if lead.get("source_intake") else "Proof attempt")
    return dict(title=title(lead["id"], lead["title"]), stage=stage)


def last_hosted(root):
    latest = None
    for path in (root / "campaign/method-runs").glob("*.json"):
        try:
            row = json.loads(path.read_text())
            if row.get("hosted_invoked") is not True or row.get("status") == "running":
                continue
            start = datetime.fromisoformat(row["started_at"])
            if latest and start <= latest[0]:
                continue
            stage = STAGES.get(row.get("method")) or STAGES.get(row["stage"], "Research")
            outcome = {"timeout": "Timed out", "failed": "Failed"}.get(row["status"])
            if not outcome:
                outcome = (row.get("outcome") or row["status"]).replace("_", " ").capitalize()
            finished = start + timedelta(seconds=row.get("elapsed_seconds") or 0)
            latest = start, dict(title=title(row["problem_id"]), stage=stage,
                                 at=finished.isoformat(), outcome=outcome)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return latest[1] if latest else None


class Heartbeat:
    def __init__(self, service):
        self.service = service
        self.task = ("Starting research cycle", "notebook")
        self.stop = Event()
        self.thread = Thread(target=self.loop, daemon=True)
        self.sha = None
        self.last_key = None
        self.last = None
        self.hosted = service/"active-hosted.json"

    def start(self):
        self.hosted.unlink(missing_ok=True)
        os.environ["OO_WORKER_HOSTED_STATUS"] = str(self.hosted)
        self.thread.start()

    def command(self, args):
        self.task = next((value for arg in args for value in
                          [TASKS.get(str(arg)) or TASKS.get(Path(str(arg)).name)] if value),
                         ("Running lab checks and preparing records", "notebook"))

    def send(self, state):
        task, field = self.task
        data = dict(state=state, task=task, field=field,
                    observed_at=datetime.now(timezone.utc).isoformat())
        root = self.service / "checkout"
        try:
            stamp = (root / "campaign/agent-dispatch.json").stat().st_mtime_ns
            if self.last_key != stamp or state != "running":
                self.last = last_hosted(root)
                self.last_key = stamp
            data["focus"] = dict(last=self.last, next=next_benchmark(root))
        except (OSError, ValueError, TypeError, KeyError):
            data["focus"] = dict(last=self.last, next=None)
        if state == "running" and self.hosted.exists():
            try:
                host = json.loads(self.hosted.read_text())
                os.kill(host["pid"], 0)
                stage = STAGES.get(host.get("method")) or STAGES.get(host.get("stage"), "Research")
                data.update(task=title(host["problem"]) + " · " + stage, hosted=True,
                            model=host["model"])
            except (OSError, ValueError, KeyError):
                pass
        try:
            if self.sha is None:
                existing = subprocess.run(["gh","api",ENDPOINT+"?ref="+BRANCH,"--jq",".sha"],
                                          capture_output=True,text=True,timeout=10)
                self.sha = existing.stdout.strip() if existing.returncode == 0 else ""
            payload = dict(branch=BRANCH, message="Report lab worker state",
                           content=base64.b64encode(json.dumps(data).encode()).decode())
            if self.sha:
                payload["sha"] = self.sha
            result = subprocess.run(["gh","api","-X","PUT",ENDPOINT,"--input","-","--jq",".content.sha"],
                                    input=json.dumps(payload),capture_output=True,text=True,timeout=20,check=True)
            self.sha = result.stdout.strip()
        except (OSError,subprocess.SubprocessError) as exc:
            self.sha = None
            print(f"Worker heartbeat unavailable ({type(exc).__name__}); continuing research.",flush=True)

    def loop(self):
        while not self.stop.is_set():
            self.send("running")
            self.stop.wait(25)

    def finish(self, state):
        self.stop.set()
        self.thread.join()
        self.send(state)
