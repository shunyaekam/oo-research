# Research methods

Elapsed seconds sum the measured duration of recorded jobs. Input tokens include cached input. Token coverage counts hosted jobs with complete usage divided by hosted jobs observed. The ledger covers the scheduled worker. Interactive sessions and work before instrumentation have unknown cost.

| Problem | Runs | Failed or timed out | Job seconds | Input / output tokens | Token coverage |
|---|---:|---:|---:|---:|---:|
| ARXP-30033 | 2 | 1 | 87.2 | 298,956 / 2,158 | 1/2 |
| ARXP-30034 | 3 | 0 | 393.9 | 999,360 / 12,140 | 3/3 |
| PHYS-0001 | 4 | 0 | 635.8 | 1,719,551 / 24,914 | 4/4 |
| PHYS-0002 | 2 | 0 | 319.5 | 785,990 / 8,982 | 2/2 |
| PHYS-0003 | 2 | 0 | 216.2 | 767,769 / 7,862 | 2/2 |
| PHYS-0004 | 1 | 0 | 117.1 | 321,668 / 4,522 | 1/1 |
| PHYS-0006 | 2 | 0 | 230.7 | 679,837 / 8,067 | 2/2 |
| PHYS-0007 | 2 | 0 | 267.2 | 890,064 / 9,446 | 2/2 |
| PHYS-0008 | 1 | 1 | 15.4 | — | — |
| PHYS-20227 | 3 | 2 | 105.6 | 209,480 / 2,286 | 1/3 |
| bernasconi-table2 | 198 | 0 | 207.6 | — | — |
| e27-schmidt | 439 | 0 | 760.6 | — | — |
| gagatsos-2026-c1 | 1194 | 0 | 3,188.5 | — | — |
| golay43 | 879 | 206 | 5,498.7 | — | — |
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
| refined-bmv | 449 | 3 | 603.7 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 40 | 0 | 3,051.4 | — | — |
| thomson-10 | 80 | 0 | 34.0 | — | — |
| thomson-11 | 79 | 0 | 31.6 | — | — |
| thomson-13 | 80 | 0 | 31.0 | — | — |
| thomson-14 | 79 | 0 | 36.3 | — | — |
| werner-endpoint | 637 | 0 | 825.6 | 67,096 / 624 | 1/1 |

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
| [2026-12-01T02:57:15.834+00:00](method-runs/5b02aef0dcc04844923f2da3e1f9c9c3.json) | PHYS-20227 | scout | independent-benchmark-challenge | gpt-6.2-sol / low | failed / RuntimeError | 21.3 | — |
| [2026-12-01T02:57:08.937+00:00](method-runs/75d2e223c6164579bda62d6f3a1f4576.json) | thomson-10 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.4 | — |
| [2026-12-01T02:57:07.148+00:00](method-runs/d8aeea13c20847c2a90ee92369b27de5.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.9 | — |
| [2026-12-01T02:57:06.207+00:00](method-runs/460e95187fbe4735bf474866b40f2b85.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.9 | — |
| [2026-12-01T02:57:05.941+00:00](method-runs/58018f13360b4af595d15c9b7bb70526.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.3 | — |
| [2026-12-01T02:57:00.195+00:00](method-runs/47bbb1864aa048828325dacb40c9039f.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.3 | — |
| [2026-12-01T02:56:58.044+00:00](method-runs/41822d55f2aa441b972084d23133e9ad.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.1 | — |
| [2026-12-01T02:56:56.562+00:00](method-runs/25b362bc711a49ff8d51fe8873deae6f.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.5 | — |
| [2026-12-01T02:56:41.463+00:00](method-runs/9bd88cb82ef24edaa426315036e3713c.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-12-01T02:56:24.798+00:00](method-runs/5d10e9f6d8834a2c8dddb1457690cab6.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 16.7 | — |
| [2026-12-01T02:56:24.528+00:00](method-runs/2887465e4e634f529f1d0ec5fce39a9f.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-12-01T02:56:23.840+00:00](method-runs/eb5b63bc463543d48dd3eb8edd7d2f81.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.8 | — |
| [2026-12-01T02:45:50.983+00:00](method-runs/71a1aa572206459d978d06120a8e16f6.json) | thomson-13 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.7 | — |
| [2026-12-01T02:45:49.286+00:00](method-runs/fed0dedacbbf48a5bc09b2ffb6fa31e0.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.8 | — |
| [2026-12-01T02:45:48.300+00:00](method-runs/ff5f0cacfe8c40dea3a8474f7e32fed7.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 1.0 | — |
| [2026-12-01T02:45:48.026+00:00](method-runs/36622731d482468f8c41c75334fade2b.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.4 | — |
| [2026-12-01T02:45:42.527+00:00](method-runs/6c9b5ebf9a1645c88ee12590682a00e4.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.3 | — |
| [2026-12-01T02:45:40.369+00:00](method-runs/62ace2caa64a4505aae6f5c34dabddc6.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.1 | — |
| [2026-12-01T02:45:38.674+00:00](method-runs/d5b60feada69460aa5aab5754dfeee08.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.7 | — |
| [2026-12-01T02:45:23.466+00:00](method-runs/7eee83af70154a63a661e320972d272c.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-12-01T02:45:07.331+00:00](method-runs/53096c867905428fbec2f012a606ff21.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 16.1 | — |
| [2026-12-01T02:45:07.097+00:00](method-runs/32bda200896443ae96504583817b8d8f.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-12-01T02:45:06.406+00:00](method-runs/123229fbdc4c46eebb371c21556da631.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.8 | — |
| [2026-12-01T02:34:33.708+00:00](method-runs/09e8e877f2bb411fab0ca9d22d4006e4.json) | thomson-11 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.5 | — |
| [2026-12-01T02:34:32.055+00:00](method-runs/747855dc69964409aa5965aac231f91a.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.8 | — |
| [2026-12-01T02:34:31.095+00:00](method-runs/44a9649b92de41f4ba23f6f71434fe0b.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 1.0 | — |
| [2026-12-01T02:34:30.839+00:00](method-runs/b21f471498ee4e56ad3196012bc99733.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.3 | — |
| [2026-12-01T02:34:25.295+00:00](method-runs/0a9bc29f868b4525aedf39d063ef6a65.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.3 | — |
| [2026-12-01T02:34:23.093+00:00](method-runs/33bb496def0c4bb2af7aadfbc69deea7.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.2 | — |
| [2026-12-01T02:34:21.462+00:00](method-runs/6026f051197449eabe0fa96862fd0528.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.6 | — |
| [2026-12-01T02:34:06.495+00:00](method-runs/baa5eb73f06942398146d08e594e0705.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-12-01T02:33:49.432+00:00](method-runs/f3ec98b53d364e2b8d08552ecbaade0e.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 17.1 | — |
| [2026-12-01T02:33:49.210+00:00](method-runs/795152e6df284b719531ff3346c08aca.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-12-01T02:33:48.391+00:00](method-runs/9d04199f2e954053a31a40229b331f0e.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.9 | — |
| [2026-12-01T02:19:32.758+00:00](method-runs/bf4f1a11b7cc42aaab71d2cd1ee2405d.json) | support-enumeration | search | continuous.advance_frontier | — | completed / search_receipt | 223.7 | — |
| [2026-12-01T02:19:32.529+00:00](method-runs/0e4499e60f544637a0389fca04ecf9ed.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-12-01T02:19:27.361+00:00](method-runs/eb78eedc99a94955aebc1f4b4d1af93a.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 3.4 | — |
| [2026-12-01T02:19:23.653+00:00](method-runs/5688c3c535064686b18a3103c70264c6.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 3.8 | — |
| [2026-12-01T02:19:19.651+00:00](method-runs/60e2e7039c4440959812abcc0c4f481e.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.2 | — |
| [2026-12-01T02:19:17.465+00:00](method-runs/848e4df0571841f3bb4fc2fb65afceba.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.2 | — |

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W49](method-trials/v1-2026-W49.json) | 23 vs 6 | 47 | 23 | 6.18 | 0 |
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
