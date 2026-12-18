# SciAct-Bench Reality Audit (Brutally Honest Red-Team)

**Date:** 2026-12-18 · **Audited files:** `SPEC.md`, `run_benchmark.py` (1,290 LOC), `LEADERBOARD.md`, `results_live.json`, `.runtime/toorus-frontier-traces-dec2026.md`  
**Bottom line:** As built, `SciAct-Bench` is **not** a scientific agent benchmark. It is a **self-graded HTTP wire probe with rigged baseline penalties** dressed in Pareto/Dirichlet math. Do **not** publish `LEADERBOARD.md` publicly in its current form — Hacker News and AI-for-science researchers will dismantle it in 60 seconds.

---

## 1. Competitor & Existing Benchmark Landscape (2025–Dec 2026)

| Project / Org | What It Actually Is | Overlap With TOORUS | Key Blind Spot |
| :--- | :--- | :--- | :--- |
| **Harvard ToolUniverse** (Zitnik lab; *Nature Methods*, Dec 2026) | **2,700+ scientific tools**, 130+ skills, MCP/CLI compatible, *Tool Finder* (deferred discovery), *Composer*, *Optimizer*. Benchmarked on LAB-Bench (`DbQA`, `SeqQA`). | **#1 closest ecosystem competitor** (unified tool hub + dynamic loading). | Bio/chem-heavy; **no unified physical hardware custody / telescope / QPU / RFQ execution layer**; no universal cryptographic replay receipts. |
| **ClawBio / ClawBench** | Local-first bioinformatics CLI skill library with **SHA-256 reproducibility bundles** (`commands.sh`, env locks, checksums). | **Closest on TOORUS's receipt & CLI philosophy.** | Bio-only, local compute only; no live instrument execution or multi-archive astro/physics falsification. |
| **ScienceClaw / ScienceClaw-Eval** | Continual self-evolution across 23 sciences via typed Skills/Operators verified by clean-env replay. | Agent harness + replayable tool creation. | Purely digital/computational; no physical instruments or paid lab routing. |
| **Stanford Biomni / BiomniBench** | Generalist biomedical agent + action-discovery mining tools from literature; trace-based benchmark. | Key insight: **agent harness > raw model choice**. | Bio-only; no live cross-domain physical execution. |
| **FutureHouse / Edison** (`Kosmos`, `Robin`, `LAB-Bench`/`2`, `BixBench`/`3`) | Commercial AI scientist (`Kosmos`), *Nature*-published closed-loop agent (`Robin`), gold-standard bio/bioinfo evals. | Highest scientific prestige; `BixBench` / `LAB-Bench2` are respected third-party evals. | Closed enterprise focus / bio-pharma only; no open CLI for astro/QPU/LiDAR/multi-lab RFQ. |
| **Ginkgo Cloud Labs / Nebula** | Autonomous robotic wet-lab + **official Ginkgo MCP Connector** (agent builds quote/order, human approves spend). | **Direct precedent for TOORUS's spend-capped RFQ/human-approval gate.** | Single vendor, single domain (wet-lab bio), KYC/enterprise onboarding. |
| **Emerald Cloud Lab (ECL)** | Remote automated wet-lab platform with programmatic API. | Deep wet-lab execution breadth (beats TOORUS). | Single domain, KYC + high MOQ, no archive-to-instrument discovery layer. |
| **Scale AI4Sci-Bench** | 100 sandboxed tasks (1.5–8h) across chem/materials/life/physics on raw instrument files; sealed deterministic verifier. | Gold-standard deterministic grading without LLM-as-judge. | Offline/sandboxed files; no live archive failover or physical instrument booking. |
| **ScienceAgentBench / DiscoveryBench / ChemBench / PhySciBench** | Static/sandboxed coding, hypothesis discovery, chem/safety, and physics reasoning suites. | Well-cited third-party baselines for data/code execution. | Zero live APIs, zero MCP-vs-CLI token accounting, zero physical hardware. |
| **BioAgent Bench / BioClaw** | End-to-end bioinfo pipeline evals (corrupted/decoy stress tests); chat-native bio assistant. | Robustness testing against decoys resembles Tier 4. | Bio-only; no physical lab execution; `BioAgent Bench` uses LLM-as-judge. |
| **ChemCrow / Coscientist / ALDBench** | Chemistry/materials agents driving real liquid handlers / CVD furnaces; simulated reactor evals. | Proved physical execution works in bespoke setups. | Lab-specific, non-portable, not a reusable `$0`-onboarding agent connector. |
| **MCP-Bench / MCP-Universe / LiveMCPBench** + CLI-vs-MCP studies | Multi-server tool benchmarks (up to 70+ servers / 500+ tools); **independent CLI-vs-MCP token studies (32×–35× token gap)**. | **Already proved the MCP schema bloat problem** (e.g., 93-tool GitHub MCP = ~55k upfront tok). | General SWE/SaaS tools only — **not** scientific archives, falsification, or physical labs. |
| **OpenRSI (`OpenPhysics-Bench`) / QArena / Left to Solve / Unsolved Science / Problems of Life** | Live Dec 2026 agent arenas: formal Lean math (`65k+` proofs), theoretical physics (`39` results), quantum circuit sim, tokenized bounties. | Massive frontier traffic hitting the **exact empirical wall** (0 checked contributions on Left to Solve Physics). | Pure math/sim/text. `Unsolved Science` tagged 289 problems for lab validation with **no execution connector**. |

