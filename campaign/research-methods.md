# Research methods

Elapsed seconds sum the measured duration of recorded jobs. Input tokens include cached input. Token coverage counts hosted jobs with complete usage divided by hosted jobs observed. The ledger covers the scheduled worker. Interactive sessions and work before instrumentation have unknown cost.

| Problem | Runs | Failed or timed out | Job seconds | Input / output tokens | Token coverage |
|---|---:|---:|---:|---:|---:|
| ARXP-30034 | 2 | 0 | 266.8 | 598,679 / 7,344 | 2/2 |
| PHYS-0001 | 2 | 0 | 312.2 | 660,967 / 12,797 | 2/2 |
| PHYS-0002 | 2 | 0 | 319.5 | 785,990 / 8,982 | 2/2 |
| PHYS-0003 | 1 | 0 | 124.6 | 481,469 / 4,557 | 1/1 |
| bernasconi-table2 | 198 | 0 | 207.6 | — | — |
| e27-schmidt | 364 | 0 | 622.2 | — | — |
| gagatsos-2026-c1 | 912 | 0 | 2,636.3 | — | — |
| golay43 | 729 | 206 | 4,208.4 | — | — |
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
| refined-bmv | 374 | 3 | 581.4 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 31 | 0 | 1,926.6 | — | — |
| thomson-10 | 61 | 0 | 29.1 | — | — |
| thomson-11 | 60 | 0 | 25.3 | — | — |
| thomson-13 | 61 | 0 | 26.6 | — | — |
| thomson-14 | 61 | 0 | 31.8 | — | — |
| werner-endpoint | 487 | 0 | 637.5 | 67,096 / 624 | 1/1 |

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
| [2026-11-30T11:45:09.567+00:00](method-runs/8c1612b8e41549c88536c36ce868dfef.json) | support-enumeration | search | continuous.advance_frontier | — | completed / search_receipt | 90.3 | — |
| [2026-11-30T11:45:09.414+00:00](method-runs/67dede98616843adb885324791d60496.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-30T11:45:05.550+00:00](method-runs/f2545f83eef449668b33871080e1ace5.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 2.7 | — |
| [2026-11-30T11:45:03.639+00:00](method-runs/6650c058d2844906ba66c15ac5456061.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 2.0 | — |
| [2026-11-30T11:45:01.219+00:00](method-runs/2beaf66188ab42ea87ef3760092a426a.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.4 | — |
| [2026-11-30T11:44:59.755+00:00](method-runs/6279afa196194d479e0f27ad288abd59.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.5 | — |
| [2026-11-30T11:44:58.368+00:00](method-runs/9163f7efe08d4d90b0a6e8d3156a1312.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.4 | — |
| [2026-11-30T11:44:47.837+00:00](method-runs/2ea8b7aa55e84c70962985eb5c2b5c11.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T11:44:36.450+00:00](method-runs/429c2cf844e44c17a7d32625cd232778.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 11.4 | — |
| [2026-11-30T11:44:36.259+00:00](method-runs/03c49f5c67554f02ba63afec02eb7d40.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T11:44:35.641+00:00](method-runs/91613b65748e4459bb18344f79f660c7.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.7 | — |
| [2026-11-30T11:32:07.705+00:00](method-runs/d5528b35ad9f458dbb073ece2a96877d.json) | PHYS-0003 | scout | benchmark-physics-notebook | gpt-6.2-sol / low | completed / shortlist | 124.6 | 481,469 / 4,557 |
| [2026-11-30T11:31:34.215+00:00](method-runs/bac631d4136944ccb9e03d054107e9ea.json) | thomson-10 | search | sphere_bounds.experiment | — | completed / bound_checked | 1.9 | — |
| [2026-11-30T11:31:17.883+00:00](method-runs/1907ea4c524c4609a8d524a086a1f112.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.7 | — |
| [2026-11-30T11:31:16.915+00:00](method-runs/91c2e7104be64536b91be59ab5db488f.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 1.0 | — |
| [2026-11-30T11:31:16.173+00:00](method-runs/d6937039f7a14023b932810ff95d2a40.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 1.3 | — |
| [2026-11-30T11:31:09.297+00:00](method-runs/90e60440bb0e4a96b4b7d94a91f1622c.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.4 | — |
| [2026-11-30T11:31:07.905+00:00](method-runs/a4fccf16d21b4c3985b851299e483112.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.4 | — |
| [2026-11-30T11:31:06.789+00:00](method-runs/0fc98d322c3d4a839cf0af0bdd2aade3.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.1 | — |
| [2026-11-30T11:30:55.337+00:00](method-runs/dbb3d7ef0be34b5c9fa3ce6d77580bc9.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T11:30:45.877+00:00](method-runs/90d7d5fb9f124f4f9dae8b4e27d93eb4.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 9.5 | — |
| [2026-11-30T11:30:45.705+00:00](method-runs/646d656cdbb4408d8ff578510d338d73.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T11:30:44.848+00:00](method-runs/3ee9222a30584a6da15a0e8528b233fa.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.9 | — |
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

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W49](method-trials/v1-2026-W49.json) | 23 vs 6 | 47 | 23 | 6.18 | 0 |
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
