# TOORUS Competitor War-Room Radar — 2026-12-20

> **Scope:** Live-grounded competitive dossier across 10 AI-for-Science & agent-infrastructure rivals (OSS + mega-funded startups + ecosystem waves), produced from live GitHub/PyPI/npm/endpoint telemetry via [`scripts/competitor_radar.py`](../../scripts/competitor_radar.py) and live web/community research as of **2026-12-20 UTC**.
>
> **TOORUS Baseline (reference for comparison):** `783+` unified tools · Live `$0` 156q QPU custody · Hard pre-execution micro-USD spend caps · `/r/<sha256>` hosted tamper-evident receipts · `11/12` SciAct-Eval v2 · `97%` live ASO discoverability. *(Verify live counts dynamically before external publication.)*

---

## 1. Live Telemetry Snapshot (2026-12-20T06:33:25Z)

Re-run anytime (zero API key required, stdlib-only):

```bash
python3 scripts/competitor_radar.py --markdown --out lab-network/benchmarks/latest_telemetry.md
python3 scripts/competitor_radar.py --json --only tooluniverse,biomni,clawbio_scienceclaw --with-issues
```

| Competitor | Repo / Org | Stars | Forks | Open Issues | Last Push | Latest GH Release | PyPI / npm Latest (Age) | Momentum (0–100) |
|---|---|---:|---:|---:|---:|---|---|---:|
| **Harvard ToolUniverse** | `mims-harvard/ToolUniverse` | 1,928 | 307 | 8 | 2d ago | `v1.6.4` (5d ago) | pypi:`tooluniverse==1.6.4` (5d ago) | **82.9** |
| **Stanford Biomni** | `snap-stanford/Biomni` | 4,160 | 760 | 154 | 5d ago | `v0.0.8` (418d ago) | pypi:`biomni==0.0.8` (418d ago) | **71.2** |
| **ClawBio / ScienceClaw** | `ClawBio/ClawBio` | 1,232 | 344 | 191 | 1d ago | `v0.7.1` (99d ago) | pypi:`clawbio==0.7.1` (105d ago)<br>npm:`clawhub@0.28.0` (10d ago) | **80.9** |
| | `beita6969/ScienceClaw` | 1,041 | 113 | 12 | 2d ago | — | | |
| | `Zaoqu-Liu/ScienceClaw` | 61 | 12 | 2 | 39d ago | — | | |
| **Edison Scientific / FutureHouse** | `Future-House/paper-qa` | 9,796 | 976 | 171 | 5d ago | `v2026.08.12` (129d ago) | pypi:`paper-qa==2026.8.12` (129d ago) | **74.9** |
| | `EdisonScientific/labbench2` | 72 | 24 | 5 | 30d ago | — | | |
| **Ginkgo Cloud Labs / Nebula** | `ginkgobioworks/ginkgo-automation-cfps` | 8 | 1 | 2 | 316d ago | `v1.0.0` (317d ago) | — | **9.5** |
| **Tamarind Bio** | `Tamarind-Bio/tamarind-cli` | 0 | 0 | 13 | 1d ago | `v0.9.1` (1d ago) | — | **50.0** |
| | `Tamarind-Bio/tamarind-custom-tools-template` | 0 | 1 | 0 | 250d ago | — | | |
| **Rowan Scientific** | `rowansci/rowan-python` | 28 | 3 | 0 | 17d ago | `v3.3.4` (29d ago) | pypi:`rowan-python==3.3.4` (29d ago) | **57.6** |
| | `k-yenko/rowan-mcp` *(3p)* | 23 | 6 | 1 | 397d ago | — | | |
| **Lila Sciences & Periodic Labs** | *(closed / no public repo)* | — | — | — | — | — | — | — |
| **Emerald Cloud Lab / Strateos** | `strateos/transcriptic` | 49 | 13 | 4 | 1,079d ago | `v9.6.3` (1,419d ago) | — | **17.0** |
| **Anthropic *Claude Conjectures*** | *(ecosystem grant wave)* | — | — | — | — | — | — | — |

**Endpoint liveness (all HTTP 200 on 2026-12-20):** `aiscientist.tools` (171 ms), `biomni.stanford.edu` (105 ms), `clawbio.ai` (158 ms), `clawhub.ai` (414 ms), `edisonscientific.com` (113 ms), `cloud.ginkgo.bio` (134 ms), `tamarind.bio` (165 ms), `rowansci.com` (237 ms), `lila.ai` (117 ms), `periodic.com` (138 ms), `emeraldcloudlab.com` (131 ms), `anthropic.com` (124 ms).

