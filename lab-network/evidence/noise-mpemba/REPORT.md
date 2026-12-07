# Noise-induced reversal of quantum entropy asymmetry

**IBM hardware replay.** Every row below comes from an archived SamplerV2 joint histogram.

The experiment asks whether two preparations trade places when ranked by entropy asymmetry. The one-site witness measures transverse polarization on a common Hilbert space. Independent uniform depolarization multiplies its squared norm by λ². More generally each exact-support component C_S scales by the product of the squared retentions on its sites. This statement concerns the specified channel family.

P1 prepares A = CZ|++⟩ and B = [Ry(π/3)|0⟩]⊗² on each selected pair. Pinching removes coherence between different excitation numbers and retains the 01–10 coherence. The pure graph state's pinched purity is 3/8, giving ΔS₂ = ln(8/3). The exact A−B contrasts (ΔS₂, ΔS₁, C¹) are (+0.20634, +0.17498, −0.37500) at retention 1 and (−0.14674, −0.14028, −0.13500) at retention 3/5.

## Observable and exact channel identity

Write $D\rho$ for the state after pinching in total excitation number. The observables are $\Delta S_2 = \ln[\mathrm{Tr}(\rho^2)/\mathrm{Tr}((D\rho)^2)]$ and $\Delta S_1 = S(D\rho) - S(\rho)$. Define $C_S = 2^{-n} \sum |\mathrm{Tr}[P(\rho - D\rho)]|^2$, summing over Pauli words whose nonidentity sites are exactly $S$. $C^{(k)}$ is the sum of $C_S$ over supports of size $k$.

A common Z rotation mixes X and Y on an occupied site and preserves each exact support. Averaging those rotations gives D, so pinching commutes with projection onto each support. Product depolarization multiplies every coefficient on support S by the same product of local retentions. Squaring gives the scaling law above. At common positive uniform retention the sign of a strict A−B gap in $C^{(k)}$ is preserved. Unequal rates can change the ordering of a sum across different supports.

## Endpoint estimates

Entries give A minus B ± one whole-shot bootstrap standard error. Entropies use natural logarithms. The final column gives the smallest signed entropy margin divided by its sampling SE at that endpoint.

| Processor | Protocol | Endpoint | ΔS₂ | ΔS₁ | C¹ | Margin/SE |
|---|---|---|---:|---:|---:|---:|
| ibm_fez | P1 | early | +0.2026 ± 0.0058 | +0.0986 ± 0.0093 | -0.3357 ± 0.0013 | 10.6 |
| ibm_fez | P1 | late | -0.1607 ± 0.0036 | -0.1389 ± 0.0022 | -0.1192 ± 0.00068 | 44.3 |
| ibm_fez | P2 | early | +0.2798 ± 0.0081 | +0.2505 ± 0.013 | -0.1143 ± 0.00038 | 18.7 |
| ibm_fez | P2 | late | -0.0609 ± 0.0066 | -0.0412 ± 0.0035 | -0.0182 ± 0.00052 | 9.2 |
| ibm_kingston | P1 | early | +0.2075 ± 0.0056 | +0.1371 ± 0.011 | -0.3449 ± 0.0015 | 12.6 |
| ibm_kingston | P1 | late | -0.1426 ± 0.0035 | -0.1329 ± 0.0023 | -0.1255 ± 0.00072 | 41.2 |
| ibm_kingston | P2 | early | +0.3443 ± 0.0072 | +0.3682 ± 0.013 | -0.1057 ± 0.00047 | 29.0 |
| ibm_kingston | P2 | late | -0.1061 ± 0.0036 | -0.0590 ± 0.0021 | -0.0154 ± 0.00045 | 28.3 |
| ibm_marrakesh | P1 | early | +0.1826 ± 0.0059 | +0.0627 ± 0.01 | -0.3383 ± 0.0014 | 6.2 |
| ibm_marrakesh | P1 | late | -0.1640 ± 0.0038 | -0.1460 ± 0.0024 | -0.1221 ± 0.00077 | 42.8 |
| ibm_marrakesh | P2 | early | +0.2890 ± 0.0082 | +0.2883 ± 0.015 | -0.1129 ± 0.00041 | 19.5 |
| ibm_marrakesh | P2 | late | -0.1444 ± 0.0065 | -0.0948 ± 0.0038 | -0.0284 ± 0.00067 | 22.3 |

## Diagnostic and decisions

- ibm_fez gave bare-X plus fractions 0.513 early, 0.490 late and 0.956 with an extra CZ. The coherent-foil check passed. The endpoint gate passed for P1, P2.
- ibm_kingston gave bare-X plus fractions 0.509 early, 0.481 late and 0.981 with an extra CZ. The coherent-foil check passed. The endpoint gate passed for P1, P2.
- ibm_marrakesh gave bare-X plus fractions 0.505 early, 0.497 late and 0.966 with an extra CZ. The coherent-foil check passed. The endpoint gate passed for P1, P2.

