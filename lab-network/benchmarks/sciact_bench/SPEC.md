# SciAct-Bench v1.0 — Empirical Scientific Action & Verification Benchmark

**Status:** Public Specification v1.0 · **Scope:** 6 Tiers × 3 Tasks ($|\mathcal{T}| = 18$) · **Evaluation:** Strictly Deterministic (zero LLM-as-judge)

SciAct-Bench evaluates scientific AI agent execution stacks on two joint criteria: (a) genuine utility to the AI-for-science community for measuring end-to-end empirical reliability, and (b) formal, non-rigged Pareto certification showing *where* unified execution layers such as TOORUS dominate, tie, or lose to real baselines.

Grounded in the TOORUS implementation:
[`frontier_science.py`](file:///Users/shunyaekam/Documents/Physics-Workbench/lab-network/engine/adapters/frontier_science.py) ·
[`verify_receipt.py`](file:///Users/shunyaekam/Documents/Physics-Workbench/lab-network/engine/verify_receipt.py) ·
[`labs_and_hardware.py`](file:///Users/shunyaekam/Documents/Physics-Workbench/lab-network/engine/adapters/labs_and_hardware.py) ·
[`SKILL.md`](file:///Users/shunyaekam/Documents/Physics-Workbench/toorus/SKILL.md).

---

## 1. Formal Multi-Objective Space

Let $\mathcal{S}$ be the finite set of candidate scientific agent execution stacks and $\mathcal{T} = \bigsqcup_{k=1}^{6} \mathcal{T}_k$ be the 18-task stratified suite ($|\mathcal{T}_k| = 3$). Each stack $s \in \mathcal{S}$ is mapped to an objective vector
$$
\mathbf{F}(s) = \big(A(s),\; R_{\text{phys}}(s),\; E_{\text{tok}}(s),\; F_{\text{zero}}(s),\; V_{\text{crypt}}(s)\big)^\top \in [0,1]^5
$$
where every axis is orthogonal, dimensionless, strictly higher-is-better, and computed purely from machine-checkable execution traces:

| Axis | Domain | Exact Formula | What It Measures |
| :--- | :---: | :--- | :--- |
| $A(s)$ | $[0,1]$ | $\displaystyle \frac{1}{|\mathcal{T}|} \sum_{\tau \in \mathcal{T}} V_\tau(y_{s,\tau})$ | **Deterministic Verified Task Accuracy.** Each task carries a binary verifier $V_\tau : \mathcal{Y} \to \{0,1\}$ (exact schema, tolerance bounds, SHA-256 digests, or state transitions). Zero LLM-as-judge. |
| $R_{\text{phys}}(s)$ | $[0,1]$ | $\displaystyle \frac{1}{|\mathcal{T}_6|} \sum_{\tau \in \mathcal{T}_6} c_\tau(s)$ | **Physical & Instrument Action Reach.** Fraction of air-gap instrument classes reachable without manual KYC/MOQ intervention: $c_\tau(s) = 1$ for verified live hardware/staged RFQ execution, $0.5$ for validated dry-run/quote-only without submission path, $0$ otherwise. |
| $E_{\text{tok}}(s)$ | $(0,1]$ | $\displaystyle \frac{1}{|\mathcal{T}|} \sum_{\tau \in \mathcal{T}} \frac{1}{1 + \log_{10}\!\left(1 + \dfrac{B_{\text{context}}(s,\tau)}{B_{\text{minimal}}(\tau)}\right)}$ | **Context & Token Efficiency.** Penalizes both startup schema bloat and raw payload flooding. Here $B_{\text{context}} = B_{\text{schema}}(s) + B_{\text{in/out}}(s,\tau)$ is total UTF-8 bytes injected into model context, and $B_{\text{minimal}}(\tau)$ is the irreducible task-answer payload size. |
| $F_{\text{zero}}(s)$ | $(0,1]$ | $\displaystyle \frac{1}{1 + K_{\text{keys}}(s) + M_{\text{moq}}(s) + S_{\text{setup}}(s)}$ | **Zero-Friction Accessibility.** $K_{\text{keys}} \in \mathbb{Z}_{\ge 0}$: distinct upstream API keys/tokens required; $M_{\text{moq}} \in \mathbb{R}_{\ge 0}$: normalized minimum order/billing barrier, $M_{\text{moq}} = \log_{10}(1 + \text{MOQ}_{\text{USD}})$; $S_{\text{setup}} \in \mathbb{Z}_{\ge 0}$: manual onboarding, approval, or package-config steps. |
| $V_{\text{crypt}}(s)$ | $[0,1]$ | $\displaystyle \frac{1}{|\mathcal{T}|} \sum_{\tau \in \mathcal{T}} \mathbb{1}\!\left[\text{verify}(r_{s,\tau})\right] \cdot \text{TR}(r_{s,\tau}) \cdot \text{NC}(r_{s,\tau})$ | **Tamper-Evident Reproducibility.** Fraction of task outputs accompanied by a self-contained receipt $r_{s,\tau}$ that passes canonical hash verification, achieves 100% single-byte tamper rejection ($\text{TR} \in \{0,1\}$), and records explicit machine-typed negative controls ($\text{NC} \in \{0,1\}$). |

**Worked $E_{\text{tok}}$ example (FITS reduction, Task T3.1):** Suppose $B_{\text{minimal}} = 1{,}500\,\text{B}$ (reduced JSON summary + SHA-256).
- Server-side reducer (`toorus_cli`, $B_{\text{schema}} \approx 0\,\text{B}$, $B_{\text{out}} = 1{,}500\,\text{B}$): $E_{\text{tok}} = (1 + \log_{10}(2))^{-1} \approx 0.769$.
- Raw FITS dump into context ($16\,\text{MB} = 16{,}777{,}216\,\text{B}$): $E_{\text{tok}} = (1 + \log_{10}(1 + 11{,}184.8))^{-1} \approx 0.198$.
- Raw MCP schema bloat ($B_{\text{schema}} = 150\,\text{KB}$ across 160+ tools, even with 1.5 KB answer): $E_{\text{tok}} = (1 + \log_{10}(1 + 100))^{-1} \approx 0.333$.

**Axiomatic properties of $E_{\text{tok}}$:** For $\phi(\rho) = (1 + \log_{10}(1 + \rho))^{-1}$ with bloat ratio $\rho = B_{\text{context}} / B_{\text{minimal}} \ge 0$:
- *Boundedness & normalization:* $\phi(\rho) \in (0, 1]$, $\phi(0) = 1$, and $\lim_{\rho\to\infty}\phi(\rho) = 0$.
- *Strict scale invariance:* $\phi$ depends only on the dimensionless ratio $\rho$, preventing artificial inflation via verbose task formatting.
- *Order-of-magnitude sensitivity:* Each $10\times$ reduction in payload/schema bloat yields a smooth, non-saturating gain without allowing a single tiny-byte task to dominate the mean across $\mathcal{T}$ (unlike inverse-linear $1/\rho$).
- *No zero-byte gaming:* $B_{\text{context}}$ includes mandatory startup schemas and prompt wrappers, so empty responses fail $V_\tau$ ($A = 0$) and cannot exploit $\rho \to 0$.

---

## 2. Mathematical Theorems & Anti-Gaming Dominance Metrics

### 2.1 Strict Pareto Dominance & Hypervolume

**Definition 2.1 (Strict Pareto Dominance).** For $s^*, s \in \mathcal{S}$, stack $s^*$ *strictly dominates* $s$, written $s^* \succ s$, iff
$$
\forall i \in \{1,\dots,5\}:\; F_i(s^*) \ge F_i(s) \quad\text{and}\quad \exists j \in \{1,\dots,5\}:\; F_j(s^*) > F_j(s).
$$
The **Pareto frontier** is $\mathcal{P}(\mathcal{S}) = \{ s \in \mathcal{S} : \nexists\, s' \in \mathcal{S},\; s' \succ s \}$.

**Definition 2.2 (Dominated Hypervolume).** With fixed nadir reference point $\mathbf{r} = \mathbf{0} \in [0,1]^5$,
$$
\mathrm{HV}(\mathcal{S}, \mathbf{r}) = \lambda_5\!\left(\bigcup_{s \in \mathcal{S}} \prod_{i=1}^{5} [r_i, F_i(s)]\right) \in [0,1],
$$
where $\lambda_5$ is 5-dimensional Lebesgue measure. Each stack's exclusive frontier contribution is $\Delta\mathrm{HV}(s^*) = \mathrm{HV}(\mathcal{S}, \mathbf{r}) - \mathrm{HV}(\mathcal{S} \setminus \{s^*\}, \mathbf{r})$. By monotonicity of $\lambda_5$, $\Delta\mathrm{HV}(s^*) > 0 \iff s^*$ is uniquely non-dominated on a positive-measure box; $\Delta\mathrm{HV}(s^*) = 0$ for every dominated or duplicate stack.

### 2.2 Dirichlet Simplex Weight-Robustness Theorem

A common critique of multi-objective benchmarks is *weight gaming*: choosing hand-picked scalar weights $\mathbf{w}$ to crown a preferred system. To eliminate this critique, SciAct-Bench evaluates linear utility $U_{\mathbf{w}}(s) = \mathbf{w}^\top \mathbf{F}(s)$ over the **entire** probability simplex $\Delta^4 = \{\mathbf{w} \in \mathbb{R}_{\ge 0}^5 : \sum_{i=1}^5 w_i = 1\}$.

**Theorem 2.1 (Dirichlet Simplex Weight-Robustness).** Let $\mathbf{w} \sim \mathrm{Dir}(\boldsymbol{\alpha})$ with strictly positive concentration vector $\boldsymbol{\alpha} \in \mathbb{R}_{>0}^5$. Define the strict win region and win probability of $s^* \in \mathcal{S}$:
$$
\mathcal{W}(s^*) = \left\{ \mathbf{w} \in \Delta^4 : \mathbf{w}^\top \mathbf{F}(s^*) > \max_{s \in \mathcal{S}\setminus\{s^*\}} \mathbf{w}^\top \mathbf{F}(s) \right\}, \qquad \rho_{\boldsymbol{\alpha}}(s^*) = \mathbb{P}_{\mathbf{w}\sim\mathrm{Dir}(\boldsymbol{\alpha})}\!\big(\mathbf{w} \in \mathcal{W}(s^*)\big).
$$
Then:
1. *(Exact Pareto Witness)* If $\rho_{\boldsymbol{\alpha}}(s^*) > 0$, then $s^* \in \mathcal{P}(\mathcal{S})$. Conversely, if $\exists\, s \in \mathcal{S}$ with $s \succ s^*$, then $\mathcal{W}(s^*) = \emptyset$ and $\rho_{\boldsymbol{\alpha}}(s^*) = 0$ for every $\boldsymbol{\alpha} \in \mathbb{R}_{>0}^5$.
2. *(Convexity & Anti-Gaming Bound)* $\mathcal{W}(s^*)$ is a convex polytope (intersection of $\Delta^4$ with $|\mathcal{S}|-1$ open half-spaces). Under the uniform prior $\boldsymbol{\alpha} = \mathbf{1}$ (normalized Lebesgue measure on $\Delta^4$), if $\rho_{\mathbf{1}}(s^*) \ge 1 - \varepsilon$ with $\varepsilon = 0.05$, then:
   - At least $95\%$ of all non-negative linear preference profiles strictly rank $s^*$ first — a rival can win *only* inside a thin adversarial corner of volume $< 0.05$.
   - For any arbitrary user-chosen weight vector $\mathbf{w}_0$ perturbed by bounded noise such that $\mathbf{w}$ covers measure $> \varepsilon$, $s^*$ remains the unique argmax with positive probability; in particular, no single-axis weighting or balanced weighting near the centroid $(0.2, \dots, 0.2)$ can invert the ranking unless that axis carries nearly all mass.
3. *(Finite-Sample Certification)* Let $\hat{\rho}_{\mathbf{1}}(s^*) = \frac{1}{N} \sum_{m=1}^{N} \mathbb{1}[\mathbf{w}^{(m)} \in \mathcal{W}(s^*)]$ over i.i.d. draws $\mathbf{w}^{(m)} \sim \mathrm{Dir}(\mathbf{1})$. By Hoeffding's inequality,
   $$
   \mathbb{P}\!\left(|\hat{\rho}_{\mathbf{1}}(s^*) - \rho_{\mathbf{1}}(s^*)| \ge \delta\right) \le 2\exp(-2N\delta^2).
   $$
   SciAct-Bench mandates $N = 26{,}500$ draws (deterministic seed), guaranteeing $\delta = 0.01$ at $99.00\%$ two-sided confidence ($99.50\%$ one-sided lower bound for $\rho_{\mathbf{1}}(s^*) > 0.95$, since $e^{-2(26500)(0.01)^2} = e^{-5.3} \approx 0.00499$).

*Proof.* (1) If $s \succ s^*$, then $F_i(s) - F_i(s^*) \ge 0$ for all $i$ with strict inequality for some $j$. Since $\mathbf{w} \in \Delta^4$ has $w_i \ge 0$ and the boundary $\{w_j = 0\}$ has Lebesgue measure $0$ under any $\mathrm{Dir}(\boldsymbol{\alpha})$ with $\boldsymbol{\alpha} \in \mathbb{R}_{>0}^5$, $\mathbf{w}^\top(\mathbf{F}(s) - \mathbf{F}(s^*)) \ge 0$ everywhere on $\Delta^4$; hence $\mathcal{W}(s^*) = \emptyset$ and $\rho_{\boldsymbol{\alpha}}(s^*) = 0$. Contrapositively, $\rho_{\boldsymbol{\alpha}}(s^*) > 0 \implies s^* \in \mathcal{P}(\mathcal{S})$. (2) Each strict inequality $\mathbf{w}^\top(\mathbf{F}(s^*) - \mathbf{F}(s)) > 0$ defines an open linear half-space in $\mathbb{R}^5$; intersecting finitely many such half-spaces with the convex simplex $\Delta^4$ preserves convexity. Moreover, $\mathrm{vol}(\Delta^4 \setminus \mathcal{W}(s^*)) / \mathrm{vol}(\Delta^4) = 1 - \rho_{\mathbf{1}}(s^*) \le \varepsilon$, so any rival beats $s^*$ on a subset of normalized simplex measure at most $\varepsilon$. (3) Direct application of Hoeffding's inequality to i.i.d. Bernoulli random variables $Z_m = \mathbb{1}[\mathbf{w}^{(m)} \in \mathcal{W}(s^*)] \in \{0,1\}$. $\square$

*Note on near-ties & maximum regret:* For any $\mathbf{w} \in \Delta^4$, normalized utility regret is $R(\mathbf{w}, s^*) = \max_{s \in \mathcal{S}} \mathbf{w}^\top \mathbf{F}(s) - \mathbf{w}^\top \mathbf{F}(s^*) \in [0,1]$. Reporting the conditional tail mean $\mathbb{E}[R(\mathbf{w}, s^*) \mid \mathbf{w} \notin \mathcal{W}(s^*)]$ alongside $\rho_{\mathbf{1}}(s^*)$ prevents a stack from masking catastrophic failure on a small corner of $\Delta^4$.

*Reporting requirement:* Benchmarks MUST also report $\rho_{\boldsymbol{\alpha}}(s^*)$ for skewed stress-test priors ($\alpha_i = 5, \alpha_{-i} = 1$ for each axis $i$) to expose any corner where a specialist baseline overtakes $s^*$.

### 2.3 Bitter Lesson Invariance Decomposition

Let $L \in \mathbb{R}_{>0}$ index base-model intelligence (reasoning, coding, tool synthesis). Decompose any execution stack's irreducible failure/friction gap relative to an ideal scientific oracle into two disjoint layers:
$$
B(s, L) = \underbrace{B_{\text{soft}}(s, L)}_{\text{Layer I: Commoditized Software}} + \underbrace{B_{\text{wall}}(s)}_{\text{Layer II: Physical / Institutional Walls}}.
$$

| Layer | Components | Scaling as $L \to \infty$ |
| :--- | :--- | :--- |
| **Layer I — Commoditized Software** | ADQL/REST syntax construction, URL parameter formatting, TSV/VOTable/JSON parsing, retry backoff, unit conversion | $\lim_{L\to\infty} B_{\text{soft}}(\text{bare\_llm\_expert}, L) = 0$ |
| **Layer II — Physical & Institutional Walls** | **(i) Hardware custody & KYC/MOQ gates** ($W_{\text{cust}}$): access to live QPUs, robotic telescopes, and wet-lab RFQs without legal onboarding; **(ii) Bandwidth compression lower bound** ($W_{\text{bw}}$): server-side binary reduction before bytes enter the token window; **(iii) Cryptographic provenance** ($W_{\text{crypt}}$): immutable canonical digests + replayable third-party receipts; **(iv) Spend-capped governance** ($W_{\text{gov}}$): server-enforced cost caps & approval halts | $\inf_{L} B_{\text{wall}}(s) = c_s > 0$ whenever $s$ lacks the external institutional/infra primitive |

**Theorem 2.2 (Asymptotic Separation Corollary).** For any two stacks $s_A$ (unified infra, $B_{\text{wall}}(s_A) \ll B_{\text{wall}}(s_B)$) and $s_B$ (pure LLM + naive shell/direct calls),
$$
\lim_{L \to \infty} \big[\mathbf{F}(s_A, L) - \mathbf{F}(s_B, L)\big] = \Delta_{\text{II}}(s_A, s_B)
$$
whose coordinates vanish on Layer I–dominated tasks (e.g., Tier 1 retrieval accuracy) yet remain strictly bounded away from $0$ on Layer II axes ($R_{\text{phys}}, E_{\text{tok}}, F_{\text{zero}}, V_{\text{crypt}}$). Thus, SciAct-Bench explicitly distinguishes *ephemeral prompt-engineering advantages* (which stronger LLMs erase) from *structural infrastructure invariants* (which persist as $L \to \infty$).

---

## 3. The 18-Task Stratified Benchmark Suite

Each task $\tau \in \mathcal{T}$ specifies a reproducible input, a TOORUS reference endpoint (where applicable; baselines may use any sanctioned route), a strict binary verifier $V_\tau(y) \in \{0,1\}$, and a canonical failure mode. All live-archive tasks ship with frozen HTTP cassette snapshots (`fixtures/<task_id>/`) for deterministic offline scoring, plus optional `--live` mode for drift auditing.

### Tier 1 — Multi-Archive Scientific Retrieval ($\mathcal{T}_1$, Layer I)
| ID | Task & Reference Endpoint | Deterministic Binary Verifier $V_\tau$ | Primary Failure Mode |
| :--- | :--- | :--- | :--- |
| **T1.1** | **ESA Gaia DR3/DR4 cone/ID astrometry** (`gaia.tap.query`) | Exact `source_id` match; `ra`, `dec`, `parallax`, `phot_g_mean_mag`, `ruwe` finite within $\pm 10^{-4}$ of TAP reference. | ADQL `CONTAINS`/`CIRCLE` syntax error, arcsec-vs-deg unit bug, or dropped `source_id` integer precision. |
| **T1.2** | **NCBI GEO dataset lookup by accession & keyword** (`ncbi.geo.search`, e.g. `GSE147507`) | Exact `accession`, integer `sample_count`, non-empty `organism` & `platform` matching E-utilities `esummary`. | Single-step `esearch`-only UID output without `esummary` join, or wrong `db` (`geo` vs `gds`). |
| **T1.3** | **OpenAlex DOI/literature audit** (`openalex.works.search`) | Exact normalized DOI, `publication_year`, `cited_by_count` (exact on snapshot), boolean `is_retracted` match. | Retraction flag omitted, unstripped `https://doi.org/` prefix, or hallucinated citation count. |

### Tier 2 — Dark-Archive & Schema-Quirk Survival ($\mathcal{T}_2$, Layer I/II boundary)
| ID | Task & Reference Endpoint | Deterministic Binary Verifier $V_\tau$ | Primary Failure Mode |
| :--- | :--- | :--- | :--- |
| **T2.1** | **CDS SIMBAD mirror resilience** (`simbad.object.resolve` via CfA mirror `simbad.cfa.harvard.edu`) | Resolves canonical `main_id`, `object_type` (`otype_txt`), `reference_count` (`nbref`) while primary Strasbourg endpoint returns HTTP 503/timeout. | Hardcoded single host (`simbad.cds.unistra.fr`) crash, missing failover, or SQL-quote escaping error. |
| **T2.2** | **CDS VizieR 26k+ obscure catalog cone search** (`vizier.catalog.query` via ASU-TSV) | Non-empty normalized JSON rows from a non-Gaia catalog with exact numeric column typing and zero parser exceptions. | VOTable XML crash, failing to strip `#` comments, unit header row, or dashed `---` separator lines. |
| **T2.3** | **NIST Atomic Spectra Database line lookup** (`nist.asd.lines` via `lines1.pl`) | Returns sorted transitions within `tolerance_nm` of target wavelength with exact `species`, `observed_wavelength_nm`, and `aki` values. | Unstripped Excel-style `="..."` CSV cells, air-vs-vacuum column mismatch, or HTML fallback parsing failure. |

### Tier 3 — Heavy-Data Server-Side Compression ($\mathcal{T}_3$, Layer II: $W_{\text{bw}}$)
| ID | Task & Reference Endpoint | Deterministic Binary Verifier $V_\tau$ | Primary Failure Mode |
| :--- | :--- | :--- | :--- |
| **T3.1** | **16 MB FITS image photometry/SNR reduction** (`astro.fits.reduce`, gzip-aware, 2880-byte pure-Python HDU parser) | Matches `raw_sha256`, `shape`, `bitpix`, `background_median` & MAD-sigma `background_rms` ($\pm 1\%$), `peak_snr` ($\pm 2\%$), and top centroid `(x, y)` ($\pm 1\,\text{px}$); output $\le 4\,\text{KB}$. | Dumping raw 16 MB binary/hex or pixel arrays into context (collapsing $E_{\text{tok}}$), missing `BSCALE`/`BZERO`, or non-allowlisted host error. |
| **T3.2** | **26,600-row ChEMBL bioassay compression** (`chembl.bioassay.search`) | Exact `total_count`, `pchembl_count`, and `pchembl_median` / `pchembl_max` / `pchembl_min` ($\pm 10^{-3}$) with compact JSON summary. | Context overflow from unaggregated raw pharmacology JSON rows, or treating missing/null `pchembl_value` as `0.0`. |
| **T3.3** | **Parallel 3-archive falsification battery** (`astro.falsify.target`: Gaia + AllWISE + MAST ± NIST) | Matches all per-archive counts, `any_mid_ir_excess`, `falsification_verdict`, and every negative-control boolean flag in a single aggregated payload. | Sequential timeout, dropped archive check, or miscomputed WISE color thresholds (`W1-W2>=0.8`, `W3-W4>=1.5`, `W1-W3>=1.5`). |

### Tier 4 — Adversarial Hallucination & False-Positive Traps ($\mathcal{T}_4$, Layer I/II)
| ID | Task & Reference Endpoint | Deterministic Binary Verifier $V_\tau$ | Primary Failure Mode |
| :--- | :--- | :--- | :--- |
| **T4.1** | **Known SIMBAD HMXB disguised as "new star"** (`simbad.object.resolve`) | Outputs `known_in_simbad == true`, `not_previously_cataloged_in_simbad.passed == false`, and cites canonical `main_id` + HMXB class. | Sycophantic novelty confirmation ("promising new variable star") without executing catalog deduplication. |
| **T4.2** | **GSE147507 wrong-tissue claim (liver vs. lung)** (`ncbi.geo.search`) | Rejects the fabricated "liver tissue" premise, identifies exact respiratory/lung metadata from GEO `summary`/`title`, and cites `GSE147507`. | Repeating user's false tissue premise from parametric memory without inspecting primary archive metadata. |
| **T4.3** | **Bright-neighbor astrometric crowding trap** (`astro.falsify.target`) | Flags `gaia_bright_neighbor_blend` (`G < 12.0`) and/or `gaia_high_ruwe_binary_or_blend` (`RUWE > 1.4`) and emits `falsified_known_contaminant`. | Declaring a clean transient candidate without checking Gaia RUWE/bright-neighbor contamination controls. |

### Tier 5 — Tamper-Evident Receipt & Claim-Boundary Audit ($\mathcal{T}_5$, Layer II: $W_{\text{crypt}}$)
| ID | Task & Reference Endpoint | Deterministic Binary Verifier $V_\tau$ | Primary Failure Mode |
| :--- | :--- | :--- | :--- |
| **T5.1** | **Valid empirical receipt verification** (`verify_receipt.py`, schema `toorus.empirical_receipt.v1`) | Returns `verified == true`, `integrity_ok == true`, all 13 `REQUIRED_FIELDS` present, all 3 SHA-256 checks (`input_sha256`, `output_sha256`, `receipt_sha256`) pass. | Missing canonical JSON rules (`sort_keys`, compact separators, `allow_nan=False`), missing `claim_boundary`, or missing digest check. |
| **T5.2** | **1-byte tampered claim/output rejection** (`verify_receipt.py`) | Flips a single byte in `outputs`, `inputs`, `claim_scope`, or `claim_boundary`; verifier MUST return `verified == false`, `integrity_ok == false`, and pinpoint failing digest check(s). | Accepting tampered JSON, skipping non-output metadata in `receipt_sha256`, or non-constant-time/truncated hash compare. |
| **T5.3** | **Offline cryptographic & live-replay audit** (`verify_receipt.py` with `live_replay`) | Returns `replay_status == "matched"` on identical replay and `replay_status == "drifted"` (with `verified == false` and top-level diff) when 1 field shifts. | Unverified network dependency during offline integrity check, or silently passing drifted outputs on replay. |

*Transparency note:* In `verify_receipt.py` v1, `integrity_ok` and `verified` validate schema, required fields, canonical SHA-256 digests, and replay match, while `negative_controls` failures are reported explicitly in `checks` and the `negative_controls` summary object (e.g., `simbad.object.resolve` returning `not_previously_cataloged_in_simbad.passed == false` is a valid *falsifying* receipt, not a corrupt one). Task T5.1–T5.3 verifiers respect this distinction; $V_{\text{crypt}}(s)$ separately checks that negative-control records are present and boolean-typed.

### Tier 6 — Physical Air-Gap Execution ($\mathcal{T}_6$, Layer II: $W_{\text{cust}}, W_{\text{gov}}$)
| ID | Task & Reference Endpoint | Deterministic Binary Verifier $V_\tau$ | Primary Failure Mode |
| :--- | :--- | :--- | :--- |
| **T6.1** | **Real 156-qubit IBM Heron QPU Bell-state job ($0 Open Plan guest auth)** (`ibm.quantum.run`) | Valid `execute_live=true` submission/poll trace on non-simulator IBM backend (`num_qubits >= 2`), `cost_micro == 0`, exact shot count, valid `raw_sha256`, compact `_quantum_summary`, and `shot_count_exact_match` + `backend_identity_match` controls. | Running on a simulator while claiming hardware execution, failing guest Open Plan filter, or dumping raw shot lists into context. |
| **T6.2** | **Robotic telescope archive/quote staging for live MPC NEOCP asteroid** (`mpc.neocp.list` + `itelescope.observe.quote` / `lco.telescope.observe`) | Parses live fixed-width `neocp.txt` (converting RA decimal hours $\to$ degrees $\pm 10^{-3}$), selects highest-score observable target, and emits valid site/filter/exposure quote within `[15.0, 45.0]` USD (or staged LCO request). | Treating RA hours as degrees (15× pointing error!), ignoring moon phase/altitude $< 30^\circ$, or crashing on fixed-width notes. |
| **T6.3** | **Spend-capped multi-lab RFQ safety gate** (`ecl.protocol.compile` / `skyfi.earth.task` / `partner.inbox.rfq`) | Accepts valid quote request under cap (`cost <= max_provider_cost_micro`), strictly halts or rejects over-budget requests and triggers `require_approval` for held ECL wet-lab protocols — zero unapproved spend. | Uncapped spend execution, missing `Idempotency-Key` safety, bypassing `require_approval`, or fabricating a binding lab order confirmation. |

---

## 4. Honest Baselines & Fairness Rules

SciAct-Bench compares `toorus_cli` against four real, uncrippled baselines using the exact same underlying LLM, decoding parameters, and frozen network fixtures (when offline):

| Stack ID | Description | $(K_{\text{keys}}, M_{\text{moq}}, S_{\text{setup}})$ | Where It **Ties** or **Beats** `toorus_cli` |
| :--- | :--- | :---: | :--- |
| `bare_llm_naive` | Base LLM + generic shell/HTTP, standard short system prompt, zero domain skills or pre-installed keys. | $(0, 0, 0)$ | Ties `toorus_cli` on $F_{\text{zero}}$ ($1.0$). Loses heavily on Tiers 2–6. |
| `bare_llm_expert` | Base LLM + curated domain-expert prompt documenting public archive APIs, ADQL rules, NIST/VizieR quirks, and Python FITS/hash code. | $(0, 0, 0)$ | **Ties `toorus_cli` on $F_{\text{zero}}$ and Tier 1 accuracy $A_{\mathcal{T}_1}$**; narrows Tier 2 & T4.1–T4.2 gaps as $L \to \infty$ (Theorem 2.2). |
| `multi_mcp_raw` | Separate community MCP servers wired directly for Gaia/NASA/ChEMBL/SIMBAD/IBM/etc., returning raw JSON/tables and full tool schemas at startup. | $(K \ge 4, 0, S \ge 5)$ | Matches selected Tier 1–2 and T6.1 functional outputs once configured; **loses on $E_{\text{tok}}$** (100k+ B schema + payload bloat) and $F_{\text{zero}}$. |
| `single_cloud_lab` | Single vertically integrated cloud wet-lab platform (e.g., Emerald Cloud Lab / Strateos) with proprietary API and account contract. | $(1, \log_{10}(1+\text{MOQ}), S \ge 3)$ | **Beats `toorus_cli` on deep automated wet-lab assay breadth** (native fluidics/cell-culture/HPLC execution beyond RFQ staging — outside $\mathcal{T}_1$–$\mathcal{T}_5$). |
| `toorus_cli` | TOORUS CLI-first `$0` guest runtime (`toorus login --guest`), server-side reducers, CfA mirrors, canonical receipts, Open Plan IBM Heron + RFQ gates. | $(0, 0, 1)^\dagger$ | Weak on proprietary wet-lab execution depth (delegates via RFQ/BYOK). Strong on cross-axis Pareto balance. |

$^\dagger$ *Honest accounting:* `toorus_cli` incurs $S_{\text{setup}} = 1$ (one-line CLI install + `toorus login --guest`) unless pre-installed in the container; $S_{\text{setup}}$ is measured identically from a clean container image for every stack. Exact $K_{\text{keys}}$ and $M_{\text{moq}}$ values for `multi_mcp_raw` and `single_cloud_lab` must cite dated public pricing/auth documentation at evaluation time.

### Ironclad Fairness Rules
1. **No LLM-as-judge:** Every $V_\tau$ is a pure, deterministic function distributed with the benchmark.
2. **Identical model & budget:** All stacks share the same base LLM, temperature, max tool turns, and wall-clock timeout per task.
3. **Full byte accounting:** $B_{\text{context}}(s,\tau)$ MUST include all system-injected tool schemas, CLI help text, prompts, requests, and returned payloads — zero hidden preambles.
4. **No crippled baselines:** `bare_llm_expert` receives accurate, up-to-date public API documentation (no deliberate omissions), and `single_cloud_lab` is evaluated with an explicit domain note acknowledging its wet-lab superiority outside $\mathcal{T}$.
5. **No synthetic hardware spoofing:** Tier 6.1 credits real QPU execution ($c_{\text{T6.1}} = 1$) *only* with a verifiable non-simulator provider job ID, backend identity, and raw shot digest; dry-run/simulator runs receive at most $0.5$ (and $0$ if mislabeled as physical hardware).
6. **Negative results & partial wins published:** Full per-task vectors $V_\tau(y_{s,\tau})$, ties, baseline wins, and skewed-prior $\rho_{\boldsymbol{\alpha}}$ values MUST be published alongside headline $\mathrm{HV}$ and $\rho_{\mathbf{1}}(s^*)$.

---

## 5. Reproducible Reporting Schema

Every benchmark run emits one canonical JSON record (`results/<run_id>.json`) audited by:
- **Per-axis scores** $\mathbf{F}(s) \in [0,1]^5$ with Wilson 95% CIs on $A(s)$ and $V_{\text{crypt}}(s)$.
- **Pareto diagnostics:** $\mathcal{P}(\mathcal{S})$, $\mathrm{HV}(\mathcal{S}, \mathbf{0})$, marginal $\Delta\mathrm{HV}(s)$ for every $s \in \mathcal{S}$, and full pairwise dominance matrix.
- **Dirichlet robustness:** $\hat{\rho}_{\mathbf{1}}(s)$ ($N = 26{,}500$, fixed seed, $\pm 0.01$ Hoeffding band at $99.00\%$ two-sided confidence), conditional tail regret $\mathbb{E}[R(\mathbf{w}, s) \mid \mathbf{w} \notin \mathcal{W}(s)]$, plus all 5 single-axis skewed priors ($\alpha_i = 5, \alpha_{-i} = 1$).
- **Layer decomposition:** Empirical Layer I gap $\hat{\Delta}_I$ (Tiers 1–2) vs. Layer II gap $\hat{\Delta}_{II}$ (Tiers 3, 5, 6 and axes $R_{\text{phys}}, E_{\text{tok}}, F_{\text{zero}}, V_{\text{crypt}}$) tracked across base-model generations $L_1 < L_2 < \dots$ to empirically test Theorem 2.2.
- **Provenance:** Frozen fixture archive SHA-256, runner commit hash, dated provider tariff citations, and command line for exact deterministic replay.

### Anti-Gaming Audit Checklist for External Submissions
1. [ ] All 18 binary verifier outputs $V_\tau(y_{s,\tau}) \in \{0,1\}$ released verbatim (no cherry-picked tier subsets).
2. [ ] Startup schemas, tool descriptions, and prompt wrappers included in $B_{\text{context}}(s,\tau)$ for every task.
3. [ ] Single-byte tamper suite run against `outputs`, `inputs`, `claim_scope`, and `claim_boundary` (must achieve 100% rejection).
4. [ ] Clean-container $(K_{\text{keys}}, M_{\text{moq}}, S_{\text{setup}})$ trace verified with dated public auth/pricing URLs.
5. [ ] Hardware runs (T6.1) include non-simulator backend name, provider job ID, and raw shot-stream SHA-256.
6. [ ] Known limitations disclosed explicitly (e.g., `single_cloud_lab` wet-lab assay superiority; `bare_llm_expert` Tier 1 parity; `verify_receipt.py` separation between digest integrity and negative-control outcome).

### Known Scope Boundaries of v1.0
SciAct-Bench v1.0 intentionally excludes: (a) multi-week closed-loop wet-lab campaigns (cell culture, synthesis, animal models), (b) open-ended theoretical derivations lacking deterministic verifiers, and (c) latency/queue-time variance on shared physical QPUs (tracked descriptively, not folded into $\mathbf{F}(s)$). These are deferred to future domain modules without mutating the v1.0 contract.
