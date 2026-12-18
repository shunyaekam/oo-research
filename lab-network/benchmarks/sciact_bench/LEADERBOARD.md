# SciAct-Bench v1.0 Wire-Level Harness Log (Internal — Do Not Publish As Agent Leaderboard)

> [!WARNING]
> **Status: Internal Wire-Level Diagnostic Only.** Per [REALITY_AUDIT.md](REALITY_AUDIT.md), this v1.0 run measures HTTP wire bytes and static schema sizes without executing a real LLM agent loop, and contains baseline framing flaws (`F_zero` penalties on keyless APIs and catalog-tag `R_phys`). Do **not** publish the composite score externally; use it strictly as an internal latency/schema regression check while we build **SciAct-Eval v2** (real frontier LLM A/B/C head-to-head against Plain Bash and Harvard ToolUniverse).

- **Generated (UTC):** `2026-12-18T18:33:12.652683+00:00`
- **Live TOORUS target:** `https://judy-beverages-hunt-tvs.trycloudflare.com` (health HTTP `200`, version `0.3.0`)
- **Total spend:** **`$0.00`** (`$0` guest session `balance_micro=0`)
- **Wall-clock suite duration:** **`48.6s`**
- **Exact 5D catalog schema tax (`engine/adapters`, 165 tools):** **`141,778 B` (`35,445` tok compact)** / `292,657 B` (`73,165` tok pretty)
- **Live TOORUS thin MCP `tools/list`:** **`7,460 B` (`1,865` tok)** — CLI `start.txt`: **`5,709 B` (`1,428` tok)**

## 1. Exact 5D Metric Vector `F(s) = (A, R_phys, E_tok, F_zero, V_crypt)`

| Stack | Mode | `A` (Archive) | `R_phys` (6 dom.) | `E_tok` (Efficiency) | `F_zero` (0-KYC/Key) | `V_crypt` (`/verify`) | Total Tok | Indiv. HV | Excl. ΔHV | Dirichlet Win % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `toorus_cli` | `live_http` | 0.8750 | 0.8333 | 0.6137 | 0.8000 | 1.0000 | 6,521 | 0.35799 | 0.35799 | **99.33%** |
| `multi_mcp_raw` | `hybrid_static_schema_plus_live_http` | 1.0000 | 0.8333 | 0.4159 | 0.1053 | 0.0000 | 48,777 | 0.00000 | 0.00000 | **0.61%** |
| `bare_python_expert` | `live_http` | 1.0000 | 0.0000 | 0.5245 | 0.1667 | 0.0000 | 14,126 | 0.00000 | 0.00000 | **0.06%** |
| `bare_python_naive` | `live_http` | 0.7500 | 0.0000 | 0.4225 | 0.1667 | 0.0000 | 44,518 | 0.00000 | 0.00000 | **0.00%** |
| `single_cloud_lab` | `reference_profile` | 0.0000 | 0.1667 | 0.5660 | 0.1679 | 0.0000 | 9,692 | 0.00000 | 0.00000 | **0.00%** |

> **Joint Pareto Frontier:** `toorus_cli, bare_python_expert, multi_mcp_raw`  
> **Exact 5D Hypervolume (inclusion-exclusion, `r=(0,0,0,0,0)`):** **`0.357992`**  
> **Monte Carlo Cross-Check (200,000 samples):** `0.359080` (abs diff `0.001088`)

## 2. Pairwise Pareto Dominance Matrix

`row` vs `col`: **`DOM`** = row dominates col, **`dom`** = row is dominated by col, **`inc`** = incomparable, `—` = self.

| Stack | `toorus_cli` | `bare_python_naive` | `bare_python_expert` | `multi_mcp_raw` | `single_cloud_lab` |
|---|---:|---:|---:|---:|---:|
| `toorus_cli` | — | **DOM** | inc | inc | **DOM** |
| `bare_python_naive` | dom | — | dom | inc | inc |
| `bare_python_expert` | inc | **DOM** | — | inc | inc |
| `multi_mcp_raw` | inc | inc | inc | — | inc |
| `single_cloud_lab` | dom | inc | inc | inc | — |

## 3. Live Archive Task Breakdown (Wire Bytes & Latency)

