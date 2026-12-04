"""Refresh a source-pinned queue for the Unsolved Science physics campaign."""
import ast
import json
from hashlib import sha256
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lab import load, write

CATALOGUE = "Unsolved Science"
UPSTREAM = "https://github.com/Okidoki9903/unsolved-science"
SITE = "https://unsolvedscience.org"
QUEUE = Path("campaign/unsolved-science/physics-queue.json")
MAX_AGE = timedelta(hours=24)
REFRESH_INTERVAL = timedelta(hours=2)
RULES_SOURCE = "tools/submission_lib.py"
RULES = {
    "verified_solution": "solution",
    "verified_milestone": "milestone",
    "anti_loophole_spec_audit": "spec_audit",
    "milestone_reduction": "reduction",
    "documented_dead_end": "dead_end",
    "independent_replication": "replication",
}


def prior_submissions(problem_id):
    """Bounded public PR title/body search; a match is a lead to read, not a credit decision."""
    if not re.fullmatch(r"[A-Z]+-[0-9]+", problem_id):
        raise ValueError("Unexpected board identifier")
    query = f'repo:Okidoki9903/unsolved-science is:pr in:title,body "{problem_id}"'
    args = urlencode({"q": query, "sort": "updated", "order": "desc", "per_page": 10})
    request = Request("https://api.github.com/search/issues?" + args,
                      headers={"User-Agent": "oo-research", "Accept": "application/vnd.github+json"})
    try:
        with urlopen(request, timeout=5) as response:
            data = json.load(response)
        return dict(matched=data["total_count"], incomplete=data["incomplete_results"],
                    recent=[dict(title=r["title"][:240], url=r["html_url"], state=r["state"]) for r in data["items"][:10]])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        # A transient search failure must not look like zero prior claims.
        return {"unavailable": type(exc).__name__}


def scoring_rules(upstream):
    # Read the current upstream point constants as data. The checked-in built
    # leaderboard can be stale and does not necessarily include new point types.
    tree = ast.parse((upstream / RULES_SOURCE).read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == "POINTS" for target in node.targets):
            values = ast.literal_eval(node.value)
            return {label: values[key] for label, key in RULES.items()}
    raise ValueError("Missing upstream POINTS table")


def fresh(queue, now, max_age=MAX_AGE):
    checked = datetime.fromisoformat(queue["checked_at"])
    return timedelta() <= now - checked < max_age


def physics_problem(row):
    return (
        re.fullmatch(r"PHYS-\d+", row["id"]) is not None
        and row["domain"] == "Physical Sciences"
        and row["field"] == "Physics & Astronomy"
        and row["status"] == "open"
    )


def screen_catalogue(upstream, revision, rows, selected):
    """Rank sources for reading. A title match cannot qualify a problem for solution credit."""
    screening = []
    for row in rows:
        if row["domain"] != "Physical Sciences" or row["field"] != "Physics & Astronomy" or row["status"] != "open":
            continue
        pid = row["id"]
        if not re.fullmatch(r"[A-Z]+-[0-9]+", pid):
            raise ValueError("Invalid catalogue problem ID")
        links = [item["url"] for item in row["sources"]]
        direct = next((url for url in links if re.match(r"https?://(?:www\.)?(?:doi\.org|arxiv\.org)/", url)), None)
        contributions = sorted((upstream / "submissions/solutions" / pid).glob("*.json"))
        reports = [load(path) for path in contributions]
        claimed = any(r["contribution_type"] == "solution" and not r.get("replication_of") for r in reports)
        verifier = row["verification"].get("verifier_repo", "")
        checker = bool(re.fullmatch(r"verifiers/[a-zA-Z0-9_-]+", verifier)
                       and (upstream / verifier / "verify.py").is_file())
        if claimed:
            route = "already_credited"
        elif pid in selected:
            route = "registered"
        elif direct:
            route = "read_primary_source"
        else:
            route = "locate_primary_source"
        title = row["title"].lower()
        focus = bool(re.search(r"quantum|condensed|entangl|ising|spin chain|hubbard", (row["subfield"]+" "+title).lower()))
        concrete = bool(re.search(r"counterexample|finite[- ]|conjecture|spin chain|ising|error.correct|rank bound", title))
        priority = (not checker, not (focus and concrete), not concrete, not focus, pid)
        screening.append((priority, dict(id=pid, title=row["title"], source=direct or next(iter(links), ""),
            route=route, checker=checker, prior_reports=[f"{UPSTREAM}/blob/{revision}/{p.relative_to(upstream).as_posix()}" for p in contributions])))
    return [row for _, row in sorted(screening)]


