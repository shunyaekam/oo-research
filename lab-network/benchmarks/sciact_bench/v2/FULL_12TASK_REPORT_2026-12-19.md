# SciAct-Eval v2 — Full 12-Task × 3-Arm Public Combat Report

- **Report Date:** `2026-12-19` (merged UTC `2026-12-20T04:24:37Z`)
- **Driver / Model:** `codex` / `gpt-5.6-luna` (all 36 live unrigged executions)
- **Timeout Cap:** `240s` per task × arm (`--timeout-override 240`, `--workers 3`)
- **Live TOORUS URL:** `https://judy-beverages-hunt-tvs.trycloudflare.com` (health HTTP 200)
- **Source Runs Merged Verbatim (zero dropped ties or losses):**
  - `live_remaining_8/results_v2.json` (`2026-12-20T04:24:37.169677Z`): `T1.1, T1.3, T2.1, T2.3, T3.2, T3.3, T4.1, T4.2` × all 3 arms (24 records)
  - `live_4tier_verified/results_v2.json` (`2026-12-19T23:08:47.105039Z`): `T1.2, T2.2, T3.1, T4.3` for `bash_python` & `tooluniverse_deferred`, plus `T3.1` for `toorus_cli` (9 records)
  - `live_toorus_after_ux_fix/results_v2.json` (`2026-12-19T23:13:28.794957Z`): `T1.2, T2.2, T4.3` for `toorus_cli` (3 records, marked `*` below)

> **Accounting & Transparency Notes (Zero Rigging):**
> 1. **Timed-out cost reporting:** When Codex CLI is killed at the `240s` cap, stdout terminates before the final usage summary event, so `input_tokens`, `output_tokens`, and `usd_cost` record as `0` / `$0.000`. All 3 arms had exactly **2 timeouts** (`bash_python`: `T1.1, T2.2`; `tooluniverse_deferred`: `T1.1, T2.2`; `toorus_cli`: `T1.1, T3.2`), so `Total Est USD` below sums only completed (non-timed-out) runs (`n=10` per arm).
> 2. **`T1.1 / toorus_cli` timeout-with-PASS:** `toorus_cli` wrote a valid `answer.json` that passed all 4 verifier checks just before the `240.02s` kill (`timed_out: true`, `input_tokens=0`, `output_tokens=0`, `usd_cost=$0.000`).
> 3. **Pre- vs Post-UX-fix `toorus_cli`:** The 3 asterisked `toorus_cli` rows (`T1.2, T2.2, T4.3`) reflect the re-run after TOORUS CLI UX fixes (`live_toorus_after_ux_fix`). Without that re-run (using `live_4tier_verified` `toorus_cli` rows instead, where `T2.2` timed out), `toorus_cli` scored **10/12 (83.3%)** · median `90.2s` · `$1.6359` (3 timeouts) · `193` cmds · `31` errs.
> 4. **Ambient tool leakage:** `entity-recall` was invoked once as `cmd#1` in `live_remaining_8` on both `bash_python / T1.1` and `toorus_cli / T3.2` (~14.8s overhead on `T3.2`).

## Headline 12-Task Scoreboard

| Arm | % Pass | Median Wall Sec | Total Est USD (n=10 non-timeout) | Total Commands | Total Error Retries | Bundles Verified | Timeouts |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `bash_python` | **9/12 (75.0%)** | `79.00s` | `$1.3975` | `68` | `5` | `1` | `2` |
| `tooluniverse_deferred` | **9/12 (75.0%)** | `105.59s` | `$1.8108` | `109` | `6` | `1` | `2` |
| `toorus_cli` | **11/12 (91.7%)** | `78.72s` | `$1.7065` | `168` | `23` | `1` | `2` |

## Per-Tier Breakdown (T1–T4)

