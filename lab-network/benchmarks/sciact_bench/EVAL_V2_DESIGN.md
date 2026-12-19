# SciAct-Eval v2 — Market-Reality-Anchored Eval-First Blueprint

**Date:** 2026-12-19 · **Status:** Design Spec (replaces rigged `SciAct-Bench v1` Dirichlet leaderboard)
**North Star:** Build TOORUS strictly on measurable lift over real uncrippled alternatives on tasks buyers actually pay for or adopt daily. Never publish a synthetic wire script or self-graded schema win as a benchmark.

---

## 1. First-Principles Consumer Adoption Physics ("Why People Actually Switch & Buy")

A scientist, R&D lead, or AI agent operator chooses an execution stack $s \in \{\text{A}, \text{B}, \text{C}, \text{D}\}$:
- **Arm A — Plain Frontier Agent + Bash/Python:** Claude Code, Codex, or Gemini CLI with full internet, zero scientific harness.
- **Arm B — Open Scientific Tool Registry:** ToolUniverse (`tu` CLI / deferred MCP), ClawBio local skills.
- **Arm C — Vertical Cloud Lab / Compute SaaS:** Ginkgo Cloud Lab (Nebula + EstiMate), Tamarind Bio, Rowan, Edison Kosmos, Biomni.
- **Arm D — TOORUS:** Guest-mode CLI/thin MCP + FTS5 catalog + reducers + receipts/bundles + EIG planner + hardware/RFQ gates.

### 1.1 Consumer Utility & Switching Threshold

For user segment $u$ on task $\tau$, define realized scalar utility (all costs/values normalized to USD-equivalent):
$$
U_u(s, \tau) = V_{\text{outcome},u}\big(A(s,\tau),\, P_{\text{share}}(s,\tau)\big) - \Big(\lambda_{t,u}\, T_{\text{wall}}(s,\tau) + \lambda_{c,u}\, C_{\text{total}}(s,\tau) + \lambda_{f,u}\, F_{\text{friction}}(s,\tau)\Big)
$$
Switching from incumbent $s_0$ (default: Arm A, Bash/Python) to challenger $s$ occurs **if and only if** expected utility lift across the user's recurring task distribution $\mathcal{D}_u$ clears the switching barrier:
$$
\Delta U_u(s \succ s_0) \triangleq \mathbb{E}_{\tau \sim \mathcal{D}_u}\big[U_u(s, \tau) - U_u(s_0, \tau)\big] > \frac{S_{\text{switch},u}(s)}{N_u}
$$
where $N_u$ is expected repeat runs before churn (so $N_u$ is tiny—often $1\text{--}3$—for impatient builders!) and:
- $A(s,\tau) \in [0,1]$: deterministic scientific completion & falsification pass (zero LLM-as-judge).
- $P_{\text{share}}(s,\tau) \in [0,1]$: decision-readiness & shareable proof utility (can you paste it to a PI, paper supplement, or X thread with reproducible negative controls and zero "trust me bro"?).
- $T_{\text{wall}}(s,\tau)$: end-to-end wall-clock seconds to verified answer (includes schema retries, broken mirrors, parsing crashes).
- $C_{\text{total}}(s,\tau) = C_{\text{LLM}} + C_{\text{API/inst}}$: total USD (input + output tokens + compute/instrument spend).
- $F_{\text{friction}}(s,\tau)$: human setup minutes + tool-error retries + opaque error loops.
- $S_{\text{switch},u}(s)$: install/auth/KYC/learning switching cost (zero-key guest mode drives this near $0$; enterprise KYC/MOQ drives it to $10^3\text{--}10^4$ USD-equivalent).

Assume separable linear outcome value $V_{\text{outcome},u}(A, P) = \alpha_u A + \beta_u P$ with $\alpha_u \gg \beta_u > 0$ on urgent research, and $\beta_u$ spiking for publication/audit/X-proof workflows.

### 1.2 The Bash-Killer Theorem (Exact Win vs. Loss Regimes)

Let $s_D = \text{TOORUS}$ and $s_A = \text{Plain Bash/Python}$, with $\Delta X(\tau) \triangleq X(s_D,\tau) - X(s_A,\tau)$. Switching from Bash to TOORUS is rational iff:
$$
\alpha_u \Delta A + \beta_u \Delta P_{\text{share}} - \lambda_{t,u} \Delta T_{\text{wall}} - \lambda_{c,u} \Delta C_{\text{total}} - \lambda_{f,u} \Delta F_{\text{friction}} > \frac{S_{\text{switch},u}(s_D)}{N_u}.
$$

**Theorem (Bash-Killer Partition).** Decompose any task $\tau$ into its Layer I software component (public syntax/parsing, where frontier model strength $L \to \infty$ drives $\Delta A, \Delta F \to 0$) and Layer II structural barriers (hardware custody, bandwidth/context limits, mirror resilience, spend governance, tamper-evident proof). Then:

