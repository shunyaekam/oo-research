# Research methods

Elapsed seconds sum the measured duration of recorded jobs. Input tokens include cached input. Token coverage counts hosted jobs with complete usage divided by hosted jobs observed. The ledger covers the scheduled worker. Interactive sessions and work before instrumentation have unknown cost.

| Problem | Runs | Failed or timed out | Job seconds | Input / output tokens | Token coverage |
|---|---:|---:|---:|---:|---:|
| ARXP-30034 | 2 | 0 | 266.8 | 598,679 / 7,344 | 2/2 |
| PHYS-0001 | 2 | 0 | 312.2 | 660,967 / 12,797 | 2/2 |
| PHYS-0002 | 2 | 0 | 319.5 | 785,990 / 8,982 | 2/2 |
| PHYS-0003 | 2 | 0 | 216.2 | 767,769 / 7,862 | 2/2 |
| PHYS-0004 | 1 | 0 | 117.1 | 321,668 / 4,522 | 1/1 |
| PHYS-0006 | 1 | 0 | 114.9 | 363,427 / 3,740 | 1/1 |
| bernasconi-table2 | 198 | 0 | 207.6 | — | — |
| e27-schmidt | 379 | 0 | 668.2 | — | — |
| gagatsos-2026-c1 | 969 | 0 | 2,823.6 | — | — |
| golay43 | 759 | 206 | 4,658.1 | — | — |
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
| refined-bmv | 389 | 3 | 586.2 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 32 | 0 | 2,043.0 | — | — |
| thomson-10 | 65 | 0 | 30.5 | — | — |
| thomson-11 | 64 | 0 | 27.2 | — | — |
| thomson-13 | 65 | 0 | 27.4 | — | — |
| thomson-14 | 64 | 0 | 32.5 | — | — |
| werner-endpoint | 517 | 0 | 678.0 | 67,096 / 624 | 1/1 |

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
| [2026-11-30T14:57:25.238+00:00](method-runs/485762b9e2374e29920f3db768f7240e.json) | PHYS-0006 | scout | benchmark-physics-notebook | gpt-6.2-sol / low | completed / shortlist | 114.9 | 363,427 / 3,740 |
| [2026-11-30T14:57:15.095+00:00](method-runs/e0f99c32a9ab43559c4f55c70fea7a20.json) | thomson-10 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.8 | — |
| [2026-11-30T14:57:12.419+00:00](method-runs/a7b70e6717f747b3873fd6f23144d37e.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 1.0 | — |
| [2026-11-30T14:57:11.369+00:00](method-runs/b4b50b4625d7482db4a8a1c320d7e63a.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 1.0 | — |
| [2026-11-30T14:57:11.124+00:00](method-runs/8a49f7a3814e4299bec91f16481dddc3.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.3 | — |
| [2026-11-30T14:57:00.580+00:00](method-runs/5614f2d59cfa4916a1d7cda57bc27f76.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 3.7 | — |
| [2026-11-30T14:56:50.381+00:00](method-runs/904e927d33414459a78f81997ee1b083.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 10.2 | — |
| [2026-11-30T14:56:05.654+00:00](method-runs/b953730abd594e74ae20a75648f7b545.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 44.7 | — |
| [2026-11-30T14:55:45.973+00:00](method-runs/5300fb5c4836408985a3c22a2bfd8dd4.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.6 | — |
| [2026-11-30T14:54:24.942+00:00](method-runs/e983ce0bce6f40b08c790c3c533ca85d.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 81.0 | — |
| [2026-11-30T14:54:19.509+00:00](method-runs/f2e31203d6d14f28acf0247d84b021ac.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 5.2 | — |
| [2026-11-30T14:53:59.158+00:00](method-runs/fd57ab91b47f42ad8eff0de639ec3976.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 20.9 | — |
| [2026-11-30T14:41:32.197+00:00](method-runs/921d0b089a8b4289bdb73b78d7375921.json) | thomson-13 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.3 | — |
| [2026-11-30T14:41:30.769+00:00](method-runs/cb0a8b69f7cf459b8cd60b505129203c.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.5 | — |
| [2026-11-30T14:41:30.286+00:00](method-runs/e7edae92d40b4ff9b13681f4efe2d9d6.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.5 | — |
| [2026-11-30T14:41:30.097+00:00](method-runs/d5a8c2ea7f0646ffb9d836e03d080473.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.3 | — |
| [2026-11-30T14:41:23.946+00:00](method-runs/34247df4138c41eca6a87d220887bbde.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.6 | — |
| [2026-11-30T14:41:21.580+00:00](method-runs/755a15f62fc447149a64a70063038d78.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.4 | — |
| [2026-11-30T14:41:19.703+00:00](method-runs/b0f038c66aa34a5a96ddb0171d197a93.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.9 | — |
| [2026-11-30T14:41:05.899+00:00](method-runs/c2e510fb92c041109f16ea8930e479fd.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-30T14:40:27.235+00:00](method-runs/215807e2fbe44c9b8ecaeb258b1f07b4.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 38.7 | — |
| [2026-11-30T14:40:26.876+00:00](method-runs/b19b1be3d6764fb4b10e2b74f1841d7a.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-30T14:40:25.218+00:00](method-runs/8af8b751f8c2402cb9a41c2257dd82c8.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 1.7 | — |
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

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W49](method-trials/v1-2026-W49.json) | 23 vs 6 | 47 | 23 | 6.18 | 0 |
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
