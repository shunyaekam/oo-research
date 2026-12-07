# Can early battery fade predict late capacity?

The primary forecast covers 3,082 published curves from 990 distinct DOIs. Each model saw the first 40% of the observed cycle span. The remaining cycles tested its forecast.

The square-root law beat the linear law on paired normalized RMSE. The median paper difference (square root minus linear) was -0.151047 [-0.162432, -0.137323]. The share of pairwise wins was 0.771585 [0.749936, 0.792007], with each paper given equal weight. The early-fitted free power gave the lowest median normalized RMSE, 0.0711512 [0.0661764, 0.0764156]. The DOI-trained power also beat square root. Neither result supports universal superiority of the textbook exponent.

**The architecture result depends on the match and the exponent fit.** Solid minus liquid was 0.0710699 [0, 0.294085] across 50 informative DOI pairs (two-sided permutation p = 0.0161968). This compares nominal Li–S families. The data cannot identify a general all-solid-state degradation law.

## Question and scope

Does an anchored square-root law forecast late discharge capacity better than linear, exponential or learned power laws? Does a difference in the full-curve exponent persist when paper, chemistry, horizon and fade depth are controlled?

The user specified the hypotheses, splits and count sweep before execution. The local implementation fixes the remaining choices below. There is no independently timestamped protocol or external replication in this packet. Each DOI is one cluster. Authors and laboratories can recur across papers.

## Data and exclusions

Starrydata stores points digitized from published figures. A curve is a plotted series. The number of physical cells behind a curve is generally unknown. The local manifest supplies the SHA-256 digest and length of each compressed file. All nine match. Project membership overlaps. Identical DOI and x/y series enter once, with solid-state, then air, then general battery priority.

| Project | All | Axes | Units | Copies removed | Bad join | Nonexp. | Bad arrays | <30 cycles | Zero anchor | Clean | Split OK | Early fade ≥2% | DOIs |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BatteryMaterials | 32586 | 6142 | 6142 | 85 | 0 | 0 | 37 | 2489 | 0 | 3531 | 3531 | 2930 | 926 |
| SolidStateBatteryMaterials | 2002 | 272 | 272 | 0 | 0 | 0 | 1 | 72 | 0 | 199 | 199 | 152 | 64 |
| AirBatteryMaterials | 1176 | 39 | 39 | 0 | 0 | 0 | 0 | 28 | 0 | 11 | 11 | 1 | 1 |


| Project | Input points after row checks | Nonfinite | Cycle rounds ≤0 | Negative Q | Duplicate cycles collapsed |
|---|---|---|---|---|---|
| BatteryMaterials | 221051 | 0 | 371 | 435 | 1625 |
| SolidStateBatteryMaterials | 11549 | 0 | 21 | 7 | 229 |
| AirBatteryMaterials | 861 | 0 | 2 | 0 | 6 |

Axes must be Cycle number (dimensionless) and Discharge capacity (A·s/kg). Join paper by SID and sample by SID plus sample ID. Require matching DOI. Round digitized cycle coordinates to the nearest positive integer (half up). Sort cycles. Take the median capacity at duplicate cycles. Keep zero capacity after the anchor. Require 30 distinct sampled cycles, four early points, two late points and 2% early endpoint fade for the primary test. The published horizon defines the time split. After point cleaning, the fade screen and all curve-specific fitted quantities use only early capacities. Matching on final fade below is a retrospective description.

## Held-out forecasts

All fits use the first positive reference capacity and its cycle as the anchor. Fixed powers use nonnegative least squares in normalized capacity. The exponential uses capacity-space least squares. The free power profiles its nonnegative rate over exponents 0.05 to 3. Predictions may fall below zero and incur the full error. A flat power fit carries no identifiable exponent. MAE and RMSE below are fractions of reference capacity. The final error divides absolute final error by observed final capacity where positive. Gaussian log scores use a training residual RMS, excluding the anchor, with a fixed floor of 0.005 of reference capacity. They score density in normalized capacity units. Each digitized late point has equal weight, so a densely sampled segment counts more. Correlated errors limit the physical interpretation of log scores.

Five deterministic DOI folds test the empirical prior. Within each training fold complement, choose a fixed exponent from 0.1, 0.25, 0.5, 0.75, 1, 1.25, 1.5, 2, 3 to minimize mean validation-window RMSE with equal paper weight. Train this population prior before the early-fade filter. Each test DOI supplies only early data for its own rate. Air papers have a separate training pool. The full-curve fits never feed a forecast.
Primary main-pool exponents by held-out fold were 0.1, 0.1, 0.1, 0.1, 0.1.