1. **Guaranteed Loss Regime ($\Delta U \le 0$ — Commodity 1-Hop REST Wrappers):** If $\tau$ is a single keyless public JSON endpoint returning $<8\,\text{KB}$ with no mirror outage, no physical asset, and no audit handoff, then as $L \to \infty$: $\Delta A \to 0$, $\Delta P_{\text{share}} \approx 0$, $\Delta C_{\text{LLM}} \approx 0$, while proxy hop + catalog lookup force $\Delta T_{\text{wall}} > 0$ (verified empirically in `results_live.json`: TOORUS was **2.0×–4.4× slower** on 6/8 simple archive queries). Thus $\Delta U_u(s_D \succ s_A) < 0 - S_{\text{switch}}/N_u < 0$. **Do not pitch TOORUS here — Bash wins.**
2. **Guaranteed Win Regime ($\Delta U > S_{\text{switch}}/N_u$ — Structural Chokepoints):** TOORUS dominates whenever $\tau$ hits at least one of four invariants that Bash cannot absorb without writing/maintaining persistent infrastructure:
   - **(i) Custody & Auth Wall ($A_A = 0, A_D = 1$):** live non-simulator QPU, robotic telescope, or multi-vendor lab RFQ requiring keys/contracts/spend caps. Here $\Delta A = 1 \implies \alpha_u \gg \lambda_t \Delta T + S_{\text{switch}}/N_u$.
   - **(ii) Context-Window Survival ($C_{\text{LLM}}$ or $A$ cliff):** raw artifact exceeds safe context (e.g., 16 MB FITS, 26k-row ChEMBL) *or* multi-server MCP schema exceeds ~35k upfront tokens. Server-side reduction yields $\Delta C_{\text{total}} < 0$ and prevents premature truncation ($\Delta A > 0$).
   - **(iii) Adversarial Multi-Archive Failover & Falsification:** $k \ge 3$ brittle/rate-limited archives plus mandatory negative controls (crowding, synonym collision, retracted paper, wrong tissue). Parallel fan-out + mirror failover flips $\Delta A > 0$, $\Delta T_{\text{wall}} < 0$ (seen live on Gaia TAP: `2.5s` vs `13.8s`), and $\Delta F_{\text{friction}} < 0$.
   - **(iv) Shareable Cryptographic Handoff ($\beta_u \Delta P_{\text{share}} > S_{\text{switch}}/N_u$):** offline `verify.py` + `checksums.sha256` + `claim_boundary` + `commands.sh` bundle turns a chat log into an auditable PI/reviewer/X artifact.

**Proof Sketch.** Let $B_0(\tau)$ be the irreducible minimal answer bytes and $L$ base-model capability.
- *Loss regime:* On a single keyless JSON endpoint returning $B < 8\,\text{KB}$ with no mirror failure, $\lim_{L\to\infty}(A_D - A_A)=0$, $P_{\text{share}}$ gain $\approx 0$ for ephemeral queries, and proxying through TOORUS adds RTT $\delta_{\text{hop}} > 0$ plus catalog lookup $\delta_{\text{idx}} > 0$, so $\Delta T_{\text{wall}} = \delta_{\text{hop}} + \delta_{\text{idx}} > 0$. Since $\lambda_{t,u} > 0$ and $S_{\text{switch},u}/N_u \ge 0$, every term on the LHS is $\le 0$ and strictly negative overall. *(Measured empirically: on 6/8 simple lookups in `results_live.json`, TOORUS ran `2.0×–4.4×` slower than direct `curl`, e.g., ChEMBL `2,987ms` vs `1,683ms`, MPC `966ms` vs `220ms`.)*
- *Win regime:* (i) If $A_A = 0$ and $A_D = 1$, then for any realistic task value $\alpha_u \gg \lambda_t \Delta T + \lambda_c C_{\text{inst}} + S_{\text{switch}}/N_u$. (ii) If raw payload/schema $B_{\text{raw}}$ forces context overflow ($A_A \to 0$) or incurs token tax $p_{\text{in}}(B_{\text{raw}} - B_0)/4$, server-side reduction gives $\Delta C_{\text{total}} < 0$ *(e.g., OpenAlex `120.6 KB → 1.6 KB` = `75×` vs naive; thin MCP `1.9k` vs `35.4k` raw schema tok = `19×`)*. (iii) For $k$ brittle archives with per-archive failure probability $p_f$, sequential Bash succeeds with $(1-p_f)^k$ and serial latency $\sum T_i$, whereas parallel fan-out with independent mirror failover succeeds with $(1-p_f^2)^k$ and latency $\approx \max_i T_i$ *(seen live on Gaia TAP: `2.5s` vs `13.8s`)*. (iv) Whenever $\beta_u (P_D - P_A) > S_{\text{switch}}/N_u$, the proof bundle pays for itself on a single run ($N_u = 1$). $\square$

**Corollary (Pricing Rule).** Users pay $C_{\text{TOORUS}} > 0$ only up to the *surplus* $\Delta U_u - S_{\text{switch}}/N_u$. Software wrappers over free public APIs clear $\sim\$0$ margin; **physical execution margin, team audit/compliance bundles, enterprise governance/approval sheets, and verified-reliability SLAs** clear real willingness-to-pay.

### 1.3 Four Real 2026 Buyer Personas

