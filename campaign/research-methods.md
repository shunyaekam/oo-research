# Research methods

Elapsed seconds sum the measured duration of recorded jobs. Input tokens include cached input. Token coverage counts hosted jobs with complete usage divided by hosted jobs observed. The ledger covers the scheduled worker. Interactive sessions and work before instrumentation have unknown cost.

| Problem | Runs | Failed or timed out | Job seconds | Input / output tokens | Token coverage |
|---|---:|---:|---:|---:|---:|
| bernasconi-table2 | 163 | 0 | 138.2 | — | — |
| e27-schmidt | 163 | 0 | 162.3 | — | — |
| gagatsos-2026-c1 | 612 | 0 | 1,617.7 | — | — |
| golay43 | 327 | 93 | 1,183.4 | — | — |
| lts-Arxiv.2607.27197.maxwell_conjecture.variants.three_charges.R1.H1 | 1 | 0 | 88.7 | 337,260 / 3,220 | 1/1 |
| lts-Arxiv.2607.27197.maxwell_conjecture.variants.three_equal_magnitudes | 4 | 4 | 517.2 | — | 0/3 |
| lts-Erdos1164.erdos_1164.R1.H2.R1.H1 | 3 | 1 | 489.7 | 878,620 / 8,904 | 2/3 |
| lts-Erdos1165.erdos_1165.R1.H1 | 1 | 0 | 146.0 | 975,341 / 4,634 | 1/1 |
| lts-Erdos1165.erdos_1165.R1.H2 | 1 | 0 | 143.0 | 842,263 / 4,374 | 1/1 |
| lts-Erdos1166.erdos_1166.variants.dembo_peres_rosen_zeitouni.R1.H2 | 1 | 0 | 91.9 | 494,151 / 3,149 | 1/1 |
| lts-OpenQuantumProblem23.hasSICPOVM_68.R1.H1 | 2 | 0 | 338.0 | 996,404 / 10,876 | 2/2 |
| lts-mo-338936 | 1 | 0 | 98.8 | 263,468 / 3,920 | 1/1 |
| lts-oeis-a100691 | 1 | 0 | 118.8 | 371,812 / 4,195 | 1/1 |
| lts-oeis-a284230 | 2 | 1 | 111.1 | 185,342 / 2,527 | 1/2 |
| oqp:A13 | 1 | 0 | 57.6 | 198,280 / 1,837 | 1/1 |
| oqp:A27 | 1 | 0 | 66.6 | 233,142 / 2,077 | 1/1 |
| oqp:A42 | 1 | 0 | 109.2 | 360,540 / 2,654 | 1/1 |
| refined-bmv | 173 | 3 | 482.8 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 21 | 0 | 878.5 | — | — |
| thomson-10 | 41 | 0 | 18.9 | — | — |
| thomson-11 | 40 | 0 | 11.8 | — | — |
| thomson-13 | 41 | 0 | 17.0 | — | — |
| thomson-14 | 41 | 0 | 19.8 | — | — |
| werner-endpoint | 327 | 0 | 365.4 | 67,096 / 624 | 1/1 |

## Time to certificate

The endpoint is the first public commit containing a full target certificate. Calendar time starts at the first logged job for that target. Earlier work and costs outside the worker remain unmeasured.

