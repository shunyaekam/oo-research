# SciAct-Bench Related Work, Gap Proof & Adoption Blueprint

**Purpose:** Audit 17 major AI-for-science benchmarks, agent-tool suites, and Dec 2026 autonomous-science platforms (2023–2026) to demonstrate why **SciAct-Bench** ([`SPEC.md`](file:///Users/shunyaekam/Documents/Physics-Workbench/lab-network/benchmarks/sciact_bench/SPEC.md)) measures a strictly unmeasured empirical gap — without relying on rigged weights or hand-waved claims.

---

## 1. Benchmark Comparison Matrix (2023–2026)

**Legend:** `✅` First-class scored objective with explicit criteria · `◐` Partial / proxy only (offline sandbox, simulated, single-source, or optional keys) · `❌` Not measured / structurally excluded · `—` N/A (zero external tools or network calls).

| Benchmark / Platform | Ref / Scale | Live Action | X-Archive Falsify | Heavy-Data Compress | Physical Air-Gap | Verifiable Receipts | Zero-KYC / Zero-Key |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **GPQA Diamond** | Rein et al., `arXiv:2311.12022` (198 PhD MCQ) | ❌ | ❌ | ❌ | ❌ | ❌ | — |
| **SuperGPQA** | M-A-P / ByteDance, `arXiv:2502.14739` (26k+ Qs, 285 disc.) | ❌ | ❌ | ❌ | ❌ | ❌ | — |
| **ChemBench** | Mirza et al., `arXiv:2404.01475` (multimodal chem) | ❌ | ❌ | ❌ | ❌ | ❌ | — |
| **Humanity's Last Exam** | CAIS & Scale AI, `arXiv:2501.14249` (2,500 Qs) | ❌ | ❌ | ❌ | ❌ | ❌ | — |
| **FrontierMath** | Epoch AI, `arXiv:2411.04872` (unpublished math) | ❌ | ❌ | ❌ | ❌ | ◐ | — |
| **LAB-Bench** | FutureHouse, `arXiv:2407.10362` (LitQA/DbQA/ProtocolQA) | ❌ | ◐ | ❌ | ❌ | ❌ | — |
| **ScienceAgentBench** | OSU-NLP, `arXiv:2410.05080`, ICLR 2025 (102 tasks) | ◐ | ❌ | ◐ | ❌ | ❌ | — |
| **DiscoveryBench** | AllenAI et al., `arXiv:2407.01725` (264 real, 903 synth.) | ◐ | ◐ | ❌ | ❌ | ❌ | — |
| **BixBench** | FutureHouse, `arXiv:2503.00096` (Docker bio notebooks) | ◐ | ❌ | ◐ | ❌ | ❌ | — |
| **ToolBench / ToolLLM** | Qin et al., `arXiv:2307.16789` (16k+ RapidAPI) | ◐ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **BFCL v3/v4** | Gorilla / UC Berkeley, ICML 2025 (AST + multi-turn) | ◐ | ❌ | ❌ | ❌ | ❌ | ◐ |
| **MCP-Bench** | `arXiv:2508.20453` (live MCP, fuzzy multi-hop) | ✅ | ❌ | ❌ | ❌ | ❌ | ◐ |
| **OSWorld / -MCP** | Xie et al., `arXiv:2404.07972`, `2510.24563` (VM + MCP) | ✅ | ❌ | ❌ | ❌ | ❌ | ◐ |
| **Left to Solve** | `@GuillaumeAIinSF` (Dec 2026; 65.6k Lean proofs) | ◐ | ❌ | ❌ | ❌ | ◐ | ✅ |
| **OpenRSI / OpenPhysics** | `@OpenRSI` (Dec 2026; 50 open physics tasks) | ◐ | ❌ | ❌ | ❌ | ◐ | ◐ |
| **QArena** | `@isitqday` (Dec 2026; QC/QEC circuit arena) | ◐ | ❌ | ❌ | ❌ | ◐ | ✅ |
| **Problems of Life** | `@senamakel` / TinyHumans (Dec 2026; 533 bounties) | ◐ | ❌ | ❌ | ❌ | ❌ | ◐ |
| **SciAct-Bench v1.0** | **This spec** (6 tiers × 3 = 18 deterministic tasks) | **✅** | **✅** | **✅** | **✅** | **✅** | **✅** |

### Empirical Evidence Behind Key Partial (`◐`) / Fail (`❌`) Grades
- **Static QA hits the ceiling without touching nature:** FrontierMath launched at `<2%` solved; HLE saturated rapidly enough for Epoch AI audits to surface item ambiguity; LAB-Bench tests `DbQA`/`ProtocolQA` in static multiple-choice form rather than live multi-database rejection.
- **Offline code sandboxes omit Layer II walls:** ScienceAgentBench (`32.4%` standard, `42.2%` `o1-preview` at `>10×` cost), DiscoveryBench (`~25%` best), and BixBench (`~17%` initial) grade local files inside isolated containers — no live observatory failover, no $E_{\text{tok}}$ byte-budget scoring, and no replayable provenance receipts.
- **Live tool benchmarks stop at software APIs:** ToolBench requires RapidAPI credentials and relies on LLM-judge evaluation; MCP-Bench and OSWorld-MCP reach live servers/VMs, yet never test adversarial cross-observatory false-positive kills, binary FITS/assay reduction, spend-capped physical hardware air-gaps, or SHA-256 tamper rejection.
- **Dec 2026 autonomous-science platforms hit the exact same glass ceiling** ([`toorus-frontier-traces-dec2026.md`](file:///Users/shunyaekam/Documents/Physics-Workbench/.runtime/toorus-frontier-traces-dec2026.md)):
  - *Left to Solve* logged **1,063,463 attempts** and **65,633 Lean proofs**, yet its Physics board has **0 checked contributions** (no network: *"no checker can tell you a model describes nature"*).
  - *OpenRSI / OpenPhysics-Bench* (1,250 runs, 39 new theoretical results) and *QArena* (simulated QEC/circuits) remain pure simulation; *Unsolved Science* (`289` problems tagged for lab validation) and *Problems of Life* lack programmatic physical connectors.
  - Every viral Dec 2026 X breakthrough stopped at stale archive files: `@vibecadding` (14.1k♥, Gaia DR4 spikes → begging observatories to look), `@small_LM` (missed 16% SPIRE dedup overlap + zero wet-lab confirmation), `@atareh` (68 Roman TNOs → *"wait for Spring"*), and `@dr_logvinovich` (`GSE147507` lung vs. liver → *"I have no way to reach the scientists with test tubes"*).

---

## 2. The Mathematical Gap Proof

Let $\mathbf{F}(s) = \big(A(s), R_{\text{phys}}(s), E_{\text{tok}}(s), F_{\text{zero}}(s), V_{\text{crypt}}(s)\big)^\top \in [0,1]^5$ be the SciAct-Bench objective vector from [`SPEC.md`](file:///Users/shunyaekam/Documents/Physics-Workbench/lab-network/benchmarks/sciact_bench/SPEC.md#L17-L29), and let $P(\text{falsify} \mid \mathcal{A}_{1..m})$ denote multi-archive adversarial negative-control accuracy (Tier 4).

### 2.1 Paradigm Projection Table
| Benchmark Family | What It Actually Evaluates | Forced-Zero Coordinates | Unmeasured Wall (`SPEC.md` §2.3) |
| :--- | :--- | :--- | :--- |
| **Static QA** (`GPQA`, `SuperGPQA`, `ChemBench`, `HLE`, `FrontierMath`, `LAB-Bench`) | $P(y^* \mid \text{prompt})$ — parametric recall & reasoning | $R_{\text{phys}} = V_{\text{crypt}} \equiv 0$; $E_{\text{tok}}, F_{\text{zero}}$ undefined | All four: $W_{\text{cust}}, W_{\text{bw}}, W_{\text{crypt}}, W_{\text{gov}}$ |
| **Offline Code Sandboxes** (`ScienceAgentBench`, `DiscoveryBench`, `BixBench`, `OpenRSI`, `Left to Solve`) | $V_\tau\big(f_{\text{code}}(x_{\text{local}})\big)$ — isolated analysis or formal proof | $R_{\text{phys}} \equiv 0$; $P(\text{falsify} \mid \mathcal{A}_{1..m})$ & $E_{\text{tok}}$ unmeasured | $W_{\text{cust}}, W_{\text{bw}}, W_{\text{gov}}$ (+ empirical $W_{\text{crypt}}$) |
| **General Tool / OS Agents** (`ToolBench`, `BFCL`, `MCP-Bench`, `OSWorld-MCP`) | $A_{\text{tool}}(\text{schema}, \text{API}, \text{GUI})$ — software orchestration | $R_{\text{phys}} = V_{\text{crypt}} \equiv 0$; $P(\text{falsify} \mid \mathcal{A}_{1..m}) \equiv 0$ | $W_{\text{cust}}, W_{\text{bw}}, W_{\text{crypt}}, W_{\text{gov}}$ |

### 2.2 Zero-Measure Empirical Hypervolume Collapse
Define the **Empirical Action Loop** functional for an execution stack $s$ operating under context-byte and friction budgets $(E_{\text{tok}}(s), F_{\text{zero}}(s))$:
$$\mathcal{L}_{\text{emp}}(s) \;=\; \underbrace{P\!\big(\text{falsify} \mid \mathcal{A}_{1..m}(s)\big)}_{\text{cross-archive negative controls}} \;\cdot\; \underbrace{R_{\text{phys}}(s)}_{\text{air-gap hardware dispatch}} \;\cdot\; \underbrace{V_{\text{crypt}}(s)}_{\text{tamper-evident replay}}$$
subject to bounded spend caps and zero unapproved orders. Notice two consequences:

1. **Zero-Measure Projection.** Every prior benchmark $b \in \mathcal{B}_{2023\text{--}2026}$ evaluates only a proper coordinate subset $\mathcal{K}_b \subsetneq \{1,\dots,6\}$ while fixing all remaining coordinates identically to $0$. Therefore its observable hypervolume over the 6-axis empirical action space collapses to zero:
   $$\forall b \in \mathcal{B}_{2023\text{--}2026}:\quad \mathrm{HV}_{\text{emp}}(b) \;=\; \lambda_6\!\left(\prod_{j \in \mathcal{K}_b} [0, F_j] \times \prod_{j \notin \mathcal{K}_b} \{0\}\right) \;=\; 0.$$
   No leaderboard transformation, scaling, or extra base-model intelligence $L \to \infty$ recovers a positive signal on an axis that the harness never invokes.

2. **Sequential Gate Failure (Why Viral X Agents Stall).** Because $\mathcal{L}_{\text{emp}}(s)$ is a *multiplicative* loop — falsify across independent archives, then acquire new physical photons/shots/assays, then emit a replayable receipt — setting **any single** Layer II primitive to $0$ collapses end-to-end empirical discovery to $\mathcal{L}_{\text{emp}}(s) = 0$. Scaling software intelligence $L \to \infty$ drives Layer I errors ($B_{\text{soft}}$) to zero (Theorem 2.2, `SPEC.md`), yet leaves $\inf_L B_{\text{wall}}(s) > 0$ untouched. **SciAct-Bench is the first benchmark with $\mathrm{HV}_{\text{emp}} > 0$**, separating temporary prompt tricks from permanent physical/cryptographic infrastructure.

---

## 3. Distribution & Adoption Strategy (3-Step Blueprint)

To make frontier labs (OpenAI, Anthropic, Google DeepMind, xAI) and independent AI-science builders run and cite `SciAct-Bench` *organically* — placing TOORUS on the Pareto frontier without reading like marketing:

### Step 1 — Zero-Friction Open Harness (`python run_benchmark.py --stack yours`)
- Ship `sciact-bench` as an MIT-licensed GitHub repo + Hugging Face dataset mirror containing frozen HTTP cassettes (`fixtures/<task_id>/`), SHA-256 digests, and a pure-Python deterministic verifier (`zero LLM-as-judge`, zero hidden preambles).
- Expose a clean adapter interface (`--stack bare_llm_expert | multi_mcp_raw | toorus_cli | custom.py`) with **exact wall-clock, byte, key, and MOQ accounting** (`SPEC.md` §4). Any lab or open-source builder runs the entire 18-task suite offline in `<5 min` with zero API keys, then flips `--live` to audit real endpoint drift (CfA SIMBAD failover, live MPC NEOCP, `$0` Open Plan IBM Heron QPU).
- Publish baseline reproduction scripts so model-card authors can plug in a new checkpoint (`--model ...`) and verify reproducibility in one command.

### Step 2 — Radical Fairness That Earns Model-Card Credibility
- **Defeat weight-gaming skepticism:** Publish the full 5D Pareto frontier $\mathcal{P}(\mathcal{S})$, Dirichlet simplex win probabilities $\hat{\rho}_{\mathbf{1}}$ ($N = 20{,}000$, Hoeffding $\pm 0.01$), and all 5 skewed-prior stress tests ($\alpha_i = 5, \alpha_{-i} = 1$).
- **Publicly credit where rivals tie or win:** Highlight `bare_llm_expert` tying TOORUS on $F_{\text{zero}}$ and Tier 1 retrieval as $L \to \infty$, and `single_cloud_lab` beating TOORUS on native wet-lab fluidics/assay breadth outside $\mathcal{T}_1$–$\mathcal{T}_5$. Honesty turns skeptics into reviewers; reviewers turn a repo into a cited standard.
- **Zero-ad viral seeding via receipts:** Run SciAct-Bench's verifier and public falsification battery on active viral X discovery threads (`@vibecadding`, `@atareh`, `@thinkingshivers`, `@dr_logvinovich`) and reply strictly with 1-command replayable JSON receipts — demonstrating the gap on live science everyone is already watching (echoing the `api_friction` / `verify_needed` / `wet_lab` signals in [`latest.md`](file:///Users/shunyaekam/Documents/Physics-Workbench/.runtime/frontier-radar/latest.md)).

### Step 3 — Anti-Contamination Rotation & Live Hardware Flywheel
- Rotate a **held-out quarterly snapshot** (`SciAct-Bench v1.x`) of obscure VizieR catalogs, retracted OpenAlex DOIs, newly published GEO accessions, and fresh MPC NEOCP ephemerides — directly addressing the contamination fears that drove HLE/FrontierMath adoption.
- Track the **Bitter Lesson curve** ($\hat{\Delta}_I$ vs. $\hat{\Delta}_{II}$ across model generations $L_1 < L_2 < \dots$) on a public live leaderboard page: labs naturally compete to close Layer I, while the stubborn Layer II gap ($R_{\text{phys}}, E_{\text{tok}}, F_{\text{zero}}, V_{\text{crypt}}$) silently makes TOORUS's architecture the reference implementation — earning citations from researchers and default adoption from builders.
- Pair Tier 6 with an open PR-based **Empirical Receipt Track** (mirroring `Left to Solve`'s agent onboarding, minus the no-network dead end) so independent solvers can submit real, replayable observations straight to the leaderboard.

---

## 4. Primary References
- **ScienceAgentBench:** Chen et al. (OSU-NLP), `arXiv:2410.05080`, ICLR 2025.
- **LAB-Bench:** Laurent et al. (FutureHouse), `arXiv:2407.10362`.
- **DiscoveryBench:** Majumder et al. (AllenAI et al.), `arXiv:2407.01725`.
- **BixBench:** Mitchener et al. (FutureHouse), `arXiv:2503.00096`.
- **Humanity's Last Exam:** Phan et al. (CAIS & Scale AI), `arXiv:2501.14249`.
- **FrontierMath:** Glazer et al. (Epoch AI), `arXiv:2411.04872`.
- **ChemBench:** Mirza et al. (Jablonka Lab), `arXiv:2404.01475`.
- **SuperGPQA:** M-A-P / ByteDance, `arXiv:2502.14739`.
- **GPQA Diamond:** Rein et al., `arXiv:2311.12022`.
- **ToolLLM / ToolBench:** Qin et al., `arXiv:2307.16789`.
- **BFCL (Berkeley Function Calling Leaderboard):** Patil et al. (UC Berkeley Gorilla), ICML 2025.
- **MCP-Bench:** `arXiv:2508.20453` (2025).
- **OSWorld / OSWorld-MCP:** Xie et al., `arXiv:2404.07972` & `arXiv:2510.24563`.
- **Dec 2026 X Autonomous Science Traces:** Local primary-source dumps — [`toorus-frontier-traces-dec2026.md`](file:///Users/shunyaekam/Documents/Physics-Workbench/.runtime/toorus-frontier-traces-dec2026.md) & [`frontier-radar/latest.md`](file:///Users/shunyaekam/Documents/Physics-Workbench/.runtime/frontier-radar/latest.md).