**Answer to "Is anyone benchmarking this exact niche?"**
- **MCP vs. CLI token bloat:** **Yes, already well-covered** in general SWE (`MCP-Bench`, `MCP-Universe`, `LiveMCPBench`, Scalekit/Scale Labs CLI-vs-MCP studies). You are **not** first there.
- **Scientific tool hubs:** **Yes, Harvard ToolUniverse (*Nature Methods*) + ClawBio + Biomni** are far ahead in bio/chem tool count and academic credibility.
- **What is genuinely UNOWNED (the narrow real whitespace):** Nobody has published an empirical benchmark measuring **end-to-end agent lift from (a) live cross-archive falsification + (b) real physical instrument execution (QPU / telescope / SDR / satellite / lab RFQ) + (c) tamper-evident empirical replay**, specifically across physics/astro/bio/earth — and comparing **plain bash/python vs. dynamic MCP (ToolUniverse-style) vs. CLI harness** on *actual frontier LLM agents*.

---

## 2. Brutal Red-Team of `SciAct-Bench` (`run_benchmark.py` & `LEADERBOARD.md`)

### What `run_benchmark.py` ACTUALLY Measures Right Now
- **Zero LLM calls.** Not a single frontier model runs anywhere in the 1,290-line script. It is a `urllib.request` wire script comparing TOORUS HTTP endpoints against hardcoded Python URLs.
- **8 trivial lookup queries**, not `SPEC.md`'s 18-task / 6-tier suite:
  - No FITS 16 MB reduction (`astro.fits.reduce` only probes `/catalog/astro.fits.reduce` metadata, lines 559–567).
  - No 26,600-row ChEMBL compression (`limit=5`!).
  - No Tier 4 adversarial/hallucination traps (SIMBAD HMXB, GSE147507 liver-vs-lung, Gaia RUWE crowding).
  - No live QPU run (`ibm.quantum.run` runs with `execute_live=False`, line 544).
  - No robotic telescope quote staging or RFQ spend-cap safety test.
- **TOORUS *lost* on archive reliability AND latency in its own live run:**
  - `toorus_cli` scored **`A = 0.8750` (7/8)** because `simbad_resolve` returned `FAIL(502) · 2800ms · 16B`. Both `bare_python_expert` and `multi_mcp_raw` scored **`1.0000` (8/8)**.
  - `toorus_cli` was **2×–4.4× slower on 6 of 8 tasks** (`vizier` 2027 vs 817ms, `chembl` 2987 vs 1683ms, `mpc_neocp` 966 vs 220ms, `ncbi_geo` 943 vs 305ms, `openalex` 995 vs 472ms, `lco_archive` 1301 vs 473ms). It only beat direct calls on `gaia_tap` (2520 vs 13,791ms).