P1 compares A and B on identical pairs. Compact mode samples physical Pauli gates with probabilities (0.7, 0.1, 0.1, 0.1) per site. Randomization is stratified across copies. When the copy count is a multiple of 25, the ensemble realizes the exact joint distribution of measurement flips in its assigned basis for identical preparations. A fixed physical pair receives one mask per setting. Enumerated mode applies all 16 masks to every pair at every late setting with exact product weights. Both modes include the actual preparation, pulses and readout in a live result.

P2 compares the graph-pair marginal tensored with I/2 and the spectator marginal tensored with I/4. The logical echo is identity, while the spectator is stored in a rotated basis. A residual extra CZ converts the ideal graph to |++⟩. At late times the foil predicts bare-X plus probability 1 and a fully dephased pair predicts 1/2. The control requires early and late upper bounds below 0.75 and a prepared foil lower bound above 0.75. The bounds use independent physical shots and a one-sided Hoeffding correction over three controls per processor.

For each setting the estimator resamples whole measured strings, preserving pair–spectator and cross-register correlations. It averages Pauli coefficients with equal register weight, projects each linear estimate onto the positive trace-one simplex, then computes entropies. The JSON includes analytic delta-method SEs from the joint shot covariance, bootstrap bias, pointwise percentile intervals and the spread of individual-register contrasts. A projection kink can make a first-order SE undefined. The register SD includes finite-shot and mask variation. Bootstrap SEs condition on the calibration and realized masks. Signal/SE is a precision diagnostic. Drift, SPAM, projection bias and mask-by-site interactions can affect the signs. The endpoint gates use point signs and the separate foil criterion. The JSON also gives the P1 residual C_S(late) − (3/5)²ˡ C_S(early) for each state, with l the size of S. A joint histogram retains within-shot correlations but loses the chronological shot order.

The live endpoint pattern is a finite observation on these marginals. Attributing the echo result to a specific noise mechanism would require independent controls for calibration drift and readout. Thermal relaxation, priority and an independently reviewed discovery certificate remain open.

## Acquisition and replay

The compact design uses 36 same-site circuits at 512 shots and 27 echo or diagnostic circuits at 160 shots on each processor. Fez and Marrakesh use 120 echo cycles and θ = π/2. Kingston uses 240 cycles and θ = 1.35. Each cycle sandwiches two native CZ gates between identical three-site Pauli frames, for 240–480 native CZ gates per pair in the echo alone. The spectator needs no connecting edge.

The runner estimates each circuit from its compiled target duration plus the larger of the configured repetition delay and the historical 27 s per 30,720 shots allowance. Each batch uses a single shot count and adds 1.5 seconds to the estimate. Each job has an execution cap of at most 28 seconds. `JOB_LIMIT=60` bounds the sum of estimates and the sum of job caps per processor. `TOTAL_LIMIT=180` bounds the total estimate across all three processors. Before submission the runner also checks that Open Plan usage so far plus the remaining job caps stays within 180 seconds and that the remaining free quota covers those caps.

For hardware acquisition, use `--live --out RUN` on the runner. Adding `--channel-design enumerated` selects exhaustive same-site injection (306 P1 circuits, 400 weighted late shots per state and basis). The runner selects an Open Plan instance and saves each job ID before waiting. Use `--collect RUN/raw_BACKEND.json` to retrieve a submitted job after an interruption. Each live archive contains ordered PUB indices, calibration properties, compressed QPY bodies and readouts, and full classical-register counts. Decode each circuit by prepending its named body to its readout. Use `replay.py --raw-dir RUN --out RUN` to regenerate the hardware table. Synthetic input files can be regenerated and retained with `--synthetic --keep-synthetic-raw`.

From the repository root run

```sh
.venv/bin/python lab-network/evidence/noise-mpemba/run_live_mpemba_heron.py --dry-run
.venv/bin/python lab-network/evidence/noise-mpemba/replay.py
```

The analysis used 1000 bootstrap replicates per setting. Toorus 0.3.0 selected bare X and returned HTTP 200. 45 of 45 field checks passed on caller-supplied numbers. The input hashes, source hashes, receipts and per-register estimates are in [results.json](results.json).

### IBM acquisition records

- ibm_fez used compact injection, 63 circuits and 22752 shots in IBM jobs dcb3ivsaia7s73esbin0, dcb3j3so36ts73d542a0.
- ibm_kingston used compact injection, 63 circuits and 22752 shots in IBM jobs dcb3j7caia7s73esbjbg, dcb3jbo6hquc73a8gimg.
- ibm_marrakesh used compact injection, 63 circuits and 22752 shots in IBM jobs dcb3jgkaia7s73esbk10, dcb3k7q47qes73bm3js0.

## Related work

- Ares, Murciano and Calabrese introduced entanglement asymmetry as a measure of symmetry breaking and used it to exhibit a quantum Mpemba reversal. [Nature Communications 14, 2036 (2023)](https://doi.org/10.1038/s41467-023-37747-8)
- Zhao and Hou showed how random telegraph noise can induce or suppress a quantum Mpemba effect by changing relaxation modes in open systems. [Communications Physics 9, 192 (2026)](https://doi.org/10.1038/s42005-026-02645-0)
