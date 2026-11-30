# Research methods

Elapsed seconds sum the measured duration of recorded jobs. Input tokens include cached input. Token coverage counts hosted jobs with complete usage divided by hosted jobs observed. The ledger covers the scheduled worker. Interactive sessions and work before instrumentation have unknown cost.

| Problem | Runs | Failed or timed out | Job seconds | Input / output tokens | Token coverage |
|---|---:|---:|---:|---:|---:|
| ARXP-30034 | 2 | 0 | 266.8 | 598,679 / 7,344 | 2/2 |
| PHYS-0001 | 2 | 0 | 312.2 | 660,967 / 12,797 | 2/2 |
| bernasconi-table2 | 198 | 0 | 207.6 | — | — |
| e27-schmidt | 348 | 0 | 574.8 | — | — |
| gagatsos-2026-c1 | 852 | 0 | 2,449.1 | — | — |
| golay43 | 697 | 206 | 3,669.6 | — | — |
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
| refined-bmv | 358 | 3 | 562.6 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 29 | 0 | 1,475.8 | — | — |
| thomson-10 | 57 | 0 | 25.1 | — | — |
| thomson-11 | 56 | 0 | 21.2 | — | — |
| thomson-13 | 57 | 0 | 24.7 | — | — |
| thomson-14 | 57 | 0 | 30.8 | — | — |
| werner-endpoint | 455 | 0 | 600.9 | 67,096 / 624 | 1/1 |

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
| [2026-11-30T08:03:02.483+00:00](method-runs/c5396296be304354afa897fc83059833.json) | ARXP-30034 | scout | independent-benchmark-challenge | gpt-6.2-sol / low | completed / shortlist | 127.2 | 276,919 / 4,391 |
| [2026-11-30T08:01:09.582+00:00](method-runs/6dec784487e047d0a587a27b4714d6c0.json) | support-enumeration | search | continuous.advance_frontier | — | completed / search_receipt | 91.6 | — |
| [2026-11-30T08:01:09.308+00:00](method-runs/bd77879931954d8ebc727afe31310757.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.3 | — |
| [2026-11-30T08:01:06.136+00:00](method-runs/6e847a86cdd3410a86d9c96e3370792f.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 2.0 | — |
| [2026-11-30T08:01:03.916+00:00](method-runs/082f3e4d038e41d3a65e7a5d1a8dbb9b.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 2.3 | — |
| [2026-11-30T08:01:00.516+00:00](method-runs/312a07f6030f4742ab359045aae8cdc0.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.0 | — |
| [2026-11-30T08:00:58.816+00:00](method-runs/4ec7a56cc3d849e2a8e590589e0529f0.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.7 | — |
| [2026-11-30T08:00:57.014+00:00](method-runs/f7b10e9470814421ae17bfa593b2c7f2.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.8 | — |
| [2026-11-30T08:00:43.340+00:00](method-runs/e2941d646dda4527bdc469de2e21dd91.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-30T08:00:29.340+00:00](method-runs/8dfcc421fb99476b9a9cf3bc0ee59e6b.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 14.0 | — |
| [2026-11-30T08:00:29.015+00:00](method-runs/f73e28735819400bafdc566c7ecf8f00.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-30T08:00:28.097+00:00](method-runs/8eafd2fd9c0244a3915afad91d85c462.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 1.0 | — |
| [2026-11-30T07:49:56.053+00:00](method-runs/5011bd784886462aa8bf8d94496a8761.json) | thomson-10 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-30T07:49:54.331+00:00](method-runs/87b1957317ab475db40e63f988edfcc6.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.8 | — |
| [2026-11-30T07:49:53.454+00:00](method-runs/96868e643f2b40e88f74f1b55b8e99c4.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.9 | — |
| [2026-11-30T07:49:53.160+00:00](method-runs/8083a5f43d8b4b0eb81e4792fd9eb331.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T07:49:46.405+00:00](method-runs/6b452febd3d6459c9796ae30be90dbce.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.1 | — |
| [2026-11-30T07:49:44.294+00:00](method-runs/df76885e20574a8d9ea2c296574be173.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.1 | — |
| [2026-11-30T07:49:43.334+00:00](method-runs/86576a5675364bdd9fb3ac04e9127fd3.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 0.9 | — |
| [2026-11-30T07:48:22.893+00:00](method-runs/35ae77861f104a8a88faaa941073b2d7.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-30T07:48:10.191+00:00](method-runs/104a8585e818422bb30286c86381ff2f.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 12.7 | — |
| [2026-11-30T07:48:09.989+00:00](method-runs/c476a13057634ac1bf38edf5cc602d18.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T07:48:09.334+00:00](method-runs/8c9ce066589d48eaa2e03550d2d150a5.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.7 | — |
| [2026-11-30T07:36:54.965+00:00](method-runs/5fdbab7cb0514e16a0ff55c444725c60.json) | thomson-13 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.4 | — |
| [2026-11-30T07:36:53.792+00:00](method-runs/fb1d7824607e4233887df0f56986a33f.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T07:36:53.257+00:00](method-runs/b210c77d54524781a64810819010849f.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.5 | — |
| [2026-11-30T07:36:52.975+00:00](method-runs/0c8dfa191b2845209aba70be55b3f4a8.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.3 | — |
| [2026-11-30T07:36:48.632+00:00](method-runs/9f57b3cbf0dc413f8e2ad7178c38047e.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.3 | — |
| [2026-11-30T07:36:45.887+00:00](method-runs/8d881f5e7a4d419fad76df3cbf44affa.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.7 | — |
| [2026-11-30T07:36:44.536+00:00](method-runs/459ac4dea75742bfbe218be3925a33ea.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.3 | — |
| [2026-11-30T07:36:20.798+00:00](method-runs/bc8f96802a3e4199b86c90458b113627.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-30T07:36:00.051+00:00](method-runs/4a51ae5418ed4553b8d7b7a135df6049.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 20.7 | — |
| [2026-11-30T07:35:59.593+00:00](method-runs/f382b97e2632473e8d1dba098d1e39e1.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.4 | — |
| [2026-11-30T07:35:58.460+00:00](method-runs/a2331b8f37f54c9f963e890c6ec6cbf8.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 1.2 | — |
| [2026-11-30T07:23:21.381+00:00](method-runs/cab8705f061a4d23a65b3f4da0cb47c0.json) | thomson-11 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.5 | — |
| [2026-11-30T07:23:16.341+00:00](method-runs/61a999cc1d6547e8a4c3f0dfab02d37e.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 2.1 | — |
| [2026-11-30T07:23:10.633+00:00](method-runs/7c65304e26264405b67017f8eeb642b1.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 5.7 | — |
| [2026-11-30T07:23:10.320+00:00](method-runs/5fe4b6ea0a754e5087454b63cdf6fba0.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 1.2 | — |
| [2026-11-30T07:22:36.488+00:00](method-runs/b23e4f502c8347a5be36c05e78a85c8e.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 17.2 | — |
| [2026-11-30T07:22:30.335+00:00](method-runs/e51f7f7e53d7405b892bc2a5df4a33cc.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 6.1 | — |

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W49](method-trials/v1-2026-W49.json) | 23 vs 6 | 47 | 23 | 6.18 | 0 |
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