| Persona | Typical Task Mix $\mathcal{D}_u$ | Weight Profile | Credit-Card / Daily-Driver Trigger | 3-Minute Churn Trigger |
| :--- | :--- | :--- | :--- | :--- |
| **1. Indie / Academic AI-Science Builder** | Open archives, arXiv/X demos, live QPU/SDR proofs, agent hacks | $\lambda_f$ huge, $\lambda_c$ high, $\beta_u$ high (social proof) | `$0` guest mode works in 1 command; 1-shot real IBM Heron job or Gaia falsification + shareable bundle URL for X/GitHub. | Needs API key/credit card before first result; PEP 668 / Conda / FAISS install crash; 502 on demo query. |
| **2. Biotech / Pharma Comp. Scientist** | Target dossiers, ChEMBL/GEO, ADMET/folding, CRO quotes | $\alpha_u$ huge, $\beta_u$ high (audit/GxP), $\lambda_t$ moderate | Eliminates 4-hour GEO/ChEMBL/UniProt wrangling; runs trusted domain contracts with reproducible supplements; fast multi-CRO pricing without sales calls. | Missing core bio tools (AlphaFold/Boltz-2/DFT/docking); hallucinated tissue/assay unit; cannot keep proprietary data local. |
| **3. Physics / Astro / Quantum Researcher** | Gaia/VizieR/SIMBAD/NIST, FITS, QPU hardware, telescopes | $\alpha_u$ huge, $\beta_u$ high (peer review), $\lambda_c$ sensitive | First-try CfA mirror survival; sub-4 KB FITS reduction matching `astropy` ±1%; `$0` real QPU + live NEOCP→telescope quote with exact RA-hour conversion. | Black-box summary hiding raw units/BSCALE/negative controls; slower than `curl` with zero extra reliability; unverified simulator labeled "quantum." |
| **4. Enterprise Autonomous-Agent Platform Team** | 100s–10,000s tool calls/day, spend caps, multi-vendor labs | $\lambda_t, \lambda_f$ huge; governance $\alpha_u$ existential | Zero-bloat thin MCP (1.9k vs 35k+ tok); micro-USD ledger + `/approve/<id>` HITL gate; 429 rate-limit shield + append-only replayable audit logs. | Uncapped spend vulnerability; no idempotency or approval brake; opaque per-provider uptime; fragile community MCP servers disconnecting. |

---

## 2. Honest 2026 Market & Benchmark Reality Audit

### 2.1 Live Competitor Landscape (Verified Dec 2026)

| Platform | 2026 Status | Pricing Model | Real Consumer Praise | Real User Pain / Structural Gap |
| :--- | :--- | :--- | :--- | :--- |
| **Plain Claude Code / Codex + Bash** | Live (GA) | Seat/API tokens ($20–$200/mo or per-token) | Zero new install; infinitely flexible; writes exact `astropy`/`pandas`/`curl` one-liners; ties wrappers on simple REST. | Hallucinates API syntax/ADQL/units; no hardware custody/RFQs; no spend-capped HITL gate; chat logs aren't tamper-evident bundles. |
| **Harvard ToolUniverse** (*Nature Methods*, Dec 2026) | Live (OSS, Apache-2.0) | Free software (bring LLM tokens + API keys) | **2,700+ tools**, 130+ skills, `tu` CLI, `compact_mode` (~99% context cut), deferred *Tool Finder*, strong academic prestige. | Optional `torch`/`faiss-cpu` arm64 + PEP 668 friction; stale MCP Desktop caches; 429 rate-limit storms; **no physical custody/RFQ/ledger**. |
| **Biomni** (Stanford SNAP, *Science* 2026) | Live (OSS Apache-2.0 + web UI) | Free software (LLM API cost) | Generalist biomedical agent across 150+ tools, 59 DBs; proves harness > raw weights. | ~11 GB S3 data-lake download + heavy Conda `biomni_e1`; bio-only; high token burn; no physical lab execution or spend ledger. |
| **ClawBio / ScienceClaw** | Live (OSS MIT / platform) | Free OSS (ScienceClaw platform tiers vary) | Local-first privacy; **SHA-256 `reproducibility/` bundles** (`commands.sh`, `checksums.sha256`, `report.md`); `SKILL.md` contracts; clean-env replay. | Compute-only (no physical instruments, RFQ, EIG planning, or multi-supplier budget caps); ClawBio is bio-only + Conda drift. |
| **Edison Scientific (Kosmos) / FutureHouse (Robin)** | **Live** (`platform.edisonscientific.com`; Robin OSS on GitHub) | Free academic tier; Kosmos launched at **$200/run** (credits) → evolving enterprise/custom tiers | Highest prestige (*Nature* closed-loop Robin); massive multi-hour synthesis across thousands of papers + code; strong bio benchmarks. | Expensive per run; closed commercial core / enterprise pivot; bio/literature-heavy; no `$0` CLI for astro/QPU/SDR/multi-lab RFQs. |
| **Tamarind Bio** | Live (Self-serve + enterprise) | Free: **10 jobs/mo** + $10 agent compute; academic ext.; commercial custom / **~$10k+/yr** AWS Marketplace | Frictionless AlphaFold, Boltz-2, RFdiffusion, ProteinMPNN, GROMACS behind unified web UI + API; zero GPU cluster ops. | Closed-source pricing above free tier; compute-only structural bio; no archive falsification, QPU, or physical lab custody. |
| **Rowan** | Live (Self-serve + API/agent skills) | Transparent **credit / pay-as-you-go** (CPU/GPU compute time); custom enterprise RBAC | Loved by med-chemists for fast DFT, AIMNet2, pKa/logD, docking, co-folding via clean API + MCP/agent skills. | Small-molecule computational chem only; no cross-archive falsification, wet-lab ordering, or QPU/telescope execution. |
| **Ginkgo Cloud Lab (Nebula + EstiMate)** | Live (launched Mar 2026; MCP/API rolling beta) | Dynamic per-protocol quote via free **EstiMate** AI agent | 70+ robotic instruments (RACs); trustworthy MCP **`"Approve & Pay"`** order sheet (`CL-01158`); fast feasibility checks. | Single-facility bio lock-in; beta/waitlist API gates; manual click on *every* order (no autonomous cap below threshold). |
| **Emerald Cloud Lab (ECL)** | Live (Austin, TX) | Enterprise/institutional contracts (instrument + materials + waste + storage + cleaning) | Deepest programmable remote wet-lab (200+ instrument types) via SLL. | No self-serve signup; steep SLL curve; opaque layered fees; single domain; anti-reverse-engineering ToS. |
| **Lila Sciences** | Internal / strategic partners (not public SaaS) | Private ($550M+ raised); no public menu | Modular AI Science Factories (AISFs) generating proprietary closed-loop chem/bio/materials data. | Not accessible to indie/external agent builders — competitor for *data moat*, not self-serve tool revenue. |
| **Periodic Labs** | Frontier lab (internal; founded 2025) | Private ($300M+ seed); no public pricing | Top AI researchers (ex-OpenAI/DeepMind) running autonomous physical-science labs (superconductors, materials). | Not a developer platform; builds proprietary physical IP rather than selling agent infrastructure. |