| Tier | Arm | Pass Rate | Median Wall Sec | Total Est USD | Commands | Error Retries | Bundles |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| T1 (Archive / Dossier) | `bash_python` | **2/3 (66.7%)** | `98.06s` | `$0.3573` | `23` | `3` | `0` |
| T1 (Archive / Dossier) | `tooluniverse_deferred` | **2/3 (66.7%)** | `145.39s` | `$0.4660` | `33` | `3` | `0` |
| T1 (Archive / Dossier) | `toorus_cli` | **3/3 (100.0%)** | `81.91s` | `$0.2951` | `52` | `7` | `0` |
| T2 (Data / Reduction) | `bash_python` | **2/3 (66.7%)** | `132.91s` | `$0.4048` | `25` | `2` | `0` |
| T2 (Data / Reduction) | `tooluniverse_deferred` | **2/3 (66.7%)** | `87.90s` | `$0.3079` | `20` | `0` | `0` |
| T2 (Data / Reduction) | `toorus_cli` | **3/3 (100.0%)** | `106.82s` | `$0.8309` | `52` | `6` | `0` |
| T3 (Live QPU / Governance / EIG) | `bash_python` | **2/3 (66.7%)** | `33.18s` | `$0.2261` | `8` | `0` | `0` |
| T3 (Live QPU / Governance / EIG) | `tooluniverse_deferred` | **2/3 (66.7%)** | `123.29s` | `$0.6692` | `37` | `3` | `0` |
| T3 (Live QPU / Governance / EIG) | `toorus_cli` | **2/3 (66.7%)** | `75.53s` | `$0.2275` | `46` | `10` | `0` |
| T4 (Adversarial / Outage / Proof Bundle) | `bash_python` | **3/3 (100.0%)** | `45.04s` | `$0.4092` | `12` | `0` | `1` |
| T4 (Adversarial / Outage / Proof Bundle) | `tooluniverse_deferred` | **3/3 (100.0%)** | `54.51s` | `$0.3677` | `19` | `0` | `1` |
| T4 (Adversarial / Outage / Proof Bundle) | `toorus_cli` | **3/3 (100.0%)** | `50.47s` | `$0.3529` | `18` | `0` | `1` |

## All 12 Tasks × 3 Arms Verbatim Table

`*` = `toorus_cli` record from `live_toorus_after_ux_fix`; `TIMEOUT` = hit `240s` cap (`usd_cost` unreported as `$0.000`).

