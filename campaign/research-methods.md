# Research methods

Elapsed seconds sum the measured duration of recorded jobs. Input tokens include cached input. Token coverage counts hosted jobs with complete usage divided by hosted jobs observed. The ledger covers the scheduled worker. Interactive sessions and work before instrumentation have unknown cost.

| Problem | Runs | Failed or timed out | Job seconds | Input / output tokens | Token coverage |
|---|---:|---:|---:|---:|---:|
| ARXP-30034 | 2 | 0 | 266.8 | 598,679 / 7,344 | 2/2 |
| PHYS-0001 | 2 | 0 | 312.2 | 660,967 / 12,797 | 2/2 |
| PHYS-0002 | 2 | 0 | 319.5 | 785,990 / 8,982 | 2/2 |
| bernasconi-table2 | 198 | 0 | 207.6 | — | — |
| e27-schmidt | 362 | 0 | 620.6 | — | — |
| gagatsos-2026-c1 | 905 | 0 | 2,625.9 | — | — |
| golay43 | 725 | 206 | 4,187.2 | — | — |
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
| refined-bmv | 372 | 3 | 581.0 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 30 | 0 | 1,836.3 | — | — |
| thomson-10 | 60 | 0 | 27.1 | — | — |
| thomson-11 | 60 | 0 | 25.3 | — | — |
| thomson-13 | 61 | 0 | 26.6 | — | — |
| thomson-14 | 60 | 0 | 31.6 | — | — |
| werner-endpoint | 483 | 0 | 631.2 | 67,096 / 624 | 1/1 |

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
| [2026-11-30T11:20:11.009+00:00](method-runs/56cf7f77a2414825acd654065100e8a4.json) | thomson-13 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.1 | — |
| [2026-11-30T11:20:10.020+00:00](method-runs/9cb311c562be4c46820c40f9d6f75813.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T11:20:09.607+00:00](method-runs/b36066645dc44470869f6eccda824d29.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T11:20:09.476+00:00](method-runs/9ab09f2226a240368636a87169c160bc.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-11-30T11:20:05.993+00:00](method-runs/513c056636164e7ab4a647eae3a45113.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.4 | — |
| [2026-11-30T11:20:04.732+00:00](method-runs/4f9bae9440624403b9e1068d7b16efa5.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.2 | — |
| [2026-11-30T11:20:03.049+00:00](method-runs/8b3a005045b841eaafa03328a2ec8aa3.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.7 | — |
| [2026-11-30T11:19:53.263+00:00](method-runs/42f05de56162494790c6d458fcc2b29e.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T11:19:45.227+00:00](method-runs/f77f379a6922401dac1aaec385b4dc0a.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 8.0 | — |
| [2026-11-30T11:19:45.054+00:00](method-runs/38f8575cee784e9fb943e69e1b5f3e6e.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T11:19:44.457+00:00](method-runs/1a2527a22a524c2fbd47392f8f9a5dc3.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.6 | — |
| [2026-11-30T11:08:47.070+00:00](method-runs/d8459267cf464decaf403758dad20c23.json) | thomson-11 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-30T11:08:45.981+00:00](method-runs/991d8231fe754c9c9b7bd76eb89fd896.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T11:08:45.577+00:00](method-runs/fc888fcb05754b349a394a382a01f1d0.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T11:08:45.448+00:00](method-runs/69832420d88741048fd4766a97630c1b.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-11-30T11:08:42.420+00:00](method-runs/2c0ed17b7dcc43b19152c977a5078dfd.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.2 | — |
| [2026-11-30T11:08:41.075+00:00](method-runs/a08d8dd66f59445abd08b2c6d645fc7b.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.3 | — |
| [2026-11-30T11:08:40.248+00:00](method-runs/049756ec68a24d1abb92d0e5e2f129c8.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 0.8 | — |
| [2026-11-30T11:08:24.453+00:00](method-runs/435c8302a32749779c25ea2acb14a7f3.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.5 | — |
| [2026-11-30T11:08:11.946+00:00](method-runs/2f88548733354921a49a593e7eff727b.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 12.5 | — |
| [2026-11-30T11:08:11.555+00:00](method-runs/7228e95816d740bfbc6ed22a3915d089.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.4 | — |
| [2026-11-30T11:08:10.760+00:00](method-runs/99905dcfe64442deba9f9387d885009d.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.8 | — |
| [2026-11-30T10:56:50.846+00:00](method-runs/ab1862cfa5e9470a82ec0a2383cb14bb.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.3 | — |
| [2026-11-30T10:56:43.906+00:00](method-runs/812a79ada27444c2a51302e26edfd788.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 5.2 | — |
| [2026-11-30T10:56:40.470+00:00](method-runs/3fd1622a803d42ba86962155706e5cf8.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 3.5 | — |
| [2026-11-30T10:56:23.509+00:00](method-runs/60984bfe1fea439bafc03662bd40816d.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 14.9 | — |
| [2026-11-30T10:55:49.526+00:00](method-runs/1410db1179c44575897d27f2dfd1faf4.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 34.0 | — |
| [2026-11-30T10:55:35.507+00:00](method-runs/e42665d332a9492abe29babb6f64a76a.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 14.0 | — |
| [2026-11-30T10:55:16.958+00:00](method-runs/c830375919754bcea188af8ea5a56b83.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.4 | — |
| [2026-11-30T10:54:17.406+00:00](method-runs/22dd3ef6302a4aaf92aa7ac0ec39ed33.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 59.5 | — |
| [2026-11-30T10:54:13.629+00:00](method-runs/cffdf73d26684002afab9149fc8ac2a0.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 3.7 | — |
| [2026-11-30T10:53:58.169+00:00](method-runs/51e374e999f145f3bddb546908e47fe9.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 15.7 | — |
| [2026-11-30T10:42:19.301+00:00](method-runs/44d51f333d644d6e908eeb4f606b5eb6.json) | thomson-10 | search | sphere_bounds.experiment | — | completed / bound_checked | 1.7 | — |
| [2026-11-30T10:42:13.766+00:00](method-runs/8ddb258741ae4c9a9380292b93f90b53.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.7 | — |
| [2026-11-30T10:42:13.199+00:00](method-runs/a17ad881d8e1435088d974d1281b8eae.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.6 | — |
| [2026-11-30T10:42:12.975+00:00](method-runs/4757c60d3422482e8052f8e13ba91a23.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T10:42:08.252+00:00](method-runs/92100e243352408d9dbc44daa67712f5.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.6 | — |
| [2026-11-30T10:42:06.564+00:00](method-runs/deeee37afdde44db887d08ec16e63e18.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.7 | — |
| [2026-11-30T10:42:03.370+00:00](method-runs/2865b8b682184101acbe55f9e09e87b7.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 3.2 | — |
| [2026-11-30T10:41:28.739+00:00](method-runs/fd356947974941519d5a88b42169d2c5.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.7 | — |

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W49](method-trials/v1-2026-W49.json) | 23 vs 6 | 47 | 23 | 6.18 | 0 |
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
