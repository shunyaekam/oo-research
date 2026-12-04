"""Screen one external intake lead against primary sources within the shared model quota."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import re
from pathlib import Path
import sys
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from lab import load,write
from ops.witness import fingerprint
from ops import unsolved_science


def source_key(url):
    parsed=urlsplit(url)
    if parsed.hostname=="arxiv.org":
        match=re.fullmatch(r"/(?:abs|html|pdf)/(\d{4}\.\d{4,5})(?:v\d+)?(?:\.pdf)?",parsed.path)
        if match:
            return "arxiv:"+match[1]
    return url.rstrip("/").replace("open-quantum-problems.vercel.app","openquantumproblems.com")


def eligible(row):
    scope=row.get("physics") or row["source"] in {"IQOQI Vienna","QIQCOP Zoo"} or "mathematical physics" in row.get("topics",[])
    status=row.get("status","").lower()
    return scope and row.get("kind") in {"problem","catalogue"} and status in {
        "open","unsolved","active","improved","partially resolved","partially solved","partial","partially open"}


def pending(root):
    # A versioned candidate gets one fresh challenge before more source scouting.
    for spec in sorted((root/"discovery/candidate-reviews").glob("*.json")):
        candidate = load(spec)
        note = spec.with_suffix(".md").read_text()
        key = fingerprint([candidate, note])[:24]
        receipt = root/"campaign/scouting"/("audit-"+key+".json")
        if not archived(candidate) and not receipt.exists():
            return dict(candidate, question=candidate["title"], candidate_note=note), receipt
    parked_file = root/"discovery/parked-board-methods.json"
    parked = load(parked_file) if parked_file.exists() else {}
    cards=load(root/"discovery/targets.json")
    admitted={source_key(c["source"]) for c in cards}
    catalogue_links={source_key(url) for c in cards for url in c["evidence_checked"]}
    reply = human_followup(root)
    if reply:
        return reply
    benchmark = benchmark_job(root)
    if benchmark:
        return benchmark
    pool = []
    for index in sorted((root/"campaign/catalogue-index").glob("*.json")):
        for row in load(index)["rows"]:
            if row["source"] == "Left to Solve" or not eligible(row) or source_key(row["url"]) in catalogue_links:
                continue
            title=row["title"].lower()
            # This is a reading order for a literature scout, not a difficulty estimate.
            concrete=any(word in title for word in ("counterexample","construction","circuit","finite-dimensional","smallest"))
            lead=dict(id=row["id"],source=row["url"],question=row["title"],title=row["title"],
                      catalogue=row["source"],listed_status=row.get("status"),topics=row.get("topics",[]))
            manageable=str(row.get("difficulty","")).startswith(("1/5","2/5"))
            pool.append((0 if manageable and concrete else 1 if concrete else 3,lead))
    for batch in sorted((root/"campaign/intake").glob("*.json"),reverse=True):
        pool.extend((2,lead) for lead in load(batch))

    def order(item):
        priority, lead = item
        subject = " ".join([lead.get("catalogue",""), lead["title"], *lead.get("topics",[])]).lower()
        focus = any(word in subject for word in ("quantum", "quant-ph", "gr-qc", "gravit", "spacetime",
                                                 "black hole", "entangl", "foundations", "relativity"))
        return not focus, priority, lead["id"]

    for _, lead in sorted(pool, key=order):
        if archived(lead) or source_key(lead["source"]) in admitted or lead["source"] in parked:
            continue
        identity = ([lead["catalogue"], lead["id"], lead["question"], lead["listed_status"]] if "catalogue" in lead
                    else [lead["source"], lead["question"]])
        path = root/"campaign/scouting"/(fingerprint(identity)[:24]+".json")
        if not path.exists():
            return lead, path
    return None


def archived(lead):
    return (lead.get("catalogue") == "Left to Solve"
            or urlsplit(lead["source"]).hostname in {"lefttosolve.com", "www.lefttosolve.com"})


def reviewed_section_job(root, lead, challenge):
    """A registered experiment gets one solve and, for a claimed advance, one review."""
    section = lead.get("research_section", {})
    if not section.get("next_test") or not section.get("worksheet") or not challenge.is_file():
        return None
    review = load(challenge)["review"]
    if review["verdict"] != "shortlist" or not review.get("remaining_obligation", "").strip():
        return None
    materials = [section[key] for key in ("worksheet", "family_proof", "diameter_three", "frontier_note", "rank_checker")
                 if section.get(key)]
    digests = [sha256((root / name).read_bytes()).hexdigest() for name in materials]
    key = fingerprint([challenge.stem, review["remaining_obligation"], section["next_test"], digests])[:24]
    return followup_job(lead, challenge, key, review["remaining_obligation"])


def followup_job(lead, challenge, key, next_test):
    attempt = challenge.with_name("continue-" + key + ".json")
    job = dict(lead, continuation=True, remaining_obligation=next_test,
               basis_receipt=challenge.name)
    if not attempt.exists():
        return job, attempt
    result = load(attempt)["review"]
    audit = attempt.with_name(attempt.stem + "-challenge.json")
    if (result["verdict"] == "shortlist" and result.get("evidence_kind") == "new_claim"
            and result.get("proof_or_witness", "").strip() and not audit.exists()):
        return dict(job, prior_attempt=result, basis_receipt=attempt.name), audit
    return None


def benchmark_job(root, *, exclude=(), only=None, quantum_only=False):
    queue_path = root / unsolved_science.QUEUE
    if not queue_path.is_file():
        return None
    queue = load(queue_path)
    if not unsolved_science.fresh(queue, datetime.now(timezone.utc)):
        return None
    now = datetime.now(timezone.utc)
    skipped = set(exclude)
    rows = queue.get("screening", []) + queue["targets"]
    if only is not None:
        skipped.update(row["id"] for row in rows if row["id"] != only)
    if quantum_only:
        ids = {row["id"] for row in rows if quantum_topic(row)}
        skipped.update(row["id"] for row in rows if row["id"] not in ids)
    fallback = None
    while True:
        job = pick_benchmark(root, queue, skipped)
        if not job:
            return fallback
        lead, path = job
        state_path = retry_state_path(path)
        if not state_path.exists():
            return job
        state = load(state_path)
        job = dict(lead, previous_timeouts=state["timeouts"]), path
        if state["timeouts"] < 2 or now >= datetime.fromisoformat(state["last_timeout"]) + timedelta(hours=2):
            return job
        # Prefer a different eligible problem during the cooldown. Keep the
        # original job available when it is the only real work in the queue.
        if fallback is None:
            fallback = job
        skipped.add(lead["id"])


def quantum_topic(row):
    return re.search(r"quantum|qubit|entangl|lindblad|stabilizer|ising|spin chain|hubbard",
                     row["title"] + " " + row.get("subfield", ""), re.I) is not None


def benchmark_wave(root, primary, slots):
    """Keep the lead assignment, then select other quantum questions with distinct sources."""
    if not slots:
        return []
    jobs = [primary]
    ids = {primary[0]["id"]}
    sources = {source_key(primary[0]["source"])}
    while len(jobs) < slots:
        job = benchmark_job(root, exclude=ids, quantum_only=True)
        if job is None:
            break
        item, _ = job
        ids.add(item["id"])
        source = source_key(item["source"])
        if source not in sources:
            jobs.append(job)
            sources.add(source)
    return jobs


def retry_state_path(receipt):
    return receipt.parent / "timeouts" / receipt.name


def record_timeout(receipt, now):
    path = retry_state_path(receipt)
    count = load(path)["timeouts"] if path.exists() else 0
    path.parent.mkdir(parents=True, exist_ok=True)
    write(path, dict(timeouts=count + 1, last_timeout=now))


def pick_benchmark(root, queue, skipped):
    handoff = root / "discovery/unsolved-science-inflight.json"
    in_flight = load(handoff) if handoff.is_file() else {}
    next_attempt = None
    continuation = None
    # A source-checked numbered question with a runnable control precedes an open-ended survey.
    screened = queue.get("screening", [])
    ready = {r["id"] for r in screened if r["checker"]}
    targets = sorted(queue["targets"], key=lambda item: ("frontier" not in item, "research_section" not in item, item["id"] not in ready))
    for target in targets:
        if target["id"] in skipped:
            continue
        # Refreshes and new reports supply context. Only a changed benchmark contract
        # opens a fresh attempt for a previously researched statement.
        contract = [target["id"], target["question"], target["verification"], target["milestones"]]
        section = target.get("research_section", {})
        if section.get("next_test"):
            contract.append([section["family_proof"], section["next_test"]])
        if "frontier" in target:
            # Editorial dates and neighboring milestone updates do not reopen a finished record attempt.
            record = target["frontier"]
            contract = [target["id"], "board-record", target["question"], target["verification"],
                        {key: record.get(key) for key in ("quantity", "direction", "best_known", "bounds", "checker")}]
        key = fingerprint(contract)[:24]
        path = root / "campaign/scouting" / ("phys-" + key + ".json")
        lead = dict(target, catalogue=unsolved_science.CATALOGUE, listed_status="open",
                    upstream_revision=queue["upstream_revision"])
        if target["id"] in in_flight:
            lead["local_handoff"] = in_flight[target["id"]]
        if not path.exists():
            if next_attempt is None:
                next_attempt = lead, path
            continue
        challenge = path.with_name(path.stem + "-challenge.json")
        review = load(path)["review"]
        if (not challenge.exists() and review["verdict"] == "shortlist"
                and review.get("proof_or_witness", "").strip()):
            lead["prior_attempt"] = {field: review[field] for field in
                                     ("primary_sources", "proof_or_witness", "remaining_obligation")}
            return lead, challenge
        if continuation is None:
            continuation = reviewed_section_job(root, lead, challenge)
    if continuation:
        return continuation
    # Complete reviews and work on an actual checker or registered subsection first.
    if next_attempt and (not screened or next_attempt[0]["id"] in ready or "research_section" in next_attempt[0] or "frontier" in next_attempt[0]):
        return next_attempt
    next_source = None
    followup = None
    followup_file = root / "discovery/benchmark-followups.json"
    registered = load(followup_file) if followup_file.exists() else {}
    def source_priority(row):
        subject = row["title"].lower()
        bounded = any(word in subject for word in ("qubit", "finite", "channel", "circuit", "query complexity",
                                                    "quantum control", "quantum walk", "contextuality"))
        return (row["id"] in in_flight, not quantum_topic(row), not bounded)

    for row in sorted(screened, key=source_priority):
        if row["id"] in skipped or row["route"] != "read_primary_source":
            continue
        key = fingerprint([row["id"], row["source"], row["title"]])[:24]
        path = root / "campaign/scouting" / ("source-" + key + ".json")
        lead = dict(row, catalogue=unsolved_science.CATALOGUE, question=row["title"],
                    source_intake=True, upstream_revision=queue["upstream_revision"])
        if row["id"] in in_flight:
            lead["local_handoff"] = in_flight[row["id"]]
        if not path.exists():
            if next_source is None:
                next_source = lead, path
            continue
        review = load(path)["review"]
        challenge = path.with_name(path.stem + "-challenge.json")
        if (review["verdict"] == "shortlist" and not challenge.exists()
                and review.get("evidence_kind", "new_claim") == "new_claim"):
            for field in ("statement", "primary_sources", "settlement_test", "proof_or_witness", "remaining_obligation"):
                lead[field] = review[field]
            lead.update(question=review["statement"], source_intake=False, prior_attempt=review)
            return lead, challenge
        if followup is None and challenge.is_file():
            checked = load(challenge)["review"]
            next_test = registered.get(challenge.name) or checked.get("next_calculation")
            if checked["verdict"] == "shortlist" and next_test and next_test.strip().lower() != "none":
                key = fingerprint([challenge.name, checked, next_test])[:24]
                work = dict(lead, source_intake=False, question=review["statement"],
                            reviewed_evidence=checked["proof_or_witness"],
                            primary_sources=checked["primary_sources"])
                followup = followup_job(work, challenge, key, next_test)
    if followup:
        return followup
    if next_source:
        return next_source
    return next_attempt


def human_followup(root):
    # The filename binds Aryan's reply to the precise brief he read.
    for note in sorted((root/"discovery/human-feedback").glob("*.md")):
        if not re.fullmatch(r"[0-9a-f]{24}", note.stem):
            continue
        parent = root/"campaign/scouting"/(note.stem+".json")
        idea = note.read_text().strip()
        if not idea or not parent.is_file():
            continue
        receipt = load(parent)
        lead, review = receipt["lead"], receipt["review"]
        if archived(lead) or review["verdict"] != "shortlist":
            continue
        dest = parent.with_name(note.stem+"-idea-"+fingerprint(idea)[:16]+".json")
        if not dest.exists():
            return dict(lead, human_idea=idea, prior_brief=review.get("human_brief",""),
                        remaining_obligation=review.get("remaining_obligation","")), dest
    return None


def evidence_instruction():
    return (" Set evidence_kind to new_claim for a distinct mathematical claim with a replayable "
            "argument or witness, control_only for a known case or illustrative model, or "
            "no_claim for literature and conjectures. This is a routing hint only.")


def screen(job,ask):
    lead,path=job
    fields=("statement","significance","settlement_test","aliases","verdict","primary_sources")
    context = lead.copy()
    prior = context.pop("prior_attempt", None)
    if prior:
        # The notebook receives the proof once as a separate file.
        context["previous_review"] = {k: prior[k] for k in ("primary_sources", "remaining_obligation")
                                      if k in prior}
        context.pop("proof_or_witness", None)
    prompt=("Search primary sources for the exact statement, alternative names, later versions and prior "
            "solutions. State the quantifiers and what finding would settle it. Return verdict shortlist, "
            "prior_resolution, duplicate or insufficient_evidence. Record primary_sources as a JSON list "
            "of HTTPS URLs you consulted. This is intake, with no automatic solution credit.\n"+json.dumps(context))
    if lead.get("previous_timeouts"):
        prompt += (" A previous session on this exact task hit its time limit. Pick one decisive "
                   "check. Give its inputs, result and remaining gap in the final response. "
                   "Finish after that check. State explicitly which obligations are still open.")
    if "submission_search" in lead or "open_submission_search" in lead:
        prompt += (" Read relevant submissions, including closed and merged work, compare the exact subquestion, "
                   "and credit any prior result. The supplied search is bounded and can lag.")
    if "candidate_note" in lead:
        fields += ("weakest_step", "remaining_obligation")
        prompt += (" Independently challenge this candidate. Read the original equations and corrections. "
                   "Reconstruct or break the argument, including constants, ensemble, geometry and scope. "
                   "Check earlier sources for the same obstruction. Report shortlist only if it survives; "
                   "give remaining obligations. This review does not publish a solution.")
        result=ask(prompt,fields,sources=True)
    elif lead.get("source_intake"):
        fields += ("proof_or_witness", "remaining_obligation", "human_brief")
        prompt += (" This is a paper-level intake lead. Read the original paper and merged reports, "
                   "then later primary papers. Name a numbered question, its hypotheses and a decisive "
                   "test. If already answered give the theorem and source. Shortlist only with a "
                   "precise unresolved claim. Try to settle the smallest numbered claim that permits an exact computation or counterexample. Record the witness and label its scope. If a later theorem settles it, map its hypotheses to the original question and credit its authors. In human_brief "
                   "explain one place physical intuition would change the next step in plain language.")
        fields += ("evidence_kind",)
        prompt += evidence_instruction()
        if lead.get("intake_variant") == "compute":
            prompt += " Use the supplied computation notebook for one decisive check, if the source supports it."
            result = ask(prompt, fields, sources=True, notebook=("discovery/solver-methods/intake-notebook.md",))
        else:
            result = ask(prompt, fields, sources=True)
    elif lead.get("catalogue") == unsolved_science.CATALOGUE:
        fields += ("attempt", "proof_or_witness", "remaining_obligation")
        prompt += (
            "\nWork the current PHYS specification. Compare the original sources, prior merged "
            "contributions, any local handoff and Graveyard entries relevant to the assigned step. "
            "Verify the current status of citations to pull requests before claiming credit or reuse. A catalogue "
            "label or the existence of a verifier description alone does not establish that a "
            "machine verifier is available, and a code-validity check may cover only part of a "
            "milestone. Do not repeat credited results or relax the physical constraints. For "
            "PHYS-0001, the published [[72,12,6]] bivariate bicycle construction is a control. "
            "A finite-size pseudo-threshold does not establish a family threshold. Preserve an "
            "explicit reproducible calculation, a proof or counterexample for one precise claim, "
            "or the strongest concrete failed test. State what an independent reviewer must check. "
            "Return a research draft only. Never submit, contact maintainers, or claim points."
        )
        options = {}
        if "frontier" in lead:
            prompt += (" Work the specified board record. Identify a published baseline for each size/rate regime "
                       "in beat_this. Test a distinct candidate against all applicable constraints. Record dimensions, "
                       "exact bounds, input and checker output. A distance upper bound below target can reject a code; "
                       "an upper bound above target cannot certify one. A finite record and the parent family "
                       "question have separate acceptance tests. Check newer primary sources before claiming an improvement.")
        if "prior_attempt" in lead:
            prior = lead["prior_attempt"]
            options["prior_proof"] = prior["proof_or_witness"]
            prompt += (
                "\nThis is a fresh independent challenge of the proposal in PreviousAttempt.txt. "
                "Reproduce the calculation or give a concrete counterexample to its weakest step. "
                "Check whether the result satisfies the original quantifiers and duplicates work "
                "already published or merged. State the unresolved obligation and the limits of "
                "any local checks."
            )
        if prior and not lead.get("continuation") and path.name.startswith("source-"):
            fields += ("next_calculation",)
            prompt += (" For next_calculation give one inexpensive decisive computation only if "
                       "you can name the inputs, primary source, output and a check that could "
                       "refute it. Use none for an open-ended obligation, a repeated control, "
                       "or a step already covered by an existing submission.")
        files = ["discovery/benchmark-methods.md"]
        if lead.get("frontier") and lead["id"] == "PHYS-0001":
            files.extend(("campaign/qec/bb72-edit/README.md", "campaign/qec/weight-six-basis/README.md"))
        section = lead.get("research_section")
        if section:
            files.append(section["worksheet"])
            files.extend(section[key] for key in ("family_proof", "diameter_three", "frontier_note", "rank_checker")
                         if section.get(key))
            if prior:
                prompt += (" Use the supplied worksheet and source as controls for one critical "
                           "step of the prior proof. Give a witness that breaks the step, or its "
                           "derivation under explicit assumptions. Name any untested steps.")
            else:
                prompt += (" Work only the numbered research section. Run its supplied worksheet as a "
                       "control, then attempt a distinct exact witness or a proof beyond the controls. "
                       "State the original quantifiers and the narrower next_test separately. "
                       "Grade prior_resolution against the assigned test: a known boundary case "
                       "outside it is a control. Preserve the scope of any partial result.")
        if lead.get("continuation"):
            fields += ("evidence_kind",)
            prompt += evidence_instruction()
            if not prior:
                prompt += (" This is a solver session. Start at the reviewed remaining obligation "
                           "and next_test. Read the supplied results. Attempt a distinct exact advance "
                           "beyond those results and report the smallest check that could refute it.")
        prompt += " Follow discovery/benchmark-methods.md and include replayable evidence in the answer."
        result = ask(prompt, fields, sources=True, notebook=tuple(files), **options)
    else:
        fields += ("attempt", "remaining_obligation", "human_brief")
        prompt += (" For an open tractable case, try the smallest decisive calculation now. For a hard "
                   "case, isolate one testable lemma. Prefer a source that gives distinct lower and upper bounds; cite the table or theorem, state both bounds, and seek either a construction meeting the lower bound or an exclusion meeting the upper. Check later work first. Report exactly what you checked in attempt and what "
                   "remains in remaining_obligation. In human_brief use at most 120 words: teach the "
                   "physical setup from scratch, give one worked toy example, and identify one choice "
                   "where an intuition or experimental constraint would change the next test. If the "
                   "source already settles the question, cite it and skip further search.")
        if lead.get("human_idea"):
            prompt += (" Test the human suggestion on the toy example first. Show what would "
                       "falsify it, what happened, and whether the exact original target advances.")
        result=ask(prompt,fields,sources=True)
    if "evidence_kind" in fields and result["evidence_kind"] not in {"new_claim", "control_only", "no_claim"}:
        raise ValueError("Unknown kind of mathematical evidence")
    links=json.loads(result["primary_sources"])
    if (result["verdict"] not in ("shortlist","prior_resolution","duplicate","insufficient_evidence")
         or not isinstance(links,list) or not links or not all(isinstance(u,str) and urlsplit(u).scheme=="https"
                                                              and urlsplit(u).hostname for u in links)):
        raise ValueError("Incomplete source screen")
    path.parent.mkdir(exist_ok=True)
    write(path,dict(lead=lead,review=result,completed_at=datetime.now(timezone.utc).isoformat()))
