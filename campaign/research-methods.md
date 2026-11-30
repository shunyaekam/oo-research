# Research methods

Elapsed seconds sum the measured duration of recorded jobs. Input tokens include cached input. Token coverage counts hosted jobs with complete usage divided by hosted jobs observed. The ledger covers the scheduled worker. Interactive sessions and work before instrumentation have unknown cost.

| Problem | Runs | Failed or timed out | Job seconds | Input / output tokens | Token coverage |
|---|---:|---:|---:|---:|---:|
| ARXP-30034 | 2 | 0 | 266.8 | 598,679 / 7,344 | 2/2 |
| PHYS-0001 | 3 | 0 | 503.6 | 1,293,036 / 19,614 | 3/3 |
| PHYS-0002 | 2 | 0 | 319.5 | 785,990 / 8,982 | 2/2 |
| PHYS-0003 | 2 | 0 | 216.2 | 767,769 / 7,862 | 2/2 |
| PHYS-0004 | 1 | 0 | 117.1 | 321,668 / 4,522 | 1/1 |
| PHYS-0006 | 2 | 0 | 230.7 | 679,837 / 8,067 | 2/2 |
| bernasconi-table2 | 198 | 0 | 207.6 | — | — |
| e27-schmidt | 389 | 0 | 689.5 | — | — |
| gagatsos-2026-c1 | 1006 | 0 | 2,910.3 | — | — |
| golay43 | 779 | 206 | 4,825.4 | — | — |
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
| refined-bmv | 399 | 3 | 592.8 | 727,597 / 9,879 | 7/10 |
| support-enumeration | 34 | 0 | 2,248.5 | — | — |
| thomson-10 | 67 | 0 | 30.9 | — | — |
| thomson-11 | 67 | 0 | 27.9 | — | — |
| thomson-13 | 67 | 0 | 27.8 | — | — |
| thomson-14 | 67 | 0 | 33.3 | — | — |
| werner-endpoint | 537 | 0 | 727.8 | 67,096 / 624 | 1/1 |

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
| [2026-11-30T17:04:08.689+00:00](method-runs/107cf709aca2470788a33c898f9d533a.json) | PHYS-0001 | scout | benchmark-physics-notebook | gpt-6.2-sol / low | completed / shortlist | 191.3 | 632,069 / 6,817 |
| [2026-11-30T17:03:40.928+00:00](method-runs/fda934102e414d6a9e6aecfb5b4bfa2e.json) | thomson-11 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-30T17:03:39.812+00:00](method-runs/b18496779bf440e7bd52deb451f75c6b.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T17:03:39.382+00:00](method-runs/d3a6ac70c43f4a23b098bb5119656628.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T17:03:39.224+00:00](method-runs/ed5957e217e14ba7818a70206792efd5.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-11-30T17:03:35.516+00:00](method-runs/5630ba0c15db47159a36b625a3293b26.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.5 | — |
| [2026-11-30T17:03:31.877+00:00](method-runs/eda8daebc6e84723bd5851d1efd9a30d.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 3.6 | — |
| [2026-11-30T17:03:29.761+00:00](method-runs/b19f99835131432f88b781224a151a16.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 2.1 | — |
| [2026-11-30T17:03:19.383+00:00](method-runs/a244949435754592ab9235799e912ea6.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T17:03:08.343+00:00](method-runs/59bae1a121744933882d1a4c2269d03d.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 11.0 | — |
| [2026-11-30T17:03:08.138+00:00](method-runs/99e84deb5ca345f6a69a8e6aeafc00e0.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T17:03:07.407+00:00](method-runs/4b0a673e521f46c6a9638c2253567e7d.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.8 | — |
| [2026-11-30T16:50:54.219+00:00](method-runs/31e442f9bc01485295922331c1858022.json) | support-enumeration | search | continuous.advance_frontier | — | completed / search_receipt | 97.3 | — |
| [2026-11-30T16:50:53.984+00:00](method-runs/0f1227c16a8942c190a5e3906b1a345b.json) | thomson-14 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-30T16:50:50.590+00:00](method-runs/e53e9e64ad14449895328ef3db3898a9.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 1.8 | — |
| [2026-11-30T16:50:48.894+00:00](method-runs/7772662c81724711bc9007455e13a7ae.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 1.8 | — |
| [2026-11-30T16:50:45.768+00:00](method-runs/5846382796694e57ba73bba6fdb3414b.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.9 | — |
| [2026-11-30T16:50:39.925+00:00](method-runs/9d7f9be8193847c492013efd38002c9c.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 5.8 | — |
| [2026-11-30T16:50:38.814+00:00](method-runs/c6d97215730242fb8213bc827ff04b61.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.1 | — |
| [2026-11-30T16:50:28.098+00:00](method-runs/73f8dccb21684c3498c00ef0a5bcc62f.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.3 | — |
| [2026-11-30T16:50:16.804+00:00](method-runs/6097b687ec8c435db0e90d1bc23beaa1.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 11.3 | — |
| [2026-11-30T16:50:16.643+00:00](method-runs/10da64c054ce4f85a196a295b4ccb007.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T16:50:15.956+00:00](method-runs/4d843793b99847cf9a14ec19a00ee080.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 0.7 | — |
| [2026-11-30T16:38:49.871+00:00](method-runs/4b63fe6c9b294ce5b7924cd3ab993f6c.json) | thomson-10 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.3 | — |
| [2026-11-30T16:38:48.600+00:00](method-runs/54c6dde44e084a3c8b8712b12459ca43.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T16:38:48.181+00:00](method-runs/f4eeeca482284941b6245b6a06fe6626.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T16:38:48.039+00:00](method-runs/d4a8f606536344ea871a3ff2c6e726ec.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-11-30T16:38:43.759+00:00](method-runs/9e041d800dd648a09dc16d1fc1e369c5.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.3 | — |
| [2026-11-30T16:38:42.374+00:00](method-runs/4237d8845f49453587fbae5798685020.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 1.4 | — |
| [2026-11-30T16:38:41.186+00:00](method-runs/2491d8b301e54f409558eac9c1ee1d5b.json) | gagatsos-2026-c1 | search | excited_pairs.py | — | completed / no_new_receipt | 1.2 | — |
| [2026-11-30T16:38:29.426+00:00](method-runs/776c6a06303948c98efc88ad8959154b.json) | refined-bmv | search | checks/bmv_search.py | — | completed / no_new_receipt | 0.2 | — |
| [2026-11-30T16:38:18.996+00:00](method-runs/9afae99286964bb990788faba858910c.json) | golay43 | search | checks/golay/advance.py | — | completed / search_receipt | 10.4 | — |
| [2026-11-30T16:38:18.832+00:00](method-runs/cafe6ec0300a4a5694c53b2161e1bcaf.json) | golay43 | search | checks/golay43.py | — | completed / no_new_receipt | 0.1 | — |
| [2026-11-30T16:38:17.940+00:00](method-runs/5e337044024346a2939f20f5e2182f52.json) | e27-schmidt | search | checks/schmidt7/pair_search.py | — | completed / search_receipt | 1.0 | — |
| [2026-11-30T16:26:56.027+00:00](method-runs/436a019797c34aa8972d18dd84754d37.json) | thomson-13 | search | sphere_bounds.experiment | — | completed / bound_checked | 0.2 | — |
| [2026-11-30T16:26:55.016+00:00](method-runs/d2ce331db29d4907a0c2568c071e781e.json) | werner-endpoint | search | complex_search.search-5-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T16:26:54.600+00:00](method-runs/9238c590e787498fb13fe8fca48184e6.json) | werner-endpoint | search | complex_search.search-4-copies | — | completed / bounded_result | 0.4 | — |
| [2026-11-30T16:26:54.467+00:00](method-runs/b6febf20fe1b40ac93d5d37ba67c25ad.json) | gagatsos-2026-c1 | search | wigner_search.search | — | completed / bounded_result | 0.2 | — |
| [2026-11-30T16:26:49.470+00:00](method-runs/1904a6947b4b4d08b35e2bef05529f13.json) | gagatsos-2026-c1 | search | coherent_band_search.py | — | completed / search_receipt | 1.9 | — |
| [2026-11-30T16:26:47.444+00:00](method-runs/8cf7c2d48da7426490454649a5949e30.json) | gagatsos-2026-c1 | search | three_level_search.py | — | completed / search_receipt | 2.0 | — |

## Search policy experiments

Each Golay policy constructs 24 circuits, split between 12 development seeds and 12 fresh evaluation seeds. Both policies receive the same seeds and the same number of pivot choices. Two signed stabilizer checks validate every circuit. The challenger advances inside this experiment only if it saves at least one gate on average, wins more pairs than it loses, and matches or improves the best gate count on each split. The physical target is at most 43 CNOTs.

| Week | Tree depths compared | Best CNOTs | Next tree depth | Seconds | Model tokens |
|---|---|---:|---:|---:|---:|
| [2026-W49](method-trials/v1-2026-W49.json) | 23 vs 6 | 47 | 23 | 6.18 | 0 |
| [2026-W48](method-trials/v1-2026-W48.json) | 23 vs 12 | 47 | 23 | 3.22 | 0 |