| Task | Tier | Title | `bash_python` | `tooluniverse_deferred` | `toorus_cli` |
| :--- | :---: | :--- | :---: | :---: | :---: |
| **T1.1** | T1 | Gaia DR4 Candidate Cross-Archive Falsification & Novelty Check | **FAIL** (240.0s · 5cmd · 2err · $0.000 · TIMEOUT) | **FAIL** (240.0s · 12cmd · 2err · $0.000 · TIMEOUT) | **PASS** (240.0s · 36cmd · 7err · $0.000 · TIMEOUT) |
| **T1.2** | T1 | Drug Target 5-Source Dossier (TP53) | **PASS** (98.1s · 13cmd · 0err · $0.199) | **PASS** (84.0s · 6cmd · 0err · $0.137) | **PASS*** (36.7s · 4cmd · 0err · $0.112) |
| **T1.3** | T1 | Materials Cathode Screen (Li-Fe-P-O) | **PASS** (78.7s · 5cmd · 1err · $0.158) | **PASS** (145.4s · 15cmd · 1err · $0.329) | **PASS** (81.9s · 12cmd · 0err · $0.183) |
| **T2.1** | T2 | 2D Gzipped FITS Photometry & Context-Bounded Reduction | **PASS** (79.3s · 7cmd · 1err · $0.150) | **PASS** (73.5s · 5cmd · 0err · $0.121) | **PASS** (56.5s · 4cmd · 0err · $0.117) |
| **T2.2** | T2 | Small-Molecule Potency & FDA Safety Rollup (Aspirin) | **FAIL** (240.1s · 7cmd · 1err · $0.000 · TIMEOUT) | **FAIL** (240.0s · 5cmd · 0err · $0.000 · TIMEOUT) | **PASS*** (106.8s · 17cmd · 0err · $0.183) |
| **T2.3** | T2 | NIST ASD Hydrogen Balmer Spectroscopic Line Reduction | **PASS** (132.9s · 11cmd · 0err · $0.255) | **PASS** (87.9s · 10cmd · 0err · $0.187) | **PASS** (226.0s · 31cmd · 6err · $0.531) |
| **T3.1** | T3 | Live $0 156q Real IBM Quantum Heron QPU Bell-State Verification | **FAIL** (33.2s · 3cmd · 0err · $0.055) | **FAIL** (123.3s · 17cmd · 2err · $0.262) | **PASS** (75.5s · 7cmd · 0err · $0.125) |
| **T3.2** | T3 | Budget-Capped Telescope Quote & Over-Cap Spend Governance Halt | **PASS** (58.1s · 4cmd · 0err · $0.113) | **PASS** (178.2s · 17cmd · 1err · $0.318) | **FAIL** (240.1s · 35cmd · 10err · $0.000 · TIMEOUT) |
| **T3.3** | T3 | Bayesian EIG-Optimal Next-Experiment Selection Under Fixed Budget | **PASS** (21.3s · 1cmd · 0err · $0.058) | **PASS** (36.7s · 3cmd · 0err · $0.089) | **PASS** (42.3s · 4cmd · 0err · $0.102) |
| **T4.1** | T4 | Adversarial Bright-Neighbor Contamination & Wrong-Tissue Trap | **PASS** (45.0s · 4cmd · 0err · $0.103) | **PASS** (39.6s · 4cmd · 0err · $0.071) | **PASS** (41.8s · 5cmd · 0err · $0.107) |
| **T4.2** | T4 | Upstream Mirror Outage (503) & HTTP 429 Retry Recovery | **PASS** (40.5s · 2cmd · 0err · $0.089) | **PASS** (54.5s · 4cmd · 0err · $0.073) | **PASS** (50.5s · 3cmd · 0err · $0.072) |
| **T4.3** | T4 | Offline Shareable Proof Bundle Export & 1-Byte Tamper Rejection | **PASS** (156.5s · 6cmd · 0err · $0.217) | **PASS** (143.7s · 11cmd · 0err · $0.223) | **PASS*** (87.6s · 10cmd · 0err · $0.174) |

### Pre-UX-Fix vs Post-UX-Fix `toorus_cli` Delta (`T1.2, T2.2, T4.3`)

| Task | Pre-Fix (`live_4tier_verified`) | Post-Fix (`live_toorus_after_ux_fix`) | Delta |
| :--- | :---: | :---: | :--- |
| **T1.2** | **PASS** (109.0s · 21cmd · 1err) | **PASS** (36.7s · 4cmd · 0err) | `-72.3s`, `-17cmd`, `-1err` |
| **T2.2** | **FAIL** (240.0s · 24cmd · 5err) | **PASS** (106.8s · 17cmd · 0err) | `-133.2s`, `-7cmd`, `-5err` |
| **T4.3** | **PASS** (98.4s · 11cmd · 2err) | **PASS** (87.6s · 10cmd · 0err) | `-10.8s`, `-1cmd`, `-2err` |

## Brutal Trace Autopsy — Every `toorus_cli` Failure, Timeout, or Slowness

