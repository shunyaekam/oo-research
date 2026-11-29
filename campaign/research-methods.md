# Research methods

Elapsed seconds sum the measured duration of recorded jobs. Input tokens include cached input. Token coverage counts hosted jobs with complete usage divided by hosted jobs observed. The ledger covers the scheduled worker. Interactive sessions and work before instrumentation have unknown cost.

| Problem | Runs | Failed or timed out | Job seconds | Input / output tokens | Token coverage |
|---|---:|---:|---:|---:|---:|
| bernasconi-table2 | 188 | 0 | 180.0 | — | — |
| e27-schmidt | 188 | 0 | 248.3 | — | — |
| gagatsos-2026-c1 | 706 | 0 | 1,934.6 | — | — |
| golay43 | 377 | 93 | 2,080.5 | — | — |
| lts-Arxiv.2607.27197.maxwell_conjecture.variants.three_charges.R1.H1 | 1 | 0 | 88.7 | 337,260 / 3,220 | 1/1 |
| lts-Arxiv.2607.27197.maxwell_conjecture.variants.three_equal_magnitudes | 8 | 8 | 1,256.0 | — | 0/6 |
| lts-Erdos1164.erdos_1164.R1.H2.R1.H1 | 3 | 1 | 489.7 | 878,620 / 8,904 | 2/3 |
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
| oqp:A43 | 2 | 0 | 145.8 | 509,988 / 3,937 | 2/2 |
| refined-bmv | 198 | 3 | 505.1 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 24 | 0 | 1,084.9 | — | — |
| thomson-10 | 47 | 0 | 20.3 | — | — |
| thomson-11 | 47 | 0 | 17.1 | — | — |
| thomson-13 | 47 | 0 | 20.1 | — | — |
| thomson-14 | 47 | 0 | 24.6 | — | — |
| werner-endpoint | 377 | 0 | 434.8 | 67,096 / 624 | 1/1 |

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
| [2026-11-29T01:51:55.731+00:00](method-runs/5045dce458784018ba59aaad29e62048.json) | oqp:A43 | scout | independent-candidate-challenge | gpt-6.2-sol / low | completed / shortlist | 66.8 | 323,971 / 1,922 |
| [2026-11-29T01:51:50.000+00:00](method-runs/cd77fe6b1fd24e0ebb73a724687ccc32.json) | thomson-11 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.3 | — |
| [2026-11-29T01:51:49.046+00:00](method-runs/7f34dd31aea644b080cb74aefa6f1db9.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-29T01:51:48.499+00:00](method-runs/e98ae921b4a447fb916f564e8bc595ae.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.5 | — |
| [2026-11-29T01:51:48.375+00:00](method-runs/d4bf2608d97647c79c4fb966456d8cb7.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-11-29T01:51:45.228+00:00](method-runs/b878459accc242c8a509cb3602354ed4.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.4 | — |
| [2026-11-29T01:51:42.990+00:00](method-runs/6ab0239e505e4ce9b949aa494f89a561.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.2 | — |
| [2026-11-29T01:51:41.855+00:00](method-runs/9e1c820fa865470490b94b25208e49a3.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.1 | — |
| [2026-11-29T01:51:31.672+00:00](method-runs/9fd4197222ac4cab8b8e03b9f3609770.json) | bernasconi-table2 | search | checks/finite_spins.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-29T01:51:31.540+00:00](method-runs/fad1438e721e42e2b69a9d33e040f2c4.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-29T01:51:20.273+00:00](method-runs/4c93a55fb00c41c3aa9eefbf9d11b87f.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 11.3 | — |
| [2026-11-29T01:51:20.118+00:00](method-runs/121593f1d7e646719bbc82da2d0c5d29.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-29T01:51:19.502+00:00](method-runs/da957ba0fec548fa8fc31a8753b8a032.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.6 | — |
| [2026-11-29T01:39:33.050+00:00](method-runs/b5026e1750bc4327bd077a48640ff472.json) | support-enumeration | search | continuous.advance_frontier | — | completed / search_receipt | 61.8 | — |
| [2026-11-29T01:39:32.884+00:00](method-runs/3a9b9e20ad63443c909ef2b8de68a348.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-29T01:39:02.601+00:00](method-runs/59abcaec957c48afb4b55ec929fbf407.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 2.5 | — |
| [2026-11-29T01:38:59.421+00:00](method-runs/ed638403f2544e9b8d91cb5afb24c504.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 3.2 | — |
| [2026-11-29T01:38:57.196+00:00](method-runs/d5d1cf0f38da4e198e7aea0c140da5b2.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.3 | — |
| [2026-11-29T01:38:55.911+00:00](method-runs/1405d6a6107d49aabb4c29e0bdfe5538.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.3 | — |
| [2026-11-29T01:38:54.864+00:00](method-runs/023c0f8330c0493f9b5180e2c1f6699e.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.0 | — |
| [2026-11-29T01:38:45.597+00:00](method-runs/9970cfe663f34387b74fa1058da98363.json) | bernasconi-table2 | search | checks/finite_spins.py | — | completed / no_new_receipt | 0.4 | — |
| [2026-11-29T01:38:45.432+00:00](method-runs/f359e6c4fb104f97b3ea4ba7eaa14737.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-29T01:38:07.409+00:00](method-runs/3139b790f5e347eab7b94d9263f37688.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 38.0 | — |
| [2026-11-29T01:38:06.968+00:00](method-runs/f8e2bb39b9274eec998994872875061f.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.4 | — |
| [2026-11-29T01:37:59.546+00:00](method-runs/c476576350f1485091c750d4f969f965.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 7.5 | — |
| [2026-11-29T01:26:24.245+00:00](method-runs/b5f20a5373f04b03bdc7a463fbd6f24a.json) | thomson-10 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.1 | — |
| [2026-11-29T01:26:22.148+00:00](method-runs/bfec4e85f1fb46cea2ffc4187b4f92db.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.6 | — |
| [2026-11-29T01:26:21.489+00:00](method-runs/17c51718a2334cc6ab03d857257e4b09.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.7 | — |
| [2026-11-29T01:26:21.214+00:00](method-runs/ac9e6d38b30d47fab800260ede9e9719.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.3 | — |
| [2026-11-29T01:26:17.186+00:00](method-runs/0640188153bd4e6ca96a5b1d3d69b7c7.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.3 | — |
| [2026-11-29T01:26:15.349+00:00](method-runs/79be7a6e6c4a410093c7ba46c559bd04.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.8 | — |
| [2026-11-29T01:26:13.573+00:00](method-runs/0bc52cae40084c1e8996b927a669e834.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.8 | — |
| [2026-11-29T01:26:01.746+00:00](method-runs/1cbee104cfc84b40868a9956e14d6655.json) | bernasconi-table2 | search | checks/finite_spins.py | — | completed / no_new_receipt | 0.4 | — |
| [2026-11-29T01:26:01.565+00:00](method-runs/49e07e5ea33a4e2f80ad8786f835aabf.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-29T01:25:17.042+00:00](method-runs/3c7ae657221c491fbbcb2f79b476053c.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 44.5 | — |
| [2026-11-29T01:25:16.857+00:00](method-runs/d4a2835938374c4f99660bc5fd50c1e8.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-29T01:25:16.153+00:00](method-runs/6eb77c35e20841298bf42a86e4770c93.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.8 | — |
| [2026-11-29T01:22:03.769+00:00](method-runs/2a7eab6b86cd41e7bddb102e4c9c6ea8.json) | thomson-13 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-29T01:22:00.468+00:00](method-runs/be277ab22e8b4291b12753b0934777be.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.6 | — |
| [2026-11-29T01:21:59.760+00:00](method-runs/7fd4031f6dc94004b6d4e127844bafb0.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.7 | — |

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