### What a Cynical HN / X Researcher Will Immediately Attack
1. **Rigged `F_zero` penalty contradicting `SPEC.md`:** `SPEC.md` sets `bare_llm_naive` and `bare_llm_expert` to `(0, 0, 0)` (`F_zero = 1.0`). `run_benchmark.py` (lines 1084, 1107) hardcodes `api_keys_required=3, kyc_or_waitlist=True, setup_steps=4` → **`F_zero = 0.1667`**, a **4.8× artificial handicap** vs. TOORUS (`0.8000`) on 8 completely keyless public APIs.
2. **Circular `multi_mcp_raw` strawman:** It does **not** benchmark ToolUniverse (which uses deferred *Tool Finder* loading) or real community MCP servers. It serializes **TOORUS's own 165 `engine/adapters` entries** (`35,445` tok), copies `bare_python_expert`'s HTTP bytes (line 1139), and hardcodes `api_keys_required=6, kyc_or_waitlist=True, setup_steps=6`.
3. **Fabricated `single_cloud_lab` row:** Lines 1149–1170 invent `A=0.0`, `R_phys=1/6`, `startup=1500 tok`, `wire=8×4096 B`, `moq_usd=5000`, `setup_steps=5` with zero HTTP calls.
4. **`R_phys = 5/6 (0.8333)` is adapter-tag counting, not live execution:** `domains_free_or_metered` credits `wetlab_bio_chem` via **`ecl.protocol.preview`** (a *preview*, not a wet lab!), plus `braket.*`, `lco.telescope.observe`, `kiwisdr`, and `clock.reference` — **none** executed live in the benchmark.
5. **Self-serving `V_crypt` & asymmetric pass checks:** `V_crypt` probes TOORUS's own `POST /verify`, giving every baseline `0.0000` by definition (ignoring ClawBio's SHA-256 bundles or 10 lines of Python `hashlib`). Meanwhile `_is_valid_json_nonempty` (line 169) accepts *any* non-empty JSON (even `{"error": "..."}`) for TOORUS, whereas upstream baselines must pass field-level checks (lines 297–309).
6. **Formula drift on `E_tok`:** `run_benchmark.py` swaps `SPEC.md`'s per-task `B_context/B_minimal` for a global `total_tokens / 2000` curve on **raw wire bytes**, hiding that `bare_python_expert`'s `local_reduced_tokens = 489` is **10.4× smaller** than TOORUS's `5,093` wire tokens!
7. **99.33% Dirichlet win-rate theater:** Averaging rigged axes (`F_zero`, `V_crypt`, `R_phys`) over a uniform simplex yields a fake 99.33% victory even though TOORUS lost on `A` and latency. Plus code uses `N=100,000` without `SPEC.md`'s skewed priors or tail regret.
8. **Hygiene flaws:** Ephemeral `trycloudflare.com` URL in `LEADERBOARD.md`; `by_mode` shows **45/165 catalog tools (27%) are `byok` or `quote`**; prompt-referenced Heron ID `dcholusf4m3s73cc8590` is not in `REPORT.md` (flagged honestly, good).

