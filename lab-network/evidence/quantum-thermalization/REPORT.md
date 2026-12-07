# Cross-Processor Physical Test of Deep Thermalization and 12-Qubit Entanglement Scaling on Three 156-Qubit Superconducting Quantum Processors

**Executed live:** December 6, 2026 (03:55 UTC) via **Toorus 0.3.0** across **three independent 156-qubit IBM Heron processors** (`ibm_kingston`, `ibm_fez`, `ibm_marrakesh`), using 81 seconds of free Open Plan QPU time (**\$0.00 spent**).

## Headline physical findings

1. **False Haar/Scrooge convergence on noisy quantum hardware:** On 6-qubit chaotic brickwork circuits (1-qubit subsystem $A$, 5-qubit bath $B$), all three independent 156-qubit processors produced projected-ensemble second frame potentials **$F^{(2)} \in [0.3058, 0.3225]$ at depths $d = 6, 8$ — strictly below the pure-state Haar/Scrooge lower bound $F^{(2)}_{\text{Haar}} = 1/3 \approx 0.3333$**, even while the exact noiseless circuit remained above $1/3$ ($0.3536$ at $d=6$, $0.3687$ at $d=8$).
   - **Physical mechanism:** Real hardware noise caused **nearly isotropic Bloch-ball contraction** ($\langle \|r\| \rangle_{\text{debiased}}$ fell from $0.880$–$0.948$ at $d=1$ to $0.773$–$0.830$ at $d=8$), driving $F^{(2)}$ toward the contracted isotropic floor $\frac{1}{4}(1 + r^4/3)$ ($0.280$–$0.290$) rather than pure-state deep thermalization, while bath Porter–Thomas anti-concentration dropped from $0.674$ (ideal) to $0.463$–$0.506$.
   - **No strong $+Z$ $T_1$-relaxation dipole:** Subtracting the exact ideal circuit mean $\langle r_z \rangle_{\text{ideal}}$ left small residual bias at $d=8$ (`+0.0036` on `ibm_kingston`, `-0.0202` on `ibm_fez`, `-0.0737` on `ibm_marrakesh`).
   - **Toorus closed-loop campaign converged in 2 independent processors:** Advancing from `ibm_kingston` (`dcador06hquc73a7bj6g`) to `ibm_fez` (`dcadori47qes73bku3cg`) under `require_fresh_replicate=True` pushed the Bayesian posterior on `H_isotropic_contraction` from $0.333 \to 0.762 \to \mathbf{0.952}$ (crossing the $0.95$ stopping rule), and the held-out third processor `ibm_marrakesh` (`dcados4o36ts73d3vjc0`) independently replicated the same regime.

2. **Genuine 12-qubit entanglement verified on all 3 processors, and live calibration tables systematically overestimate multi-qubit fidelity by 10–19 points:**
   - Using log-depth linear-chain GHZ circuits + Multiple Quantum Coherence (MQC) parity phases, **all three 156-qubit processors beat the genuine 12-partite entanglement witness ($F_{12} > 0.5$) by $>25\sigma$**: `ibm_fez` **$0.738 \pm 0.007$**, `ibm_marrakesh` **$0.700 \pm 0.008$**, `ibm_kingston` **$0.692 \pm 0.008$**.
   - **Zero-free-parameter predictions from live IBM calibration tables (`2Q + readout`) overestimated $N=8,10,12$ fidelity on every processor** (`RMSE = 0.104` on `fez`, `0.110` on `marrakesh`, `0.169` on `kingston`; real per-qubit decay was **2.1×–2.9× higher** than isolated gate + readout error sums).
   - **Out-of-sample (fit ONLY on $N=3,4,6$ → predict unseen $N=8,10,12$):** simple linear-in-$N$ exponential decay $F_N = F_0 e^{-\lambda N}$ beat both live calibration (4×–24× lower RMSE) and correlated quadratic $N^2$ dephasing (2×–18× lower RMSE) on **all three processors**, forecasting 12-qubit fidelity to **0.27% error on `ibm_fez`** (`0.7357` vs `0.7384`) and **0.84% error on `ibm_kingston`** (`0.7007` vs `0.6923`).

