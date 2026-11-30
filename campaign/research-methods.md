# Research methods

Elapsed seconds sum the measured duration of recorded jobs. Input tokens include cached input. Token coverage counts hosted jobs with complete usage divided by hosted jobs observed. The ledger covers the scheduled worker. Interactive sessions and work before instrumentation have unknown cost.

| Problem | Runs | Failed or timed out | Job seconds | Input / output tokens | Token coverage |
|---|---:|---:|---:|---:|---:|
| ARXP-30034 | 3 | 0 | 393.9 | 999,360 / 12,140 | 3/3 |
| PHYS-0001 | 4 | 0 | 635.8 | 1,719,551 / 24,914 | 4/4 |
| PHYS-0002 | 2 | 0 | 319.5 | 785,990 / 8,982 | 2/2 |
| PHYS-0003 | 2 | 0 | 216.2 | 767,769 / 7,862 | 2/2 |
| PHYS-0004 | 1 | 0 | 117.1 | 321,668 / 4,522 | 1/1 |
| PHYS-0006 | 2 | 0 | 230.7 | 679,837 / 8,067 | 2/2 |
| PHYS-0007 | 2 | 0 | 267.2 | 890,064 / 9,446 | 2/2 |
| PHYS-0008 | 1 | 1 | 15.4 | — | — |
| bernasconi-table2 | 198 | 0 | 207.6 | — | — |
| e27-schmidt | 411 | 0 | 740.8 | — | — |
| gagatsos-2026-c1 | 1089 | 0 | 3,044.2 | — | — |
| golay43 | 823 | 206 | 5,086.2 | — | — |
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
| refined-bmv | 421 | 3 | 598.3 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 36 | 0 | 2,467.0 | — | — |
| thomson-10 | 73 | 0 | 32.2 | — | — |
| thomson-11 | 72 | 0 | 29.5 | — | — |
| thomson-13 | 73 | 0 | 29.1 | — | — |
| thomson-14 | 72 | 0 | 34.6 | — | — |
| werner-endpoint | 581 | 0 | 764.0 | 67,096 / 624 | 1/1 |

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
| [2026-11-30T21:24:50.866+00:00](method-runs/1b00a886709742508b1545e144b3d9b2.json) | ARXP-30034 | scout | benchmark-physics-notebook | gpt-6.2-sol / low | completed / prior_resolution | 127.1 | 400,681 / 4,796 |
| [2026-11-30T21:24:45.777+00:00](method-runs/5f7a61f924d941e290dcb88366a02d07.json) | thomson-10 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-30T21:24:44.627+00:00](method-runs/e6ff1751750e4735ad98fcf29193cafe.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T21:24:44.141+00:00](method-runs/76694a886d1447d1a1d13e68e7e07005.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.5 | — |
| [2026-11-30T21:24:43.959+00:00](method-runs/fe9aa0dcd1fc4a9c92b41da32648a617.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.3 | — |
| [2026-11-30T21:24:38.443+00:00](method-runs/8c980595a37b43a7a12e1d0bb48fdc52.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.9 | — |
| [2026-11-30T21:24:36.557+00:00](method-runs/8d6bcbdfe5374ef5972623d756066beb.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.8 | — |
| [2026-11-30T21:24:34.686+00:00](method-runs/a2503e3730d64865987bdb8aed9cc486.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.9 | — |
| [2026-11-30T21:24:22.804+00:00](method-runs/0337dfd0062c4c0e94f4e35e66273e9d.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-30T21:24:11.348+00:00](method-runs/32d60026ee724a038cf4e9fdf1fbdf02.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 11.5 | — |
| [2026-11-30T21:24:11.134+00:00](method-runs/70c3792feebc4b63b62811fb3b3e6290.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T21:24:10.589+00:00](method-runs/bc7cedd30f0e489082fe45ff292fa4f0.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.6 | — |
| [2026-11-30T21:13:31.402+00:00](method-runs/dfc747741b7f4f5c96a6a71d0e5c318a.json) | thomson-13 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.3 | — |
| [2026-11-30T21:13:30.145+00:00](method-runs/e5e2a60af031416fbf13bfc03e653bd5.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.7 | — |
| [2026-11-30T21:13:29.209+00:00](method-runs/929667e99e6543968ac3972f19d8712d.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.9 | — |
| [2026-11-30T21:13:28.982+00:00](method-runs/8184644536b64c1183583033f7b9a56c.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.3 | — |
| [2026-11-30T21:13:25.352+00:00](method-runs/ff1b5f6182134c03af26521d827ed477.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.5 | — |
| [2026-11-30T21:13:23.167+00:00](method-runs/3cfb8713e63643c28692ad53d6c857a6.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.2 | — |
| [2026-11-30T21:13:22.040+00:00](method-runs/b7c63a77c0dc42b1a240749d6a6f906c.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.1 | — |
| [2026-11-30T21:13:12.109+00:00](method-runs/ec2a5684dc7845d49c44404dfc25cf1f.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-30T21:13:01.481+00:00](method-runs/cd2a2b1b9f094c9e8c3b7b48dfc4f26e.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 10.6 | — |
| [2026-11-30T21:13:01.209+00:00](method-runs/891f6d1924da44868f4864b0c751365a.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T21:13:00.566+00:00](method-runs/43150d74d02740bbbeba4163d7776d02.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.7 | — |
| [2026-11-30T21:02:09.288+00:00](method-runs/df8a594ce9154c6b854a879c6768f4ed.json) | thomson-11 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.3 | — |
| [2026-11-30T21:02:07.981+00:00](method-runs/313f4f8c53c547cea4c4de6ba7198bf6.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.5 | — |
| [2026-11-30T21:02:07.469+00:00](method-runs/cc7a77b5d0af4a10b55c7e413bb6628c.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.5 | — |
| [2026-11-30T21:02:07.296+00:00](method-runs/33e6aeb8037543498db0e5ec0f2b71d0.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-11-30T21:02:02.853+00:00](method-runs/ca9adc6f57394144b6bbc3f4d91e9933.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.9 | — |
| [2026-11-30T21:02:00.698+00:00](method-runs/f02ce5bf0cfe4dd3b824567ec28ca2d7.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.1 | — |
| [2026-11-30T21:01:59.313+00:00](method-runs/7b06f4609815472998497e4f83db2b29.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.4 | — |
| [2026-11-30T21:01:46.661+00:00](method-runs/a15e0c45f0564ecc87f123711b55b7de.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-30T21:01:34.126+00:00](method-runs/85762d698fea4325a0e46c54ee0c759c.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 12.5 | — |
| [2026-11-30T21:01:33.836+00:00](method-runs/439c690ad7bd4d98abfebaa41b21b793.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-30T21:01:33.155+00:00](method-runs/48a986f895134bc88c85e51498634b98.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.8 | — |
| [2026-11-30T20:55:56.987+00:00](method-runs/ae993a9c14bf4daeb49c599462cf2bdc.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.5 | — |
| [2026-11-30T20:55:53.733+00:00](method-runs/5f7f1cc996594cf4a4cf5130f1c69bb4.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 1.9 | — |
| [2026-11-30T20:55:51.801+00:00](method-runs/9226d2a2eb9a4b05af4f2601c974a9be.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 2.0 | — |
| [2026-11-30T20:55:49.221+00:00](method-runs/50463fc0d3be4ff9bacb7f16a149dc37.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.5 | — |
| [2026-11-30T20:55:47.548+00:00](method-runs/886af809297943e5861844ef9e25c56a.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.7 | — |
| [2026-11-30T20:55:46.549+00:00](method-runs/a8852b727a0546b0b4fad89d60db06c6.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 0.9 | — |

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W49](method-trials/v1-2026-W49.json) | 23 vs 6 | 47 | 23 | 6.18 | 0 |
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