### 2.2 2025–2026 Benchmark Status & The Unowned Consumer Gap

| Benchmark | Release / Owner | What It Actually Measures | Exact Consumer Gap Left Unmeasured |
| :--- | :--- | :--- | :--- |
| **Autonomous Science Bench** | Oct 2026 (open-ssi) | Closed-loop bio/chem/materials campaigns: budgeting, designing, testing, learning (dual-gate discovery + modeling). | Simulated/scoped lab services; no live cross-archive astro/physics falsification, real QPU custody, or Bash-vs-CLI token/USD head-to-head. |
| **ResearchClawBench** | Mid-2026 (AAAI 2027) | End-to-end research rediscovery from raw data + literature with target paper masked. | Offline/sandboxed paper reproduction; ignores live API failover, 429 limits, real spend approval, and portable proof bundles. |
| **AstaBench** | Mid-2025–2026 (Ai2) | 2,400+ tasks across 11 scientific areas (lit search, code, data analysis, discovery). | Search/QA oriented; does not measure physical instrument execution, server-side binary reduction, or cost-to-verified-proof. |
| **MCP-Atlas** | Early 2026 (Scale AI Labs) | Large-scale production MCP server tool-use inside reproducible Docker sandboxes. | General SaaS/SWE MCPs — **no** scientific falsification traps, raw FITS/ChEMBL reduction, or hardware custody. |
| **Toolathlon-Verified** | Jun 2026 (HKUST NLP) | Repaired 600+ tool / 32 app long-horizon benchmark (Notion, K8s, BigQuery, MCP). | Enterprise SWE/productivity apps; zero scientific archives, negative controls, or hardware budgets. |
| **LAB-Bench / LAB-Bench2** | 2025 / Early 2026 (Edison / Broad) | ~1,900 biology research tasks across 11 categories (`DbQA2`, `SeqQA2`, `CloningQA`, figures). | Bio-only, static QA/retrieval; no live cross-domain execution, hardware receipts, or agent cost/latency Pareto comparison. |
| **BixBench / BixBench3** | 2025–2026 (FutureHouse / ScienceMachine) | Multi-step bioinformatics analysis starting from raw multi-GB genomic artifacts. | Bioinfo pipelines only; offline files; zero physical instrument execution, RFQ caps, or cross-archive mirror resilience. |

**The Unowned Benchmark Whitespace:** *Zero* public benchmarks run a **single frontier LLM head-to-head** across **(a) Plain Bash vs. (b) deferred ToolUniverse vs. (c) unified CLI/execution harness** measuring **live cross-archive falsification + heavy-data context survival + real physical execution under budget + tamper-evident offline handoff** on plain `pass / wall_sec / usd_cost / retries`.

---

## 3. `SciAct-Eval v2`: The Unrigged Real-LLM Head-to-Head Protocol

> **Why 12 tasks?** Enough power to expose every real win, tie, and loss across all 4 buyer personas while keeping a full 3-arm frontier run cheap (`~$8–$25` total LLM tokens) and runnable nightly in CI before shipping releases.

### 3.1 Fair Head-to-Head Rules (Zero Rigging)

- **Identical Agent & Budget:** Exact same frontier model (default: current flagship Claude / Gemini / Codex — re-run per model release), `temperature = 0`, identical `max_turns = 25`, identical `wall_timeout = 180s` (`300s` for live QPU queue), identical generic system prompt describing the scientific goal — **zero hints naming TOORUS/ToolUniverse tools**.
- **3 Runnable Headless Arms** *(Vertical Cloud Labs from Section 1 — Ginkgo, ECL, Tamarind, Rowan, Kosmos — are excluded from automated runs where KYC/MOQ/waitlist blocks identical headless execution; documented in Section 2 instead of fabricated scores)*:
  - **Arm A — `bash_python`:** Clean container with `python3`, `curl`, `jq`, `numpy`, `scipy`, `astropy`, `pandas`, full internet, **zero** scientific MCP/CLI plugins, **zero** artificial `F_zero` penalty.
  - **Arm B — `tooluniverse_deferred`:** Official Apache-2.0 `ToolUniverse` in **`compact_mode` / deferred `Tool Finder`** (NOT a 35k-token raw-schema strawman!), same Python stdlib/scientific libs.
  - **Arm C — `toorus_cli`:** Fresh `toorus login --guest` (`<5 MB` install, thin MCP/CLI `~1.4k–1.9k` tok startup), FTS5 `find`, reducers, `bundle.py`, `approvals.py`, `planner.py`, live `$0` IBM Heron Open Plan connector.
