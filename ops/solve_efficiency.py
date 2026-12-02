"""Compare worker scheduling policies using recorded attempts and linked outcomes."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from functools import cache
from hashlib import sha256
from heapq import heappop, heappush
import json
import math
from pathlib import Path
import re
from statistics import median
import subprocess
import sys
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ops.method_runs import TOKEN_FIELDS
from ops.witness import fingerprint

DAILY = "71dfc852a5dd8a6e3bf800037ba2ef46e7e0291d"
PARALLEL = "965c4aa18053a69ad981cf367a287d0f14488384"
EPOCHS = {
    "hourly": "Hourly",
    "daily_serial": "Daily serial",
    "daily_parallel": "Daily parallel",
    "unclassified": "Unclassified",
}
GIT_SHA = re.compile(r"[0-9a-f]{40}")
EXACT_REPLAYS = {
    ("checks/golay_certificate.py", "signed_47_cnot_witness"): "47-CNOT signed witness, above the 43-CNOT target",
    ("checks/sharp_qubit.py", "single_rail_order_cover_replayed"): "Restricted single-rail order cover",
}
BOARD_PATH = "campaign/unsolved-science/scorecard.json"
CERTIFICATES_PATH = "certificates/index.json"
LEFT_TO_SOLVE_PATH = "site/left-to-solve/accepted.json"
RESOLUTIONS_PATH = "discovery/resolutions"


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, text=True, capture_output=True)


def ref_hash(root, ref):
    result = git(root, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}")
    return result.stdout.strip() if result.returncode == 0 else None


def git_json(root, revision, path):
    if revision is None:
        return None
    result = git(root, "show", revision + ":" + path)
    return json.loads(result.stdout) if result.returncode == 0 else None


def revision_classifier(root, daily=DAILY, parallel=PARALLEL):
    def ancestor(a, b):
        return git(root, "merge-base", "--is-ancestor", a, b).returncode == 0

    available = bool(ref_hash(root, daily) and ref_hash(root, parallel) and ancestor(daily, parallel))
    hourly = set(git(root, "rev-list", daily + "^").stdout.splitlines()) if available else set()
    daily_serial = (set(git(root, "rev-list", "--ancestry-path", daily + "..HEAD").stdout.splitlines())
                    if available else set())
    daily_parallel = (set(git(root, "rev-list", "--ancestry-path", parallel + "..HEAD").stdout.splitlines())
                      if available else set())

    @cache
    def classify(revision):
        if not available or not isinstance(revision, str) or not GIT_SHA.fullmatch(revision):
            return "unclassified"
        if revision in hourly:
            return "hourly"
        if revision == parallel or revision in daily_parallel:
            return "daily_parallel"
        if revision == daily:
            return "daily_serial"
        if not ref_hash(root, revision):
            return "unclassified"
        if ancestor(parallel, revision):
            return "daily_parallel"
        if revision in daily_serial or ancestor(daily, revision):
            return "daily_serial"
        if ancestor(revision, daily):
            return "hourly"
        return "unclassified"

    return classify, available


def timestamp(value):
    if isinstance(value, str):
        try:
            result = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if result.tzinfo is not None:
                return result.astimezone(timezone.utc)
        except ValueError:
            pass
    return None


def duration(value):
    return value if type(value) in (float, int) and math.isfinite(value) and value >= 0 else None


def timed(rows, field):
    values = [value for row in rows if (value := duration(row.get(field))) is not None]
    return {"seconds": round(sum(values), 6) if values else None, "covered": len(values), "runs": len(rows)}


def window(rows):
    starts = [start for row in rows if (start := timestamp(row.get("started_at"))) is not None]
    intervals = sorted(
        (start, start + timedelta(seconds=elapsed))
        for row in rows
        if (start := timestamp(row.get("started_at"))) is not None
        and (elapsed := duration(row.get("elapsed_seconds"))) is not None
    )
    last = max(starts + [end for _, end in intervals], default=None)
    occupied = timedelta()
    end = None
    for start, finish in intervals:
        if end is None or end < start:
            occupied += finish - start
        elif end < finish:
            occupied += finish - end
        end = max(end, finish) if end is not None else finish
    peak = 0
    active = []
    for start, finish in intervals:
        if finish == start:
            continue
        while active and active[0] <= start:
            heappop(active)
        heappush(active, finish)
        peak = max(peak, len(active))
    return {
        "first_start_utc": min(starts).isoformat() if starts else None,
        "last_observation_utc": last.isoformat() if last is not None else None,
        "started_span_seconds": (max(starts) - min(starts)).total_seconds() if len(starts) >= 2 else None,
        "wall_span_seconds": ((last - min(starts)).total_seconds()
                              if intervals or len(starts) >= 2 else None),
        "occupied_wall_seconds": occupied.total_seconds() if intervals else None,
        "peak_overlapping_intervals": peak if intervals else None,
        "starts_with_timestamp": len(starts),
        "runs_with_full_interval": len(intervals),
        "runs": len(rows),
    }


def invoked(row):
    return bool(row.get("model")) and row.get("hosted_invoked") is True


def valid_usage(row):
    counts = row.get("usage")
    return (isinstance(counts, dict)
            and all(type(counts.get(field)) is int and counts[field] >= 0 for field in TOKEN_FIELDS)
            and counts["cached_input_tokens"] <= counts["input_tokens"])


def token_totals(rows):
    if not rows:
        return None
    totals = {field: sum(row["usage"][field] for row in rows) for field in TOKEN_FIELDS}
    totals["uncached_input_tokens"] = totals["input_tokens"] - totals["cached_input_tokens"]
    totals["cached_share_of_input"] = (
        round(totals["cached_input_tokens"] / totals["input_tokens"], 6) if totals["input_tokens"] else None
    )
    return totals


def stats(rows):
    hosted = [row for row in rows if invoked(row)]
    observed = [row for row in hosted if valid_usage(row)]
    complete = [row for row in observed if row.get("usage_complete") is True]
    return {
        "runs": len(rows),
        "distinct_problems": len({row["problem_id"] for row in rows}),
        "status": dict(sorted(Counter(row["status"] for row in rows).items())),
        "outcomes": dict(sorted(Counter(row.get("outcome") or "unreported" for row in rows).items())),
        "evidence_kinds": dict(sorted(Counter(row["evidence_kind"] for row in rows if row.get("evidence_kind")).items())),
        "stage_seconds": timed(rows, "elapsed_seconds"),
        "wall": window(rows),
        "hosted_intended": sum(bool(row.get("model")) for row in rows),
        "hosted_confirmed": len(hosted),
        "hosted_no_invocation": sum(bool(row.get("model")) and row.get("hosted_invoked") is False for row in rows),
        "hosted_unknown_invocation": sum(bool(row.get("model")) and row.get("hosted_invoked") is None for row in rows),
        "hosted_status": dict(sorted(Counter(row["status"] for row in hosted).items())),
        "hosted_stage_wall": window(hosted),
        "hosted_agent_seconds": timed(hosted, "hosted_elapsed_seconds"),
        "tokens": {
            "invocations": len(hosted),
            "with_observed_usage": len(observed),
            "with_complete_usage": len(complete),
            "observed_totals": token_totals(observed),
            "complete_totals": token_totals(complete),
        },
    }


def phase(row):
    stage, method = row["stage"], row["method"]
    if stage == "math_review" or method.startswith("independent-"):
        return "independent_review"
    if method in {"benchmark-paper-intake", "source-screen", "source-screen-and-notebook"}:
        return "intake"
    if method in {"benchmark-physics-notebook", "continue-scored-lemma", "pinned-lean-repair"}:
        return "exploratory_notebook"
    return stage


def is_benchmark(row):
    return row["problem_id"].startswith(("PHYS-", "ARXP-"))


def relative_path(root, name):
    if not isinstance(name, str):
        return None
    path = Path(name)
    if not path.is_absolute() and ".." not in path.parts and (root / path).is_file():
        return root / path
    return None


@cache
def read_json(path):
    return json.loads(path.read_text()) if path.is_file() else None


def exact_checks(root, rows):
    """Use typed checker output. A scout verdict or a PDF citation alone provides no replay."""
    found = {}
    contracts = read_json(root / "discovery/proof-contracts.json") or {}
    for row in rows:
        if row["status"] != "completed" or not (path := relative_path(root, row.get("evidence"))):
            continue
        problem, outcome = row["problem_id"], row.get("outcome")
        scope = EXACT_REPLAYS.get((row["method"], outcome)) if row["stage"] == "replay" else None
        identity = (outcome, row["evidence"])
        if row["method"] == "notebook-witness" and row["stage"] == "solve":
            packet = read_json(path)
            contract = contracts.get(problem)
            if (not contract or row.get("contract_hash") != fingerprint(contract) or
                    packet.get("contract_hash") != row.get("contract_hash") or packet.get("problem_id") != problem):
                continue
            attempt_number = row.get("attempt_number")
            attempts = packet["attempts"]
            if type(attempt_number) is not int or not 0 < attempt_number <= len(attempts):
                continue
            attempt = attempts[attempt_number - 1]
            identity = row.get("witness_hash")
            if (not identity or identity != attempt.get("witness_hash") or
                    identity != fingerprint(attempt.get("witness")) or "rejection" in attempt):
                continue
            result = attempt.get("result", {})
            mode = contract["mode"]
            if mode == "scoped_proof" and result.get("kernel_checked") is True:
                scope = "Kernel-checked supporting proof"
            elif mode in {"full_counterexample", "full_construction", "full_optimum", "scoped_test"}:
                if result.get("decisive") is True and outcome == "decisive_witness" and mode.startswith("full_"):
                    scope = "Decisive checker result awaiting any applicable release"
                elif result.get("decisive") is False and outcome == "bounded_result":
                    scope = "Exact bounded checker result"
        if scope:
            found.setdefault((problem, identity), {
                "problem": problem, "run_id": row["run_id"], "scope": scope, "evidence": row["evidence"],
            })
    return list(found.values())


def benchmark_review_pairs(root, rows, classify):
    pairs = []
    for row in rows:
        if (row["method"] != "independent-benchmark-challenge" or row["status"] != "completed"
                or not invoked(row)):
            continue
        evidence = row.get("evidence")
        suffix = "-challenge.json"
        if not isinstance(evidence, str) or not evidence.startswith("campaign/scouting/") or not evidence.endswith(suffix):
            continue
        base = evidence.removesuffix(suffix) + ".json"
        seed = read_json(root / base)
        review = read_json(root / evidence)
        if not seed or not review or seed["lead"]["id"] != row["problem_id"] or review["lead"]["id"] != row["problem_id"]:
            continue
        start, finish = timestamp(seed.get("completed_at")), timestamp(review.get("completed_at"))
        job_start, elapsed = timestamp(row.get("started_at")), duration(row.get("elapsed_seconds"))
        if not start or not finish or not job_start or elapsed is None:
            continue
        if not start <= job_start <= finish <= job_start + timedelta(seconds=elapsed, milliseconds=1):
            continue
        pairs.append({"review_epoch": classify(row.get("revision")), "problem": row["problem_id"],
                      "review_run_id": row["run_id"], "original_receipt": base, "review_receipt": evidence,
                      "seconds_to_completed_review": (finish - start).total_seconds()})
    return pairs


def source_snapshot(root, rows, classify, publication_ref):
    revision = ref_hash(root, publication_ref)
    board_file = read_json(root / BOARD_PATH)
    board = board_file.get("board") if isinstance(board_file, dict) else None
    left_to_solve = git_json(root, revision, LEFT_TO_SOLVE_PATH)
    index = git_json(root, revision, CERTIFICATES_PATH)
    certificates = None
    if index is not None:
        certificates = []
        by_witness = defaultdict(list)
        for row in rows:
            if row.get("outcome") == "decisive_witness" and row["status"] == "completed":
                key = row["problem_id"], row.get("contract_hash"), row.get("witness_hash")
                by_witness[key].append(row)
        for problem, entry in sorted(index.items()):
            path = "certificates/" + entry["file"]
            certificate = git_json(root, revision, path)
            link = None
            if certificate and certificate.get("witness") is not None:
                key = problem, certificate.get("contract_hash"), fingerprint(certificate["witness"])
                research = certificate.get("research_commit")
                if isinstance(research, str) and GIT_SHA.fullmatch(research):
                    candidates = by_witness[key]
                    linked = [row for row in candidates if git_json(
                        root, research, "campaign/method-runs/" + row["run_id"] + ".json"
                    ) == row]
                    if len(linked) == 1:
                        row = linked[0]
                        link = {"run_id": row["run_id"], "epoch": classify(row.get("revision"))}
            certificates.append({"problem": problem, "path": path, "worker_solve": link})
    resolutions = None
    if revision is not None:
        paths = git(root, "ls-tree", "-r", "--name-only", revision, "--", RESOLUTIONS_PATH).stdout.splitlines()
        resolutions = []
        for path in paths:
            if not path.endswith(".json"):
                continue
            entry = git_json(root, revision, path)
            if (entry.get("scope") == "full" and entry.get("decision") == entry.get("math_verdict") == "accepted"
                    and entry.get("prior_art_verdict") == "cleared"):
                resolutions.append({"problem": entry["problem_id"], "path": path,
                                    "review_scope": entry.get("review_scope")})
    return {
        "publication_ref": publication_ref,
        "publication_revision": revision,
        "release_certificates": certificates,
        "editorial_full_resolutions": resolutions,
        "left_to_solve": ({"accepted_entries": left_to_solve["solutions"], "path": LEFT_TO_SOLVE_PATH}
                          if left_to_solve is not None else None),
        "unsolved_science": board,
    }


def build(root, *, publication_ref="origin/main", daily=DAILY, parallel=PARALLEL):
    read_json.cache_clear()
    classify, boundaries_available = revision_classifier(root, daily, parallel)
    files = sorted((root / "campaign/method-runs").glob("*.json"))
    receipt_hash = sha256()
    groups = {epoch: [] for epoch in EPOCHS}
    by_id = {}
    for path in files:
        content = path.read_bytes()
        row = json.loads(content)
        identifier = row["run_id"]
        if path.stem != identifier or identifier in by_id:
            raise ValueError(f"Unexpected or duplicate run ID in {path.name}")
        receipt_hash.update(path.name.encode() + b"\0" + content + b"\0")
        by_id[identifier] = row
        groups[classify(row.get("revision"))].append(row)
    inventory = source_snapshot(root, by_id.values(), classify, publication_ref)
    pairs = benchmark_review_pairs(root, by_id.values(), classify)
    exact_by_epoch = defaultdict(list)
    ordered = sorted(by_id.values(), key=lambda row: (
        timestamp(row.get("started_at")) or datetime.max.replace(tzinfo=timezone.utc), row["run_id"]
    ))
    for check in exact_checks(root, ordered):
        exact_by_epoch[classify(by_id[check["run_id"]].get("revision"))].append(check)
    cohorts = {}
    for epoch, rows in groups.items():
        by_phase = defaultdict(list)
        for row in rows:
            by_phase[phase(row)].append(row)
        matched = [c["problem"] for c in (inventory["release_certificates"] or [])
                   if c["worker_solve"] and c["worker_solve"]["epoch"] == epoch]
        delays = [x["seconds_to_completed_review"] for x in pairs if x["review_epoch"] == epoch]
        cohorts[epoch] = {
            "all_runs": stats(rows),
            "benchmark_runs": stats([row for row in rows if is_benchmark(row)]),
            "phases": {name: stats(group) for name, group in sorted(by_phase.items())},
            "paired_review_turnaround": {"pairs": len(delays), "median_seconds": median(delays) if delays else None,
                                         "min_seconds": min(delays, default=None), "max_seconds": max(delays, default=None)},
            "exact_checker_outputs": exact_by_epoch[epoch],
            "attributed_release_certificates": matched if inventory["release_certificates"] is not None else None,
            "accepted_external_full_solves": None,
        }

    reset = "campaign/quantum-control/reset"
    unassigned = []
    if all((root / reset / filename).is_file() for filename in ("result.md", "review.md", "check.py")):
        unassigned.append({"problem": "ARXP-30016", "scope": "Independently upheld transient reset result",
                           "evidence": reset + "/review.md"})
    return {
        "schema_version": 1,
        "sources": {"receipts": "campaign/method-runs/*.json", "receipt_count": len(files),
                    "receipt_fingerprint_sha256": receipt_hash.hexdigest()},
        "boundaries": {"daily_serial": daily, "daily_parallel": parallel, "available": boundaries_available},
        "cohorts": cohorts,
        "benchmark_review_pairs": sorted(pairs, key=lambda pair: pair["review_run_id"]),
        "unattributed_reviewed_outputs": unassigned,
        "publication_and_board": inventory,
    }


def number(value, digits=0):
    return "—" if value is None else f"{value:,.{digits}f}"


def counts(tallies):
    return ", ".join(f"{label.replace('_', ' ')} {count:,}" for label, count in tallies.items()) or "—"


def seconds_time(entry):
    return f"{number(entry['seconds'], 1)} ({entry['covered']}/{entry['runs']})"


def usage_line(bundle, field):
    totals = bundle[field] or {}
    return " / ".join(number(totals.get(key)) for key in
                      ("input_tokens", "cached_input_tokens", "uncached_input_tokens", "output_tokens"))


def local_link(path, title):
    return f"[{title}](../{path})"


def render(report):
    cohorts = report["cohorts"]
    lines = [
        "# Worker solve efficiency",
        "",
        f"Compared {report['sources']['receipt_count']:,} method-run receipts. Worker revisions are classified by Git ancestry.",
        f"[Daily serial began at `{report['boundaries']['daily_serial'][:8]}`](https://github.com/shunyaekam/oo-research/commit/{report['boundaries']['daily_serial']}). "
        f"[Daily parallel began at `{report['boundaries']['daily_parallel'][:8]}`](https://github.com/shunyaekam/oo-research/commit/{report['boundaries']['daily_parallel']}).",
        "Hourly covers ancestors of the serial change. Daily serial runs descend from the serial change and predate the parallel change in ancestry. "
        "Daily parallel runs descend from the parallel change. Each change itself belongs to its new cohort.",
        "— indicates unavailable, unattributed, or insufficient observations. An empty cohort has zero recorded runs.",
        "",
        "## Benchmark workload",
        "",
        "Benchmark rows have PHYS or ARXP identifiers. Failure, timeout and running receipts remain in the stage denominators. "
        "The hosted figures use confirmed model invocations, including unsuccessful calls. Budget denials removed before invocation leave no attempt receipt.",
        "",
        "| Policy | Benchmark runs / distinct problems | Benchmark status | Hosted confirmed / intended | Confirmed hosted status |",
        "|---|---:|---|---:|---|",
    ]
    if not report["boundaries"]["available"]:
        lines.insert(5, "Policy history is unavailable in this checkout. All receipts are unclassified.")
    for key, label in EPOCHS.items():
        data = cohorts[key]["benchmark_runs"]
        lines.append(f"| {label} | {data['runs']:,} / {data['distinct_problems']:,} | {counts(data['status'])} | "
                     f"{data['hosted_confirmed']:,} / {data['hosted_intended']:,} | {counts(data['hosted_status'])} |")
    lines.extend([
        "",
        "Stage wall time uses receipt start and duration. Calendar span includes gaps between observations. "
        "Occupied wall time merges overlapping intervals. Agent seconds sum the separate hosted durations and can include overlapping work. "
        "The receipts do not record the precise start of each hosted subprocess, so both wall fields use stage intervals for confirmed hosted calls.",
        "",
        "| Policy | First hosted stage start (UTC) | Last hosted stage observation (UTC) | Hosted stage calendar span (h) | Hosted stage occupied wall (s) and interval coverage | Peak overlapping hosted stages | Hosted agent seconds and coverage |",
        "|---|---|---|---:|---:|---:|---:|",
    ])
    for key, label in EPOCHS.items():
        data = cohorts[key]["benchmark_runs"]
        wall = data["hosted_stage_wall"]
        span = wall["wall_span_seconds"]
        lines.append(f"| {label} | {wall['first_start_utc'] or '—'} | {wall['last_observation_utc'] or '—'} | "
                     f"{number(span / 3600 if span is not None else None, 2)} | "
                     f"{number(wall['occupied_wall_seconds'], 1)} ({wall['runs_with_full_interval']}/{wall['runs']}) | "
                     f"{number(wall['peak_overlapping_intervals'])} | {seconds_time(data['hosted_agent_seconds'])} |")
    lines.extend([
        "",
        "## Benchmark tokens",
        "",
        "Observed totals include valid partial usage when recorded. Complete totals use only the calls marked complete. "
        "Input includes cache hits. Cached and uncached input break that input total down. Token totals describe this ledger and cash costs are unmeasured.",
        "",
        "| Policy | Any usage / complete usage / confirmed calls | Observed input / cached / uncached / output | Complete input / cached / uncached / output |",
        "|---|---:|---:|---:|",
    ])
    for key, label in EPOCHS.items():
        tokens = cohorts[key]["benchmark_runs"]["tokens"]
        lines.append(f"| {label} | {tokens['with_observed_usage']} / {tokens['with_complete_usage']} / {tokens['invocations']} | "
                     f"{usage_line(tokens, 'observed_totals')} | {usage_line(tokens, 'complete_totals')} |")
    lines.extend([
        "",
        "## Review turnaround",
        "",
        "Pairs use the linked original scouting receipt and the independent challenge’s completion time. "
        "They are grouped by the review run’s revision. The interval measures queueing and execution after the original completed. "
        "Failed, missing and unfinished challenges remain in the workload above. Paired turnaround is conditional on a completed review.",
        "",
        "| Review policy | Completed pairs | Median minutes | Range in minutes |",
        "|---|---:|---:|---:|",
    ])
    for key, label in EPOCHS.items():
        summary = cohorts[key]["paired_review_turnaround"]
        center, low, high = (summary[f"{name}_seconds"] for name in ("median", "min", "max"))
        span = f"{number(low / 60, 1)}–{number(high / 60, 1)}" if low is not None else "—"
        lines.append(f"| {label} | {summary['pairs']} | {number(center / 60 if center is not None else None, 1)} | {span} |")
    lines.extend([
        "",
        "## All tracked work by phase",
        "",
        "The phase follows the recorded stage, with method-specific labels for intake, exploratory notebooks and independent review. "
        "Stage seconds sum durations across recorded jobs. Failed local search stages and hosted preflight failures are included.",
        "",
        "| Policy | Phase | Runs | Status | Stage seconds and coverage | Hosted confirmed / intended | Complete usage / confirmed calls |",
        "|---|---|---:|---|---:|---:|---:|",
    ])
    for key, label in EPOCHS.items():
        cohort = cohorts[key]
        for name, data in [("All phases", cohort["all_runs"]), *cohort["phases"].items()]:
            lines.append(f"| {label} | {name.replace('_', ' ')} | {data['runs']:,} | {counts(data['status'])} | "
                         f"{seconds_time(data['stage_seconds'])} | {data['hosted_confirmed']}/{data['hosted_intended']} | "
                         f"{data['tokens']['with_complete_usage']}/{data['tokens']['invocations']} |")
    lines.extend([
        "",
        "## Scientific outputs and acceptance",
        "",
        "Exact outputs require a typed deterministic check outside the proposing notebook or a recorded independent replay. "
        "This is a conservative tally of identifiable checker receipts, including bounded checks. "
        "Scout shortlists, model review verdicts and numerical screens are tracked as run outcomes in the JSON. "
        "The same identifiable checked object counts once, at its first recorded check.",
        "",
        "| Policy | Distinct exact outputs linked to ledger | Publication certificates linked to a worker solve | Accepted external full solves attributable to policy |",
        "|---|---:|---:|---:|",
    ])
    for key, label in EPOCHS.items():
        cohort = cohorts[key]
        matched = cohort["attributed_release_certificates"]
        lines.append(f"| {label} | {len(cohort['exact_checker_outputs']) if cohort['all_runs']['runs'] else '—'} | "
                     f"{len(matched) if matched is not None and cohort['all_runs']['runs'] else '—'} | — |")
    lines.extend([
        "",
        "| Policy | Benchmark verdicts and outcomes | Explicit evidence kinds |",
        "|---|---|---|",
    ])
    for key, label in EPOCHS.items():
        data = cohorts[key]["benchmark_runs"]
        lines.append(f"| {label} | {counts(data['outcomes'])} | {counts(data['evidence_kinds'])} |")
    lines.append("")
    for key, label in EPOCHS.items():
        for item in cohorts[key]["exact_checker_outputs"]:
            record = local_link(f"campaign/method-runs/{item['run_id']}.json", "run receipt")
            lines.append(f"- {label}, {item['problem']}. {item['scope']}. "
                         f"{local_link(item['evidence'], 'Evidence')} and {record}.")
    for item in report["unattributed_reviewed_outputs"]:
        lines.append(f"- {item['problem']}. {item['scope']} with no linked worker attempt. {local_link(item['evidence'], 'Independent review')}.")
    if lines[-1]:
        lines.append("")
    sources = report["publication_and_board"]
    board = sources["unsolved_science"]
    certificates = sources["release_certificates"]
    left_to_solve = sources["left_to_solve"]
    if board:
        lines.append(f"- Unsolved Science snapshot checked {board['checked_at']}. "
                     f"{number(board.get('full_solutions'))} total credited full solutions and {number(board.get('points'))} points. "
                     f"{local_link(BOARD_PATH, 'Leaderboard receipt')}.")
    else:
        lines.append("- Unsolved Science leaderboard receipt unavailable.")
    if certificates is None:
        lines.append("- Publication-branch certificate index unavailable.")
    else:
        lines.append(f"- Publication branch holds {len(certificates)} replay certificate entries at "
                     f"[`{sources['publication_revision'][:8]}`](https://github.com/shunyaekam/oo-research/blob/"
                     f"{sources['publication_revision']}/{CERTIFICATES_PATH}). "
                     "Worker attribution requires the matching witness, contract and receipt in the certificate's research revision.")
    for item in sources["editorial_full_resolutions"] or []:
        lines.append(f"- {item['problem']} has a full editorial resolution with internal review. "
                     f"{item['review_scope'] or ''} "
                     f"[Publication decision](https://github.com/shunyaekam/oo-research/blob/"
                     f"{sources['publication_revision']}/{item['path']}).")
    if left_to_solve is None:
        lines.append("- Left to Solve accepted-entry register unavailable.")
    else:
        entries = left_to_solve["accepted_entries"]
        outcomes = Counter(entry.get("outcome") or "unreported" for entry in entries)
        lines.append(f"- Left to Solve accepted-entry snapshot by outcome. {counts(dict(sorted(outcomes.items())))}. "
                     f"Board credit remains unattributed by policy. "
                     f"[Accepted-entry register](https://github.com/shunyaekam/oo-research/blob/"
                     f"{sources['publication_revision']}/{LEFT_TO_SOLVE_PATH}).")
    lines.extend([
        "",
        "## Limits",
        "",
        "These are descriptive, unequal-length observations of an evolving queue, with changes in assignments, models, evidence and task difficulty. "
        "The ledger covers instrumented worker stages. Interactive work, scheduler waiting outside paired reviews, external review delay and activity before instrumentation are unmeasured. "
        "A faster completed review measures a shorter review loop. Time and tokens per accepted external full solution remain unavailable without linked acceptances and complete exposure.",
    ])
    return "\n".join(lines) + "\n"


def write_atomic(path, content):
    with NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as temporary:
        temporary.write(content)
    Path(temporary.name).replace(path)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--publication-ref", default="origin/main")
    parser.add_argument("--output-dir", type=Path, help="Defaults to the campaign directory in the checkout.")
    args = parser.parse_args()
    report = build(args.root.resolve(), publication_ref=args.publication_ref)
    output = args.output_dir or args.root / "campaign"
    output.mkdir(parents=True, exist_ok=True)
    write_atomic(output / "solve-efficiency.json", json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    write_atomic(output / "solve-efficiency.md", render(report))


if __name__ == "__main__":
    main()
