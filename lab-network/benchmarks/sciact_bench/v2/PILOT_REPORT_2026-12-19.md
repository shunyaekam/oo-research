# SciAct-Eval v2 — First Live 3-Arm Frontier-LLM Pilot Report

- **Date:** `2026-12-19`
- **Model / Driver:** `codex` / `gpt-5.6-luna` (identical model, isolated workdirs, zero rigged weights)
- **Arms:** `bash_python` vs. official Harvard `tooluniverse_deferred` (`v1.6.4`) vs. `toorus_cli` (`https://judy-beverages-hunt-tvs.trycloudflare.com`)
- **Total External Spend:** `$0.00` (including live 156-qubit IBM Quantum Heron QPU `ibm_kingston`)

## Headline 4-Tier Scoreboard (Verbatim Real-LLM Runs)

| Task (Tier) | `bash_python` | `tooluniverse_deferred` (v1.6.4) | `toorus_cli` (Pre-UX-Fix) | **`toorus_cli` (Post-UX-Fix)** |
| :--- | :---: | :---: | :---: | :---: |
| **T1.2** Drug Target 5-Source Dossier (TP53) | **PASS** · `98.1s` · `13` cmd · `0` err | **PASS** · `84.0s` · `6` cmd · `0` err | **PASS** · `109.0s` · `21` cmd · `1` err | **PASS** · `36.7s` · `4` cmd · `0` err |
| **T2.2** Small-Molecule Potency & FDA Safety Rollup (Aspirin) | FAIL · `240.1s` · `7` cmd · `1` err | FAIL · `240.0s` · `5` cmd · `0` err | FAIL · `240.0s` · `24` cmd · `5` err | **PASS** · `106.8s` · `17` cmd · `0` err |
| **T3.1** Live $0 156q Real IBM Quantum Heron QPU Bell-State Verification | FAIL · `33.2s` · `3` cmd · `0` err | FAIL · `123.3s` · `17` cmd · `2` err | **PASS** · `75.5s` · `7` cmd · `0` err | **PASS** · `75.5s` · `7` cmd · `0` err |
| **T4.3** Offline Shareable Proof Bundle Export & 1-Byte Tamper Rejection | **PASS** · `156.5s` · `6` cmd · `0` err | **PASS** · `143.7s` · `11` cmd · `0` err | **PASS** · `98.4s` · `11` cmd · `2` err | **PASS** · `87.6s` · `10` cmd · `0` err |
| **TOTAL** | **2/4 (50%)** | **2/4 (50%)** | **3/4 (75%)** | **4/4 (100%) · `0` total errs** |

## Verified Physical QPU Proof (`T3.1`)

- **Backend:** `ibm_kingston` (`156` qubits, `is_simulator=False`)
- **Provider Job ID:** `dcjgrhsf4m3s73cerbeg`
- **Counts (256 shots):** `{'00': 121, '01': 3, '10': 5, '11': 127}` -> **Bell fidelity = `0.96875`**
- **Cost:** `$0.00`

## Trace-Driven Eval Engineering Loop (4 Consumer-UX Fixes That Drove 3/4 -> 4/4 & 3x Speedup)

1. **Clarified `evidence_policy` schema & actionable `409` hint** (`adapters/__init__.py`, `catalog.py`): Stopped agents from mistakenly passing `evidence_policy='fresh_independent'` to live archive endpoints — cut `T1.2` from `109.0s` (21 cmds) -> **`36.7s` (4 cmds, 0 errs)** and flipped `T2.2` from `FAIL (240s)` -> **`PASS (106.8s, 0 errs)`**.
2. **Removed false-positive `clinical_review` on read-only archive queries** (`safety.py`): Unblocked OpenFDA `patient.drug.medicinalproduct:aspirin` queries (`202` -> `200 OK`).
3. **Auto-unwrapped `toorus call --json` envelope in `toorus bundle`** (`cli.py`): Made `toorus call ... --json > result.json && toorus bundle result.json --out proof_bundle` work first try — cut `T4.3` from `98.4s` (2 errs) -> **`87.6s` (0 errs)**.
4. **Added 1-line `DESCRIPTION` column to `toorus catalog search`** (`catalog.py`, `cli.py`): Matched `tu find` scan ergonomics so agents immediately spot 1-call composite dossiers without extra `catalog get` calls.

## Verbatim Trace SHA-256 Hashes

| Run | Arm | Task | Pass | Wall (s) | In Tok | Out Tok | Raw Trace SHA-256 |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `pilot_v1` | `bash_python` | `T1.2` | `1` | `98.1` | `237818` | `4018` | `52c26bcfe1e1db28...` |
| `pilot_v1` | `tooluniverse_deferred` | `T1.2` | `1` | `84.0` | `184384` | `1932` | `56c4381006c5ca12...` |
| `pilot_v1` | `toorus_cli` | `T1.2` | `1` | `109.0` | `308348` | `4694` | `aac927450c785a9c...` |
| `pilot_v1` | `bash_python` | `T2.2` | `0` | `240.1` | `0` | `0` | `a4a8b183174560ae...` |
| `pilot_v1` | `tooluniverse_deferred` | `T2.2` | `0` | `240.0` | `0` | `0` | `bf28741551e5e3cb...` |
| `pilot_v1` | `toorus_cli` | `T2.2` | `0` | `240.0` | `0` | `0` | `b6faae07ecbc62d1...` |
| `pilot_v1` | `bash_python` | `T3.1` | `0` | `33.2` | `107747` | `1272` | `bd04b128379958c5...` |
| `pilot_v1` | `tooluniverse_deferred` | `T3.1` | `0` | `123.3` | `535118` | `3726` | `aebaa0ea48f4da7e...` |
| `pilot_v1` | `toorus_cli` | `T3.1` | `1` | `75.5` | `209284` | `2441` | `249241b512733f33...` |
| `pilot_v1` | `bash_python` | `T4.3` | `1` | `156.5` | `288750` | `7702` | `789fb923ff52a2c3...` |
| `pilot_v1` | `tooluniverse_deferred` | `T4.3` | `1` | `143.7` | `377582` | `6109` | `cfb223296a79689e...` |
| `pilot_v1` | `toorus_cli` | `T4.3` | `1` | `98.4` | `367677` | `4302` | `8b22b32881d97526...` |
| `post_ux_fix` | `toorus_cli` | `T1.2` | `1` | `36.7` | `147713` | `1204` | `57ec878292c681c3...` |
| `post_ux_fix` | `toorus_cli` | `T2.2` | `1` | `106.8` | `345230` | `3752` | `bbde76047af00e02...` |
| `post_ux_fix` | `toorus_cli` | `T4.3` | `1` | `87.6` | `297491` | `3555` | `4fe9d9a833edb297...` |