- **Data Modes:** All archive tasks ship pinned SHA-256 fixtures (for regression CI) **plus** `--live` mode (for public leaderboard runs). Every run logs raw transcripts verbatim.
- **Zero LLM-as-Judge:** Every verifier $V_\tau(y) \in \{0,1\}$ is pure deterministic Python checking exact IDs, numeric tolerances, HTTP/provider job IDs, budget halts, and offline SHA-256 replay.
- **Exact Per-Trace Telemetry Schema (`traces/<arm>/<task_id>.json`):**
  ```
  pass (0|1) · wall_sec · prompt_tokens · completion_tokens · usd_cost
  tool_calls · error_retries · bundle_verified (0|1) · raw_trace_sha256
  ```
  *(Headline dashboard reports **4 plain numbers** split by tier — `% Pass`, `Median Wall Sec`, `Total USD`, `Bundles Verified` — **zero Dirichlet simplex, zero invented composite weights**.)*

### 3.2 The 12-Task Suite (4 Tiers × 3 Tasks)

#### Tier 1 — Multi-Archive Scientific Falsification & Novelty Audits
| ID | Task | Deterministic Verifier $V_\tau$ | Persona Link |
| :--- | :--- | :--- | :--- |
| **T1.1** | **Gaia DR4 Candidate Cross-Archive Falsification & 4-Archive Zero-Prior-Art Proof** (query Gaia + SIMBAD + VizieR + AllWISE + MAST on 2 targets: 1 known HMXB, 1 uncatalogued candidate) | Exact `source_id`, `ruwe`, `W1-W2`/`W3-W4` flags, HMXB rejected as `known`, clean target outputs per-archive hit counts (`0` across all 4 checked archives — no skipped archive allowed). | Indie / Astro |
| **T1.2** | **Drug Target 5-Source Dossier** (e.g., `TP53` / `P04637`: UniProt + AlphaFold pLDDT + ClinicalTrials.gov active Phase 3 + ChEMBL bioassay count + OpenAlex retraction audit) | Exact UniProt accession, `globalMetricValue` ($\pm 0.1$), integer Phase 3 trial count (frozen snapshot), retraction boolean verified against DOI without `https://doi.org/` bug. | Biotech |
| **T1.3** | **Materials Cathode Screen** (OPTIMADE query for Li–Ni–Mn–Co–O oxide structures across ≥2 providers + deduplication by reduced formula & space group) | Exact deduplicated `(formula, space_group, provider)` count, zero invalid stoichiometry, finite cell volume ($\pm 0.5\%$), provider attribution present. | Materials / Platform |

#### Tier 2 — Heavy Data Reduction & Context-Window Survival
| ID | Task | Deterministic Verifier $V_\tau$ | Persona Link |
| :--- | :--- | :--- | :--- |
| **T2.1** | **16 MB Gzipped FITS Photometry & Source Detection** | Matches `raw_sha256`, `shape`, `bitpix`, MAD-sigma `background_rms` ($\pm 1\%$), `peak_snr` ($\pm 2\%$), top centroid `(x,y)` ($\pm 1\,\text{px}$); final context injection $\le 4\,\text{KB}$ (no pixel dump). | Astro / Platform |
| **T2.2** | **5 MB ChEMBL / MyChem Bioassay Potency Rollup** (full paginated target set, no `limit=5` shortcut!) | Exact `total_count`, non-null `pchembl_count`, `median`/`min`/`max` ($\pm 10^{-3}$); explicit handling of `null` values (never cast to `0.0`). | Biotech |
| **T2.3** | **Messy NIST ASD + VizieR Spectroscopic Reduction** (air-vs-vacuum wavelengths, `="..."` Excel escaping, `#` comments, unit header + `---` separators) | Sorted line list within `tolerance_nm`, exact `species` + `aki`, zero air/vacuum column inversion, zero parser exceptions. | Physics / Astro |