*Momentum formula:* `min(50, 10*log10(1+max_stars)) + recency_push(0..35) + recency_release(0..15)`. Closed startups return `—`.

---

## 2. Brutally Honest Head-to-Head Matrix

| Competitor | Funding / Backing | Pricing Model | Tool / Lab Surface | MCP / A2A / Registry Presence | Live Hardware Custody | Spend Caps | Cryptographic Proof | Where They Currently Beat Us | Exact Hormozi Wedge to Beat Them Fast |
|---|---|---|---|---|---|---|---|---|---|
| **Harvard ToolUniverse** | Academic (Zitnik Lab, HMS); *Nature Methods* Dec 7 2026 | Free / OSS (BYO LLM + upstream keys) | Thousands of wrapped APIs, DBs, ML models (`tu` CLI, Python SDK) | Native MCP (`SMCP`), Smithery listings, Claude/Cursor plugins | None (software wrappers only) | None (raw API pass-through) | None (no hosted execution receipts) | **Academic prestige & distribution moat:** *Nature Methods* citation, 1,928 stars, `v1.6.4` shipped 5d ago, only 8 open issues, rapid community PR velocity | **"ToolUniverse + Guardrails in 1 line":** Ship a drop-in proxy/MCP gateway that wraps ToolUniverse calls with hard micro-USD caps, schema-health monitoring (zero silent upstream breakage), and public `/r/<sha256>` receipts—ride their citation wave instead of fighting it. |
| **Stanford Biomni** | Academic (Leskovec Lab, Stanford); BiomniBench | Free / OSS (`biomni.stanford.edu` + local SDK) | Biomedical unified action space (`Biomni-E1/A1`), literature + code exec | MCP support, Hugging Face datasets (`BiomniBench`), PyPI | None | None | None (users manually inspect generated code) | **4,160 stars + benchmark authority:** BiomniBench sets process-level eval standards with 100+ domain experts | **Exploit their unpatched risk & staleness:** PyPI `v0.0.8` is **418d stale** and open issue **`#392` documents live CWE-78 OS command injection** (`subprocess(..., shell=True)`). Lead with *"Zero shell injection, sandboxed execution, signed `/r/<sha256>` receipts, fresh weekly releases."* |
| **ClawBio / ScienceClaw** | OSS / OpenClaw community | Free / OSS (local-first) | Genomics/PharmGx/metagenomics `SKILL.md` skills; multi-agent & self-evolving forks | **Native ClawHub (`npm clawhub@0.28.0`)**, `.clawhub/lock.json`, `SKILL.md` | None (local machine CPU) | None (requested in `Zaoqu-Liu/ScienceClaw#4`!) | Local `commands.sh` + SHA-256 checksums (**no hosted verifier**) | **ClawHub viral distribution + local-first trust:** 1,232 + 1,041 stars across ClawBio & ScienceClaw; tight OpenClaw/Claude Code integration | **Turn their open issues into our launch wedge:** 61 ClawBio skills lack snapshot tests (`#1096`), `nutrigx` had inverted risk alleles (`#1274`), and ScienceClaw#68 runs `curl \| sh`. Ship **verified ClawHub skills with remote `/r/<sha256>` receipts + micro-USD budgets**—literally answering `ScienceClaw#4`. |
| **Edison Scientific / FutureHouse** | **$70M seed** (Dec 18 2025, ~$250M val); FutureHouse spinout | Kosmos: expensive credit bundles (~200 credits/run); PaperQA2: OSS | Kosmos world-model discovery runs (~1,500 papers + tens of k LoC); Robin; LABBench2 | No standard low-friction public MCP catalog for Kosmos | None (in-silico; pharma partnerships like Incyte) | Coarse enterprise credits (no per-call micro-USD cap) | Citation trails in PaperQA2; **no tamper-evident compute receipts** | **9,796 stars on `paper-qa` + $70M war chest + pharma logos:** Huge brand gravity and long-horizon synthesis demos | **"Kosmos for the 99% at 1/50th the price":** Reddit `r/agi` slams Kosmos as *"insanely expensive"* with ~20% error rate requiring manual re-checking. Sell **PAYG micro-USD capped runs with cryptographic provenance**, zero enterprise sales call, and live QPU physics verification Kosmos cannot run. |
| **Ginkgo Cloud Labs / Nebula** | Public (`NYSE: DNA`); Boston Nebula autonomous foundry | Itemized per-run quotes via **EstiMate** (human payment gate) | 70+ integrated instruments on RAC maglev fleet (CFPS, Echo-MS, minibinders) | **Official Ginkgo MCP Connector + Cloud Lab Skill** | **Yes — massive physical wet-lab fleet** | Human-in-the-loop order approval (slow, manual) | Internal lab LIMS data (no public `/r/<sha256>`) | **Real physical wet-lab automation + EstiMate quoting:** They actually move liquid and run assays at industrial scale | **Don't clone robots — be their verifiable AI front-end & physics pre-screen:** Build a free TOORUS pre-flight step that filters candidates with quantum/physics tools + generates a receipted packet *before* someone spends thousands at Nebula. |
| **Tamarind Bio** | **$13.6M Series A** (Dimension Capital, YC) | Free (10 jobs/mo, $10 agent credits); Academic; Premium/Ent custom | 200–300 managed-GPU bio models (AlphaFold, RFdiffusion, Boltz, Chai-1, GROMACS) | **Official MCP Server** + REST API + `tamarind-cli` (`v0.9.1`, 1d ago!) | Managed GPUs (no QPU, no wet lab) | Tiered credits / sales-gated API & MCP on Premium | None (cloud job output only) | **Commercial traction & polish:** ~100 biotech customers (Bayer, Boehringer Ingelheim), clean GPU orchestration, shipping CLI daily | **Un-gate MCP + kill SaaS markup fear:** Tamarind gates full Open API & MCP behind Premium custom quotes, and users compare markup vs raw Modal/RunPod. Offer **instant zero-sales-call MCP key + live micro-USD ceiling + multi-physics/QPU breadth** beyond pure protein folding. |
| **Rowan Scientific** | **$2.1M pre-seed** (Pillar VC, AI Grant) | Credits (Free 20/wk, Team ~2,000/wk, Enterprise custom) | Comp chem DFT, pKa, conformers, solubility, docking, FEP | `rowan-python` (`v3.3.4`, 29d ago); **3p `rowan-mcp` is 397d stale** | Managed CPU/GPU cloud (no QPU) | Weekly credit pool (coarse) | None | **Best-in-class comp-chem UX & scientist trust:** Loved by medicinal chemists; crisp Python SDK (`0` open issues) | **Win the agent-native chemistry lane:** Their community `rowan-mcp` hasn't been pushed in **397 days**. Ship a maintained, auto-tested MCP covering comp-chem *plus* QPU/quantum chemistry with **per-call micro-USD caps & signed receipts**. |
| **Lila Sciences & Periodic Labs** | **Lila $550M+** ($350M Series A); **Periodic $300M seed** ($500M+ talks @ ~$7.5B) | Closed / proprietary / mega-pharma & sovereign partnerships | "Science factories" (Lila: bio/chem/materials); Periodic: powder synthesis, superconductors | **None** (zero public MCP, zero public CLI/SDK, zero self-serve) | **Yes — massive proprietary robotic labs** | Closed internal capex | Closed internal telemetry | **Capital, talent, and proprietary physical data flywheel:** Unbeatable balance sheet for closed-loop physical discovery | **Pure asymmetric jujitsu:** Neither serves the 99% of independent labs, grad students, or AI agent builders. We own **open, self-serve, verifiable, interoperable rails**—and become the standard verification/receipt layer for everyone *outside* their walled gardens. |
| **Emerald Cloud Lab / Strateos** | ECL private; Strateos ~$90M ($56M Series B) | Instrument-time + consumables (`PriceExperiment` estimates); enterprise workcells | Full remote wet-lab-as-a-service (ECL) + on-prem LodeStar robotics (Strateos) | Legacy DSL/Python (`strateos/transcriptic` **1,079d stale**); minimal MCP | **Yes — deep physical lab execution rails** | Pre-run quote estimates (high minimum spend) | Internal structured audit logs (proprietary) | **Incumbent hardware footprint & CMU Cloud Lab:** Decades of physical assay engineering | **Modernize the developer UX they abandoned:** `strateos/transcriptic` hasn't shipped in **nearly 4 years** and users cite steep learning curves + reliability skepticism. Wrap legacy execution quotes with **modern MCP + pre-execution spend caps + external `/r/<sha256>` audit trails**. |
| **Anthropic *Claude Conjectures*** | Dec 17 2026: **$100M wet-lab grant program** (`$120k` cash + `$100k` credits/project) | Open catalog (~270 genomics/bio conjectures); zero IP lock-in on grantees | Hypothesis catalog (e.g., FRIDGE RNA-guided editor, 8-letter code, shark ORs) | Distribution driver for Claude/MCP ecosystems | Small in-house Anthropic wet lab (validated >=4 leads) | Grant-bounded credits | None built into the open catalog (**massive gap!**) | **Unmatched attention & distribution shockwave:** Instantly funded hundreds of academic wet labs hunting computational pre-checks | **PARTNER, don't fight:** Build the **"Claude Conjectures Verification Pack"** — one-click pre-wet-lab checks, reproducible negative-result logging, and public `/r/<sha256>` receipts so every grant applicant submits verifiable prior evidence! |

