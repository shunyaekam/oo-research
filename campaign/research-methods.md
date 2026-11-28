# Research methods

Elapsed seconds sum the measured duration of recorded jobs. Input tokens include cached input. Token coverage counts hosted jobs with complete usage divided by hosted jobs observed. The ledger covers the scheduled worker. Interactive sessions and work before instrumentation have unknown cost.

| Problem | Runs | Failed or timed out | Job seconds | Input / output tokens | Token coverage |
|---|---:|---:|---:|---:|---:|
| bernasconi-table2 | 169 | 0 | 147.1 | — | — |
| e27-schmidt | 169 | 0 | 174.7 | — | — |
| gagatsos-2026-c1 | 635 | 0 | 1,678.3 | — | — |
| golay43 | 339 | 93 | 1,316.4 | — | — |
| lts-Arxiv.2607.27197.maxwell_conjecture.variants.three_charges.R1.H1 | 1 | 0 | 88.7 | 337,260 / 3,220 | 1/1 |
| lts-Arxiv.2607.27197.maxwell_conjecture.variants.three_equal_magnitudes | 4 | 4 | 517.2 | — | 0/3 |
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
| oqp:A43 | 1 | 0 | 79.0 | 186,017 / 2,015 | 1/1 |
| refined-bmv | 179 | 3 | 488.8 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 21 | 0 | 878.5 | — | — |
| thomson-10 | 42 | 0 | 19.2 | — | — |
| thomson-11 | 42 | 0 | 14.0 | — | — |
| thomson-13 | 43 | 0 | 17.7 | — | — |
| thomson-14 | 42 | 0 | 21.6 | — | — |
| werner-endpoint | 339 | 0 | 377.2 | 67,096 / 624 | 1/1 |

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
| [2026-11-28T21:33:18.522+00:00](method-runs/6aef6ce315ea47aeadb5a9cd4b5328bb.json) | oqp:A43 | scout | source-screen | gpt-6.2-sol / low | completed / shortlist | 79.0 | 186,017 / 2,015 |
| [2026-11-28T21:33:12.601+00:00](method-runs/737eb395736c40daa27cdd53462463f2.json) | thomson-13 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.4 | — |
| [2026-11-28T21:33:10.568+00:00](method-runs/3d811850d2ca4f1bbb0c5e98be52c445.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.6 | — |
| [2026-11-28T21:33:10.118+00:00](method-runs/d3b9b758ec41474080d387426de18a14.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-28T21:33:09.987+00:00](method-runs/af314b8cf805464fa1722437c4e515bd.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-11-28T21:33:06.141+00:00](method-runs/0882e17f99154d45a9a2320249523106.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.7 | — |
| [2026-11-28T21:33:04.520+00:00](method-runs/7bfc46c7f92c440b874c4bf7ae44c272.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.6 | — |
| [2026-11-28T21:33:03.773+00:00](method-runs/f000cd74a3cb462a86e010d2476b92e1.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 0.7 | — |
| [2026-11-28T21:32:47.104+00:00](method-runs/ac7b54659f71408185e7db7b63f99b3e.json) | bernasconi-table2 | search | checks/finite_spins.py | — | completed / no_new_receipt | 0.4 | — |
| [2026-11-28T21:32:46.979+00:00](method-runs/6efc7f5ad1bb42deb83bbbbe1b70573f.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-28T21:32:35.597+00:00](method-runs/8eafc56321b64f469a786117e312d25e.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 11.4 | — |
| [2026-11-28T21:32:35.284+00:00](method-runs/54e0f48a8e674233ba094c6883c62837.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-28T21:32:34.651+00:00](method-runs/2ed351ea75394f7db9bfcfc54720aa32.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.7 | — |
| [2026-11-28T21:20:57.633+00:00](method-runs/f4ec02432dc940f399db1700556679ef.json) | thomson-11 | search | sphere_bounds.experiment | — | completed / bound_checked | 1.9 | — |
| [2026-11-28T21:20:41.189+00:00](method-runs/61e0c2f11088415b9abcd756bb2ab8e3.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.5 | — |
| [2026-11-28T21:20:40.545+00:00](method-runs/31399cd5154f4ddeae806de3d27b5f3d.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.6 | — |
| [2026-11-28T21:20:40.244+00:00](method-runs/9ecadd80182b4dbd8024a4a763b22f50.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.6 | — |
| [2026-11-28T21:20:25.848+00:00](method-runs/aba2ed5022cd44de90f72941a4329976.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 4.6 | — |
| [2026-11-28T21:20:23.184+00:00](method-runs/d4bd668b268a45f88e7ba4b11353c279.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.6 | — |
| [2026-11-28T21:20:21.834+00:00](method-runs/71251a595bb24cd79d7410db4348a067.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.3 | — |
| [2026-11-28T21:20:08.534+00:00](method-runs/bd2888f5353a4423b66f11df43cb40cd.json) | bernasconi-table2 | search | checks/finite_spins.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-28T21:20:08.390+00:00](method-runs/1c054061750b40f4b1228843bb3721d4.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-28T21:19:55.590+00:00](method-runs/264346191a8a43379d84b1917bf3a5d9.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 12.8 | — |
| [2026-11-28T21:19:55.424+00:00](method-runs/2844b924027448ed9e99cc5915bf41e2.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-28T21:19:54.524+00:00](method-runs/813858d92cce4308ad3120536ed693fb.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.9 | — |
| [2026-11-28T21:08:35.009+00:00](method-runs/998a076013474af9814aaf71b5e25fc5.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 1.8 | — |
| [2026-11-28T21:08:16.916+00:00](method-runs/e14b20bef0e746c8a1f711e902eb20e1.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 2.3 | — |
| [2026-11-28T21:08:14.029+00:00](method-runs/8c0e9e2c3d5c47ffa628ba54b56388a1.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 3.1 | — |
| [2026-11-28T21:08:03.479+00:00](method-runs/64cb1eee6c19400b8a919f9090bb04e6.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 7.3 | — |
| [2026-11-28T21:07:57.910+00:00](method-runs/0992ee74bc9d41949784382a450e4576.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 5.5 | — |
| [2026-11-28T21:07:53.986+00:00](method-runs/cd2458845b0045c58d8097074bc2bb21.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 3.9 | — |
| [2026-11-28T21:07:08.677+00:00](method-runs/63144ef830da4e5a8b9124b140a5c23c.json) | bernasconi-table2 | search | checks/finite_spins.py | — | completed / no_new_receipt | 1.0 | — |
| [2026-11-28T21:07:08.463+00:00](method-runs/e42a7e133d774d93bd964418ac68a453.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-28T21:06:41.207+00:00](method-runs/e5aed3995335490aad8dba425eff9b46.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 27.3 | — |
| [2026-11-28T21:06:40.740+00:00](method-runs/dd753e9801384b73a17afed573202850.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.4 | — |
| [2026-11-28T21:06:33.867+00:00](method-runs/99916a30d9264589afe2f9503c1f7ba4.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 7.1 | — |
| [2026-11-28T20:54:01.716+00:00](method-runs/186e0398082f4fa2a7468e91d1c56135.json) | thomson-10 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.3 | — |
| [2026-11-28T20:53:59.297+00:00](method-runs/f0c6f7ece3464523854ed62de73dbed2.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.9 | — |
| [2026-11-28T20:53:58.300+00:00](method-runs/dbfe905fe05749dd855e4ab598cb22e2.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 1.0 | — |
| [2026-11-28T20:53:58.045+00:00](method-runs/08829e77e0c24b53aa360334b9d3c09c.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.4 | — |

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
