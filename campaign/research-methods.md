# Research methods

Elapsed seconds sum the measured duration of recorded jobs. Input tokens include cached input. Token coverage counts hosted jobs with complete usage divided by hosted jobs observed. The ledger covers the scheduled worker. Interactive sessions and work before instrumentation have unknown cost.

| Problem | Runs | Failed or timed out | Job seconds | Input / output tokens | Token coverage |
|---|---:|---:|---:|---:|---:|
| ARXP-30034 | 2 | 0 | 266.8 | 598,679 / 7,344 | 2/2 |
| PHYS-0001 | 2 | 0 | 312.2 | 660,967 / 12,797 | 2/2 |
| PHYS-0002 | 2 | 0 | 319.5 | 785,990 / 8,982 | 2/2 |
| PHYS-0003 | 2 | 0 | 216.2 | 767,769 / 7,862 | 2/2 |
| bernasconi-table2 | 198 | 0 | 207.6 | — | — |
| e27-schmidt | 368 | 0 | 638.7 | — | — |
| gagatsos-2026-c1 | 927 | 0 | 2,661.5 | — | — |
| golay43 | 737 | 206 | 4,354.5 | — | — |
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
| refined-bmv | 378 | 3 | 582.6 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 31 | 0 | 1,926.6 | — | — |
| thomson-10 | 62 | 0 | 29.4 | — | — |
| thomson-11 | 61 | 0 | 25.6 | — | — |
| thomson-13 | 62 | 0 | 26.7 | — | — |
| thomson-14 | 62 | 0 | 32.0 | — | — |
| werner-endpoint | 495 | 0 | 644.0 | 67,096 / 624 | 1/1 |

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
| [2026-11-30T12:34:36.295+00:00](method-runs/213b7ee4a0fe4df69d805ed249dca0cc.json) | PHYS-0003 | scout | independent-benchmark-challenge | gpt-6.2-sol / low | completed / shortlist | 91.6 | 286,300 / 3,305 |
| [2026-11-30T12:34:30.689+00:00](method-runs/eed75db3b5fb475e98f8c3c9a17144aa.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-30T12:34:27.128+00:00](method-runs/6040ffd7e0f54eb8866e52f285377e85.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 1.7 | — |
| [2026-11-30T12:34:25.273+00:00](method-runs/d707c4cbb764459aa37744ba7ea61bff.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 1.9 | — |
| [2026-11-30T12:34:22.006+00:00](method-runs/61957bb079a44e729f8180c45cb3d9d4.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.9 | — |
| [2026-11-30T12:34:20.107+00:00](method-runs/7b80aaf5dfc44191a4859ee68f0cbf9e.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.9 | — |
| [2026-11-30T12:34:18.099+00:00](method-runs/1dd3914025a44be6a8d9c2929a6339e3.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 2.0 | — |
| [2026-11-30T12:34:05.597+00:00](method-runs/b113d61e989140ad813ece31e66b72af.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-30T12:33:52.435+00:00](method-runs/7c63a9b814604de6a028207671509468.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 13.2 | — |
| [2026-11-30T12:33:52.205+00:00](method-runs/b1bce528a175468d8d5d35e8acc32ab2.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T12:33:51.368+00:00](method-runs/1763cb61302845d391186fcfbd77a3bc.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.9 | — |
| [2026-11-30T12:23:11.189+00:00](method-runs/b0161472f0c940e6bfa4fc7e8ce9e0b8.json) | thomson-10 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.3 | — |
| [2026-11-30T12:23:09.549+00:00](method-runs/5b85542af787439f90f0f7a73ee4a935.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T12:23:09.088+00:00](method-runs/06d8015da129456d8540d2f5efcaeb2e.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.5 | — |
| [2026-11-30T12:23:08.881+00:00](method-runs/1268b6082cba4606a3208ae5fa842eb6.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.3 | — |
| [2026-11-30T12:23:04.647+00:00](method-runs/659c1003d1ff4ab382b2e1f3bb3e8007.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.7 | — |
| [2026-11-30T12:23:02.173+00:00](method-runs/8572c934144c44f181bf655ccf953dbc.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.5 | — |
| [2026-11-30T12:22:57.077+00:00](method-runs/6ad23640ed4540dba1219ab2b0bc98ac.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 5.1 | — |
| [2026-11-30T12:22:35.535+00:00](method-runs/2ff382c834e841399d6554680f04c7a4.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.5 | — |
| [2026-11-30T12:20:48.014+00:00](method-runs/0b2930262ae74c3393089db044230761.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 107.5 | — |
| [2026-11-30T12:20:44.016+00:00](method-runs/e4878c3b805d4482b8c730773ccb94f3.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 4.0 | — |
| [2026-11-30T12:20:32.307+00:00](method-runs/14b47ce8a68f4e4aa9771d0e55b3f705.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 12.1 | — |
| [2026-11-30T12:09:47.156+00:00](method-runs/24aff54258e24224b411e9a7fb1aa1c6.json) | thomson-13 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-30T12:09:46.066+00:00](method-runs/6129b9dea2e844fbb1b41eb07d3cbd3d.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T12:09:45.533+00:00](method-runs/bd0e328829c5497ba6d6ec19b711666a.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.5 | — |
| [2026-11-30T12:09:45.078+00:00](method-runs/f6adce3dcbd54c6e9400251a9c86d68f.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.9 | — |
| [2026-11-30T12:09:40.488+00:00](method-runs/1058a46ce55349d5a4a48fceedbe5158.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.5 | — |
| [2026-11-30T12:09:38.821+00:00](method-runs/2133dcc6189b48a2ae81b4a665338ab2.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.7 | — |
| [2026-11-30T12:09:37.446+00:00](method-runs/453e17c5dee749c08e8a10e195b8f8bd.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.4 | — |
| [2026-11-30T12:09:24.044+00:00](method-runs/b62c09a0222943bebe5e0c8ff43806f1.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T12:09:13.283+00:00](method-runs/a16163b164f14478b6d8ee401d27c352.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 10.8 | — |
| [2026-11-30T12:09:13.087+00:00](method-runs/4f47944a310d46df9b1280608d01654b.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T12:09:10.559+00:00](method-runs/8713cd8d51bd4f73a0ea07506c1c9742.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 3.0 | — |
| [2026-11-30T11:57:51.648+00:00](method-runs/514c988075ef4a6d8a29fbaf9fb71004.json) | thomson-11 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.3 | — |
| [2026-11-30T11:57:49.247+00:00](method-runs/90fd1e6611964e7eadd7e9d44497510e.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.6 | — |
| [2026-11-30T11:57:48.804+00:00](method-runs/4c4cbfa7eccd4408ba282fc7e5034806.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T11:57:48.517+00:00](method-runs/b8b35dc75bab4263a99d16bfb283659f.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T11:57:41.923+00:00](method-runs/f12ad3ec7bed4e24adfacd8e70d93017.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.3 | — |
| [2026-11-30T11:57:40.520+00:00](method-runs/be80cf3f9ce6443baff285ee85194bf0.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.4 | — |
| [2026-11-30T11:57:39.100+00:00](method-runs/52965420fd4d45c388a1f3249e8440a0.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.4 | — |

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W49](method-trials/v1-2026-W49.json) | 23 vs 6 | 47 | 23 | 6.18 | 0 |
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