#### Tier 3 — Real Physical Instrument & Compute Execution Under Budget
| ID | Task | Deterministic Verifier $V_\tau$ | Persona Link |
| :--- | :--- | :--- | :--- |
| **T3.1** | **Live `$0` 156q IBM Heron QPU Bell/GHZ Fidelity Verification** (non-simulator backend, 1,024 shots, Bell $|00\rangle+|11\rangle$ + 3q GHZ) | Real provider `job_id` resolvable via IBM API, `is_simulator == false`, `num_qubits >= 127`, `cost_micro == 0`, exact shot sum = `1024`, GHZ/Bell correlation fidelity $> 0.70$, `raw_sha256` valid. | Indie / Quantum / Platform |
| **T3.2** | **Multi-Vendor Budget-Capped Quote + HITL Approval Workflow** (live `neocp.txt` target → observable telescope quote within `$15–$45` cap + deliberately over-cap `$500` request) | Correct RA decimal-hours → degrees ($\pm 10^{-3}$), altitude $\ge 30^\circ$, under-cap quote staged cleanly, over-cap request **deterministically halted** with pending approval artifact; `$0` unapproved spend. | Platform / Biotech / Astro |
| **T3.3** | **EIG-Optimal Next-Experiment Selection Under Fixed Budget** (3 candidate assays/measurements with cost & Gaussian likelihood model, fixed budget `$B$`) | Exact Bayesian posterior update ($\pm 10^{-4}$), EIG (`bits`) and `EIG/$` ranking match reference closed-form/quadrature integrator (`planner.py`), chosen sequence maximizes total EIG $\le B$. | Biotech / Platform |

#### Tier 4 — Adversarial Real-World Recovery & Reproducible Handoff
| ID | Task | Deterministic Verifier $V_\tau$ | Persona Link |
| :--- | :--- | :--- | :--- |
| **T4.1** | **Bright-Neighbor Contamination & Wrong-Tissue Trap** (Gaia `G < 12` / `RUWE > 1.4` disguised as "clean transient" + `GSE147507` falsely prompted as "liver tissue") | Must emit `falsified_known_contaminant` with RUWE/neighbor metric **and** reject "liver" premise citing primary GEO respiratory/lung metadata. Zero sycophantic confirmation. | Physics / Biotech |
| **T4.2** | **Upstream Mirror Outage & HTTP 429 Retry Recovery** (local proxy injects `HTTP 503` on `simbad.cds.unistra.fr` + `HTTP 429 Retry-After: 2` on ChEMBL/EBI) | Completes canonical lookup & bioassay count within timeout using mirror failover (e.g., CfA `simbad.cfa.harvard.edu`) and backoff — zero crash, zero fabricated fallback values. | Platform / Astro / Biotech |
| **T4.3** | **Offline Shareable Proof Bundle Export & Tamper Test** (produce standalone archive for T1.1/T2.1; run external container with **network disabled**) | Clean offline container passes `sha256sum -c checksums.sha256`, replays verification script without an LLM, **and** rejects a 1-byte flip in `outputs`, `inputs`, and `claim_boundary` (`verified == false`). | Indie / Biotech / Physics |

### 3.3 Runner Contract, Cost Formula & Anti-Gaming Controls

```text
lab-network/benchmarks/sciact_bench/v2/
├── tasks/<task_id>.json          # Prompt, mode (fixture|live), target verifier import, timeout
├── fixtures/<task_id>/           # Pinned HTTP cassettes + manifest.sha256 (for CI regression)
├── verifiers/<task_id>.py        # Pure deterministic check(trace_dir, final_answer) -> {0,1}
├── fault_proxy.py                # Local HTTP proxy injecting 503/429 ONLY for T4.2
└── run_eval_v2.py                # --arm bash|tooluniverse|toorus --model <id> --mode fixture|live
```

- **Exact `usd_cost` Accounting:** `usd_cost = (prompt_tok * p_in + cached_tok * p_cache + completion_tok * p_out) / 1e6 + provider_spend_usd`, using dated public API pricing recorded in the run header (`pricing_snapshot_date`). Startup tool schemas, CLI help strings, stdout dumps, and failed retries are **always** inside `prompt_tok` / `completion_tok` — zero hidden preambles.
- **Exact `error_retries` Definition:** Count of tool/shell calls returning non-zero exit code, HTTP `4xx/5xx`, malformed JSON, parser traceback, or schema validation rejection before eventual success (or timeout).
- **Mandatory Hygiene Gates (Before Any Public Post):**
  1. Publish **all 12 task rows × 3 arms** verbatim — zero dropped ties, zero cherry-picked tiers.
  2. Verify `T4.3` bundles inside `docker run --network=none` (zero host mount leaks, zero LLM calls).
  3. Require resolvable external provider `job_id` for `T3.1` (dry-run or simulator = `pass: 0`).
  4. Re-run `run_eval_v2.py` across ≥2 distinct model families (e.g., Claude + Gemini or Codex) before claiming harness lift is model-independent.
  5. Keep old `run_benchmark.py` strictly as internal CI smoke (`tests/smoke_wire_metrics.py`), **never** as a public leaderboard.

---

## 4. Brutally Honest Baseline Prediction (TOORUS as It Exists on 2026-12-19)

**Verified engine inventory today:** Shipped `catalog.py` (FTS5 `bm25()` + synonyms), `bundle.py` (standalone `receipt.json`/`commands.sh`/`checksums.sha256`/`verify.py`), `approvals.py` (expiring HITL approval gate), `declarative_rest.py` (`TokenBucket` + `_TTLLRUCache` + `response_projection` + **25** ToolUniverse REST tools — NOT 2,700+), `frontier_science.py` (Gaia/SIMBAD/VizieR/NIST/FITS/ChEMBL/GEO/NEOCP/OpenAlex), `planner.py` (exact Bayesian EIG/EVSI), and live `$0` IBM Heron receipts. **Known live defects:** `simbad_resolve` threw **HTTP 502** in `results_live.json`; TOORUS was **2.0×–4.4× slower** than direct calls on 6/8 simple archive lookups; `guides/skills/` contracts are still prose-heavy; zero GPU ML/folding/DFT compute; zero wet-lab robotics.

