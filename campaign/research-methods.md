# Research methods

Elapsed seconds sum the measured duration of recorded jobs. Input tokens include cached input. Token coverage counts hosted jobs with complete usage divided by hosted jobs observed. The ledger covers the scheduled worker. Interactive sessions and work before instrumentation have unknown cost.

| Problem | Runs | Failed or timed out | Job seconds | Input / output tokens | Token coverage |
|---|---:|---:|---:|---:|---:|
| PHYS-0001 | 1 | 0 | 123.1 | 241,143 / 5,109 | 1/1 |
| bernasconi-table2 | 198 | 0 | 207.6 | — | — |
| e27-schmidt | 332 | 0 | 559.3 | — | — |
| gagatsos-2026-c1 | 792 | 0 | 2,283.5 | — | — |
| golay43 | 665 | 206 | 3,324.1 | — | — |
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
| refined-bmv | 342 | 3 | 554.4 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 27 | 0 | 1,308.7 | — | — |
| thomson-10 | 53 | 0 | 23.3 | — | — |
| thomson-11 | 52 | 0 | 19.9 | — | — |
| thomson-13 | 53 | 0 | 23.5 | — | — |
| thomson-14 | 53 | 0 | 29.9 | — | — |
| werner-endpoint | 423 | 0 | 553.6 | 67,096 / 624 | 1/1 |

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
| [2026-11-30T04:38:13.626+00:00](method-runs/cb3949dbae714b37b79426b053577460.json) | PHYS-0001 | scout | benchmark-physics-notebook | gpt-6.2-sol / low | completed / shortlist | 123.1 | 241,143 / 5,109 |
| [2026-11-30T04:36:39.558+00:00](method-runs/b6cce1080de843949059ec041890ccd4.json) | support-enumeration | search | continuous.advance_frontier | — | completed / search_receipt | 75.1 | — |
| [2026-11-30T04:36:39.308+00:00](method-runs/76eb0b614282488aada33bd521584c02.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-30T04:36:35.150+00:00](method-runs/191059360f8940da9b6a537a06521e7b.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 2.7 | — |
| [2026-11-30T04:36:32.480+00:00](method-runs/e24760fc31ea4656afc7db523031c5ac.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 2.7 | — |
| [2026-11-30T04:36:29.467+00:00](method-runs/a4f13ba700d74c0886b0d77d3a531803.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.7 | — |
| [2026-11-30T04:36:27.696+00:00](method-runs/31ba0e9220754c5395b0a06fc00f7a0a.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.8 | — |
| [2026-11-30T04:36:23.459+00:00](method-runs/25f31e125958412a9fadda1f3c2f186d.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 4.2 | — |
| [2026-11-30T04:36:06.959+00:00](method-runs/09ae9df7079d45ca804fc776ea3981b5.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T04:35:54.325+00:00](method-runs/932c54956d1840debd75a767ed1fe714.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 12.6 | — |
| [2026-11-30T04:35:54.153+00:00](method-runs/47a632500b014bcd976393534d92d9e5.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T04:35:53.622+00:00](method-runs/67f4e475c1754cc3b5f48314dfcb989e.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.6 | — |
| [2026-11-30T04:32:36.821+00:00](method-runs/7ed900f087be42b6943cf92425de75c4.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T04:32:25.424+00:00](method-runs/b42cb843842648c98a96b59a0a01b60c.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 11.4 | — |
| [2026-11-30T04:32:25.255+00:00](method-runs/84405c72b5f44652bd02cd1bda04923c.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T04:32:24.895+00:00](method-runs/963b24af9e0e4a1db1791686c886fdc8.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.4 | — |
| [2026-11-30T04:22:10.088+00:00](method-runs/8b7594a5a06c43eca943070ae7fc8e5c.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T04:22:09.920+00:00](method-runs/9a753daa1eb3497fae91f1288605cfab.json) | golay43 | search | checks/golay/advance.py | — | failed / CalledProcessError | 0.2 | — |
| [2026-11-30T04:22:09.721+00:00](method-runs/b8a91229923a47d1a5e50cdf7712d7fa.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T04:22:09.181+00:00](method-runs/29f35aa7241f420f9a732df858434520.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.6 | — |
| [2026-11-30T04:11:54.404+00:00](method-runs/fcd4a213e5fc4c8a8221760a208a812d.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T04:11:54.207+00:00](method-runs/5aff8aeb940e4e8b9295d78ada8075af.json) | golay43 | search | checks/golay/advance.py | — | failed / CalledProcessError | 0.2 | — |
| [2026-11-30T04:11:54.016+00:00](method-runs/b6852b9e5fbd4a5cb03d321795bb8ccb.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T04:11:53.482+00:00](method-runs/86b1078bc7a647e1bfccbc1f0f694e74.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.6 | — |
| [2026-11-30T04:01:39.493+00:00](method-runs/5579f109656444129ccb968ba98e38f0.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T04:01:39.287+00:00](method-runs/e3e9f506864f465fb9348223b6edf6ad.json) | golay43 | search | checks/golay/advance.py | — | failed / CalledProcessError | 0.2 | — |
| [2026-11-30T04:01:39.034+00:00](method-runs/ecd40dfd88674b94917317f766d23ff6.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T04:01:38.502+00:00](method-runs/4fe9d728833f44b6b6b46c95fac11360.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.6 | — |
| [2026-11-30T03:51:24.184+00:00](method-runs/0c3cbcddf61c442ea891bbb37dc8e772.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T03:51:24.013+00:00](method-runs/722ed73912b04f72b350181a81e7745a.json) | golay43 | search | checks/golay/advance.py | — | failed / CalledProcessError | 0.2 | — |
| [2026-11-30T03:51:23.872+00:00](method-runs/7c970ce974a6413fbbf9d55d7832e7dd.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T03:51:23.429+00:00](method-runs/095472ec98f44c27bf8e12521a577990.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.5 | — |
| [2026-11-30T03:41:10.853+00:00](method-runs/ce865edaafa54ca28400fcac050a8862.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T03:41:10.728+00:00](method-runs/273b2d244304482b8bb06bdb7cd93c11.json) | golay43 | search | checks/golay/advance.py | — | failed / CalledProcessError | 0.1 | — |
| [2026-11-30T03:41:10.609+00:00](method-runs/dddb27a2407b4dddaa82d7e05df99fc8.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T03:41:10.192+00:00](method-runs/7aecb36d1fd947b38e44945250bf8d8a.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.4 | — |
| [2026-11-30T03:30:56.818+00:00](method-runs/d53a54babd6440f0b2299fd40bf4d1b9.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T03:30:56.630+00:00](method-runs/19c31fdb619e4e6aba84710daa209ed2.json) | golay43 | search | checks/golay/advance.py | — | failed / CalledProcessError | 0.2 | — |
| [2026-11-30T03:30:56.498+00:00](method-runs/506d6018830f4b88b9ca3ed22bebfe2e.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T03:30:56.087+00:00](method-runs/7170a184ca8f471da9595a2e38775206.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.4 | — |

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W49](method-trials/v1-2026-W49.json) | 23 vs 6 | 47 | 23 | 6.18 | 0 |
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
