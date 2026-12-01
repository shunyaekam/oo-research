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
| e27-schmidt | 425 | 0 | 751.0 | — | — |
| gagatsos-2026-c1 | 1141 | 0 | 3,113.6 | — | — |
| golay43 | 851 | 206 | 5,316.1 | — | — |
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
| refined-bmv | 435 | 3 | 601.0 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 38 | 0 | 2,710.7 | — | — |
| thomson-10 | 76 | 0 | 33.0 | — | — |
| thomson-11 | 76 | 0 | 30.8 | — | — |
| thomson-13 | 76 | 0 | 29.9 | — | — |
| thomson-14 | 76 | 0 | 35.7 | — | — |
| werner-endpoint | 609 | 0 | 796.2 | 67,096 / 624 | 1/1 |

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
| [2026-12-01T00:11:51.624+00:00](method-runs/4ef79c25bfb242aa984e837db9fa2027.json) | thomson-11 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.1 | — |
| [2026-12-01T00:11:50.760+00:00](method-runs/9974071b19024a7881f6696aa89586ba.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-12-01T00:11:50.278+00:00](method-runs/2d6ac03b752a4585981ec0127a465836.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.5 | — |
| [2026-12-01T00:11:50.153+00:00](method-runs/65d067b84ecc466faf659574db025126.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-12-01T00:11:46.729+00:00](method-runs/28f9cf344b914c74aef478760018df3b.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.2 | — |
| [2026-12-01T00:11:44.754+00:00](method-runs/84ba9c0701ff4a0f90a0085fc29e781c.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.0 | — |
| [2026-12-01T00:11:43.321+00:00](method-runs/41f31a2b451c40749f5daadf1950a801.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.4 | — |
| [2026-12-01T00:11:32.602+00:00](method-runs/1bac4c9c08fb404595baed7c624fd9d8.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-12-01T00:11:24.972+00:00](method-runs/63c354272263417fac688b0d9907f726.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 7.6 | — |
| [2026-12-01T00:11:24.856+00:00](method-runs/5a39d9aca4494adfbf1158819ef2572b.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-12-01T00:11:24.483+00:00](method-runs/cc17d3d7fcf44484abf33f0c414b3636.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.4 | — |
| [2026-12-01T00:00:56.112+00:00](method-runs/12c7fb3d9af04029b984bd995d932b77.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-12-01T00:00:53.816+00:00](method-runs/a6f79246d4f84c999efd2e900ca2c05c.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 1.5 | — |
| [2026-12-01T00:00:52.048+00:00](method-runs/4cccb466b58341dc8258495ca655fc08.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 1.8 | — |
| [2026-12-01T00:00:49.992+00:00](method-runs/6b96d13458a943e7bf537e2a939ce453.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.1 | — |
| [2026-12-01T00:00:48.812+00:00](method-runs/1bb7cd057ae54233a980f2f78f4ce562.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.2 | — |
| [2026-12-01T00:00:48.056+00:00](method-runs/2fb041acc6834782a15588ae6d7bfafa.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 0.7 | — |
| [2026-12-01T00:00:39.499+00:00](method-runs/c3d6e1ce9be249b2bc2a11d1cef13d17.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T23:59:40.430+00:00](method-runs/472d1980d96d4290889e6891eda8107f.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 59.1 | — |
| [2026-11-30T23:59:40.220+00:00](method-runs/9ed8daeb21834883864bd193f1ba6f87.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T23:59:39.794+00:00](method-runs/a32da62a71f4465e81a8ec4dfd51a78e.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.5 | — |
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

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W49](method-trials/v1-2026-W49.json) | 23 vs 6 | 47 | 23 | 6.18 | 0 |
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
