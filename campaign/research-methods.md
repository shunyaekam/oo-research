# Research methods

Elapsed seconds sum the measured duration of recorded jobs. Input tokens include cached input. Token coverage counts hosted jobs with complete usage divided by hosted jobs observed. The ledger covers the scheduled worker. Interactive sessions and work before instrumentation have unknown cost.

| Problem | Runs | Failed or timed out | Job seconds | Input / output tokens | Token coverage |
|---|---:|---:|---:|---:|---:|
| ARXP-30033 | 1 | 1 | 20.6 | — | 0/1 |
| ARXP-30034 | 3 | 0 | 393.9 | 999,360 / 12,140 | 3/3 |
| PHYS-0001 | 4 | 0 | 635.8 | 1,719,551 / 24,914 | 4/4 |
| PHYS-0002 | 2 | 0 | 319.5 | 785,990 / 8,982 | 2/2 |
| PHYS-0003 | 2 | 0 | 216.2 | 767,769 / 7,862 | 2/2 |
| PHYS-0004 | 1 | 0 | 117.1 | 321,668 / 4,522 | 1/1 |
| PHYS-0006 | 2 | 0 | 230.7 | 679,837 / 8,067 | 2/2 |
| PHYS-0007 | 2 | 0 | 267.2 | 890,064 / 9,446 | 2/2 |
| PHYS-0008 | 1 | 1 | 15.4 | — | — |
| bernasconi-table2 | 198 | 0 | 207.6 | — | — |
| e27-schmidt | 420 | 0 | 748.2 | — | — |
| gagatsos-2026-c1 | 1122 | 0 | 3,091.1 | — | — |
| golay43 | 841 | 206 | 5,212.0 | — | — |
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
| refined-bmv | 430 | 3 | 600.2 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 38 | 0 | 2,710.7 | — | — |
| thomson-10 | 75 | 0 | 32.8 | — | — |
| thomson-11 | 74 | 0 | 30.5 | — | — |
| thomson-13 | 75 | 0 | 29.7 | — | — |
| thomson-14 | 75 | 0 | 35.6 | — | — |
| werner-endpoint | 599 | 0 | 789.2 | 67,096 / 624 | 1/1 |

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
| [2026-11-30T23:11:52.838+00:00](method-runs/52f60444c3d64c8a9534f99bbb4bce7e.json) | support-enumeration | search | continuous.advance_frontier | — | completed / search_receipt | 124.9 | — |
| [2026-11-30T23:11:52.655+00:00](method-runs/ee06eec0e88c49708ee1e88d71c1c845.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-30T23:11:49.505+00:00](method-runs/31737808fd57451ca5eddc9c12d7fa35.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 2.3 | — |
| [2026-11-30T23:11:47.342+00:00](method-runs/6cb81df9c9164a89a06ea95ad7b3275f.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 2.2 | — |
| [2026-11-30T23:11:44.817+00:00](method-runs/981c0d1a1e204277bb108b13428fc2c3.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.1 | — |
| [2026-11-30T23:11:43.760+00:00](method-runs/78c4c37f479e4c32bd85ca94ec1d995f.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.0 | — |
| [2026-11-30T23:11:42.960+00:00](method-runs/41ff571e3cca45898ed39fe0ba4ec219.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 0.8 | — |
| [2026-11-30T23:11:31.959+00:00](method-runs/efc9e12515114d32a68323358c7d8255.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T23:11:22.308+00:00](method-runs/516126c97f634fee99246936d30b028e.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 9.6 | — |
| [2026-11-30T23:11:22.153+00:00](method-runs/82cf00ecd5844e3189559d6544efc6d7.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T23:11:21.447+00:00](method-runs/5058accdb320482aab450842a1d2d8ef.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.7 | — |
| [2026-11-30T23:00:07.156+00:00](method-runs/f4d84a5f57514a458e4dd83714289f9e.json) | thomson-10 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.3 | — |
| [2026-11-30T23:00:06.060+00:00](method-runs/14e104231824420cb1687c58868e91ea.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T23:00:05.579+00:00](method-runs/ae18f37d3071496f81451bc810762b74.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.5 | — |
| [2026-11-30T23:00:05.427+00:00](method-runs/08e35b765c5c4b9a947333e3975beb0b.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-11-30T23:00:02.291+00:00](method-runs/6c65b0a16fe84c65a18a95ce9741a14e.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.2 | — |
| [2026-11-30T23:00:00.959+00:00](method-runs/0a1d4316208f48dcbcede132fc1d88da.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.3 | — |
| [2026-11-30T22:59:59.952+00:00](method-runs/aad1faa8f848468a8660c8695acbcb73.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.0 | — |
| [2026-11-30T22:59:49.337+00:00](method-runs/dae498d4e4fa4fd180b0dd52cb6ed728.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T22:59:38.745+00:00](method-runs/1bdef14229d940c69ea8f926a5e98796.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 10.6 | — |
| [2026-11-30T22:59:38.613+00:00](method-runs/c9ae5db7042f4c0db842483156294076.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T22:59:38.044+00:00](method-runs/ad7c9b5da6604f3184abafdf27b4b407.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.6 | — |
| [2026-11-30T22:49:06.697+00:00](method-runs/6ac3606eeedd48d4b3f8cb71168100f4.json) | thomson-13 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.4 | — |
| [2026-11-30T22:49:04.907+00:00](method-runs/6339fb21b980452a8c6d5d82751d9314.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.9 | — |
| [2026-11-30T22:49:03.920+00:00](method-runs/23d28b77424040bf8b4b7037f04c54e9.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 1.0 | — |
| [2026-11-30T22:49:03.645+00:00](method-runs/193ad2e59b1941329ed6756d0303d47e.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.3 | — |
| [2026-11-30T22:48:57.713+00:00](method-runs/3df0a795f733435396d38099eec44568.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.4 | — |
| [2026-11-30T22:48:55.545+00:00](method-runs/39e608092bb34c38819d71c4616f27f2.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.2 | — |
| [2026-11-30T22:48:54.197+00:00](method-runs/1008adb318124f7b9d458e452d6da96f.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.3 | — |
| [2026-11-30T22:48:37.193+00:00](method-runs/4d105ed680424bc98ce9f1349b4a9c49.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T22:48:18.617+00:00](method-runs/b857e5eb7a7146f6b7986182b89ad8d5.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 18.6 | — |
| [2026-11-30T22:48:18.371+00:00](method-runs/93d504ef67904fd69f479ec434705474.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T22:48:17.671+00:00](method-runs/eba28c6c213a49219752e3e9f5909b2a.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.8 | — |
| [2026-11-30T22:37:42.157+00:00](method-runs/c6278e6988404021915397f17be01054.json) | thomson-11 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.5 | — |
| [2026-11-30T22:37:40.346+00:00](method-runs/76745ca71a44487e8cebc63366640ba9.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.9 | — |
| [2026-11-30T22:37:39.299+00:00](method-runs/38477d932e604f8baab5bf3b4574290a.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 1.0 | — |
| [2026-11-30T22:37:39.015+00:00](method-runs/4010f01f397642389b880a3cb56ff060.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T22:37:33.203+00:00](method-runs/0f04f39273c64e60957c234b81d5a6a0.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.4 | — |
| [2026-11-30T22:37:29.731+00:00](method-runs/8a127cc6542340dc8408c680c1ad2aff.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 3.5 | — |
| [2026-11-30T22:37:27.912+00:00](method-runs/ca40d06df847471686333d6f11e7375b.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.8 | — |

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W49](method-trials/v1-2026-W49.json) | 23 vs 6 | 47 | 23 | 6.18 | 0 |
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