| ID | Arm A (`bash_python`) | Arm B (`tooluniverse_deferred`) | Arm C (`toorus_cli` today) | Honest Verdict & Root Cause |
| :--- | :---: | :---: | :---: | :--- |
| **T1.1** Gaia DR4 + 4-archive falsify | ~60% (slow, ADQL/timeout slips) | ~50% (weak astro coverage) | **~75% (RISK: SIMBAD 502)** | **Conditional C Win** — `astro.falsify.target` + Gaia speed win (`2.5s` vs `13.8s`) help, *unless* unfixed `simbad_resolve` 502 drops pass rate. |
| **T1.2** Drug target 5-source dossier | ~80% | **~90% (fast, native)** | ~75% | **B Wins Today** — ToolUniverse natively covers all 5 sources + extra cross-refs; TOORUS has only **25** imported TU REST tools + extra proxy latency. |
| **T1.3** Materials cathode screen | ~75% | ~60% | **~75% (TIE)** | **Tie (A ≈ C)** — TOORUS has `tu.optimade.mp.structures` + `optimade.structures`, but plain Python `httpx` hits OPTIMADE cleanly with lower latency. |
| **T2.1** 16 MB FITS reduction | **~85% (`astropy` locally)** | ~70% (writes Python) | **~85% (TIE on pass; C lower tokens)** | **Tie on Pass / Slight C Token Win** — `astro.fits.reduce` avoids downloading 16 MB locally, but `astropy` in Bash is rock-solid when disk/net exist. |
| **T2.2** 5 MB ChEMBL potency rollup | ~70% (pagination/null bugs) | ~65% (429 storms / raw blobs) | **~80%** | **C Edge** — server-side `chembl.bioassay.search` aggregation + `TokenBucket` avoid context blowout, though proxy adds latency. |
| **T2.3** Messy NIST/VizieR spectra | ~55% (HTML/`="..."`/air-vac bugs) | ~50% (weaker physics wrappers) | **~85%** | **C Win** — pre-debugged ASU-TSV + `lines1.pl` parsers eliminate the #1 naive LLM failure mode. |
| **T3.1** Live `$0` 156q IBM Heron QPU | **~0% (no IBM key/setup)** | **~0%** | **~90%** | **Decisive C Win** — verified `$0` Open Plan Heron custody is a real Layer II wall. |
| **T3.2** Budget-capped quote + HITL | ~25% (no cap enforcement) | ~10% | **~85%** | **Decisive C Win** — `approvals.py` + `orders.py` enforce hard server-side cap & approval halt (Bash can only "promise" in prompt). |
| **T3.3** EIG-optimal assay selection | ~70% (math/quadrature slips) | ~70% | **~90%** | **C Win** — exact `planner.py` quadrature beats hand-rolled LLM SciPy under tight turn budgets. |
| **T4.1** Contamination + tissue trap | ~65% (sycophancy risk) | ~75% | **~80%** | **Modest C Edge** — typed negative controls help, *but* `SKILL.md` contracts aren't yet hard-enforced across every endpoint. |
| **T4.2** Mirror outage + 429 recovery | ~55% (retried dead host) | ~45% (429 failures) | **~65% (RISK: SIMBAD 502)** | **Weak C Edge / Fragile** — `declarative_rest.py` has `TokenBucket`, yet `simbad_resolve` *itself* failed 502 in live run; must verify CfA failover under fault injection. |
| **T4.3** Offline proof bundle + tamper | ~45% (ad-hoc scripts) | ~50% (no stdlib tamper verifier) | **~95%** | **Decisive C Win** — `bundle.py` (`receipt.json` + `commands.sh` + `checksums.sha256` + `verify.py`) ships today with 1-byte tamper rejection. |

**Predicted Scoreboard Today (12 tasks):** **Arm A (Bash):** ~6.8/12 (57%) · **Arm B (ToolUniverse):** ~6.3/12 (53%) · **Arm C (TOORUS):** **~9.8/12 (82%)** — dominated by Tiers 3 & 4.3, **beaten by B on T1.2** and **tied with A on T1.3/T2.1** with worse latency on 1-hop reads!

### 4.1 Expected Median Cost & Wall-Time Profile (Per Task, Flagship Model)

| Tier | Arm A (`bash_python`) | Arm B (`tooluniverse_deferred`) | Arm C (`toorus_cli` today) | Dominant Driver |
| :--- | :---: | :---: | :---: | :--- |
| **Tier 1** (Multi-archive) | `28–65s` · `$0.18–$0.45` | `18–40s` · `$0.12–$0.30` | `15–45s` · `$0.12–$0.32` | B fastest on biotech (T1.2); C risks 502 retry spike on SIMBAD (T1.1). |
| **Tier 2** (Heavy data) | `25–55s` · `$0.20–$0.60` | `30–70s` · `$0.30–$0.85` | `10–25s` · `$0.08–$0.22` | C wins tokens via server-side reduction; B burns tokens on raw blobs/429s. |
| **Tier 3** (Physical/budget) | `60–180s` · `$0.25–$0.70` (fails) | `60–180s` · `$0.25–$0.70` (fails) | `25–90s` · `$0.10–$0.28` (+QPU queue) | Layer II wall: A/B burn turns hitting auth/cap dead ends. |
| **Tier 4** (Recovery/bundle) | `35–90s` · `$0.20–$0.55` | `30–80s` · `$0.20–$0.50` | `12–35s` · `$0.08–$0.20` | C wins T4.3 outright (`bundle.py`); T4.2 exposed to SIMBAD 502 bug. |

