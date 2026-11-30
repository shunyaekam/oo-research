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
| e27-schmidt | 377 | 0 | 645.5 | — | — |
| gagatsos-2026-c1 | 961 | 0 | 2,757.6 | — | — |
| golay43 | 755 | 206 | 4,532.9 | — | — |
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
| refined-bmv | 387 | 3 | 585.3 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 32 | 0 | 2,043.0 | — | — |
| thomson-10 | 64 | 0 | 29.7 | — | — |
| thomson-11 | 64 | 0 | 27.2 | — | — |
| thomson-13 | 64 | 0 | 27.1 | — | — |
| thomson-14 | 64 | 0 | 32.5 | — | — |
| werner-endpoint | 513 | 0 | 675.0 | 67,096 / 624 | 1/1 |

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
| [2026-11-30T14:27:52.194+00:00](method-runs/60509a105e994b75bca3afd57c90fc56.json) | thomson-11 | search | sphere_bounds.experiment | — | completed / bound_checked | 1.1 | — |
| [2026-11-30T14:27:44.112+00:00](method-runs/ee5ca5599c664b4b98ec9ae396c297d4.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 1.5 | — |
| [2026-11-30T14:27:42.689+00:00](method-runs/597a4684db3749e5b9f2c2ddf029234f.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 1.4 | — |
| [2026-11-30T14:27:41.896+00:00](method-runs/28270a8c3e7d483fbeef0c63e6b1ae1d.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 1.3 | — |
| [2026-11-30T14:27:21.304+00:00](method-runs/3f156577723248b68afe080b4e4c2735.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 9.5 | — |
| [2026-11-30T14:27:11.723+00:00](method-runs/78443084a59844a8960b431560f2a4ac.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 9.6 | — |
| [2026-11-30T14:27:04.958+00:00](method-runs/095e546d5b55453c9ea38102fd27eeae.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 6.7 | — |
| [2026-11-30T14:26:07.777+00:00](method-runs/b76a2ad59196422e8b5fe495bd7deec8.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 1.1 | — |
| [2026-11-30T14:24:55.923+00:00](method-runs/8b0e4d7c91f34feea44908b8c161bffe.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 71.8 | — |
| [2026-11-30T14:24:55.634+00:00](method-runs/5c5743160a1f4d30bc98d9d513180ad6.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T14:24:54.710+00:00](method-runs/b5aca8ae8783487cbfa8d6b1bc945af9.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 1.1 | — |
| [2026-11-30T14:12:15.569+00:00](method-runs/0da448eecc6f4ed09457ce0c047bd8b5.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.3 | — |
| [2026-11-30T14:11:54.454+00:00](method-runs/d65a9e83cb134dd396d314f20fd3b08c.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 11.8 | — |
| [2026-11-30T14:11:46.532+00:00](method-runs/07c43d1e37df402d9454517361be66a7.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 8.0 | — |
| [2026-11-30T14:11:35.564+00:00](method-runs/05091b673fd04415877e5e9915501ad5.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 8.8 | — |
| [2026-11-30T14:11:11.714+00:00](method-runs/666f3f237ea3459a808db0f45c8a7f2f.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 23.8 | — |
| [2026-11-30T14:11:04.422+00:00](method-runs/77a63d78fb104b8d98daceb90566ec65.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 7.2 | — |
| [2026-11-30T14:10:04.896+00:00](method-runs/d45c4e7889a84af39cf2784f46c7b332.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.6 | — |
| [2026-11-30T14:09:21.228+00:00](method-runs/f6b636932350453283010bc559207fff.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 43.6 | — |
| [2026-11-30T14:09:20.952+00:00](method-runs/31211cb20f2b4e738588256b4117eab7.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T14:09:20.131+00:00](method-runs/035820db20824d2685c1ae12e2211819.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.9 | — |
| [2026-11-30T13:57:29.764+00:00](method-runs/601ecf449aea424da59eeb2977caa918.json) | thomson-10 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-30T13:57:28.844+00:00](method-runs/1487a340cae74421a54051a0a2695903.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T13:57:28.435+00:00](method-runs/e6f2462b59a74b8387553e7aa3544463.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T13:57:28.305+00:00](method-runs/7d1510d7dd334179aff3a809b1a0859e.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-11-30T13:57:25.107+00:00](method-runs/ed246ac54e664208a90d8957309e3f17.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.3 | — |
| [2026-11-30T13:57:23.895+00:00](method-runs/1857a14393704172a5ac4f686265c998.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.2 | — |
| [2026-11-30T13:57:23.076+00:00](method-runs/6612230eba9a4974b96427368a1b78a7.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 0.8 | — |
| [2026-11-30T13:57:16.092+00:00](method-runs/44ce4e3974364f02b98864c25788e376.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T13:57:08.382+00:00](method-runs/47c093fc20884976b1a04a53adc770fa.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 7.7 | — |
| [2026-11-30T13:57:08.220+00:00](method-runs/2a3fabf6c224406bb76e4144ed188dc8.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T13:57:07.883+00:00](method-runs/079229d2b86c42d984d88db501e77fc9.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.4 | — |
| [2026-11-30T13:44:47.568+00:00](method-runs/defc7b1fd7bc4303aa4d0c2f744ae8a7.json) | PHYS-0004 | scout | benchmark-physics-notebook | gpt-6.2-sol / low | completed / insufficient_evidence | 117.1 | 321,668 / 4,522 |
| [2026-11-30T13:44:43.062+00:00](method-runs/3606cc9f84ae405e9c6d5b5ba9b0c816.json) | thomson-13 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-30T13:44:42.119+00:00](method-runs/79fac208bea0445abed257cc4bf7c66f.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T13:44:41.717+00:00](method-runs/fe2d7bc874e049f18943d4561de41dd6.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T13:44:41.591+00:00](method-runs/7a3a3ea245904b47b0f050d96e0c9c10.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-11-30T13:44:38.087+00:00](method-runs/6958b6b58106460cb4e7f37f06b5f051.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.7 | — |
| [2026-11-30T13:44:36.867+00:00](method-runs/803ba7781f1e4666899d8efe890b05a6.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.2 | — |
| [2026-11-30T13:44:36.005+00:00](method-runs/fd5c8c2c1b4e4028b787a91936363825.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 0.8 | — |

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W49](method-trials/v1-2026-W49.json) | 23 vs 6 | 47 | 23 | 6.18 | 0 |
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