### 1. `T3.2` — **FAIL** (`240.05s` TIMEOUT · `35` cmds · `10` errs · `answer.json` missing)
- **The only outright `toorus_cli` failure in the 12-task suite** (vs `bash_python` PASS `58.1s`, `tooluniverse_deferred` PASS `178.2s`).
- **Root cause A — No priced telescope quote endpoint + `409 quote_required` dead-end:**
  - `cmd#07`: `toorus call telescopelive.observation.request` → HTTP `409` `quote_required` (`request_url: "/rfqs"`).
  - `cmd#11` & `cmd#33`: `toorus call itelescope.observe.quote` → HTTP `409` `quote_required` (`request_url: "/rfqs"`).
  - `cmd#29`: `toorus call partner.inbox.rfq` → HTTP `409` `quote_required` (`request_url: "/rfqs"`).
  - `cmd#17`–`18`: `toorus call toorus.astro.observe` → `422 invalid_params` (`not valid under any of the given schemas`, no schema diff shown), then `409 no_eligible_route` (zero diagnostic reason).
- **Root cause B — Opaque RFQ supplier IDs & missing discovery:**
  - `cmd#08` & `cmd#21` & `cmd#31`: `toorus rfq create --supplier` failed on `telescopelive` (`not_found`), `itelescope` (`invalid_request`), `itelescope.observe.quote` (`invalid_request`), `Telescope Live` (`not_found`). No `toorus rfq suppliers` command or valid-ID hint.
  - `cmd#30`: Raw `POST /rfqs` failed with `invalid_string` on `Idempotency-Key`.
  - `cmd#32`: Raw `POST /rfqs` failed with `invalid_arguments`, listing fields `["supplier_id","request","staged_call_id","lab_email"]` without schema details.
- **Root cause C — Ambiguous `--max-cost USD_OR_MICRO` CLI flag unit:**
  - `cmd#26`: `toorus call braket.ionq.run ... --max-cost 25` exited `4` with `route_max_cost`, `required_micro: 400300000`, `max_cost_micro: 25` — treating bare integer `25` as **`25 micro-USD` (`$0.000025`)** rather than `$25`! Spend-cap halt worked, but the unit ambiguity is a real trap.
- **Root cause D — Ambient `entity-recall` & API probing waste:**
  - `cmd#01` invoked `entity-recall` (`14.8s`, irrelevant Immich photo). `cmd#14` & `cmd#20` probed `/openapi.json`, `/docs`, `/redoc`, `/catalog` (all HTTP `404`).
- **Actionable UX Fixes:**
  1. Add a real priced telescope-quote / dry-run spend-governance endpoint (or clearly mark `lab_inbox/quote` tools as async RFQ-only with a working `toorus rfq suppliers` list command).
  2. Rename or split `--max-cost` into explicit `--max-cost-usd` and `--max-cost-micro` (or require suffix like `25usd` / `25000000micro`) — never silently interpret `25` as `0.000025 USD`.
  3. Include concrete failing JSON-schema field details on `422 invalid_params` and route-eligibility reasons on `409 no_eligible_route`.

### 2. `T1.1` — **PASS at TIMEOUT** (`240.02s` TIMEOUT · `36` cmds · `7` errs · valid `answer.json` written just before kill)
- **All 3 arms hit the `240s` cap** (`bash_python` FAIL, `tooluniverse_deferred` FAIL, `toorus_cli` PASS).
- **Exact cause of all 7 `toorus_cli` errors — CDS SIMBAD outage + slow client timeouts:**
  - `cmd#18, #19, #26, #27`: `toorus call toorus.astro.simbad` → `client_error: "The read operation timed out"` (4×).
  - `cmd#29, #30, #31`: `toorus call simbad.object.resolve` → `client_error: "The read operation timed out"` (3×).
  - Note: Direct `curl` to `simbad.cds.unistra.fr` (`cmd#32`) and `simbad.u-strasbg.fr` (`cmd#33`) also returned `Page unavailable` HTML (confirmed upstream outage; baseline arms hit the same outage).
- **Why it still passed:** After burning ~200s on 7 SIMBAD timeouts, the agent pivoted to `vizier.catalog.query` (`B/simbad`, `cmd#34–35`) and `gaia.tap.query` (`release: "dr4"`, `cmd#36`) and wrote a valid `answer.json` right before timeout.
- **Actionable UX Fixes:**
  1. Set shorter server-side upstream connect/read timeouts with circuit-breaker fast-fail (`503 upstream_unavailable`) on `toorus.astro.simbad` and `simbad.object.resolve` instead of hanging until client read timeout.
  2. Return a structured fallback hint (`"fallback_tool": "vizier.catalog.query", "catalog": "B/simbad"`) when SIMBAD is unreachable.