---

## 3. Live User Complaints & Vulnerability Signals (X / Reddit / GitHub Issues)

Concrete, sourced friction points harvested directly from live GitHub issues (2026-12-20) and public community discussions:

1. **Unpatched security & supply-chain hazards in OSS rivals:**
   - `snap-stanford/Biomni#392` (open): OS command injection via `subprocess(..., shell=True)` in `cancer_biology.py` and `genetics.py` (**CWE-78**).
   - `beita6969/ScienceClaw#68` (open): `lean4-prover` skill installs `elan` via `curl ... | sh`.
2. **Broken/untested scientific outputs eroding researcher trust:**
   - `ClawBio/ClawBio#1096` (open): **61 skills lack demo snapshot tests**; `#1274` (open): inverted FADS1/FADS2 risk alleles in `nutrigx/snp_panel.json`.
   - `r/bioinformatics` on Biomni: *"still have to manually review generated code line-by-line to catch logical errors or subtle hallucinations"*; stumbles on niche molecule workflows.
   - ToolUniverse: massive wrapped catalogs suffer **context-window bloat, routing confusion, and silent breakage** when third-party upstream APIs deprecate endpoints.
3. **High pricing & sales-gated barriers:**
   - `r/agi` on Edison Scientific Kosmos: *"insanely expensive"* (~200 credits/run), creating a *"manufactured barrier to entry"* for indie researchers/small teams; ~20% error rate still demands human verification.
   - Tamarind Bio: Open API & MCP gated behind custom-quoted Premium plans; devs scrutinize GPU markup vs direct Modal/RunPod.
   - ECL / Strateos: weeks-to-months DSL learning curve, cost-prohibitive for small academic labs, plus community skepticism around remote sample degradation and noisy sensitive assays.
