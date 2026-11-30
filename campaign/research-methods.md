# Research methods

Elapsed seconds sum the measured duration of recorded jobs. Input tokens include cached input. Token coverage counts hosted jobs with complete usage divided by hosted jobs observed. The ledger covers the scheduled worker. Interactive sessions and work before instrumentation have unknown cost.

| Problem | Runs | Failed or timed out | Job seconds | Input / output tokens | Token coverage |
|---|---:|---:|---:|---:|---:|
| ARXP-30034 | 2 | 0 | 266.8 | 598,679 / 7,344 | 2/2 |
| PHYS-0001 | 4 | 0 | 635.8 | 1,719,551 / 24,914 | 4/4 |
| PHYS-0002 | 2 | 0 | 319.5 | 785,990 / 8,982 | 2/2 |
| PHYS-0003 | 2 | 0 | 216.2 | 767,769 / 7,862 | 2/2 |
| PHYS-0004 | 1 | 0 | 117.1 | 321,668 / 4,522 | 1/1 |
| PHYS-0006 | 2 | 0 | 230.7 | 679,837 / 8,067 | 2/2 |
| PHYS-0007 | 2 | 0 | 267.2 | 890,064 / 9,446 | 2/2 |
| PHYS-0008 | 1 | 1 | 15.4 | — | — |
| bernasconi-table2 | 198 | 0 | 207.6 | — | — |
| e27-schmidt | 406 | 0 | 737.8 | — | — |
| gagatsos-2026-c1 | 1070 | 0 | 3,018.9 | — | — |
| golay43 | 813 | 206 | 5,030.6 | — | — |
| lts-Arxiv.2607.27197.maxwell_conjecture.variants.three_charges.R1.H1 | 1 | 0 | 88.7 | 337,260 / 3,220 | 1/1 |
| lts-Arxiv.2607.27197.maxwell_conjecture.variants.three_equal_magnitudes | 11 | 11 | 1,753.6 | — | 0/8 |
| lts-Erdos1164.erdos_1164.R1.H2.R1.H1 | 3 | 1 | 489.7 | 878,620 / 8,904 | 2/3 |
| lts-Erdos1164.erdos_1164.variants.dembo_peres_rosen_zeitouni | 2 | 1 | 114.3 | 554,930 / 2,624 | 1/1 |
| lts-Erdos1165.erdos_1165.R1.H1 | 1 | 0 | 146.0 | 975,341 / 4,634 | 1/1 |
| lts-Erdos1165.erdos_1165.R1.H2 | 1 | 0 | 143.0 | 842,263 / 4,374 | 1/1 |
| lts-Erdos1166.erdos_1166.variants.dembo_peres_rosen_zeitouni.R1.H2 | 1 | 0 | 91.9 | 494,151 / 3,149 | 1/1 |
| lts-OpenQuantumProblem23.hasSICPOVM_68.R1.H1 | 2 | 0 | 338.0 | 996,404 / 10,876 | 2/2 |
| lts-mo-338936 | 1 | 0 | 98.8 | 263,468 / 3,920 | 1/1 |
| lts-mo-352675 | 1 | 0 | 127.8 | 604,075 / 4,365 | 1/1 |
| lts-oeis-a100691 | 1 | 0 | 118.8 | 371,812 / 4,195 | 1/1 |
| lts-oeis-a284230 | 2 | 1 | 111.1 | 185,342 / 2,527 | 1/2 |
| oqp:A13 | 1 | 0 | 57.6 | 198,280 / 1,837 | 1/1 |
| oqp:A27 | 1 | 0 | 66.6 | 233,142 / 2,077 | 1/1 |
| oqp:A42 | 1 | 0 | 109.2 | 360,540 / 2,654 | 1/1 |
| oqp:A43 | 3 | 0 | 227.3 | 1,115,826 / 6,460 | 3/3 |
| refined-bmv | 416 | 3 | 597.1 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 36 | 0 | 2,467.0 | — | — |
| thomson-10 | 71 | 0 | 31.7 | — | — |
| thomson-11 | 71 | 0 | 29.2 | — | — |
| thomson-13 | 72 | 0 | 28.8 | — | — |
| thomson-14 | 71 | 0 | 34.1 | — | — |
| werner-endpoint | 571 | 0 | 755.7 | 67,096 / 624 | 1/1 |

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
| [2026-11-30T20:33:00.583+00:00](method-runs/3ffd97fbcabf4784909e7fb47ff11f45.json) | PHYS-0008 | scout | benchmark-physics-notebook | gpt-6.2-sol / low | timeout / TimeoutExpired | 15.4 | — |
| [2026-11-30T20:32:15.644+00:00](method-runs/3552c6d187cb47d1bed509dbb73bdf14.json) | thomson-13 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.3 | — |
| [2026-11-30T20:32:13.894+00:00](method-runs/8bccfc35bc5c454b90d25af84addc0f7.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.8 | — |
| [2026-11-30T20:32:13.059+00:00](method-runs/340c13b5004647c0925ac4207be0288c.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.8 | — |
| [2026-11-30T20:32:12.771+00:00](method-runs/7120f2ee1b95413680a199cbb6f3f754.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T20:32:06.801+00:00](method-runs/ef9c3b77280f4303b0eba3343c23c5d1.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.2 | — |
| [2026-11-30T20:32:04.422+00:00](method-runs/27c25819b2f34a409bfb829c92e6b099.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.4 | — |
| [2026-11-30T20:32:03.125+00:00](method-runs/5160877b95d642119dd36f0fef9ecc3f.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.3 | — |
| [2026-11-30T20:31:48.131+00:00](method-runs/9ee23291cf6d480ead4475241042a5c4.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-30T20:31:32.658+00:00](method-runs/896b370f92df481c8028c7e803bbec1c.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 15.4 | — |
| [2026-11-30T20:31:32.464+00:00](method-runs/8c1114bf3a254c7f8c47ca27a1e43ef9.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T20:31:31.843+00:00](method-runs/38025ccf26224e9ca5a749cf4b8cad8e.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.7 | — |
| [2026-11-30T20:17:53.707+00:00](method-runs/0a004f02f70a4bfc85f65cc2bc6040de.json) | PHYS-0007 | scout | independent-benchmark-challenge | gpt-6.2-sol / low | completed / shortlist | 110.9 | 269,835 / 4,462 |
| [2026-11-30T20:17:49.074+00:00](method-runs/f530e4f6729d4970895ad924abe20d84.json) | thomson-11 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.4 | — |
| [2026-11-30T20:17:47.905+00:00](method-runs/65bd2835b23449508b26fd1f3cde97b9.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.5 | — |
| [2026-11-30T20:17:47.403+00:00](method-runs/cb98a36f5181429badce9cd25d8c6eb5.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.5 | — |
| [2026-11-30T20:17:47.240+00:00](method-runs/8aed49ca44eb4103af0ceaf5c538375c.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-11-30T20:17:43.048+00:00](method-runs/3835a713f793465abcac281b94eefa16.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.6 | — |
| [2026-11-30T20:17:41.753+00:00](method-runs/6da4a71433814affb3582e9436cb2467.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.3 | — |
| [2026-11-30T20:17:40.840+00:00](method-runs/f7bdf9f4b8874df8a16727dce114120b.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 0.9 | — |
| [2026-11-30T20:17:30.017+00:00](method-runs/eddcfc45fd4346709401b80dbe706944.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T20:17:20.095+00:00](method-runs/9394d0d6a17d4539890c7ed6c94e844a.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 9.9 | — |
| [2026-11-30T20:17:19.930+00:00](method-runs/405990fe371143f3865725ed078b3721.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T20:17:19.388+00:00](method-runs/7f6c13190fae4995874b44f2d7a32899.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.6 | — |
| [2026-11-30T20:04:03.259+00:00](method-runs/133ed484e0db40d5add879751d301093.json) | support-enumeration | search | continuous.advance_frontier | — | completed / search_receipt | 108.4 | — |
| [2026-11-30T20:04:03.086+00:00](method-runs/cf2e7865f3054044a595c20f9a51b4b7.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-30T20:03:59.621+00:00](method-runs/0adf316b21c34c498f08a36daf58ebfe.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 2.1 | — |
| [2026-11-30T20:03:56.822+00:00](method-runs/2159bc3848f54c83bef45fc8953bb83b.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 2.8 | — |
| [2026-11-30T20:03:53.811+00:00](method-runs/15a62d0560cd4afd98f2b3d1ff827e1e.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.9 | — |
| [2026-11-30T20:03:51.688+00:00](method-runs/e1bd7eee4fdf46b786fcb5c019f6de3e.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.1 | — |
| [2026-11-30T20:03:50.259+00:00](method-runs/18a2958f1ae64c3a96f737fedfb3df6e.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.4 | — |
| [2026-11-30T20:03:35.956+00:00](method-runs/eeb49fdb17774ae6a39142515015723c.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 1.1 | — |
| [2026-11-30T20:03:26.533+00:00](method-runs/7240441eb5374d38adb69ab7b03c2439.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 9.4 | — |
| [2026-11-30T20:03:26.387+00:00](method-runs/b6a9d835775449e6ad295d4dd6d22cc4.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T20:03:25.919+00:00](method-runs/5d73211cce9845428e90bda29b796264.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.5 | — |
| [2026-11-30T19:52:58.545+00:00](method-runs/27e68c60881a47809beae42768dc3e26.json) | thomson-10 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.1 | — |
| [2026-11-30T19:52:57.560+00:00](method-runs/9d85f1184b424cadb5ef60e07b27f489.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T19:52:57.147+00:00](method-runs/cf70217be5924d2f9dc83fc33f20f125.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T19:52:57.008+00:00](method-runs/5466e27c31f34c9aa9321b0aaef1c430.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-11-30T19:52:53.630+00:00](method-runs/ff0b98cb428f4e05873a20c6d8db55c3.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.4 | — |

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W49](method-trials/v1-2026-W49.json) | 23 vs 6 | 47 | 23 | 6.18 | 0 |
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