---

## Verified IBM Quantum Job IDs and SHA-256 Receipts

| Processor (156q Heron) | GHZ Job ID ($N=3\dots 12$) | Thermalization Job ID ($d=1\dots 8$) | $F_{12}$ (meas ± SE) | $F^{(2)}_{d=8}$ (ideal 0.3687, Haar 0.3333) | $\langle \|r\| \rangle_{d=8}$ | $\Delta r_{z,d=8}$ vs ideal |
|---|---|---|---:|---:|---:|---:|
| **`ibm_kingston`** | `dcadoqq47qes73bku3ag` | `dcador06hquc73a7bj6g` | **0.6923 ± 0.0075** | **0.3225** | 0.7957 | +0.0036 |
| **`ibm_fez`** | `dcadorco36ts73d3vjb0` | `dcadori47qes73bku3cg` | **0.7384 ± 0.0075** | **0.3181** | 0.8295 | -0.0202 |
| **`ibm_marrakesh`** | `dcadorsaia7s73er6v50` | `dcados4o36ts73d3vjc0` | **0.6996 ± 0.0079** | **0.3193** | 0.7728 | -0.0737 |

## Out-of-Sample GHZ Scaling Benchmark (Fit $N \in \{3,4,6\}$ → Predict $N \in \{8,10,12\}$)

| Processor | Live Calib RMSE (0-param) | Quadratic $N^2$ RMSE | Independent Exp $e^{-\lambda N}$ RMSE | Effective $\lambda$ / qubit | Calib (2Q + RO) / qubit | Ratio |
|---|---:|---:|---:|---:|---:|---:|
| `ibm_fez` | 0.1039 | 0.1125 | **0.0063** | 0.0262 | 0.0122 | 2.15× |
| `ibm_kingston` | 0.1695 | 0.0194 | **0.0070** | 0.0295 | 0.0102 | 2.89× |
| `ibm_marrakesh` | 0.1098 | 0.0478 | **0.0258** | 0.0322 | 0.0156 | 2.06× |

## Limits and Scientific Attribution

- **Scope:** Experiment 2 tested one fixed 6-qubit random brickwork circuit seed across five depths on three superconducting processors; generalizing the contraction rate across arbitrary seeds, circuit families, and larger bath sizes requires multi-seed ensemble averaging. The Toorus Bayesian campaign uses illustrative discrete likelihoods (`0.80` / `0.15` / `0.05`) to test the decision-and-stopping loop rather than a full microscopic noise likelihood.
- **Prior work:** Deep thermalization and the projected / Scrooge ensemble follow Choi et al. (*Nature* 2023), Cotler et al. (*PRX Quantum* 2023), Ippoliti & Ho (*PRX Quantum* 2022), and Mark et al. (*PRL* 2024). MQC parity-oscillation GHZ verification follows standard superconducting multipartite entanglement benchmarks (Wei et al. *PRA* 2020; Mooney et al. *J. Phys. Commun.* 2021).

## Deterministic Replay

The packet stores the raw hardware counts (`raw_ibm_kingston.json`, `raw_ibm_fez.json`, `raw_ibm_marrakesh.json`) and live calibration metadata alongside `results.json`. The offline replay checks the hardware count hashes, checks the archived GHZ fidelities and frame potentials through `field_checks.verify`, and reruns the Toorus Bayesian campaign. The replay command records current engine source hashes in `results.json`. The test checks those hashes without rewriting the packet.

```sh
.venv/bin/python lab-network/evidence/quantum-thermalization/replay.py
.venv/bin/pytest lab-network/tests/test_quantum_heron_discovery.py -q
```