4. **Exact demand pull for TOORUS's micro-USD spend caps:**
   - `Zaoqu-Liu/ScienceClaw#4` (open): *"Per-agent compute budgets + optional feeless settlement for sub-cent research calls."* — **Direct verbatim validation of TOORUS's architecture.**
5. **Conceptual pushback against mega-funded "AI scientist" hype:**
   - HN / `r/labrats` / Contrary Research critiques of Lila & Periodic Labs: gradient-based models interpolate *"normal science"*, cross-domain generalization remains unproven, and turning noisy physical experiments into clean loops is notoriously fragile.

---

## 4. Top 3 Real Threats Where Funded/Established Rivals Currently Beat Us

1. **Academic Brand & Citation Gravity (`ToolUniverse` + `Biomni` + `paper-qa`):**
   *Nature Methods* (Dec 7 2026) + **15,884 combined GitHub stars** across `mims-harvard/ToolUniverse` (1,928), `snap-stanford/Biomni` (4,160), and `Future-House/paper-qa` (9,796). When a PI or grad student starts a project, they default to what cites cleanly in a grant or *Nature* methods section.
2. **Physical Wet-Lab Execution & Proprietary Data Flywheels (`Ginkgo Nebula`, `Lila $550M+`, `Periodic $300M+`, `ECL`):**
   TOORUS owns live `$0` 156q **QPU** custody (a real moat in quantum/physics!), **not** robotic pipettors, Echo-MS, or powder-synthesis furnaces. For wet-lab-only discovery, Ginkgo/Lila/Periodic generate proprietary physical data software-only stacks cannot touch.
3. **Distribution & Commercial Polish (`ClawHub` + `Tamarind Bio` + `Edison Kosmos`):**
   Tamarind already serves ~100 biotechs (including Bayer/Boehringer) with daily CLI releases (`v0.9.1`, 1d ago); ClawHub has a live npm CLI (`0.28.0`, 10d ago) driving open-agent skill installs; Edison has **$70M** to buy enterprise pilots and headline *Nature*-grade narratives.

---