| Task | `toorus_cli` | `bare_python_naive` | `bare_python_expert` |
|---|---|---|---|
| `simbad_resolve` | FAIL(502) · 2800ms · 16B | FAIL(404) · 396ms · 4,245B | PASS · 1691ms · 591B |
| `vizier_cone` | PASS · 2027ms · 1,922B | FAIL(404) · 395ms · 4,245B | PASS · 817ms · 3,197B |
| `chembl_bioassay` | PASS · 2987ms · 3,081B | PASS · 1821ms · 7,649B | PASS · 1683ms · 7,649B |
| `mpc_neocp` | PASS · 966ms · 1,129B | PASS · 242ms · 7,548B | PASS · 220ms · 7,548B |
| `ncbi_geo` | PASS · 943ms · 9,055B | PASS · 331ms · 20,373B | PASS · 305ms · 20,373B |
| `openalex_works` | PASS · 995ms · 1,604B | PASS · 405ms · 120,642B | PASS · 472ms · 2,177B |
| `lco_archive` | PASS · 1301ms · 2,557B | PASS · 398ms · 10,764B | PASS · 473ms · 10,764B |
| `gaia_tap` | PASS · 2520ms · 1,007B | PASS · 14760ms · 1,026B | PASS · 13791ms · 1,026B |

## 4. Cryptographic Verification & Physical Hardware Evidence

- **Receipt source:** `vizier.catalog.query` (`POST /verify` live)
- **Valid receipt check:** `verified=True`, `integrity_ok=True`, `110.5 ms`
- **1-byte tampered check:** `verified=False`, `integrity_ok=False` (`outputs (1 char flipped)`)
- **Live QPU check (`ibm.quantum.run`, `execute_live=false`, `$0.00`):** HTTP `200`, `validated=True`, `576.5 ms`
- **Composite `astro.falsify.target` probe (separate from 8-task parity):** HTTP `200`, `passed=True`, `9535.1 ms`
- **Verified 156q IBM Heron job IDs in repo (`REPORT.md`):** `6` IDs (`dcadoqq47qes73bku3ag, dcador06hquc73a7bj6g, dcadorco36ts73d3vjb0, dcadori47qes73bku3cg, dcadorsaia7s73er6v50, dcados4o36ts73d3vjc0`)
- **Note on prompt-referenced ID `dcholusf4m3s73cc8590`:** `present_in_repo_report=False`

## 5. Honest Sensitivity Slice: Free-Archive-Only Comparison

Ignoring physical hardware, KYC, and receipt verification (`A` & `E_tok` only), `bare_python_expert` is a very strong baseline:

| Stack | `A` (Archive Only) | Wire Bytes (Passed + Failed) | Startup/Code Tok | Wire Tok | Local-Reduced Tok | Total Tok |
|---|---:|---:|---:|---:|---:|---:|
| `toorus_cli` | 0.8750 | 20,371 | 1,428 | 5,093 | 5,093 | 6,521 |
| `bare_python_expert` | 1.0000 | 53,325 | 794 | 13,332 | 489 | 14,126 |
| `bare_python_naive` | 0.7500 | 176,492 | 395 | 44,123 | 44,123 | 44,518 |
| `multi_mcp_raw` | 1.0000 | 53,325 | 35,445 | 13,332 | 13,332 | 48,777 |

## 6. Formula Transparency

- `A`: `tasks_passed / 8` live archive tasks (`0.0` for `single_cloud_lab`).
- `R_phys`: `covered_physical_domains / 6` across `{quantum_qpu, robotic_telescope, radio_earth_obs, wetlab_bio_chem, materials_beamline, physics_metrology}`.
- `E_tok`: `1 / (1 + log10(1 + total_tokens(s) / 2000))` (absolute logarithmic efficiency per `SPEC.md`, where `total_tokens = startup_tokens + ceil(wire_bytes / 4)`).
- `F_zero`: `1 / (1 + api_keys_required + I_kyc + log10(1 + moq_usd / 100) + 0.25 * setup_steps)` (per `SPEC.md`).
- `V_crypt`: `0.5 * valid_receipt_accepted + 0.5 * tampered_receipt_rejected` on live `POST /verify`.
- `single_cloud_lab` is explicitly marked `reference_profile` (no `$0` guest API exists without KYC + `$5k–$10k` MOQ).