| Model | Normalized RMSE [95% CI] | Normalized MAE | Relative final error | Log score per late point | Five-way win share [95% CI] |
|---|---|---|---|---|---|
| M_sei | 0.113314 [0.102724, 0.123568] | 0.104616 | 0.260115 | -2.44635 | 0.13735 [0.122887, 0.152044] |
| M_lin | 0.242197 [0.223362, 0.256847] | 0.220828 | 0.629536 | -8.36308 | 0.138546 [0.121886, 0.155353] |
| M_exp | 0.149039 [0.140737, 0.158678] | 0.138868 | 0.362453 | -2.36542 | 0.110013 [0.0966135, 0.124272] |
| M_pow | 0.0711512 [0.0661764, 0.0764156] | 0.0632438 | 0.163115 | -1.71619 | 0.461581 [0.438144, 0.485673] |
| M_emp_prior | 0.0814126 [0.0777685, 0.0857226] | 0.0771097 | 0.18221 | -0.926677 | 0.15251 [0.13692, 0.168888] |


| Square root minus competitor | Paired normalized RMSE [95% CI] | Two-sided p | Square-root win fraction [95% CI] |
|---|---|---|---|
| M_lin | -0.151047 [-0.162432, -0.137323] | 0.00019996 | 0.771585 [0.749936, 0.792007] |
| M_exp | -0.0242324 [-0.0303761, -0.0192197] | 0.00019996 | 0.593441 [0.569733, 0.616727] |
| M_pow | 0.0346752 [0.0272917, 0.044796] | 0.00019996 | 0.331913 [0.309796, 0.35464] |
| M_emp_prior | 0.0236311 [0.0132728, 0.0351564] | 0.00019996 | 0.444374 [0.418628, 0.469911] |


| Project | Curves / DOIs | Square root minus linear [95% CI] | Full p [95% CI] | Log-fit p [95% CI] | Knee ratio [95% CI] |
|---|---|---|---|---|---|
| BatteryMaterials | 2930 / 926 | -0.151047 [-0.162432, -0.136832] | 0.285159 [0.224205, 0.321925] | 0.212734 [0.169891, 0.256222] | 0.441359 [0.412467, 0.477893] |
| SolidStateBatteryMaterials | 152 / 64 | -0.149522 [-0.21553, -0.0854494] | 0.2716 [0.0723672, 0.404247] | 0.180672 [0.05, 0.42578] | 0.393796 [0.324475, 0.467742] |
| AirBatteryMaterials | 1 / 1 | 0.0334803 [CI unavailable] | 2.94747 [CI unavailable] | 0.878392 [CI unavailable] | 12.482 [CI unavailable] |

Each paper contributes its median curve score. The headline is the median of those paper scores. Paired model differences are formed within curve first. Win shares are means within paper, then across papers. Ties split the credit. Error intervals are marginal percentile intervals from 5,000 seeded paper resamples. Model tests swap the two model labels for a whole DOI. All p-values are two-sided, without multiplicity correction. The intervals condition on the fitted fold priors. They omit uncertainty from selecting a new training corpus.

## Does architecture change the exponent?

Full-curve fits minimize Huber loss in reference-capacity units (transition at 0.02). The log check profiles the slope exponent in log(1 − Q/Qref) against log(Nᵖ − Nrefᵖ), fitting an intercept and requiring four positive fade values. Both fits constrain p to [0.05, 3]. The knee ratio divides the late-half capacity slope by the early-half slope. Both halves use cycle time and ordinary least squares. An early slope ≥ −10⁻¹² in normalized capacity per cycle, or a half with fewer than two points, leaves the ratio undefined.

Both project medians for the knee ratio are below one. The typical late decline was slower than the early decline. Individual curves can still accelerate.

Linear minus the cross-paper prior gives a paired RMSE difference of 0.171333 [0.146614, 0.189502] (p = 0.00019996).

| Solid-project electrolyte text tag (tags can overlap) | Curves | Papers | Full p [95% CI] |
|---|---|---|---|
| sulfide | 21 | 10 | 0.228541 [0.05, 0.833157] |
| oxide | 9 | 4 | 0.125293 [0.05, 0.293232] |
| halide | 0 | 0 | — |
| polymer | 35 | 13 | 0.249967 [0.05, 0.404247] |
| unspecified | 96 | 43 | 0.30495 [0.05, 0.443733] |

Among 3082 primary curves, 3077 have an identifiable robust exponent. 1213 hit the lower bound and 15 hit the upper bound. 100 have no defined knee ratio.

The comparator requires a named solvent in sample metadata and screens out solid/gel context in the title. Solid-project records with liquid-control sample names or recorded solvents are uncertain. The remaining solid-project label still depends on source curation. Chemistry comes first from the sample composition and electrode fields. Solid electrolyte keywords use sample text and paper title and can describe a composite or another arm. Journal and title are decoded per DOI. Every identified structure link is formula-level context only. The five archived OPTIMADE responses cannot establish the phase in a cycled cell.