def build_queue(upstream, revision, now):
    data = upstream / "web/data"
    rows = load(data / "shards/physical-sciences.json")
    physics = {row["id"]: row for row in rows if physics_problem(row)}
    if not physics:
        raise ValueError("No open PHYS physics problems in the upstream shard")
    # Start with reviewed flagship specifications. Bulk literature rows need their own
    # physical scope check before they enter a hosted research queue.
    selected = {pid: row for pid, row in physics.items() if row["source_type"] == "curated_flagship"}
    if not selected:
        raise ValueError("No curated PHYS physics problems in the upstream shard")
    # The board lists some records in the shard and others in an optional seed file.
    seed_path = upstream / "seed/frontier_targets.json"
    seed = load(seed_path) if seed_path.is_file() else []
    seed_rows = seed.get("targets", []) if isinstance(seed, dict) else seed
    seed_records = {r["problem_id"]: r["frontier"] for r in seed_rows
                    if isinstance(r, dict) and r.get("problem_id") and isinstance(r.get("frontier"), dict)}
    records = {}
    for pid, row in physics.items():
        record = row.get("frontier") if isinstance(row.get("frontier"), dict) else seed_records.get(pid)
        if record and record.get("beat_this") and record.get("direction") in {"min", "max"} and record.get("best_known") is not None:
            records[pid] = record
            selected[pid] = row
    sections = load(ROOT / "discovery/benchmark-sections.json")
    by_id = {row["id"]: row for row in rows}
    linked_sections = defaultdict(list)
    for section in sections:
        row = by_id.get(section["parent"])
        if not row or row["status"] != "open" or row["field"] != "Physics & Astronomy":
            continue
        source_urls = [item["url"].replace("http://", "https://") for item in row["sources"]]
        if not any(re.sub(r"v[0-9]+$", "", url) == section["paper"] for url in source_urls):
            continue
        selected[row["id"]] = row
        linked_sections[row["id"]].append(section)
    milestones = defaultdict(list)
    for row in load(data / "milestones.json"):
        milestones[row["parent_problem_id"]].append(row)

    dead_ends = defaultdict(list)
    for row in load(data / "graveyard.json"):
        if row["problem_id"] in selected:
            dead_ends[row["problem_id"]].append({key: row[key] for key in ("approach", "reason", "category")})

    prior = defaultdict(list)
    for pid in sorted(selected):
        for area in ("solutions", "graveyard"):
            for path in sorted((upstream / "submissions" / area / pid).glob("*.json")):
                row = load(path)
                if row["problem_id"] != pid:
                    raise ValueError(f"Contribution path disagrees with problem ID: {path}")
                prior[pid].append(dict(
                    kind=row["contribution_type"], sha256=sha256(path.read_bytes()).hexdigest(),
                    milestone_id=row.get("milestone_id"),
                    replication_of=row.get("replication_of"),
                    status="merged_upstream",
                    summary=row.get("summary") or row.get("reason", ""),
                    source=f"{UPSTREAM}/blob/{revision}/{path.relative_to(upstream).as_posix()}",
                ))
    targets = []
    for pid, row in sorted(selected.items()):
        previous = prior[pid]
        solution_digests = {item["sha256"] for item in previous
                            if item["kind"] == "solution" and not item["replication_of"]}
        sections_for_target = [section for section in linked_sections.get(pid, [])
                               if solution_digests <= {r["sha256"] for r in section.get("reviewed_other_solutions", [])}]
        # The milestone catalogue can still say "open" after its first accepted claim.
        credited_milestones = {item["milestone_id"] for item in previous
                               if item["kind"] == "milestone" and not item["replication_of"]}
        target = dict(
            id=pid, title=row["title"], source=f"{SITE}/problems/#{pid}",
            question=row["statement"], verification=row["verification"],
            sources=row["sources"], subfield=row["subfield"], spec_audit=row["spec_audit"],
            milestones=[dict(item, already_claimed=item["id"] in credited_milestones)
                        for item in milestones[pid]],
            dead_ends=dead_ends[pid], prior_contributions=previous,
        )
        if pid in records:
            targets.append(dict(target, frontier=records[pid], parent_question=row["statement"],
                                question=records[pid]["beat_this"], published_controls=row.get("do_not", [])))
        if not solution_digests and pid not in linked_sections:
            targets.append(target)
        for section in sections_for_target:
            targets.append(dict(target, question=section["question"], research_section=section))
    screening = screen_catalogue(upstream, revision, rows, selected)
    active_sections = {target["id"] for target in targets if "research_section" in target}
    for row in screening:
        if row["id"] in active_sections and row["route"] == "already_credited":
            row["route"] = "registered_other_section"
    return dict(
        checked_at=now.isoformat(), upstream_revision=revision,
        catalogue_source=f"{UPSTREAM}/blob/{revision}/web/data/shards/physical-sciences.json",
        scoring_source=f"{UPSTREAM}/blob/{revision}/{RULES_SOURCE}",
        scoring_rules=scoring_rules(upstream),
        physics_count=len(physics), targets=targets,
        screening=screening,
    )


def refresh(root, upstream, now):
    path = root / QUEUE
    if path.is_file() and "screening" in load(path) and fresh(load(path), now, REFRESH_INTERVAL):
        print("Unsolved Science PHYS queue is current", flush=True)
        return
    if upstream.exists():
        subprocess.run(["git", "-C", str(upstream), "fetch", "--depth=1", "origin", "main"],
                       check=True, timeout=50)
        subprocess.run(["git", "-C", str(upstream), "checkout", "--detach", "FETCH_HEAD"],
                       check=True, timeout=20)
    else:
        subprocess.run(["git", "clone", "--depth=1", "--branch", "main", UPSTREAM + ".git", str(upstream)],
                       check=True, timeout=65)
    revision = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"],
                                       text=True, timeout=10).strip()
    queue = build_queue(upstream, revision, now)
    path.parent.mkdir(parents=True, exist_ok=True)
    write(path, queue)
    print(f"Unsolved Science PHYS {revision[:12]}: {len(queue['targets'])} targets "
          f"from {queue['physics_count']} open catalogue entries", flush=True)


if __name__ == "__main__":
    refresh(ROOT, ROOT.parent / "unsolved-science-upstream", datetime.now(timezone.utc))
