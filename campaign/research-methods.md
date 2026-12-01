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
| PHYS-20227 | 4 | 3 | 126.7 | 209,480 / 2,286 | 1/4 |
| bernasconi-table2 | 198 | 0 | 207.6 | — | — |
| e27-schmidt | 444 | 0 | 764.6 | — | — |
| gagatsos-2026-c1 | 1212 | 0 | 3,219.8 | — | — |
| golay43 | 889 | 206 | 5,583.3 | — | — |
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
| refined-bmv | 454 | 3 | 604.9 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 41 | 0 | 3,287.4 | — | — |
| thomson-10 | 81 | 0 | 34.3 | — | — |
| thomson-11 | 80 | 0 | 32.1 | — | — |
| thomson-13 | 81 | 0 | 31.5 | — | — |
| thomson-14 | 81 | 0 | 37.4 | — | — |
| werner-endpoint | 647 | 0 | 845.9 | 67,096 / 624 | 1/1 |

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
| [2026-12-01T03:58:16.221+00:00](method-runs/e3bdd4f39bcd44bfb2e11a809458865f.json) | PHYS-20227 | scout | independent-benchmark-challenge | gpt-6.2-sol / low | failed / RuntimeError | 21.1 | — |
| [2026-12-01T03:54:13.063+00:00](method-runs/e0b2d6907e6d4a399bc27d6ee2bcdbd5.json) | support-enumeration | search | continuous.advance_frontier | — | completed / search_receipt | 236.0 | — |
| [2026-12-01T03:54:12.479+00:00](method-runs/4ee5620aabe14411b0e92b447240db32.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.6 | — |
| [2026-12-01T03:54:07.298+00:00](method-runs/9a97955aedf944adb9012e22668e79c8.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 3.6 | — |
| [2026-12-01T03:54:03.531+00:00](method-runs/47824618badb438191c9383e5a938119.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 3.8 | — |
| [2026-12-01T03:53:59.439+00:00](method-runs/04be64617e6b4428a5c951a3ba0fed4f.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.5 | — |
| [2026-12-01T03:53:57.253+00:00](method-runs/3910712ace21463e8ca53f15da03736f.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.2 | — |
| [2026-12-01T03:53:55.789+00:00](method-runs/2e11ea9009d943379ca6714e5d76227e.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.4 | — |
| [2026-12-01T03:53:40.679+00:00](method-runs/cacef52e953f4e598e9edab16b628573.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-12-01T03:53:24.370+00:00](method-runs/4397504bfaab4bf986b02459a1f8962b.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 16.3 | — |
| [2026-12-01T03:53:24.151+00:00](method-runs/f8e7900731804c919969abf9078eb70c.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-12-01T03:53:23.477+00:00](method-runs/f5fe5590c74f4655817c10f40a96da24.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.7 | — |
| [2026-12-01T03:42:50.138+00:00](method-runs/2e3a00f4c1fe4866b50dc997abd38d4f.json) | thomson-10 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.3 | — |
| [2026-12-01T03:42:48.216+00:00](method-runs/1e782d03c04042bfa6a5bbf1e3fd6852.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.9 | — |
| [2026-12-01T03:42:47.249+00:00](method-runs/d9cd18b89ce24b969c8469e2434efbc7.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 1.0 | — |
| [2026-12-01T03:42:47.003+00:00](method-runs/d33e09a8e7cb4dbdbf5e96bbf42c0201.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.3 | — |
| [2026-12-01T03:42:41.276+00:00](method-runs/53e0dc1c5cc043d9bb6755918fd70202.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.4 | — |
| [2026-12-01T03:42:39.005+00:00](method-runs/1f1672a45a9f482a80f3e33ed1784129.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.3 | — |
| [2026-12-01T03:42:37.541+00:00](method-runs/f850658aba0a475b928d9c27b644e01b.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.4 | — |
| [2026-12-01T03:42:22.479+00:00](method-runs/67a0bd09be3d473da0702835aa7a58c4.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-12-01T03:42:06.102+00:00](method-runs/fb3e8d30058b41f78a308b5d3137801d.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 16.4 | — |
| [2026-12-01T03:42:05.792+00:00](method-runs/5c3db9270f1b469dafbeba73dd414ba6.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-12-01T03:42:05.075+00:00](method-runs/1b59a464f66640e88050e8998b81fba9.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.8 | — |
| [2026-12-01T03:31:32.153+00:00](method-runs/05944eb356e740be848ceafb8783427b.json) | thomson-13 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.5 | — |
| [2026-12-01T03:31:30.321+00:00](method-runs/db0f530d9b3348a69a16ad87a81bf53a.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.9 | — |
| [2026-12-01T03:31:29.416+00:00](method-runs/4903b5e7ef6a483996add64bfe9a1ac8.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.9 | — |
| [2026-12-01T03:31:29.119+00:00](method-runs/e02613844c0a4b7abd8ab539806536c0.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.4 | — |
| [2026-12-01T03:31:23.589+00:00](method-runs/e5f5d8a0875e49c7be36f3a092c5a9c6.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.3 | — |
| [2026-12-01T03:31:21.505+00:00](method-runs/0817cc39bf8c430e804bcd38358c6e9f.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.1 | — |
| [2026-12-01T03:31:20.128+00:00](method-runs/5839ee081b814c26a8cbfc428e37d297.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.4 | — |
| [2026-12-01T03:31:04.722+00:00](method-runs/6e61a9564e9a4df4ad7765d6b0294cd3.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-12-01T03:30:47.575+00:00](method-runs/739c2646d71c4d1794d2f8f863a72037.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 17.1 | — |
| [2026-12-01T03:30:47.337+00:00](method-runs/a475fe3b05e14cc581e01a479b39f6b3.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-12-01T03:30:46.442+00:00](method-runs/571a31c4a9f241549474b93f73a024d6.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 1.0 | — |
| [2026-12-01T03:20:13.304+00:00](method-runs/2ad101fc83204cd18ff562a6e272674f.json) | thomson-11 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.5 | — |
| [2026-12-01T03:20:11.386+00:00](method-runs/264abbe2dc2d48d28db9c2d73d15119f.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 1.0 | — |
| [2026-12-01T03:20:10.454+00:00](method-runs/5b6c83fac7bf480ba1d0009cc82f5b4d.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.9 | — |
| [2026-12-01T03:20:10.210+00:00](method-runs/731e374dfe034db6be59562727b329ed.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.3 | — |
| [2026-12-01T03:20:04.622+00:00](method-runs/8a923eb451b644759c154a301e1ff54c.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.2 | — |
| [2026-12-01T03:20:02.384+00:00](method-runs/ef1c8c9a736d43ae8567d4edfd0492be.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.2 | — |

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W49](method-trials/v1-2026-W49.json) | 23 vs 6 | 47 | 23 | 6.18 | 0 |
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