## 5. Top 5 Asymmetric "Hormozi Wedges" a Scrappy Team Can Execute in <14 Days

Moves that `$300M` startups are **structurally too slow, sales-gated, or PR-risk-averse** to copy:

1. **Ship the "Claude Conjectures Pre-Wet-Lab Verification Pack" (Days 1–5)**
   - **Why it wins:** Anthropic just put **$100M** in front of academic wet labs on Dec 17 2026 (`$120k` cash + `$100k` credits/project) with **zero built-in cryptographic provenance or negative-result ledger**.
   - **Exact play:** Publish a free, copy-paste workflow that runs computational sanity checks across any public conjecture ID and outputs a **permanent public `/r/<sha256>` receipt URL** grantees can paste straight into their grant application and pre-registration. A `$550M` closed lab can't even touch open grant tooling without legal review.

2. **Publish a Live "Agent Science Security & Freshness Scorecard" — Lead with Zero CWE-78 (Days 2–6)**
   - **Why it wins:** Today's live telemetry exposes Biomni's open **CWE-78 OS command injection (`#392`)** & 418-day stale PyPI release, ScienceClaw's `curl | sh` (`#68`), ClawBio's **61 untested skills (`#1096`)**, and Rowan's **397-day stale `rowan-mcp`**.
   - **Exact play:** Auto-publish a factual, weekly-refreshed scoreboard directly powered by `scripts/competitor_radar.py` comparing **live tool health, sandbox safety, release freshness, and signed `/r/<sha256>` receipts**. Zero trash talk — pure verifiable telemetry that CTOs and PIs forward in Slack.

3. **Answer `Zaoqu-Liu/ScienceClaw#4` Publicly with a Drop-In Micro-USD Budget Proxy for ToolUniverse & Biomni (Days 4–9)**
   - **Why it wins:** Developers are *literally opening GitHub issues* asking for per-agent sub-cent compute budgets, while Edison charges ~200 opaque credits/run and Tamarind gates MCP behind sales quotes.
   - **Exact play:** Release a 1-command MCP sidecar ("**Plug in ToolUniverse or Biomni, get hard micro-USD caps + `/r/<sha256>` receipts + zero surprise bills**") plus a ClawHub-native skill card. Instant parasitism on 15k+ stars of distribution with zero cost to fight their core catalog.

4. **Own the "Live `$0` 156q QPU Verification Challenge" (Days 6–11)**
   - **Why it wins:** **Zero** rivals in this 10-company matrix—not Lila, not Periodic, not Edison, not Tamarind, not Rowan, not ToolUniverse—give external AI agents instant, `$0`, hardware-custodied **156q QPU execution** with cryptographic receipts.
   - **Exact play:** Launch a dead-simple public benchmark challenge ("Run a real quantum chemistry / physics circuit on live 156q QPU via MCP in 60 seconds — get a shareable `/r/<sha256>` proof badge"). Post verifiable receipts on X/HN/r/QuantumComputing. Mega-labs spend 9 months negotiating NDAs for what we ship publicly in a weekend.

5. **Run a "No-Sales-Call Cost Comparison Guarantee" Against Kosmos & Tamarind (Days 10–14)**
   - **Why it wins:** `r/agi` hates Kosmos's credit wall, and biotech founders hate waiting on Tamarind/Ginkgo sales quotes just to test MCP.
   - **Exact play:** Add a 3-line pricing calculator + instant self-serve API key with a **$1 hard-capped trial** showing *exact micro-USD spent per tool call* vs an itemized equivalent run on Kosmos/Tamarind/cloud GPUs. Hormozi Grand Slam framing: *"Test 100 verifiable scientific calls with a hard `$1.00` ceiling—impossible to overspend, instant `/r/<sha256>` proof on every call, zero sales call."*

---

## 6. Maintenance Cadence

- **Weekly (automated):** Run `python3 scripts/competitor_radar.py --json --markdown --out ...` (pass `GITHUB_TOKEN` if adding `--with-issues` across all repos to avoid the 60 req/hr unauthenticated GitHub limit).
- **Triggers for immediate war-room update:**
  - Any rival ships native micro-USD spend caps or hosted cryptographic receipts (`/r/<sha256>` equivalent).
  - ToolUniverse releases `v2.x` or Biomni patches `#392` and cuts a new PyPI release.
  - Tamarind removes the Premium gate on Open API / MCP, or Rowan takes over official maintenance of `rowan-mcp`.
  - First wave of Anthropic *Claude Conjectures* wet-lab grant awards is announced.