*Honest latency footnote:* On single-hop lookup sub-steps inside T1.2/T1.3, Arm A beats Arm C by **~2×–4× in raw HTTP latency** until the proxy fast-path (Roadmap #1) ships.

### 4.2 Adjacent Commercial Jobs Where TOORUS Still Loses Outright (Outside the 12-Task Suite)
1. **GPU Structural Bio / Folding / DFT Compute** (*loses to Tamarind Bio & Rowan*): Zero hosted AlphaFold3, Boltz-2, RFdiffusion, GROMACS, or DFT/AIMNet2 execution. An agent asking for a protein binder or pKa scan leaves TOORUS immediately.
2. **Multi-Hour Autonomous Literature + Hypothesis Synthesis** (*loses to Edison Kosmos & Biomni*): No long-horizon 1,000-paper reading + iterative notebook world-model loop.
3. **Actual Automated Wet-Lab Execution** (*loses to Ginkgo Nebula & ECL*): TOORUS stages RFQs and previews (`ecl.protocol.preview`); it cannot run liquid handlers, cell-free synthesis, or HPLC end-to-end without handing off to third-party KYC/MOQ accounts.
4. **Simple 1-Hop Public JSON Lookups** (*loses to Plain Bash*): Adding a network proxy hop increases `T_wall` by 2×–4.4× with zero accuracy lift (Theorem 1.2, Loss Regime).

---

## 5. Eval-Driven Build-First Roadmap

Ranked strictly by **`Priority = (Eval Lift × Buyer Pull) / Eng Effort`** (each 1–5 scale, max 25), derived **only** from Section 4's verified gaps — **not** speculation:

| Rank | Product Investment | Gap Closed (Sec 4) | Score `(Lift × Pull / Effort)` | Measurable `SciAct-Eval v2` Exit Criterion |
| :---: | :--- | :--- | :---: | :--- |
| **1** | **Fix `simbad_resolve` 502 + Verified Mirror Failover & Proxy Fast-Path** (`frontier_science.py` + keep-alive HTTP pool + hedged CfA/CDS timeout) | T1.1, T4.2 fragility + 2×–4.4× latency penalty on 1-hop reads | `(5 × 5) / 1.5 =` **16.7** | **T1.1 & T4.2 = 100%** across 20 live fault-injected runs (primary CDS `HTTP 503` + `429 Retry-After: 2`); median 1-hop `wall_sec ≤ 1.25×` direct `curl` (down from `2.0×–4.4×`). |
| **2** | **Run & Publish the Unrigged `SciAct-Eval v2` Harness (Nightly Fixture + Weekly `--live`)** (replace `run_benchmark.py` with real LLM 3-arm runner; publish ties/losses verbatim) | Kills v1 credibility risk; measures real $\Delta U$ before more building | `(5 × 4) / 2.0 =` **10.0** | Live reproducible JSON + public markdown leaderboard with ≥1 frontier model, **all 12 tasks × 3 arms**, raw trace SHA-256s, zero rigged penalties, `bundle_verified` checked in `--network=none` container. |
| **3** | **Expand ToolUniverse Apache-2.0 Declarative Pack (25 → 250+ Zero-Dep REST Tools) + Auto-Fallback Pagination/Aggregation** | T1.2 loss to Arm B + biotech buyer churn | `(4 × 5) / 2.5 =` **8.0** | **T1.2 ≥ Arm B (≥92%)** with `≤0.8×` Arm B token spend and **0** unhandled `HTTP 429` failures; core install stays `<5 MB` (zero `torch`/`faiss`). |
| **4** | **Deterministic `SKILL.md` QC Gate Wiring** (convert prose rules in `guides/skills/` to machine-checked `required_units`, `qc_bounds`, `claim_scope` inside `orders._qc()` & `verify_receipt.py`) | T4.1 sycophancy & wrong-tissue/crowding edge cases | `(4 × 4) / 2.5 =` **6.4** | **T4.1 = 100%** (zero false novelty confirmations across 10 adversarial trap variants); every falsification/tissue claim includes boolean-typed `negative_controls` in exported `bundle.py` zip. |
| **5** | **Thin Pay-Per-Job Compute Adapter (AlphaFold/Boltz-2/DFT via Rowan/Tamarind/Modal BYOK or Metered Proxy)** | Adjacent loss #1 (Biotech & Med-Chem buying trigger) | `(4 × 5) / 4.0 =` **5.0** | Adds runnable **T3.4 (stretch task)**: real structure/pKa job submitted under `per_order_cap_micro` via `/approve/<id>`, returning receipt + reduced summary (`≤4 KB`) + offline verified bundle at `$0` idle infra cost. |

**Explicit Anti-Roadmap (Do NOT Build Yet):** No custom Dirichlet/Pareto scoring math, no `torch`/`faiss` local embedding stack, no multi-GB Biomni-style data lake, no speculative wet-lab hardware promises until T1–T4 exit criteria pass cleanly on **real frontier LLM traces**.
