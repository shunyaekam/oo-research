# SciAct-Eval-1000 (v3)

Statistically rigorous **1,000-task**, zero-LLM-judge scientific-action evaluation suite for TOORUS, with external benchmark adapters (`LAB-Bench2`, `BixBench-Verified-50`, `ScienceAgentBench`) and empirical bottleneck analysis.

## Files
| File | Purpose |
| :--- | :--- |
| `generator.py` | Deterministic generator producing exactly 1,000 unique, vendor-neutral tasks across 8 stratified tracks (`50` live-verified UniProt accessions, `50` live-verified PubChem CIDs/formulas & ChEMBL IDs, `30` real astronomical targets, `25` OPTIMADE crystal systems, `50` NIST spectral lines, `25` landmark DOIs, Bayesian EIG, micro-USD governance, proof-bundle tamper, and `10` live QPU hardware canaries). |
| `tasks_1000.jsonl` | Generated deterministic dataset (`737.3 KiB`, manifest SHA-256 `4519ae5fdea1249a151101ab6d14487b713eaad0f2b767a62565789c84a7b46b`). |
| `verifiers.py` | 24 pure deterministic zero-LLM-judge verifier functions. |
| `external_adapters.py` | Offline-fixture + file-hydration adapters for `EdisonScientific/labbench2`, `BixBench-Verified-50`, and `ScienceAgentBench`. |
| `runner.py` | Stratified sampler, cost/wall-time estimator, snapshot/live/fault runner, Wilson 95% CI, and exact two-sided McNemar p-value utilities. |
| `BOTTLENECK_ANALYSIS.md` | Quantitative bottleneck audit (cost wall, API rate limits, live `n=20` probe, concurrency ceiling, temporal drift, QPU quota) + recommended `<$40 / <30 min` architecture. |

## Track Distribution
- **T1 Biotech Target & Protein Dossiers:** 150
- **T2 Pharmacology & Drug Safety:** 150
- **T3 Astronomy Cross-Archive Falsification:** 150
- **T4 Materials & Crystal Screening:** 125
- **T5 Spectroscopy & Physical Reduction:** 125
- **T6 Literature Novelty & Prior-Art Falsification:** 100
- **T7 Spend Governance, RFQ & Bayesian EIG Planning:** 100
- **T8 Proof Bundles, 1-Byte Tamper & Outage Recovery:** 100 (includes `n=10` `live_hardware` QPU canaries)

## Usage
```bash
cd lab-network
.venv/bin/python -m benchmarks.sciact_bench.v3.generator
.venv/bin/python -m benchmarks.sciact_bench.v3.runner --tier core --sample 100 --snapshot-mode cached --concurrency 20
```

## Hydrating External Benchmarks
```bash
hf download EdisonScientific/labbench2 --repo-type dataset --local-dir ./external_data/labbench2
hf download futurehouse/BixBench --repo-type dataset --include '*verified*' --local-dir ./external_data/bixbench
git clone --depth 1 https://github.com/osunlp/ScienceAgentBench.git ./external_data/ScienceAgentBench
```
