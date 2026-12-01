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
| PHYS-20227 | 5 | 4 | 148.2 | 209,480 / 2,286 | 1/5 |
| bernasconi-table2 | 198 | 0 | 207.6 | — | — |
| e27-schmidt | 450 | 0 | 769.3 | — | — |
| gagatsos-2026-c1 | 1235 | 0 | 3,257.0 | — | — |
| golay43 | 901 | 206 | 5,683.6 | — | — |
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
| refined-bmv | 460 | 3 | 606.3 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 41 | 0 | 3,287.4 | — | — |
| thomson-10 | 82 | 0 | 34.7 | — | — |
| thomson-11 | 82 | 0 | 33.0 | — | — |
| thomson-13 | 83 | 0 | 32.5 | — | — |
| thomson-14 | 82 | 0 | 38.0 | — | — |
| werner-endpoint | 659 | 0 | 862.3 | 67,096 / 624 | 1/1 |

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
| [2026-12-01T05:06:32.058+00:00](method-runs/b5598f96b43646b8933d5124326429cb.json) | PHYS-20227 | scout | independent-benchmark-challenge | gpt-6.2-sol / low | failed / RuntimeError | 21.5 | — |
| [2026-12-01T05:06:24.845+00:00](method-runs/9ced698c56294df9b319f272435dadd3.json) | thomson-13 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.4 | — |
| [2026-12-01T05:06:23.148+00:00](method-runs/e40327c1eaa24e4b8c9e9c0518abd715.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 1.0 | — |
| [2026-12-01T05:06:22.149+00:00](method-runs/b0daa11505734919b8eac422f7355837.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 1.0 | — |
| [2026-12-01T05:06:21.906+00:00](method-runs/1560ea7e46fc420e80788fab7ac053ab.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.3 | — |
| [2026-12-01T05:06:16.319+00:00](method-runs/1b3f9cd11d2e418a911199e543f4ef8b.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.2 | — |
| [2026-12-01T05:06:14.025+00:00](method-runs/8f2dacccbb8e492b9be192b3d1a2270c.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.2 | — |
| [2026-12-01T05:06:12.659+00:00](method-runs/a083de2c87034bd4ad47d4f66f6c684e.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.3 | — |
| [2026-12-01T05:05:57.885+00:00](method-runs/1d47316c5325431eb0f19935a2d7dd60.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-12-01T05:05:42.538+00:00](method-runs/19ac5c15201c4245b03024a38e715d02.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 15.3 | — |
| [2026-12-01T05:05:42.207+00:00](method-runs/40aa94141e9f44ada5b8babaf251b67e.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-12-01T05:05:41.534+00:00](method-runs/625073b77ef84636a77cc6508c754641.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.7 | — |
| [2026-12-01T04:55:07.916+00:00](method-runs/59118a77bf58405698beccbfb03218eb.json) | thomson-11 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.5 | — |
| [2026-12-01T04:55:05.801+00:00](method-runs/27f7a554d5e24c098016b5aadef4ec42.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.9 | — |
| [2026-12-01T04:55:04.892+00:00](method-runs/02929158648c4d6bb1d85c5bd084e139.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.9 | — |
| [2026-12-01T04:55:04.637+00:00](method-runs/b355d0b1c143476ea543f96029f00697.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.3 | — |
| [2026-12-01T04:54:59.064+00:00](method-runs/0cd024400e9d47d88c609911daf17dea.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.3 | — |
| [2026-12-01T04:54:56.951+00:00](method-runs/226533d34d5a41128c5686671a2cc82b.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.1 | — |
| [2026-12-01T04:54:55.533+00:00](method-runs/86ab194958d946d1a679a6e5edad8df0.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.4 | — |
| [2026-12-01T04:54:40.262+00:00](method-runs/f3bdb77747f3494ba0059367bd94deb7.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-12-01T04:54:23.837+00:00](method-runs/63f3eb3a65a340ed8a2ff2b5af224f33.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 16.4 | — |
| [2026-12-01T04:54:23.525+00:00](method-runs/3860183d5606428a9fda93a86f3775fc.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-12-01T04:54:22.811+00:00](method-runs/e93f8e75298e4098a8cad27bfc9cdaae.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.8 | — |
| [2026-12-01T04:43:50.278+00:00](method-runs/7bb925bcc4f742109e7088bbe3f3bad4.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.5 | — |
| [2026-12-01T04:43:45.293+00:00](method-runs/92fc228b722c453a948b4bcb63dad6e9.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 3.5 | — |
| [2026-12-01T04:43:41.508+00:00](method-runs/9b0355561eda44fbbef23019d290d293.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 3.8 | — |
| [2026-12-01T04:43:37.366+00:00](method-runs/a9e7039e0efd4524bf68ea52c8e6d2ff.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.5 | — |
| [2026-12-01T04:43:35.392+00:00](method-runs/783cdc3a20e0412994efd851fe2fcc5d.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.0 | — |
| [2026-12-01T04:43:33.905+00:00](method-runs/afb9796692f54dd0a51dc854b1e46a25.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.5 | — |
| [2026-12-01T04:43:18.599+00:00](method-runs/27abe172e5174bd7be429d98dfd1eb14.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-12-01T04:43:02.000+00:00](method-runs/282565da3e934e29945ff1c6634963bb.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 16.6 | — |
| [2026-12-01T04:43:01.682+00:00](method-runs/1be71c308bfc4ee3a8fe052c6b342b3a.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-12-01T04:43:01.042+00:00](method-runs/a0fa2668de14455a9be61388deeabe93.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.7 | — |
| [2026-12-01T04:32:27.916+00:00](method-runs/8f09a2278b8e44ab83e61fb73612b579.json) | thomson-10 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.3 | — |
| [2026-12-01T04:32:26.157+00:00](method-runs/2ea2d57391e349cdbc60c958f79547be.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.9 | — |
| [2026-12-01T04:32:25.117+00:00](method-runs/2dfc03b9d41b429489c89337a6a83c42.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 1.0 | — |
| [2026-12-01T04:32:24.865+00:00](method-runs/f60e776c73d5478fab9bb90f40a0e82c.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.3 | — |
| [2026-12-01T04:32:19.126+00:00](method-runs/d2f99d248ba74068ac3923d84a49b52b.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.3 | — |
| [2026-12-01T04:32:17.123+00:00](method-runs/6b4a4b14b1984e0d838c76c09aaf23b6.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.0 | — |
| [2026-12-01T04:32:15.686+00:00](method-runs/414958fdd6ea448481121fd7ddd2f1fc.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.4 | — |

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W49](method-trials/v1-2026-W49.json) | 23 vs 6 | 47 | 23 | 6.18 | 0 |
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
