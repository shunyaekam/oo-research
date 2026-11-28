# Research methods

Elapsed seconds sum the measured duration of recorded jobs. Input tokens include cached input. Token coverage counts hosted jobs with complete usage divided by hosted jobs observed. The ledger covers the scheduled worker. Interactive sessions and work before instrumentation have unknown cost.

| Problem | Runs | Failed or timed out | Job seconds | Input / output tokens | Token coverage |
|---|---:|---:|---:|---:|---:|
| bernasconi-table2 | 159 | 0 | 131.5 | — | — |
| e27-schmidt | 159 | 0 | 158.8 | — | — |
| gagatsos-2026-c1 | 597 | 0 | 1,545.5 | — | — |
| golay43 | 319 | 93 | 1,097.6 | — | — |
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
| refined-bmv | 169 | 3 | 477.5 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 20 | 0 | 823.4 | — | — |
| thomson-10 | 40 | 0 | 18.5 | — | — |
| thomson-11 | 39 | 0 | 11.5 | — | — |
| thomson-13 | 40 | 0 | 16.6 | — | — |
| thomson-14 | 40 | 0 | 19.4 | — | — |
| werner-endpoint | 319 | 0 | 357.3 | 67,096 / 624 | 1/1 |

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
| [2026-11-28T19:22:52.193+00:00](method-runs/5abd7682152e4b12b14c8ddb781dec13.json) | oqp:A42 | scout | source-screen | gpt-6.2-sol / low | completed / shortlist | 109.2 | 360,540 / 2,654 |
| [2026-11-28T19:22:36.069+00:00](method-runs/e58ea2a7c6314c408272bdb57758b47e.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 1.9 | — |
| [2026-11-28T19:22:04.486+00:00](method-runs/a59350e45f594531aa727ef06167d219.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 2.3 | — |
| [2026-11-28T19:22:02.008+00:00](method-runs/f0d387e5a4054b4fb452fa64f0e30fad.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 2.5 | — |
| [2026-11-28T19:21:59.411+00:00](method-runs/3d09a0fe270e4003a5989aec9696e840.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.5 | — |
| [2026-11-28T19:21:58.068+00:00](method-runs/6907ea0d1b414dad9a75c1488d455a10.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.3 | — |
| [2026-11-28T19:21:56.545+00:00](method-runs/566734067b5747ebb54216a9d681e589.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.5 | — |
| [2026-11-28T19:21:41.514+00:00](method-runs/77c62e46c75a4588a1e2adeafab0bee4.json) | bernasconi-table2 | search | checks/finite_spins.py | — | completed / no_new_receipt | 0.7 | — |
| [2026-11-28T19:21:41.320+00:00](method-runs/cf5792180ef24c3c9444af619d539576.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-28T19:21:27.276+00:00](method-runs/264dc4ca913c44d7acb568e9feee6780.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 14.0 | — |
| [2026-11-28T19:21:26.974+00:00](method-runs/9a44f269e0bb4a2d9b08ea2444fcdb50.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-28T19:21:26.246+00:00](method-runs/8f0d14c4629443b1b95c5c47857a0d16.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.8 | — |
| [2026-11-28T18:12:04.619+00:00](method-runs/e144089d2dc9402180dc9bd2513f47bd.json) | lts-oeis-a100691 | scout | source-screen-and-notebook | gpt-6.2-sol / low | completed / prior_resolution | 118.8 | 371,812 / 4,195 |
| [2026-11-28T18:12:01.204+00:00](method-runs/30e741b5515a43ccbed5df81e1067562.json) | thomson-10 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.4 | — |
| [2026-11-28T18:11:59.610+00:00](method-runs/e1c1a188002c4d398548e6f79613a164.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.8 | — |
| [2026-11-28T18:11:58.635+00:00](method-runs/228909911a3f468b94beea6277b1212b.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 1.0 | — |
| [2026-11-28T18:11:58.367+00:00](method-runs/419e4df2f3aa422da6fa0aa78a0a3a8f.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.3 | — |
| [2026-11-28T18:11:53.320+00:00](method-runs/73c96bfbc840482687e212c6539e915e.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.3 | — |
| [2026-11-28T18:11:50.865+00:00](method-runs/86f6d0243b29436cb11e0a864f0e0d3d.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.4 | — |
| [2026-11-28T18:11:49.100+00:00](method-runs/9b4c5a2fe5e4444f9a3abbf7ecf07641.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.8 | — |
| [2026-11-28T18:11:38.594+00:00](method-runs/b4de33f45f2141b6b8028849023fd2a2.json) | bernasconi-table2 | search | checks/finite_spins.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-28T18:11:38.449+00:00](method-runs/e1c59287bda44ee2925cda52e475bd61.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-28T18:11:24.603+00:00](method-runs/d3229f3c19974d3282713a0ece765f36.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 13.8 | — |
| [2026-11-28T18:11:24.365+00:00](method-runs/95d980167ad04b51ab5aa355095114ed.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-28T18:11:23.782+00:00](method-runs/92d84b06813949dea5747135dc6b62e4.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.6 | — |
| [2026-11-28T18:00:02.781+00:00](method-runs/c107b99c91fa465799231ae8447fd2f2.json) | thomson-13 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.3 | — |
| [2026-11-28T17:59:58.972+00:00](method-runs/7112b3d0f4bf44be8fbf7a10ad78b21e.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 1.1 | — |
| [2026-11-28T17:59:58.528+00:00](method-runs/bef7c399628540d88a332ac6f23a0982.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-28T17:59:58.379+00:00](method-runs/151d8ffc97594b31bb3e8434dd76e17b.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-11-28T17:59:52.866+00:00](method-runs/6afb836e03fa4814b6762865ce6a0440.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.1 | — |
| [2026-11-28T17:59:51.237+00:00](method-runs/1751435a82f04621b1ec746a7a9c81c1.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.6 | — |
| [2026-11-28T17:59:50.020+00:00](method-runs/60c0dc1ce45449fa97fb40b1100a4567.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.2 | — |
| [2026-11-28T17:59:37.369+00:00](method-runs/04ef4ad412614e6c950f16cf1f40927f.json) | bernasconi-table2 | search | checks/finite_spins.py | — | completed / no_new_receipt | 0.4 | — |
| [2026-11-28T17:59:37.149+00:00](method-runs/3c944b45097e4fdbab73b1dbb5922d8e.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-28T17:59:24.520+00:00](method-runs/1049bd3b498f43a8883948f868f8c040.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 12.6 | — |
| [2026-11-28T17:59:24.300+00:00](method-runs/e8590ea3ed1f434dbc02bc245b4fe319.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-28T17:59:22.934+00:00](method-runs/30d8ab7492a147edbb05c66e7f08b28b.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 1.4 | — |
| [2026-11-28T17:47:01.667+00:00](method-runs/6a49ed255d9b4beaa31194cb4cc98de0.json) | thomson-11 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.4 | — |
| [2026-11-28T17:46:58.558+00:00](method-runs/5194b1f083c04fd9a9c4748b9e389939.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.5 | — |
| [2026-11-28T17:46:58.115+00:00](method-runs/2647c3fc562f4a44a4589a1dd6f745ff.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.4 | — |

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