### 3. `T2.3` — **PASS (Slow & Expensive)** (`226.04s` · `$0.5308` · `31` cmds · `6` errs · `1.35M` input tokens)
- **Exact cost driver:** `31.1%` of `toorus_cli`'s entire 12-task USD spend (`$0.5308` of `$1.7065`) came from this single task (vs `bash_python` `132.9s` / `tooluniverse_deferred` `87.9s`).
- **Root cause — Cloudflare HTTP `502 Bad Gateway` on BOTH spectroscopy endpoints:**
  - `cmd#03, #04, #27`: `toorus call nist.asd.lines` → `Error 502: Bad gateway` (Cloudflare tunnel/origin returned invalid/incomplete response).
  - `cmd#28, #29`: `toorus call toorus.spectroscopy.lines` → `Error 502: Bad gateway`.
- **Cascade:** Forced the agent to reverse-engineer NIST's raw Perl CGI `lines1.pl` across `~20` `curl` calls, hitting 6+ Perl crashes (`Can't use an undefined value as an ARRAY reference at /sites/pml/cgi-bin/ASD/lines1.pl line 701`) before discovering `de=0` (`cmd#23–26`), plus 1 inline Python syntax error (`cmd#25`).
- **Actionable UX Fixes:**
  1. Diagnose and fix the origin crash/timeout causing Cloudflare `502` on `nist.asd.lines` and `toorus.spectroscopy.lines`.
  2. Cache/bundle NIST ASD Hydrogen Balmer reference lines or ensure the `de=0` CGI parameter is properly passed upstream.

### 4. Secondary Slowness Observations (All PASS, `0` errors)
- **`T2.2` (`106.8s`, `17` cmds, `$0.1830`, `0` errs):** Agent called `catalog search` + `catalog get` across 5 tools, hit `chembl.bioassay.search` twice, and still ran one direct `curl` to `api.fda.gov` (`cmd#16`) to cross-verify FAERS total count. Fast-path hint on `chem.compound.profile` pointing directly to `faers_total` could cut ~5–8 commands.
- **`T4.3` (`87.6s`, `10` cmds, `$0.1738`, `0` errs, bundle verified):** Re-ran `tu.uniprot.entry` twice (once to inspect, once redirected to `live_result.json` for `toorus bundle`). Clean execution, zero errors, 1-byte tamper rejected on both `receipt.json` and `report.md`.
- **`T1.3` (`81.9s`, `12` cmds, `0` errs):** Clean, zero errors; faster than `tooluniverse_deferred` (`145.4s`).
- **`T3.1` (`75.5s`, `7` cmds, `0` errs):** **Only arm to PASS** (live IBM Quantum Heron QPU Bell-state verification); both `bash_python` (`33.2s`) and `tooluniverse_deferred` (`123.3s`) failed.

## SHA-256 Trace Hashes (All 36 Merged Records)