The unpaired paper-median difference in robust p is -0.0665446 [-0.22666, 0.144329] (p = 0.507898). Exclude 0 DOI(s) present in both architecture groups. Use one stable hash-selected representative per DOI for matching. Greedy nearest pairs share a horizon bin (30–99, 100–299 or ≥300 elapsed cycles, inclusive span). Fade bins have boundaries at 0, 10%, 25% and 50% final fade. Within an eligible bin pair, minimize absolute log horizon ratio plus absolute fade difference (horizon term alone for horizon-only). The tight match also requires horizon ratio ≤1.2, fade within five percentage points and the same known family. Bootstrap whole DOI pairs. Swap architecture labels within each pair for permutation tests. These observational tests assume exchangeability within the matched sets.

| Match | Pairs | Median paired Δp [95% CI] | p | Median paired Δknee [95% CI] | p |
|---|---|---|---|---|---|
| horizon | 63 | 0 [-0.0594131, 0] | 1 | -0.232936 [-0.407717, 0.0439047] | 0.0557888 |
| horizon_fade | 63 | 0 [0, 0.210342] | 1 | 0.0416085 [-0.062954, 0.124419] | 0.541092 |
| horizon_fade_chemistry | 63 | 0 [0, 0.265372] | 1 | -0.03065 [-0.0815627, 0.0928591] | 0.710658 |
| tight | 50 | 0.0710699 [0, 0.294085] | 0.0161968 | -0.00636878 [-0.0777609, 0.126598] | 1 |


| Tight match by horizon | Informative pairs | Median paired Δp [95% CI] | p |
|---|---|---|---|
| 30-99 | 31 | 0.118096 [0, 0.393733] | 0.0105979 |
| 100-299 | 17 | 0 [-0.0663677, 0.441594] | 1 |
| 300+ | 2 | -0.766657 [-1.00516, -0.528158] | 0.5 |


| Tight Li–S pairs, square root minus competitor | Solid RMSE difference [95% CI] | p | Liquid RMSE difference [95% CI] | p |
|---|---|---|---|---|
| M_lin | -0.138248 [-0.199255, -0.0551879] | 0.00019996 | -0.193828 [-0.245776, -0.152839] | 0.00019996 |
| M_exp | 0 [-0.0392863, 0.0236527] | 1 | -0.0558965 [-0.0761273, -0.0417295] | 0.00179964 |
| M_pow | 0.0259123 [-0.0111428, 0.057325] | 0.0707858 | 0.0886714 [0.056241, 0.119794] | 0.00019996 |
| M_emp_prior | 0.000341423 [-0.0135032, 0.0824988] | 0.883223 | 0.0863483 [0.0533946, 0.122853] | 0.00019996 |

The tight robust-fit permutation test detects a positive shift, while its percentile interval touches zero. Many pairs tie at the lower exponent bound. The percentile interval resamples DOI pairs. The permutation test swaps architecture labels within those same pairs. Ties can make the two results disagree. The log-fit check gives 0 [0, 0.44338] (p = 1). The knee check also gives little evidence for an architecture difference. There are only two tight pairs beyond 299 cycles.

A secondary metadata audit followed inspection of mixed cells in the solid project. It keeps an explicit all-solid-state title, excludes gel, wetted and liquid descriptions from that arm, and pairs the same explicitly tagged sulfur source and counterelectrode in the two arms. It yielded 5 informative pairs and Δp = 0 [-1.00516, 0.243232] (p = 1). This narrower check has limited common support. Neither title screening nor a solvent tag verifies a complete cell recipe.

## Sensitivity and interpretation

- Square root versus M_lin: lower median paired RMSE in 27/27 populated settings. Differences ranged from -0.236617 to -0.0774897.
- Square root versus M_exp: lower median paired RMSE in 27/27 populated settings. Differences ranged from -0.0612746 to -0.00329003.
- Square root versus M_pow: lower median paired RMSE in 0/27 populated settings. Differences ranged from 0.0142661 to 0.0498172.
- Square root versus M_emp_prior: lower median paired RMSE in 0/27 populated settings. Differences ranged from 0 to 0.0595933.

The selected empirical exponent reaches the lower grid edge in all five primary folds. The archive favors strong curvature, but it does not identify a precise universal exponent. The sweep crosses 30%, 40% and 50% training spans, 30, 50 and 100 observed-cycle minima, and unrestricted, 2% and 5% early fade. Each setting reports denominators in results.json, including empty strata. These settings share data. These direction counts do not imply significance in each small stratum. Changing the sampling-density requirement can change the battery population.

