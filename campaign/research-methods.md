# Research methods

Elapsed seconds sum the measured duration of recorded jobs. Input tokens include cached input. Token coverage counts hosted jobs with complete usage divided by hosted jobs observed. The ledger covers the scheduled worker. Interactive sessions and work before instrumentation have unknown cost.

| Problem | Runs | Failed or timed out | Job seconds | Input / output tokens | Token coverage |
|---|---:|---:|---:|---:|---:|
| ARXP-30033 | 2 | 1 | 87.2 | 298,956 / 2,158 | 1/2 |
| ARXP-30034 | 3 | 0 | 393.9 | 999,360 / 12,140 | 3/3 |
| PHYS-0001 | 4 | 0 | 635.8 | 1,719,551 / 24,914 | 4/4 |
| PHYS-0002 | 2 | 0 | 319.5 | 785,990 / 8,982 | 2/2 |
| PHYS-0003 | 2 | 0 | 216.2 | 767,769 / 7,862 | 2/2 |
| PHYS-0004 | 1 | 0 | 117.1 | 321,668 / 4,522 | 1/1 |
| PHYS-0006 | 2 | 0 | 230.7 | 679,837 / 8,067 | 2/2 |
| PHYS-0007 | 2 | 0 | 267.2 | 890,064 / 9,446 | 2/2 |
| PHYS-0008 | 1 | 1 | 15.4 | — | — |
| bernasconi-table2 | 198 | 0 | 207.6 | — | — |
| e27-schmidt | 423 | 0 | 750.2 | — | — |
| gagatsos-2026-c1 | 1134 | 0 | 3,105.9 | — | — |
| golay43 | 847 | 206 | 5,249.2 | — | — |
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
| refined-bmv | 433 | 3 | 600.7 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 38 | 0 | 2,710.7 | — | — |
| thomson-10 | 76 | 0 | 33.0 | — | — |
| thomson-11 | 75 | 0 | 30.6 | — | — |
| thomson-13 | 76 | 0 | 29.9 | — | — |
| thomson-14 | 75 | 0 | 35.6 | — | — |
| werner-endpoint | 605 | 0 | 792.0 | 67,096 / 624 | 1/1 |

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
| [2026-11-30T23:49:08.477+00:00](method-runs/25d4c8491cf7418587a9f9b19a850376.json) | thomson-10 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-30T23:49:07.380+00:00](method-runs/e292a9519b4244d6a11313b0e1804bfb.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T23:49:06.876+00:00](method-runs/908b29bc38b543499eefa1f9ee11bee7.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.5 | — |
| [2026-11-30T23:49:06.724+00:00](method-runs/a520307df5f54635bc776d8f7a70c49c.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-11-30T23:49:02.163+00:00](method-runs/08a3c379c6aa42e8af4fa6e766cdde5f.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.2 | — |
| [2026-11-30T23:48:59.910+00:00](method-runs/9875a64427be4561a38a8e0eced9c9ed.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.2 | — |
| [2026-11-30T23:48:58.175+00:00](method-runs/62c7cddf9e354edcb672855d58aa72bd.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.7 | — |
| [2026-11-30T23:48:45.419+00:00](method-runs/e83e9dd6de59477684541b4e8f67fa03.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T23:48:29.976+00:00](method-runs/bfd76e16722c4f6babf8f4ee378740c1.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 15.4 | — |
| [2026-11-30T23:48:29.641+00:00](method-runs/5240103e056141afb19527d2d0f015cb.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-30T23:48:28.587+00:00](method-runs/1bdcfbc930a44882b52da6b9828819ce.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 1.1 | — |
| [2026-11-30T23:36:55.051+00:00](method-runs/c35524fee7a24fc1918e960ec6dc76bc.json) | ARXP-30033 | scout | benchmark-paper-intake | gpt-6.2-sol / low | completed / prior_resolution | 66.6 | 298,956 / 2,158 |
| [2026-11-30T23:36:51.677+00:00](method-runs/075505ce5498489988fa64218baec124.json) | thomson-13 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-30T23:36:50.708+00:00](method-runs/b90ddd9f8352495f913eab2ddc38bfe7.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T23:36:50.223+00:00](method-runs/9e4d0ab959a54c07aef6cdb0a7470760.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.5 | — |
| [2026-11-30T23:36:50.081+00:00](method-runs/9e5d2c9cb98d4ab7bd71023154ad6e0e.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-11-30T23:36:47.048+00:00](method-runs/80bfc0e9b8984f5abe9acc9c783d33f0.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.4 | — |
| [2026-11-30T23:36:45.493+00:00](method-runs/e124a749fda842c48b0fc5e3660d4340.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.5 | — |
| [2026-11-30T23:36:43.979+00:00](method-runs/cdcf0cf038f9484b98874ec542536944.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.5 | — |
| [2026-11-30T23:36:34.067+00:00](method-runs/a7102276aae849b88a25f65e457a20ec.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T23:36:24.286+00:00](method-runs/33eb35a1dcde4ff6a28e62e8069dac75.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 9.8 | — |
| [2026-11-30T23:36:24.165+00:00](method-runs/6546aad897ec45049cc188bc692922d6.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T23:36:23.781+00:00](method-runs/760ae3e13fcd40f2b51bb0b38f01d850.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.4 | — |
| [2026-11-30T23:25:55.608+00:00](method-runs/ee4c6122dfe24848a631fac02e30259c.json) | thomson-11 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-30T23:25:54.354+00:00](method-runs/cf46c9c35dec4256a4ff7cd9d9481b54.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.5 | — |
| [2026-11-30T23:25:53.914+00:00](method-runs/a8dfbcf528be4ed18480e4f5dbd068f3.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T23:25:53.564+00:00](method-runs/cca5f7b6d16e4dfda35868f17d716d94.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T23:25:49.702+00:00](method-runs/660036f1cdea426292f44ea7289fdc39.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.0 | — |
| [2026-11-30T23:25:48.293+00:00](method-runs/ac1aa8ef68ef4493b3c3d13aa555c288.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.4 | — |
| [2026-11-30T23:25:47.262+00:00](method-runs/8969a3142af64f7e87e464c27d0838e7.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.0 | — |
| [2026-11-30T23:25:35.194+00:00](method-runs/20e278706a6b4219b9d6b35aae6e569b.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T23:25:23.724+00:00](method-runs/8fc78d978d464cb6a05c69cc884346aa.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 11.5 | — |
| [2026-11-30T23:25:23.601+00:00](method-runs/d3c9a4fde68b43e8abe790feb7f2111c.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T23:25:23.221+00:00](method-runs/7b4867b8358e466e926d09d90fbab354.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.4 | — |
| [2026-11-30T23:11:52.838+00:00](method-runs/52f60444c3d64c8a9534f99bbb4bce7e.json) | support-enumeration | search | continuous.advance_frontier | — | completed / search_receipt | 124.9 | — |
| [2026-11-30T23:11:52.655+00:00](method-runs/ee06eec0e88c49708ee1e88d71c1c845.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-30T23:11:49.505+00:00](method-runs/31737808fd57451ca5eddc9c12d7fa35.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 2.3 | — |
| [2026-11-30T23:11:47.342+00:00](method-runs/6cb81df9c9164a89a06ea95ad7b3275f.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 2.2 | — |
| [2026-11-30T23:11:44.817+00:00](method-runs/981c0d1a1e204277bb108b13428fc2c3.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.1 | — |
| [2026-11-30T23:11:43.760+00:00](method-runs/78c4c37f479e4c32bd85ca94ec1d995f.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.0 | — |

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W49](method-trials/v1-2026-W49.json) | 23 vs 6 | 47 | 23 | 6.18 | 0 |
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
