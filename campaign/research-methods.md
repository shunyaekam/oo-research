# Research methods

Elapsed seconds sum the measured duration of recorded jobs. Input tokens include cached input. Token coverage counts hosted jobs with complete usage divided by hosted jobs observed. The ledger covers the scheduled worker. Interactive sessions and work before instrumentation have unknown cost.

| Problem | Runs | Failed or timed out | Job seconds | Input / output tokens | Token coverage |
|---|---:|---:|---:|---:|---:|
| PHYS-0001 | 2 | 0 | 312.2 | 660,967 / 12,797 | 2/2 |
| bernasconi-table2 | 198 | 0 | 207.6 | — | — |
| e27-schmidt | 338 | 0 | 562.4 | — | — |
| gagatsos-2026-c1 | 815 | 0 | 2,310.9 | — | — |
| golay43 | 677 | 206 | 3,389.1 | — | — |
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
| refined-bmv | 348 | 3 | 555.4 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 27 | 0 | 1,308.7 | — | — |
| thomson-10 | 54 | 0 | 23.6 | — | — |
| thomson-11 | 54 | 0 | 20.2 | — | — |
| thomson-13 | 55 | 0 | 23.8 | — | — |
| thomson-14 | 54 | 0 | 30.1 | — | — |
| werner-endpoint | 435 | 0 | 563.4 | 67,096 / 624 | 1/1 |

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
| [2026-11-30T05:46:20.075+00:00](method-runs/bce6100b30814fc6bc392b244be99bd2.json) | PHYS-0001 | scout | independent-benchmark-challenge | gpt-6.2-sol / low | completed / shortlist | 189.2 | 419,824 / 7,688 |
| [2026-11-30T05:46:17.347+00:00](method-runs/5724743b953e47438295b6a58b662497.json) | thomson-13 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.1 | — |
| [2026-11-30T05:46:16.458+00:00](method-runs/5457512176f64ca6b0a48f4acf1d8967.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T05:46:16.026+00:00](method-runs/14c4bea2d0ae4d9d97fe3dd82f7b0279.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T05:46:15.899+00:00](method-runs/5ed8c9420b4a402590c329fcc69eab16.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-11-30T05:46:12.612+00:00](method-runs/9e48afe3b88546e68e0b6c539e33272c.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.8 | — |
| [2026-11-30T05:46:10.486+00:00](method-runs/e17d1fc58af147d28a61247d09b53c39.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.1 | — |
| [2026-11-30T05:46:09.348+00:00](method-runs/e657408384a44bebaa9c7232468fc7dc.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.1 | — |
| [2026-11-30T05:45:59.476+00:00](method-runs/55d0a1c0e8e44cbf95ce4c4ea7df7948.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T05:45:48.294+00:00](method-runs/bc175ba8d94b44a1a8662a8574e840ea.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 11.2 | — |
| [2026-11-30T05:45:48.023+00:00](method-runs/a724197f08c048c9ad06e999611db870.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T05:45:47.274+00:00](method-runs/0c4d7aaf65e3413392d68ae25e7c2b8a.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.8 | — |
| [2026-11-30T05:35:15.648+00:00](method-runs/4995d5362c3b46b3b4f43b81e240ef08.json) | thomson-11 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.1 | — |
| [2026-11-30T05:35:14.740+00:00](method-runs/e6d36ea65ff8476da65e2da5887514e5.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T05:35:14.311+00:00](method-runs/d3e8fe9ba5f64531b17702b3df5c1a7f.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T05:35:14.178+00:00](method-runs/4bcafa5d4ba44946b74a4c701db34831.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-11-30T05:35:10.584+00:00](method-runs/9344c6e2d4e14188bc65fc8a05270e83.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.9 | — |
| [2026-11-30T05:35:08.320+00:00](method-runs/34e13e8a2c5c47539bf00f81f644a3e4.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.2 | — |
| [2026-11-30T05:35:07.010+00:00](method-runs/be7dd8e33f1742668ab104f535b5a2ee.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.3 | — |
| [2026-11-30T05:34:58.818+00:00](method-runs/920ee7e05f1e41c9b6615f7fd9f0095a.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T05:34:48.024+00:00](method-runs/80c18031f5d04dedb07a3f420747ae28.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 10.8 | — |
| [2026-11-30T05:34:47.911+00:00](method-runs/e6479d5207fe4f64a20d29b354f989ea.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T05:34:47.537+00:00](method-runs/52809888fb4548ff8614951869a74a51.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.4 | — |
| [2026-11-30T05:24:21.307+00:00](method-runs/526e9703e4ca4fda8928dbad08c5efa3.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.1 | — |
| [2026-11-30T05:24:18.951+00:00](method-runs/43c4727434034074a1a790e3399009f3.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 1.6 | — |
| [2026-11-30T05:24:16.702+00:00](method-runs/b3bea858542645d6a9763533b74d8a38.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 2.3 | — |
| [2026-11-30T05:24:13.225+00:00](method-runs/bc0cfbb037e443838066975842c02690.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.9 | — |
| [2026-11-30T05:24:11.979+00:00](method-runs/6a8a14e68a194951b28d96208c216766.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.2 | — |
| [2026-11-30T05:24:10.381+00:00](method-runs/783255a556fe4b29a8d11dcdc285af50.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.6 | — |
| [2026-11-30T05:24:01.412+00:00](method-runs/eb9e554a805f4e4ca79e322a5f0d7391.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T05:23:50.453+00:00](method-runs/9687f3980bd548e5b890558390fe99ee.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 11.0 | — |
| [2026-11-30T05:23:50.331+00:00](method-runs/a6e75589c8a7436289448c5e360fb419.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T05:23:49.920+00:00](method-runs/d077a1b0c5f04b9491c5c8eee3358e6a.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.4 | — |
| [2026-11-30T05:13:20.442+00:00](method-runs/3103cd25e7714068bac23caaf9b0a6f5.json) | thomson-10 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-30T05:13:18.239+00:00](method-runs/88968d8c4b0e4e24af2290c81bb17571.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.9 | — |
| [2026-11-30T05:13:17.225+00:00](method-runs/5f846237097c405a8b4c1e1f831f33a4.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 1.0 | — |
| [2026-11-30T05:13:16.942+00:00](method-runs/4aabc503d633491d8d0e4ec139df7b99.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.3 | — |
| [2026-11-30T05:13:13.725+00:00](method-runs/de846348dde842ada3c0bb7c10326355.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.3 | — |
| [2026-11-30T05:13:12.201+00:00](method-runs/f4f981f48f874209ad81b02070184c91.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.5 | — |
| [2026-11-30T05:13:11.265+00:00](method-runs/632cfbd0a0f047cea931ef39cb55d337.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 0.9 | — |

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W49](method-trials/v1-2026-W49.json) | 23 vs 6 | 47 | 23 | 6.18 | 0 |
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