A good square-root forecast is compatible with diffusion-limited SEI growth. Several processes produce similar curve shape. Calendar time, temperature, current, voltage window, active loading, pressure, formation and failure reporting vary across papers. Cycle count represents elapsed time only when the protocol supports that approximation. No shared raw protocol identifies the aging mechanism here. The strict comparison concerns the chemistry with common support. The provenance of each plotted point and each laboratory identity remains limited by the archive.

## Toorus evidence and follow-up

The shipped ASGI service registered an organization, issued a zero-spend scoped token, discovered the three endpoints, and hashed the summary table and call result. A verified table hash establishes the bytes and recorded comparisons. The public Starrydata URL attributes the input. The supplied summary is locally derived.

The fresh-replicate campaign returned HTTP 409 (fresh_replicate_required) for the archive. It has zero accepted steps. The separate archive campaign used new DOI batches. Each batch contained eight distinct Li–S papers from one architecture. No DOI recurred. At each step the planner ranked remaining batches by expected information gain. The observed category was the lowest median paper RMSE among p = 0.25, 0.5, 1. The four equally weighted scenarios assign 0.70 to their favored outcome and 0.15 to each other outcome. The split scenario favors square root for liquid and linear for solid. The universal sublinear scenario uses p = 0.25. These working likelihoods are illustrative. Posterior values depend on them and do not measure the probability of a real SEI mechanism.

| Batch | EIG bits | Observed | H_sei_wins | H_linear_wins | H_sublinear_universal | H_architecture_split |
|---|---|---|---|---|---|---|
| 1-liquid | 0.377417 | quarter | 0.130435 | 0.130435 | 0.608696 | 0.130435 |
| 1-solid | 0.326029 | quarter | 0.0403587 | 0.0403587 | 0.878924 | 0.0403587 |
| 2-liquid | 0.13235 | sqrt | 0.145329 | 0.0311419 | 0.678201 | 0.145329 |
| 2-solid | 0.293727 | sqrt | 0.442438 | 0.020316 | 0.442438 | 0.0948081 |
| 3-solid | 0.353169 | quarter | 0.168723 | 0.00774749 | 0.787374 | 0.0361549 |
| 4-solid | 0.207465 | quarter | 0.0434066 | 0.00199316 | 0.945299 | 0.00930141 |

The archive campaign ended in max_runs_reached after 6 batches. The stopping threshold was 0.95 with a maximum of 6 batches and zero spend.

The largest 90th–10th percentile spread among named electrode families with at least three DOIs and paper exponents on both sides of one was 1.82068 for LCO (11 papers). This is an exploratory ranking. Differences in test conditions could account for the spread.

- Paper-median p = 0.05. [Original paper](https://doi.org/10.1039/d1ta03343c)
- Paper-median p = 0.924746. [Original paper](https://doi.org/10.1002/eem2.12412)
- Paper-median p = 1.87068. [Original paper](https://doi.org/10.1016/j.jpowsour.2020.229253)

The local test supplier received RFQ rfq_4416fe00e82843fab67cd96d6ba22ec0 for LiCoO2 versus Li, 3.0–4.2 V, C/2 in both directions, 25 ± 0.5 °C and 500 scored cycles. Three independent labs would receive the same lots and run six cells per electrolyte arm. No external supplier received an order and no new cells have been measured.

## Sources and replay

Katsura et al. and the Starrydata team at NIMS curated and digitized the source papers. The archived tables carry the underlying DOI, figure and sample identifiers. The source dataset uses CC BY 4.0. [Starrydata datasets](https://github.com/starrydata/starrydata_datasets) · [License](https://creativecommons.org/licenses/by/4.0/)

Broussely et al. (2001), *Aging mechanism in Li ion cells and calendar life predictions*. Ploehn, Ramadass and White (2004), *Solvent Diffusion Model for Aging of Lithium-Ion Battery Cells*. Pinson and Bazant (2013), *Theory of SEI Formation in Rechargeable Batteries*. [Pinson and Bazant](https://doi.org/10.1149/2.044302jes)

From the repository root, with the nine compressed tables and manifest in .runtime/toorus-discovery-data, run

```sh
.venv/bin/python lab-network/evidence/battery-scaling/run_toorus_discovery.py
.venv/bin/pytest lab-network/tests/test_battery_scaling_discovery.py -q
```

Scientific tables and batch decisions replay deterministically. Toorus issues new credentials, IDs, timings and receipt timestamps on each run. results.json stores full precision, per-curve score arrays in score_fields order, DOI fold membership, matched curve IDs, exact posterior paths, source hashes and the RFQ. The rate field uses Q/Qref per cycleᵖ for powers and inverse cycles for the exponential.
