# Research methods

Elapsed seconds sum the measured duration of recorded jobs. Input tokens include cached input. Token coverage counts hosted jobs with complete usage divided by hosted jobs observed. The ledger covers the scheduled worker. Interactive sessions and work before instrumentation have unknown cost.

| Problem | Runs | Failed or timed out | Job seconds | Input / output tokens | Token coverage |
|---|---:|---:|---:|---:|---:|
| ARXP-30034 | 2 | 0 | 266.8 | 598,679 / 7,344 | 2/2 |
| PHYS-0001 | 2 | 0 | 312.2 | 660,967 / 12,797 | 2/2 |
| PHYS-0002 | 2 | 0 | 319.5 | 785,990 / 8,982 | 2/2 |
| PHYS-0003 | 2 | 0 | 216.2 | 767,769 / 7,862 | 2/2 |
| PHYS-0004 | 1 | 0 | 117.1 | 321,668 / 4,522 | 1/1 |
| bernasconi-table2 | 198 | 0 | 207.6 | — | — |
| e27-schmidt | 374 | 0 | 643.1 | — | — |
| gagatsos-2026-c1 | 950 | 0 | 2,687.1 | — | — |
| golay43 | 749 | 206 | 4,409.2 | — | — |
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
| refined-bmv | 384 | 3 | 583.5 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 32 | 0 | 2,043.0 | — | — |
| thomson-10 | 63 | 0 | 29.5 | — | — |
| thomson-11 | 63 | 0 | 26.1 | — | — |
| thomson-13 | 64 | 0 | 27.1 | — | — |
| thomson-14 | 63 | 0 | 32.2 | — | — |
| werner-endpoint | 507 | 0 | 651.5 | 67,096 / 624 | 1/1 |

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
| [2026-11-30T13:44:47.568+00:00](method-runs/defc7b1fd7bc4303aa4d0c2f744ae8a7.json) | PHYS-0004 | scout | benchmark-physics-notebook | gpt-6.2-sol / low | completed / insufficient_evidence | 117.1 | 321,668 / 4,522 |
| [2026-11-30T13:44:43.062+00:00](method-runs/3606cc9f84ae405e9c6d5b5ba9b0c816.json) | thomson-13 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-30T13:44:42.119+00:00](method-runs/79fac208bea0445abed257cc4bf7c66f.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T13:44:41.717+00:00](method-runs/fe2d7bc874e049f18943d4561de41dd6.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T13:44:41.591+00:00](method-runs/7a3a3ea245904b47b0f050d96e0c9c10.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-11-30T13:44:38.087+00:00](method-runs/6958b6b58106460cb4e7f37f06b5f051.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.7 | — |
| [2026-11-30T13:44:36.867+00:00](method-runs/803ba7781f1e4666899d8efe890b05a6.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.2 | — |
| [2026-11-30T13:44:36.005+00:00](method-runs/fd5c8c2c1b4e4028b787a91936363825.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 0.8 | — |
| [2026-11-30T13:44:29.012+00:00](method-runs/d12253ca06764d3792fd42be59a9b9f8.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T13:44:21.079+00:00](method-runs/7ec68d8ad9804e1ca2e8306c13e964f1.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 7.9 | — |
| [2026-11-30T13:44:20.904+00:00](method-runs/c7888a3717fa4337be7ddf4360e01421.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T13:44:20.259+00:00](method-runs/7d11debac04f4bb4abe72fa38432d539.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.7 | — |
| [2026-11-30T13:33:45.789+00:00](method-runs/7e6a768e76044c3485a29f6c7fc8b83c.json) | thomson-11 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.3 | — |
| [2026-11-30T13:33:44.833+00:00](method-runs/d46e9cf9bc2942f198d5f977f7221da8.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T13:33:44.433+00:00](method-runs/b8dd83314eeb47679b97a48289d73d6c.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T13:33:44.304+00:00](method-runs/f976dab620da44f191c4e3bddde083c4.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-11-30T13:33:41.156+00:00](method-runs/7421f20ee4bf4ebe926e0727502c62d0.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.3 | — |
| [2026-11-30T13:33:39.957+00:00](method-runs/f008fdbc099f4ffb9ab84d0579d9ad4e.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.2 | — |
| [2026-11-30T13:33:39.159+00:00](method-runs/6b15ac0f54a14838826100a9b762e5e0.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 0.8 | — |
| [2026-11-30T13:33:30.630+00:00](method-runs/19c2eadb3d4e4352bea04a1bb1cfc56e.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T13:33:21.894+00:00](method-runs/b897df1b1dc34144a038e137780648a2.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 8.7 | — |
| [2026-11-30T13:33:21.721+00:00](method-runs/7ad145b779254a679231a835af2a20fa.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T13:33:21.124+00:00](method-runs/14b9a97a6412478b8f013401feae9780.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.6 | — |
| [2026-11-30T13:20:47.357+00:00](method-runs/4a14ea55f30c4a41bfa392baf5f64005.json) | support-enumeration | search | continuous.advance_frontier | — | completed / search_receipt | 116.3 | — |
| [2026-11-30T13:20:47.197+00:00](method-runs/a7aa34e752bb4f0db2a7c31fed4e25ba.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-30T13:20:44.352+00:00](method-runs/b7b4512f3fc2499dbf5f2521394ed41c.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 1.6 | — |
| [2026-11-30T13:20:42.660+00:00](method-runs/7e10658269ea4642a0e1fa950d262cc0.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 1.8 | — |
| [2026-11-30T13:20:39.925+00:00](method-runs/1c29fd07515a499fa1ab9c4806cac132.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.5 | — |
| [2026-11-30T13:20:37.668+00:00](method-runs/5ce0435a154d48058b178883644f35e1.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.2 | — |
| [2026-11-30T13:20:36.160+00:00](method-runs/f59085db12f843979a85cebfe8d1fb67.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.5 | — |
| [2026-11-30T13:20:26.358+00:00](method-runs/5edf8f917ed34ffebbde80a2f5ddacf9.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T13:20:17.226+00:00](method-runs/f400741a346841bcb31cfdf71f82887f.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 9.1 | — |
| [2026-11-30T13:20:17.025+00:00](method-runs/9acc0e05d5bc4d209b396a2024bd5889.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T13:20:16.264+00:00](method-runs/ba8fa453c52540c9b3f2f57f3dea2527.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.8 | — |
| [2026-11-30T13:09:40.919+00:00](method-runs/d920d1be695e49bea523ac20a4b10650.json) | thomson-10 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.1 | — |
| [2026-11-30T13:09:39.874+00:00](method-runs/2c000e7ab2744dba8b44bef59b22b65b.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T13:09:39.446+00:00](method-runs/a32a66cb37a0405f8adb1e36b228f591.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T13:09:39.298+00:00](method-runs/6b7820a59a45410bbc257b80b0640065.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-11-30T13:09:35.449+00:00](method-runs/5e9f71a5721847bfad86734816b04190.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.6 | — |
| [2026-11-30T13:09:33.990+00:00](method-runs/999ae3bf91244e6cb7ab7c0fef61781a.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.4 | — |

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W49](method-trials/v1-2026-W49.json) | 23 vs 6 | 47 | 23 | 6.18 | 0 |
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