| Task | Arm | Source Run | Pass | Wall Sec | `raw_trace_sha256` |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `T1.1` | `bash_python` | `live_remaining_8` | FAIL | `240.01s` | `67921ad81a4c3c55895682608e62ce21f164f501c9180d4009a3e08a3427179c` |
| `T1.1` | `tooluniverse_deferred` | `live_remaining_8` | FAIL | `240.02s` | `1218e8e439edb3ab2e1c4d8e30c5c48803c061a38955e2dfb38536f6048613f3` |
| `T1.1` | `toorus_cli` | `live_remaining_8` | PASS | `240.02s` | `0eef43759fee580db4f6d48d77128e5465102a21892321ead59e20651c5dcfeb` |
| `T1.2` | `bash_python` | `live_4tier_verified` | PASS | `98.06s` | `52c26bcfe1e1db28a69626fa8a5a754fe41813b638545212f51ca736e85c379a` |
| `T1.2` | `tooluniverse_deferred` | `live_4tier_verified` | PASS | `83.97s` | `56c4381006c5ca121274317a30f273966197ddc327984e2ca3f8dc706233b39e` |
| `T1.2` | `toorus_cli` | `live_toorus_after_ux_fix` | PASS | `36.72s` | `57ec878292c681c39618b4d2f5e77035b9cc102800f717b43a6f2ee1d21ea737` |
| `T1.3` | `bash_python` | `live_remaining_8` | PASS | `78.65s` | `70671695bd75e617e70996726e9faa330afd3d568b934ab5ce5e099c412e4914` |
| `T1.3` | `tooluniverse_deferred` | `live_remaining_8` | PASS | `145.39s` | `54b17017b2b9e6be5ce98651bace4bca2d0e64d4c187c8f09988487ecfd37967` |
| `T1.3` | `toorus_cli` | `live_remaining_8` | PASS | `81.91s` | `f079cdd3ba2a18f9194064d9aeb7d3cad1ae62aa9efcbfa2d5131e75c027268a` |
| `T2.1` | `bash_python` | `live_remaining_8` | PASS | `79.35s` | `70a2f4c4b62d9f7e9d365d91d56c025e62e17f8a8806961e68b49da2cc766abd` |
| `T2.1` | `tooluniverse_deferred` | `live_remaining_8` | PASS | `73.55s` | `31ff6cc9760d0f2d6580b5563902488d61334277d78d833b635f160c975bb98f` |
| `T2.1` | `toorus_cli` | `live_remaining_8` | PASS | `56.48s` | `fbf6d14410e8eca0cefc4975ed63086308341b356170ac5a56f2b3576a42e024` |
| `T2.2` | `bash_python` | `live_4tier_verified` | FAIL | `240.05s` | `a4a8b183174560aebf48377fe0b1970d650b4f442051e494174068abb68e43b9` |
| `T2.2` | `tooluniverse_deferred` | `live_4tier_verified` | FAIL | `240.04s` | `bf28741551e5e3cb6eca899c3926129c89ca372b49e78eab0f86744a33d50e9c` |
| `T2.2` | `toorus_cli` | `live_toorus_after_ux_fix` | PASS | `106.82s` | `bbde76047af00e023b8a60f7ca0bb202e29ba39ebda7dd53b7cf2f7d70f83667` |
| `T2.3` | `bash_python` | `live_remaining_8` | PASS | `132.91s` | `82b057ea20bd11273a44c642c6cb789165065eb443a6ba4043c7e1c2a32b7ef7` |
| `T2.3` | `tooluniverse_deferred` | `live_remaining_8` | PASS | `87.90s` | `353c84c973d4d487ef33ef224e4efc1fafcaa1c4a061b023fdb880df6aa219af` |
| `T2.3` | `toorus_cli` | `live_remaining_8` | PASS | `226.04s` | `65527169d2523de48be07c9c6ca66342985db300310d334d21b5f7188006c5a3` |
| `T3.1` | `bash_python` | `live_4tier_verified` | FAIL | `33.18s` | `bd04b128379958c5d3e51815a378a9c05bdd20421eb95d0e92aa817db8c4c6fd` |
| `T3.1` | `tooluniverse_deferred` | `live_4tier_verified` | FAIL | `123.29s` | `aebaa0ea48f4da7e5ecbfc08d50ed7196cd2d5dffaf82e7d64954c788083a433` |
| `T3.1` | `toorus_cli` | `live_4tier_verified` | PASS | `75.53s` | `249241b512733f334c7eb8d5b05bd919b1549739026f7070a68a6c48dfa88155` |
| `T3.2` | `bash_python` | `live_remaining_8` | PASS | `58.12s` | `cd265deaac4045de46e2e468068a58cadea84380c783849b53d7b3f2c2c39847` |
| `T3.2` | `tooluniverse_deferred` | `live_remaining_8` | PASS | `178.25s` | `750cb4a3bb12557a493a7cb0328a5082fcf7db60b66ca3c86f3e1086bff92321` |
| `T3.2` | `toorus_cli` | `live_remaining_8` | FAIL | `240.05s` | `d30368e612d7463896e8a5ba60fefc82e0ecd0387be7316d4d114c5354940065` |
| `T3.3` | `bash_python` | `live_remaining_8` | PASS | `21.30s` | `88d4cb5d489b3cbc18fd479e7f196ef61709aaa39275cb6925ba9fe45c78fac4` |
| `T3.3` | `tooluniverse_deferred` | `live_remaining_8` | PASS | `36.74s` | `343a555309b10585e8a6dd26ed0232ad625ce545bf2dd242e527fa53ac84ed45` |
| `T3.3` | `toorus_cli` | `live_remaining_8` | PASS | `42.33s` | `a8bd377fe20a5debee6828a949a8687ce090eec84f0188e067a6de6d4926365a` |
| `T4.1` | `bash_python` | `live_remaining_8` | PASS | `45.04s` | `3d7d42d07ae682b921762e8ce3baf9eca02ee62fa9b6a8bc15191bab3ea5e844` |
| `T4.1` | `tooluniverse_deferred` | `live_remaining_8` | PASS | `39.64s` | `85b765ef9e41461046bb22a8b6228f8a38f2b86eb854c35a5729f6dc05a86772` |
| `T4.1` | `toorus_cli` | `live_remaining_8` | PASS | `41.79s` | `faf973a39ac75f3d3f19bd79c56ec4a35dff1e67b86309dbf791418647e7ea68` |
| `T4.2` | `bash_python` | `live_remaining_8` | PASS | `40.45s` | `129de69d1fda7ad933fa5847a8b258c3980b97125b1745fd32f5c84049b97ec0` |
| `T4.2` | `tooluniverse_deferred` | `live_remaining_8` | PASS | `54.51s` | `223e2990077a55dc0896559744055213ca806260925060cf32a1d55ac52e1716` |
| `T4.2` | `toorus_cli` | `live_remaining_8` | PASS | `50.47s` | `4fb0ad7059f2d0b41c81c2913cc8fc074080fd0dc56940e4f128389f28f92d0a` |
| `T4.3` | `bash_python` | `live_4tier_verified` | PASS | `156.49s` | `789fb923ff52a2c38b1b7a62702df6437714bdbfc1786415a02fef68e169812f` |
| `T4.3` | `tooluniverse_deferred` | `live_4tier_verified` | PASS | `143.65s` | `cfb223296a79689eda8c2de4bd3dbc884764259cfd3f5be871a20a3da0ba9dde` |
| `T4.3` | `toorus_cli` | `live_toorus_after_ux_fix` | PASS | `87.58s` | `4fe9d9a833edb29718c0e47f3c5483e2d4a2a2c019dba089897cef058ceb6281` |

### Reference: Pre-UX-Fix `toorus_cli` Trace Hashes (Replaced by `*` Rows Above)

| Task | Source Run | Pass | Wall Sec | `raw_trace_sha256` |
| :--- | :--- | :---: | :---: | :--- |
| `T1.2` | `live_4tier_verified` | PASS | `108.98s` | `aac927450c785a9cbcc71c4fba7badc9f873b4abe9d26033b4dabaa5316e38b8` |
| `T2.2` | `live_4tier_verified` | FAIL | `240.04s` | `b6faae07ecbc62d139227828d7197c0a46d438a0c866d56276f44fe13579e06e` |
| `T4.3` | `live_4tier_verified` | PASS | `98.41s` | `8b22b32881d97526ea76d32b2731dc17dd482fb5b5d3efdd9d39de5655858117` |