| Certified target | Observed hours to release | Job seconds before release | Input / output tokens | Token coverage |
|---|---:|---:|---:|---:|
| [wei-10-2-4](https://github.com/shunyaekam/oo-research/blob/main/certificates/wei-10-2-4.json) | Unmeasured | — | — | — |
| [wei-12-3-4](https://github.com/shunyaekam/oo-research/blob/main/certificates/wei-12-3-4.json) | Unmeasured | — | — | — |
| [wei-12-4-4](https://github.com/shunyaekam/oo-research/blob/main/certificates/wei-12-4-4.json) | Unmeasured | — | — | — |

## Latest attempts

| Started (UTC) | Problem | Stage | Method | Model / effort | Status / outcome | Job seconds | Input / output tokens |
|---|---|---|---|---|---|---:|---:|
| [2026-11-28T20:12:43.126+00:00](method-runs/61a9fc25732247b5b213acc5249b3fc1.json) | support-enumeration | search | continuous.advance_frontier | — | completed / search_receipt | 55.1 | — |
| [2026-11-28T20:12:42.798+00:00](method-runs/9b6ce15bc44c4bfc9600d0ecb9352568.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.3 | — |
| [2026-11-28T20:12:38.290+00:00](method-runs/0be86a5be2524508b3d76cf3603a7392.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 2.2 | — |
| [2026-11-28T20:12:36.093+00:00](method-runs/ceba2fb3f9f6469282e41f22534d1c51.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 2.3 | — |
| [2026-11-28T20:12:30.450+00:00](method-runs/04a4db214e6046a49f1e3b87fc79049a.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 3.4 | — |
| [2026-11-28T20:12:27.590+00:00](method-runs/5b7844b9714b4e95911bc3d46abf58e5.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.9 | — |
| [2026-11-28T20:12:25.546+00:00](method-runs/8cccc059c2d24f51838c6b6ffe1bce47.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 2.0 | — |
| [2026-11-28T20:12:10.266+00:00](method-runs/b8871c8fb8a64619bfc34c7018c40006.json) | bernasconi-table2 | search | checks/finite_spins.py | — | completed / no_new_receipt | 0.6 | — |
| [2026-11-28T20:12:09.935+00:00](method-runs/e68ea39f416f44c98a0ae4bdd12d5b07.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-28T20:11:56.371+00:00](method-runs/158276129c1e4aca8f49afe70535d659.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 13.5 | — |
| [2026-11-28T20:11:56.066+00:00](method-runs/718dab7414f641caaa7621ab95d9bbfb.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-28T20:11:55.277+00:00](method-runs/8cb72e4cbb24459893ec729dbb1f6733.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.9 | — |
| [2026-11-28T20:01:07.962+00:00](method-runs/a28a4cf0c2df4b3bad805b06d3deecb4.json) | thomson-10 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.4 | — |
| [2026-11-28T20:01:06.287+00:00](method-runs/5d2ab1dcdcaf451abcb1af6b57135539.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.5 | — |
| [2026-11-28T20:01:05.688+00:00](method-runs/a9d323918bcc452d8bd192137ae0ec74.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.6 | — |
| [2026-11-28T20:01:05.483+00:00](method-runs/2543f0344d31498e8d664e90d06283bd.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.3 | — |
| [2026-11-28T20:00:59.300+00:00](method-runs/d1f9384d48b246b9bdb75e213822eb3d.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.3 | — |
| [2026-11-28T20:00:56.066+00:00](method-runs/91abe6e57acc4e50bffcd59fe53e9d93.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 3.2 | — |
| [2026-11-28T20:00:48.195+00:00](method-runs/a2817c1945534f23acec0947ff903a74.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 7.8 | — |
| [2026-11-28T20:00:30.209+00:00](method-runs/55844f9595124e1b84bee439dae49e03.json) | bernasconi-table2 | search | checks/finite_spins.py | — | completed / no_new_receipt | 4.8 | — |
| [2026-11-28T20:00:26.043+00:00](method-runs/d8a80da48c51476ebf4af3a51220b33e.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 4.2 | — |
| [2026-11-28T19:59:50.114+00:00](method-runs/57dd4f76955f450596fec51e897823a1.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 35.9 | — |
| [2026-11-28T19:59:49.814+00:00](method-runs/d2b9ec41aab348bda4373eb0def221ba.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-28T19:59:49.033+00:00](method-runs/b07271ba7d314f7f90c368bc490be0b3.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.8 | — |
| [2026-11-28T19:49:04.847+00:00](method-runs/6b0cebf681dc4b8d8985661daa355fd1.json) | thomson-13 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.4 | — |
| [2026-11-28T19:49:02.934+00:00](method-runs/8f119285186948adad46d153fb825b6b.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.6 | — |
| [2026-11-28T19:49:02.472+00:00](method-runs/7976bf0c0dbf4a3ba4d1702da039b3c9.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.5 | — |
| [2026-11-28T19:49:02.308+00:00](method-runs/2e6dc4399c584da7b4764b1753924dfb.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.4 | — |
| [2026-11-28T19:48:55.845+00:00](method-runs/0046cc5510864daf8d73d06b708e156c.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.8 | — |
| [2026-11-28T19:48:33.025+00:00](method-runs/ef36c15070224288a6d0335ba9e174bd.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 22.8 | — |
| [2026-11-28T19:48:15.734+00:00](method-runs/d5156d1c0f91414abdec52ff3d9f5159.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 17.3 | — |
| [2026-11-28T19:48:05.414+00:00](method-runs/77d32fdf1b7048e9accc561ff2a41fb7.json) | bernasconi-table2 | search | checks/finite_spins.py | — | completed / no_new_receipt | 0.6 | — |
| [2026-11-28T19:48:05.040+00:00](method-runs/d32365ebdb6348bcaa0d07c46e229106.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.4 | — |
| [2026-11-28T19:47:51.128+00:00](method-runs/c4e06b21a4ba46cf96facd9463a97fbd.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 13.9 | — |
| [2026-11-28T19:47:50.822+00:00](method-runs/ac24d47ded33404b9096fb99817a14a3.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-28T19:47:50.063+00:00](method-runs/eda0cbbf0f0744c4b653db10d8d78aea.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.8 | — |
| [2026-11-28T19:37:04.412+00:00](method-runs/afb0ebab78cf4c1c9aaf83774107b819.json) | thomson-11 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.3 | — |
| [2026-11-28T19:37:02.269+00:00](method-runs/4ccc9c4b19204ecc8563dc1bdd5c20d3.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.7 | — |
| [2026-11-28T19:37:01.447+00:00](method-runs/3ec727bcc78546fc81daf6879ce5030e.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.8 | — |
| [2026-11-28T19:37:01.181+00:00](method-runs/c3d92f81d8aa4bd6a6773490f048fe73.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.4 | — |

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