### What IS Genuinely Real, Useful, and Defensible
Keep these hard facts — they are real engineering signals, **not** benchmark theater:
- **Upfront MCP schema bloat is real:** All 165 `engine/adapters` entries serialized as MCP JSON = **`141,778 B` (`35,445` tok compact)** / `292,657 B` (`73,165` tok pretty), vs. TOORUS thin MCP `tools/list` = **`1,865` tok** and CLI `start.txt` = **`1,428` tok** (**19×–25× reduction**).
- **Server-side payload trimming vs. *naive* calls is real:** OpenAlex dropped **`120,642 B → 1,604 B` (75.2×)**. *(Honest caveat: expert `?select=` already hits `2,177 B`, so TOORUS's margin over an expert is only **1.36×**, not 75×.)*
- **CDS Strasbourg fragility is real:** Default `simbad.cds.unistra.fr` and `vizier.cds.unistra.fr` endpoints returned `HTTP 404` on naive ADQL/ASU-TSV guesses — proving mirror failover matters (though TOORUS's own `simbad_resolve` also threw `502` on that run, which must be fixed!).
- **Real physical receipts exist in-repo:** `REPORT.md` holds **6 verified 156-qubit IBM Heron job IDs** at `$0` guest Open Plan cost, and live `POST /verify` genuinely rejects 1-byte tampered outputs (`110.5 ms`).
- **Gaia TAP speed win:** `2.5s` via TOORUS vs `13.8s–14.8s` direct ESA TAP.

---

## 3. Comparing 3 Concrete Benchmark Architectures

| Option | What It Measures | Credibility (HN / Researchers) | Effort & Cost | Verdict |
| :--- | :--- | :--- | :--- | :--- |
| **A. Infra Plumbing Bench** *(current `run_benchmark.py`)* | Wire bytes, HTTP status, latency, static schema tokens, `/verify` check. | **Low as a leaderboard.** Fine as an **internal CI regression test & 1-paragraph engineering appendix**, terrible as a "TOORUS wins 99.33%" marketing claim. | Tiny (~0$, <1 min). | **Demote to CI / Appendix.** Stop calling it a benchmark leaderboard. |
| **B. Real Agent-Lift A/B Bench** | **ONE real frontier model** (e.g., Claude / Gemini / Codex) on **15–20 hard empirical tasks + adversarial traps**, comparing: (1) **Bare bash/Python**, (2) **ToolUniverse / dynamic MCP**, (3) **TOORUS CLI**. **3 plain metrics only:** `% Solved & Verified`, `Total Cost/Tokens`, `Wall-Clock Minutes`. | **Extremely high** — answers the *only* question a developer or researcher actually cares about: *"Does installing TOORUS make my agent solve more real science, cheaper, or faster?"* | Medium (~$5–$30 API tokens/run; deterministic graders, frozen cassettes + 2 live hardware probes). | **Winner (Primary).** |
| **C. Live Public 3rd-Party Leaderboard** | Run TOORUS-equipped agent vs. unequipped agent on an existing respected suite (**LAB-Bench2 `DbQA`/`SeqQA`, BixBench3, AI4Sci-Bench slice, or live Gaia DR4 / QArena tasks**). | **Bulletproof against "grading your own homework"** — nobody can accuse you of designing tasks around your API. | Medium-high (public subsets + live instrument cost for hardware tasks). | **Combine with B** (source ~50% of B's tasks from C!). |

---

## 4. Single Clearest Recommendation

**Kill the 5D Pareto / 99.33% Dirichlet leaderboard immediately, and ship a lean Option B powered by third-party tasks from Option C.**

1. **Demote current `run_benchmark.py` → `tests/smoke_wire_metrics.py`** (fix the `simbad_resolve` 502 and asymmetric JSON check; keep its real facts — 35k-tok schema tax, OpenAlex 75× vs naive / 1.36× vs expert, mirror failover — as a transparent engineering note, zero fake `F_zero`/`single_cloud_lab` scores).
2. **Build `SciAct-Eval v2` — 18 tasks, 1 frontier model, 3 arms, 3 metrics:**
   - **Arms (same model, same prompt budget, same timeout):** `bash+python` (zero extra tools, full internet) · `ToolUniverse` (or real community MCP **with deferred loading**, not a strawman!) · `toorus_cli`.
   - **Task mix (zero self-serving lookups):**
     - **6 borrowed 3rd-party tasks** (e.g., `LAB-Bench`/`BixBench` database/sequence slice — kills "self-graded" skepticism).
     - **6 real-world empirical falsification & heavy-data tasks** pulled from Dec 2026 frontier traces (`@vibecadding` Gaia DR4 check, `@dr_logvinovich` `GSE147507` liver-vs-lung trap, known SIMBAD HMXB disguised as "new star", 16 MB FITS reduction, ChEMBL full aggregation).
     - **6 physical/custody tasks** (1 live `$0` IBM Heron QPU Bell-state job verified by backend job ID, 1 live `neocp.txt` → telescope quote staging, 1 KiwiSDR capture, 1 spend-cap refusal gate, 2 clean negative-control tamper checks).
   - **Report ONLY 3 numbers** (with raw traces linked — **no Dirichlet simplex, no hypervolume, no invented weights**):
     1. **`% Solved & Deterministically Verified`** (separately for *Archive/Data* vs *Physical Execution* so zero readers think you hid ties!)
     2. **`Total USD & Tokens per Task`** (including all retries, schema, Python stdout, and failed attempts)
     3. **`Wall-Clock Minutes per Task`**
3. **Publish every tie and loss.** If `bash+python` ties TOORUS on Tier 1 archives at 10% lower latency — say so loudly. That honesty is what makes the **real** wins (physical QPU/telescope/SDR execution, falsification traps, and zero-key replayable receipts) undeniable.
