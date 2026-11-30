# Research methods

Elapsed seconds sum the measured duration of recorded jobs. Input tokens include cached input. Token coverage counts hosted jobs with complete usage divided by hosted jobs observed. The ledger covers the scheduled worker. Interactive sessions and work before instrumentation have unknown cost.

| Problem | Runs | Failed or timed out | Job seconds | Input / output tokens | Token coverage |
|---|---:|---:|---:|---:|---:|
| ARXP-30034 | 1 | 0 | 139.7 | 321,760 / 2,953 | 1/1 |
| PHYS-0001 | 2 | 0 | 312.2 | 660,967 / 12,797 | 2/2 |
| bernasconi-table2 | 198 | 0 | 207.6 | — | — |
| e27-schmidt | 343 | 0 | 569.9 | — | — |
| gagatsos-2026-c1 | 834 | 0 | 2,394.4 | — | — |
| golay43 | 687 | 206 | 3,559.1 | — | — |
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
| refined-bmv | 353 | 3 | 559.7 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 28 | 0 | 1,384.2 | — | — |
| thomson-10 | 56 | 0 | 24.8 | — | — |
| thomson-11 | 55 | 0 | 20.7 | — | — |
| thomson-13 | 56 | 0 | 24.3 | — | — |
| thomson-14 | 55 | 0 | 30.2 | — | — |
| werner-endpoint | 445 | 0 | 579.6 | 67,096 / 624 | 1/1 |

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
| [2026-11-30T06:55:16.906+00:00](method-runs/549e4a74562942b895300d5eb0b4f263.json) | ARXP-30034 | scout | benchmark-physics-notebook | gpt-6.2-sol / low | completed / shortlist | 139.7 | 321,760 / 2,953 |
| [2026-11-30T06:55:01.408+00:00](method-runs/f047a5ddbe93427f82820e554d544027.json) | thomson-10 | search | sphere_bounds.experiment | — | completed / bound_checked | 1.1 | — |
| [2026-11-30T06:54:59.129+00:00](method-runs/d82e12108beb4b65ac334199b78d1f49.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.9 | — |
| [2026-11-30T06:54:57.913+00:00](method-runs/b167b8bd0595465e9d8a957a70ad44ce.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 1.2 | — |
| [2026-11-30T06:54:56.534+00:00](method-runs/d9e2d0fb4b57443886f8ac20177dcbd3.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 1.4 | — |
| [2026-11-30T06:54:19.780+00:00](method-runs/6d815c4504654c97bc2ede4bbe70b1ec.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 19.6 | — |
| [2026-11-30T06:54:09.633+00:00](method-runs/0e39fff20861432f8f021da43f47372f.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 10.1 | — |
| [2026-11-30T06:53:51.279+00:00](method-runs/3bca57fd14054bdd8ddc9c779798e1e8.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 18.3 | — |
| [2026-11-30T06:51:41.021+00:00](method-runs/08581c18ffe24d9a86bbfdf702516830.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 3.2 | — |
| [2026-11-30T06:49:55.012+00:00](method-runs/59381044997547619b44da68d17decc9.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 106.0 | — |
| [2026-11-30T06:49:54.230+00:00](method-runs/b62abd2d17954ba4bb32bde3bbe051b4.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.7 | — |
| [2026-11-30T06:49:50.484+00:00](method-runs/4506cb88dc7b4ce8aba36d943ecf5c64.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 4.1 | — |
| [2026-11-30T06:37:15.188+00:00](method-runs/fefb5fe224c845998754422d29070cf6.json) | thomson-13 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.6 | — |
| [2026-11-30T06:37:08.397+00:00](method-runs/09c3da8b92e54fb4919ee1c9cb810fdb.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 3.8 | — |
| [2026-11-30T06:37:06.808+00:00](method-runs/36e256d007054fc4ac0df8befebe5eb2.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 1.6 | — |
| [2026-11-30T06:37:06.509+00:00](method-runs/bafff22baaa84e58a7198730aad5f884.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.5 | — |
| [2026-11-30T06:36:55.650+00:00](method-runs/dd9b039955bc42c7b7a830efd30cba22.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 4.1 | — |
| [2026-11-30T06:36:49.053+00:00](method-runs/6e33ed8f51fc45ce9d8a822f192a934b.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 6.5 | — |
| [2026-11-30T06:36:43.981+00:00](method-runs/560744cbd945489599c8881a5d34ba3a.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 5.0 | — |
| [2026-11-30T06:36:12.108+00:00](method-runs/9bc46d426a884ae59b84cbcb51f445fc.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.6 | — |
| [2026-11-30T06:35:49.388+00:00](method-runs/6ad2387e3b6a4526bf6ba781e78934be.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 22.7 | — |
| [2026-11-30T06:35:49.188+00:00](method-runs/da0a5a7429da46068500cb0b426b5768.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T06:35:48.320+00:00](method-runs/6fb15b3bc3a44ef781955f44c7e85f26.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.9 | — |
| [2026-11-30T06:25:00.815+00:00](method-runs/76dd57811d224468a644edfd831d19dd.json) | thomson-11 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.5 | — |
| [2026-11-30T06:24:58.695+00:00](method-runs/1a6695341e2c445b83da57607646d9f7.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 1.0 | — |
| [2026-11-30T06:24:57.572+00:00](method-runs/598c572f27be4effa8f838b5441ac825.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 1.1 | — |
| [2026-11-30T06:24:57.252+00:00](method-runs/4839ea6cce874ceda123b7f011eecfb6.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T06:24:51.366+00:00](method-runs/6f4cdb7cf1444010b5033a59c459338a.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 2.6 | — |
| [2026-11-30T06:24:48.708+00:00](method-runs/bf66a91a300741f8b860233218b98c18.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.6 | — |
| [2026-11-30T06:24:45.946+00:00](method-runs/58ff98d63fec44ac8fdfd1dd0a160fb5.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 2.7 | — |
| [2026-11-30T06:24:27.274+00:00](method-runs/ecce863c6abd4e9fa791bbc449efd666.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T06:24:11.533+00:00](method-runs/bfe2c6e2dae74498b054c1233932caf9.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 15.7 | — |
| [2026-11-30T06:24:11.208+00:00](method-runs/f4d2d44778724f26962f95fb37ede24f.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-30T06:24:10.115+00:00](method-runs/dc2c1cd36f6143b6bbea3f3dc09cbad0.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 1.1 | — |
| [2026-11-30T06:11:35.583+00:00](method-runs/60e1e4ca79a649fea842fbab3faf14ab.json) | support-enumeration | search | continuous.advance_frontier | — | completed / search_receipt | 75.5 | — |
| [2026-11-30T06:11:35.465+00:00](method-runs/65f2ea3973254cb3baeac85aa8bc1c5a.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.1 | — |
| [2026-11-30T06:11:32.257+00:00](method-runs/df8ff8045d9548a59eaed9a5f0cb9f29.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 2.3 | — |
| [2026-11-30T06:11:29.024+00:00](method-runs/66d60f4c2c2342ae821e617eef28eac3.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 3.3 | — |
| [2026-11-30T06:11:26.179+00:00](method-runs/ec1d9ec0b2fc4fe18df3462c32864360.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.9 | — |
| [2026-11-30T06:11:24.605+00:00](method-runs/f68aa9fcb3614c29b72f2afbd72d3383.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.6 | — |

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W49](method-trials/v1-2026-W49.json) | 23 vs 6 | 47 | 23 | 6.18 | 0 |
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
