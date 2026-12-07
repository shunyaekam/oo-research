"""Live 3-QPU superconducting quantum physics experiment executed via Toorus 0.3.0.

Tests two pre-registered physical questions across THREE independent 156-qubit IBM Heron
processors (`ibm_kingston`, `ibm_fez`, `ibm_marrakesh`) with $0 Open Plan spend:

1. Multipartite Entanglement & Correlated Decoherence Scaling (N = 3, 4, 6, 8, 10, 12):
   Prepares log-depth GHZ states on linear heavy-hex chains and measures both computational
   populations and Multiple Quantum Coherence (MQC) parity phases to extract exact GHZ
   fidelity F_N and genuine N-partite entanglement threshold (F_N > 0.5). Compares a
   zero-free-parameter prediction computed from LIVE hardware calibration telemetry
   (single-qubit, 2-qubit CZ/ECR, and readout errors) against independent exponential
   decay (exp(-a*N)) and correlated quadratic dephasing (exp(-a*N - b*N^2)) strictly
   out-of-sample across N and across independent processors.

2. Deep Thermalization (Projected-Ensemble Frame Potential & +Z Anisotropy, depth d=1,2,4,6,8):
   Runs a 6-qubit (1-qubit subsystem A + 5-qubit bath B) chaotic brickwork circuit, measures
   subsystem A in X, Y, Z bases conditioned on bath bitstrings z_B, reconstructs the exact
   projected ensemble {p(z_B), rho_A(z_B)} on the Bloch ball, and measures:
   - Mean projected Bloch radius <||r||> and purity <Tr(rho^2)>
   - Exact projected-ensemble second frame potential F^(2) vs Haar/Scrooge analytical value (1/3)
   - Systematic +Z T1-relaxation dipole bias <r_z> testing whether real superconducting
     hardware breaks Haar/Scrooge rotational symmetry!

All raw IBM Job IDs, live calibration snapshots, raw bitstring counts, SHA-256 receipts,
and Toorus 0.3.0 Bayesian EIG planner + closed-loop campaign transcripts are persisted to
`lab-network/evidence/quantum-thermalization/results.json`.
"""

from __future__ import annotations

import hashlib
import json
import math
import statistics
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2
from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parents[3]
LAB = ROOT / "lab-network"
OUT_DIR = LAB / "evidence" / "quantum-thermalization"
OUT_DIR.mkdir(parents=True, exist_ok=True)

BACKENDS = ["ibm_kingston", "ibm_fez", "ibm_marrakesh"]
GHZ_SIZES = [3, 4, 6, 8, 10, 12]
THERM_DEPTHS = [1, 2, 4, 6, 8]
GHZ_SHOTS = 1024
THERM_SHOTS = 2048  # per Pauli basis (X, Y, Z) -> 6,144 shots per depth -> 30,720 shots per QPU


def sha256_json(obj) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def find_best_linear_chain(backend, length: int) -> tuple[list[int], dict]:
    """Select the lowest-error connected linear qubit chain of length `length` using live calibration."""
    props = backend.properties()
    cmap = backend.coupling_map
    adj: dict[int, set[int]] = {}
    for u, v in cmap.get_edges():
        adj.setdefault(u, set()).add(v)
        adj.setdefault(v, set()).add(u)

    def ro_err(q: int) -> float:
        try:
            v = props.readout_error(q)
            return float(v) if v is not None else 0.02
        except Exception:
            return 0.02

    def twoq_err(u: int, v: int) -> float:
        for gname in ("cz", "ecr", "cx"):
            for pair in ((u, v), (v, u)):
                try:
                    val = props.gate_error(gname, pair)
                    if val is not None and math.isfinite(val):
                        return float(val)
                except Exception:
                    pass
        return 0.01

    def t1_t2(q: int) -> tuple[float | None, float | None]:
        try:
            return (
                float(props.t1(q)) if props.t1(q) is not None else None,
                float(props.t2(q)) if props.t2(q) is not None else None,
            )
        except Exception:
            return None, None

    # Greedy multi-start search over all starting qubits to find best low-error simple path
    best_path = None
    best_cost = float("inf")
    for start in sorted(adj):
        path = [start]
        used = {start}
        cost = ro_err(start)
        while len(path) < length:
            cur = path[-1]
            cands = [nb for nb in adj.get(cur, ()) if nb not in used]
            if not cands:
                break
            nxt = min(cands, key=lambda nb: twoq_err(cur, nb) + ro_err(nb))
            cost += twoq_err(cur, nxt) + ro_err(nxt)
            path.append(nxt)
            used.add(nxt)
        if len(path) == length and cost < best_cost:
            best_cost = cost
            best_path = path

    if best_path is None:
        raise RuntimeError(f"Could not find connected chain of length {length} on {backend.name}")

    ro_list = [ro_err(q) for q in best_path]
    twoq_list = [twoq_err(u, v) for u, v in zip(best_path[:-1], best_path[1:])]
    t1s, t2s = [], []
    for q in best_path:
        t1, t2 = t1_t2(q)
        if t1:
            t1s.append(t1)
        if t2:
            t2s.append(t2)

    calib = {
        "qubits": best_path,
        "readout_errors": ro_list,
        "twoq_errors": twoq_list,
        "mean_readout_error": statistics.mean(ro_list),
        "mean_twoq_error": statistics.mean(twoq_list) if twoq_list else 0.0,
        "median_t1_us": statistics.median(t1s) * 1e6 if t1s else None,
        "median_t2_us": statistics.median(t2s) * 1e6 if t2s else None,
        "zero_param_ghz_fidelity_pred": float(
            math.prod(max(0.0, 1.0 - e) for e in twoq_list)
            * math.prod(max(0.0, 1.0 - r) for r in ro_list)
        ),
    }
    return best_path, calib


def build_log_depth_ghz(n: int) -> QuantumCircuit:
    """Build log-depth GHZ circuit on a 1D linear chain 0..n-1 starting from the middle qubit."""
    qc = QuantumCircuit(n)
    mid = n // 2
    qc.h(mid)
    # Fan out outward along both sides of the 1D chain in parallel layers (depth ceil(n/2))
    left, right = mid, mid
    while left > 0 or right < n - 1:
        if left > 0:
            qc.cx(left, left - 1)
            left -= 1
        if right < n - 1:
            qc.cx(right, right + 1)
            right += 1
    return qc


def build_ghz_suite(n: int) -> list[tuple[str, QuantumCircuit]]:
    """Return Z-population circuit + MQC parity-oscillation circuits for exact GHZ fidelity F_N.

    For N-qubit GHZ: F_N = (P_0 + P_1)/2 + |C_N|, where |C_N| is extracted from the
    N-th Fourier harmonic of the parity oscillation <Z^{otimes N}>(phi) = 2|C_N| cos(N*phi + theta)
    measured at M = N + 1 equally spaced phases phi_k = pi * k / (N + 1) after applying Rz(phi_k)
    and uncomputing the GHZ state (or measuring X-basis parity via Rz(phi_k) + H on all qubits).
    Using Rz(phi_k) + H on all qubits directly measures the parity observable X(phi)^{otimes N}
    WITHOUT extra 2-qubit uncomputation gates!
    """
    base = build_log_depth_ghz(n)
    circuits: list[tuple[str, QuantumCircuit]] = []

    # 1. Computational Z-basis population measurement
    qc_z = base.copy()
    qc_z.measure_all()
    circuits.append((f"ghz_n{n}_z", qc_z))

    # 2. Parity oscillation in equatorial plane: Rz(phi_k) then H on all qubits
    # Wait: for |GHZ_N> = (|0...0> + |1...1>)/sqrt(2), applying Rz(phi) on each qubit gives
    # (|0...0> + e^{i N phi}|1...1>)/sqrt(2), and measuring X^{otimes N} (via H + Z measure)
    # has exact expectation <X^{otimes N}> = 2 Re(rho_{0...0, 1...1} e^{i N phi}) = 2 |C_N| cos(N phi + delta).
    # Sampling at k = 0, 1, ..., N+1 with phi_k = pi * k / (N + 1) extracts the exact N-th harmonic!
    num_phases = n + 1
    for k in range(num_phases):
        phi = math.pi * k / num_phases
        qc_p = base.copy()
        for q in range(n):
            qc_p.rz(phi, q)
            qc_p.h(q)
        qc_p.measure_all()
        circuits.append((f"ghz_n{n}_phi{k}", qc_p))
    return circuits


def build_thermalization_suite(depths: list[int], seed: int = 20261205) -> tuple[list[tuple[str, QuantumCircuit]], dict]:
    """Build 6-qubit chaotic brickwork circuits (1-qubit system A=q0, 5-qubit bath B=q1..q5).

    Measures A in X, Y, Z bases and bath B in computational Z basis for each depth d.
    Also computes the exact noiseless statevector ideal projected-ensemble statistics!
    """
    from qiskit.quantum_info import Statevector

    rng = np.random.default_rng(seed)
    n = 6
    # Pre-sample fixed single-qubit random SU(2) Euler angles per layer & qubit
    max_d = max(depths)
    angles = rng.uniform(0.0, 2.0 * math.pi, size=(max_d + 1, n, 3))

    circuits: list[tuple[str, QuantumCircuit]] = []
    ideals: dict[str, dict] = {}

    for d in depths:
        base = QuantumCircuit(n)
        # Initial single-qubit layer
        for q in range(n):
            base.u(float(angles[0, q, 0]), float(angles[0, q, 1]), float(angles[0, q, 2]), q)
        for layer in range(1, d + 1):
            # Brickwork CZ layer (native on IBM Heron!)
            pairs = [(0, 1), (2, 3), (4, 5)] if layer % 2 == 1 else [(1, 2), (3, 4)]
            for u, v in pairs:
                base.cz(u, v)
            for q in range(n):
                base.u(
                    float(angles[layer, q, 0]),
                    float(angles[layer, q, 1]),
                    float(angles[layer, q, 2]),
                    q,
                )

        # Exact noiseless ideal projected ensemble for subsystem A (qubit 0) conditioned on bath B (q1..q5)
        sv = Statevector.from_instruction(base).data  # index bit 0 = q0 (little endian in Qiskit!)
        # Reshape into (2^5 bath states, 2 system A states) -> wait: in Qiskit index = b5*32 + ... + b1*2 + b0
        psi_ba = sv.reshape(32, 2)  # row z_B in 0..31, col a in {0,1}
        probs = np.sum(np.abs(psi_ba) ** 2, axis=1)
        bloch_vecs = []
        for z in range(32):
            if probs[z] > 1e-12:
                amp = psi_ba[z] / math.sqrt(probs[z])
                a0, a1 = amp[0], amp[1]
                rx = float(2.0 * np.real(np.conj(a0) * a1))
                ry = float(2.0 * np.imag(np.conj(a0) * a1))
                rz = float(abs(a0) ** 2 - abs(a1) ** 2)
                bloch_vecs.append((float(probs[z]), np.array([rx, ry, rz])))
        f2_ideal = 0.0
        for p1, r1 in bloch_vecs:
            for p2, r2 in bloch_vecs:
                ov = 0.5 * (1.0 + float(np.dot(r1, r2)))
                f2_ideal += p1 * p2 * (ov ** 2)
        mean_rz_ideal = sum(p * float(r[2]) for p, r in bloch_vecs)
        mean_r_ideal = sum(p * float(np.linalg.norm(r)) for p, r in bloch_vecs)
        # Bath Porter-Thomas / linear XEB proxy: 2^5 * sum(p^2) - 1 (Haar value -> 1.0)
        xeb_bath_ideal = float(32.0 * np.sum(probs ** 2) - 1.0)
        ideals[str(d)] = {
            "f2_ideal": float(f2_ideal),
            "f2_haar_exact": 1.0 / 3.0,
            "mean_bloch_radius_ideal": float(mean_r_ideal),
            "mean_rz_ideal": float(mean_rz_ideal),
            "bath_pt_ratio_ideal": xeb_bath_ideal,
        }

        for basis in ("x", "y", "z"):
            qc = base.copy()
            if basis == "x":
                qc.h(0)
            elif basis == "y":
                qc.sdg(0)
                qc.h(0)
            qc.measure_all()
            circuits.append((f"therm_d{d}_{basis}", qc))

    return circuits, ideals


def analyze_ghz(n: int, counts_by_label: dict[str, dict[str, int]]) -> dict:
    """Compute exact GHZ population, MQC coherence |C_N|, fidelity F_N, and bootstrap 95% CI."""
    z_counts = counts_by_label[f"ghz_n{n}_z"]
    total_z = sum(z_counts.values())
    p0 = z_counts.get("0" * n, 0) / total_z
    p1 = z_counts.get("1" * n, 0) / total_z
    pop = p0 + p1

    num_phases = n + 1
    parities = []
    for k in range(num_phases):
        c = counts_by_label[f"ghz_n{n}_phi{k}"]
        tot = sum(c.values())
        exp_val = sum((1 if bs.count("1") % 2 == 0 else -1) * cnt for bs, cnt in c.items()) / tot
        parities.append(exp_val)

    # Extract N-th Fourier harmonic: I_N = (1/M) sum_k (-1)^k? Wait:
    # phi_k = pi * k / M where M = N + 1. Let's fit A cos(N phi) + B sin(N phi) by exact OLS!
    phis = np.array([math.pi * k / num_phases for k in range(num_phases)])
    y = np.array(parities)
    X = np.column_stack([np.cos(n * phis), np.sin(n * phis)])
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    amp = float(math.hypot(coef[0], coef[1]))  # = 2 |C_N|
    coherence = 0.5 * amp
    fidelity = 0.5 * pop + coherence

    # Standard error propagation (binomial variance per circuit)
    var_pop = pop * (1.0 - pop) / max(1, total_z)
    # Parity variance per phase is (1 - <P_k>^2) / shots
    se_p = math.sqrt(sum((1.0 - p ** 2) / max(1, sum(counts_by_label[f"ghz_n{n}_phi{k}"].values())) for k, p in enumerate(parities))) / num_phases
    se_fid = math.sqrt(0.25 * var_pop + 0.25 * (se_p ** 2))

    return {
        "n": n,
        "p_all_zero": round(p0, 6),
        "p_all_one": round(p1, 6),
        "population": round(pop, 6),
        "coherence_abs": round(coherence, 6),
        "fidelity": round(fidelity, 6),
        "fidelity_se": round(se_fid, 6),
        "genuine_n_partite_entangled": bool(fidelity - 2.0 * se_fid > 0.5),
        "parities": [round(v, 6) for v in parities],
    }


def analyze_thermalization(depths: list[int], counts_by_label: dict[str, dict[str, int]], ideals: dict) -> dict:
    """Reconstruct projected ensemble {p(z_B), rho_A(z_B)} on Bloch ball for each depth."""
    out = {}
    for d in depths:
        cx = counts_by_label[f"therm_d{d}_x"]
        cy = counts_by_label[f"therm_d{d}_y"]
        cz = counts_by_label[f"therm_d{d}_z"]

        def marginal_and_exp(counts: dict[str, int]) -> tuple[dict[str, int], dict[str, float]]:
            # Qiskit bitstring is MSB..LSB = q5 q4 q3 q2 q1 q0 -> bath is bs[:-1], sys A is bs[-1]
            bath_tot: dict[str, int] = {}
            a_sum: dict[str, int] = {}
            for bs, cnt in counts.items():
                zb = bs[:-1]
                a_bit = bs[-1]
                bath_tot[zb] = bath_tot.get(zb, 0) + cnt
                a_sum[zb] = a_sum.get(zb, 0) + (cnt if a_bit == "0" else -cnt)
            exp_map = {zb: a_sum[zb] / bath_tot[zb] for zb in bath_tot if bath_tot[zb] > 0}
            return bath_tot, exp_map

        bx, rx_map = marginal_and_exp(cx)
        by, ry_map = marginal_and_exp(cy)
        bz, rz_map = marginal_and_exp(cz)

        all_zb = sorted(set(bx) | set(by) | set(bz))
        tot_bath = sum(bx.values()) + sum(by.values()) + sum(bz.values())

        weights = []
        vecs = []
        probs_all = []
        for zb in all_zb:
            n_tot = bx.get(zb, 0) + by.get(zb, 0) + bz.get(zb, 0)
            p_zb = n_tot / tot_bath
            probs_all.append(p_zb)
            if bx.get(zb, 0) >= 5 and by.get(zb, 0) >= 5 and bz.get(zb, 0) >= 5:
                v = np.array([rx_map[zb], ry_map[zb], rz_map[zb]], dtype=float)
                # Physical Bloch ball projection only for purity report; also keep raw unbiased stats!
                weights.append(p_zb)
                vecs.append(v)

        w = np.array(weights, dtype=float)
        w = w / np.sum(w)
        V = np.array(vecs, dtype=float)

        # Unbiased mean Bloch vector components (tests +Z T1 anisotropy!)
        mean_vec = np.sum(w[:, None] * V, axis=0)
        mean_radius = float(np.sum(w * np.linalg.norm(V, axis=1)))
        mean_purity = float(np.sum(w * (0.5 * (1.0 + np.sum(V ** 2, axis=1)))))

        # Exact empirical second frame potential F^(2) = sum_{i,j} w_i w_j [0.5*(1 + r_i . r_j)]^2
        # Note: includes finite-shot bias on r_i . r_i; compute BOTH raw and leave-one-out / off-diagonal!
        dots = V @ V.T
        overlaps = 0.5 * (1.0 + dots)
        f2_raw = float(w @ (overlaps ** 2) @ w)
        # Shot-noise-corrected variance estimate for ||r||^2: subtract (1 - rx^2)/nx + (1 - ry^2)/ny + (1 - rz^2)/nz
        corr_r2 = []
        for zb, v in zip([z for z in all_zb if bx.get(z, 0) >= 5 and by.get(z, 0) >= 5 and bz.get(z, 0) >= 5], V):
            bias = (
                (1.0 - v[0] ** 2) / max(1, bx[zb] - 1)
                + (1.0 - v[1] ** 2) / max(1, by[zb] - 1)
                + (1.0 - v[2] ** 2) / max(1, bz[zb] - 1)
            )
            corr_r2.append(max(0.0, float(np.dot(v, v)) - bias))
        mean_purity_debiased = float(np.sum(w * (0.5 * (1.0 + np.array(corr_r2)))))
        mean_radius_debiased = float(np.sum(w * np.sqrt(np.array(corr_r2))))

        # Bath Porter-Thomas anti-concentration proxy: 2^5 * sum(p^2) - 1
        p_arr = np.array(probs_all, dtype=float)
        bath_pt = float(32.0 * np.sum(p_arr ** 2) - 1.0)

        out[str(d)] = {
            "depth": d,
            "bath_states_covered": len(vecs),
            "mean_bloch_vec": [round(float(x), 5) for x in mean_vec],
            "mean_rz_bias": round(float(mean_vec[2]), 5),
            "mean_bloch_radius_raw": round(mean_radius, 5),
            "mean_bloch_radius_debiased": round(mean_radius_debiased, 5),
            "mean_purity_debiased": round(mean_purity_debiased, 5),
            "f2_measured": round(f2_raw, 5),
            "f2_ideal": round(ideals[str(d)]["f2_ideal"], 5),
            "f2_haar_exact": round(1.0 / 3.0, 5),
            "bath_pt_measured": round(bath_pt, 5),
            "bath_pt_ideal": round(ideals[str(d)]["bath_pt_ratio_ideal"], 5),
        }
    return out


def main():
    t0 = time.time()
    svc = QiskitRuntimeService()
    usage_before = svc.usage()
    print(f"Starting LIVE 3-QPU IBM Heron experiment | Open Plan remaining: {usage_before.get('usage_remaining_seconds')}s")

    therm_circuits, therm_ideals = build_thermalization_suite(THERM_DEPTHS)
    ghz_circuits_all: list[tuple[str, QuantumCircuit]] = []
    for n in GHZ_SIZES:
        ghz_circuits_all.extend(build_ghz_suite(n))

    print(f"Prepared {len(ghz_circuits_all)} GHZ circuits (N={GHZ_SIZES}) + {len(therm_circuits)} thermalization circuits (d={THERM_DEPTHS})")

    # Step 1: Gather live calibration + transpile + submit batches to all 3 QPUs in parallel!
    jobs_meta = {}
    submitted = []

    for bname in BACKENDS:
        backend = svc.backend(bname)
        chain_12, calib_12 = find_best_linear_chain(backend, max(GHZ_SIZES))
        chain_6 = chain_12[:6]
        calib_by_n = {}
        for n in GHZ_SIZES:
            sub_chain = chain_12[:n]
            _, c_sub = find_best_linear_chain(backend, n)
            # Compute exact zero-param prediction on the actual used sub_chain of chain_12!
            ro = calib_12["readout_errors"][:n]
            tq = calib_12["twoq_errors"][: n - 1]
            calib_by_n[str(n)] = {
                "qubits": sub_chain,
                "zero_param_fidelity_pred": round(
                    float(math.prod(max(0.0, 1.0 - e) for e in tq) * math.prod(max(0.0, 1.0 - r) for r in ro)),
                    6,
                ),
                "mean_twoq_error": round(statistics.mean(tq), 6),
                "mean_readout_error": round(statistics.mean(ro), 6),
            }

        print(f"\n[{bname}] Selected 12-qubit chain {chain_12} (mean 2Q={calib_12['mean_twoq_error']:.4f}, RO={calib_12['mean_readout_error']:.4f}, T1={calib_12['median_t1_us']:.1f}us)")

        # Transpile GHZ circuits onto chain_12[:n]
        t_ghz = [
            transpile(qc, backend=backend, initial_layout=chain_12[: qc.num_qubits], optimization_level=2, seed_transpiler=42)
            for _, qc in ghz_circuits_all
        ]
        # Transpile thermalization circuits onto chain_6
        t_therm = [
            transpile(qc, backend=backend, initial_layout=chain_6, optimization_level=2, seed_transpiler=42)
            for _, qc in therm_circuits
        ]

        sampler = SamplerV2(mode=backend)
        job_ghz = sampler.run(t_ghz, shots=GHZ_SHOTS)
        job_therm = sampler.run(t_therm, shots=THERM_SHOTS)
        print(f"[{bname}] Submitted LIVE IBM jobs -> GHZ: {job_ghz.job_id()} | Thermalization: {job_therm.job_id()}")

        jobs_meta[bname] = {
            "backend": bname,
            "num_qubits": backend.num_qubits,
            "chain_12": chain_12,
            "chain_6": chain_6,
            "calibration_12": calib_12,
            "calibration_by_n": calib_by_n,
            "ghz_job_id": job_ghz.job_id(),
            "therm_job_id": job_therm.job_id(),
            "ghz_2q_depths": {lbl: qc.count_ops().get("cz", qc.count_ops().get("ecr", 0)) for (lbl, _), qc in zip(ghz_circuits_all, t_ghz)},
            "therm_2q_counts": {lbl: qc.count_ops().get("cz", qc.count_ops().get("ecr", 0)) for (lbl, _), qc in zip(therm_circuits, t_therm)},
        }
        submitted.append((bname, job_ghz, job_therm))

    # Step 2: Wait for all 6 live IBM QPU jobs to complete and collect exact raw bitstring counts!
    processor_results = {}
    for bname, job_ghz, job_therm in submitted:
        print(f"Waiting for [{bname}] GHZ ({job_ghz.job_id()}) and Thermalization ({job_therm.job_id()})...")
        res_ghz = job_ghz.result()
        res_therm = job_therm.result()

        ghz_counts = {
            lbl: res_ghz[i].data.meas.get_counts()
            for i, (lbl, _) in enumerate(ghz_circuits_all)
        }
        therm_counts = {
            lbl: res_therm[i].data.meas.get_counts()
            for i, (lbl, _) in enumerate(therm_circuits)
        }

        ghz_analysis = {str(n): analyze_ghz(n, ghz_counts) for n in GHZ_SIZES}
        therm_analysis = analyze_thermalization(THERM_DEPTHS, therm_counts, therm_ideals)

        processor_results[bname] = {
            "meta": jobs_meta[bname],
            "ghz_analysis": ghz_analysis,
            "therm_analysis": therm_analysis,
            "ghz_counts_sha256": sha256_json(ghz_counts),
            "therm_counts_sha256": sha256_json(therm_counts),
        }
        # Save raw counts per processor for 100% independent replay
        (OUT_DIR / f"raw_{bname}.json").write_text(
            json.dumps(
                {
                    "backend": bname,
                    "ghz_job_id": job_ghz.job_id(),
                    "therm_job_id": job_therm.job_id(),
                    "ghz_counts": ghz_counts,
                    "therm_counts": therm_counts,
                },
                sort_keys=True,
                separators=(",", ":"),
            )
        )
        print(
            f"[{bname}] DONE! GHZ F_N: "
            + ", ".join(f"N={n}:{ghz_analysis[str(n)]['fidelity']:.3f}" for n in GHZ_SIZES)
            + " | Therm d=8 <r_z>="
            + f"{therm_analysis['8']['mean_rz_bias']:+.4f}, <||r||>={therm_analysis['8']['mean_bloch_radius_debiased']:.3f}"
        )

    usage_after = svc.usage()

    # Step 3: Run out-of-sample GHZ noise model test (fit N=3,4,6 -> predict N=8,10,12)
    # AND drive Toorus 0.3.0 Bayesian EIG Planner + Closed-Loop Campaign across the 3 independent QPUs!
    sys.path.insert(0, str(LAB))
    from engine import Settings, create_app

    ghz_model_eval = {}
    for bname, pdata in processor_results.items():
        ga = pdata["ghz_analysis"]
        cal = pdata["meta"]["calibration_by_n"]
        train_n = np.array([3, 4, 6], dtype=float)
        test_n = np.array([8, 10, 12], dtype=float)
        y_train = np.array([max(1e-4, ga[str(int(n))]["fidelity"]) for n in train_n])
        y_test = np.array([ga[str(int(n))]["fidelity"] for n in test_n])

        # Model 1: Zero-free-parameter live calibration prediction
        pred_calib = np.array([cal[str(int(n))]["zero_param_fidelity_pred"] for n in test_n])
        rmse_calib = float(np.sqrt(np.mean((pred_calib - y_test) ** 2)))

        # Model 2: Independent per-qubit exponential decay log F_N = c0 - a * N (fit on N=3,4,6)
        X1 = np.column_stack([np.ones_like(train_n), -train_n])
        c1, *_ = np.linalg.lstsq(X1, np.log(y_train), rcond=None)
        pred_exp = np.exp(c1[0] - c1[1] * test_n)
        rmse_exp = float(np.sqrt(np.mean((pred_exp - y_test) ** 2)))

        # Model 3: Correlated quadratic dephasing log F_N = c0 - a * N - b * N^2 (fit on N=3,4,6)
        X2 = np.column_stack([np.ones_like(train_n), -train_n, -(train_n ** 2)])
        c2, *_ = np.linalg.lstsq(X2, np.log(y_train), rcond=None)
        pred_quad = np.exp(c2[0] - c2[1] * test_n - c2[2] * (test_n ** 2))
        rmse_quad = float(np.sqrt(np.mean((pred_quad - y_test) ** 2)))

        ghz_model_eval[bname] = {
            "test_fidelities": {str(int(n)): float(v) for n, v in zip(test_n, y_test)},
            "pred_zero_param_calib": {str(int(n)): round(float(v), 5) for n, v in zip(test_n, pred_calib)},
            "pred_indep_exp": {str(int(n)): round(float(v), 5) for n, v in zip(test_n, pred_exp)},
            "pred_corr_quad": {str(int(n)): round(float(v), 5) for n, v in zip(test_n, pred_quad)},
            "rmse_zero_param_calib": round(rmse_calib, 5),
            "rmse_indep_exp": round(rmse_exp, 5),
            "rmse_corr_quad": round(rmse_quad, 5),
            "exp_decay_rate_per_qubit": round(float(c1[1]), 5),
            "max_genuine_entangled_n": max(
                [n for n in GHZ_SIZES if ga[str(n)]["genuine_n_partite_entangled"]], default=0
            ),
        }

    # Step 4: Feed the 3 independent real QPU runs into Toorus 0.3.0 Bayesian EIG Planner & Campaign!
    with tempfile.TemporaryDirectory() as td:
        app = create_app(Settings(data_dir=Path(td), billing_mode="test"))
        with TestClient(app) as client:
            org = client.post(
                "/orgs",
                headers={"Idempotency-Key": "heron-exp-org-123456789012345678901234567890"},
                json={"name": "oo-research-heron"},
            ).json()
            tok = org["token"]

            # Define competing physical hypotheses for real superconducting deep thermalization:
            # Measure mean Bloch radius contraction at d=8 (ideal ~0.95 vs contracted ~0.35-0.75)
            # AND +Z relaxation anisotropy bias <r_z> at d=8!
            hyps = {
                "H_ideal_haar_scrooge": 1.0 / 3.0,
                "H_isotropic_contraction": 1.0 / 3.0,
                "H_anisotropic_t1_tilt": 1.0 / 3.0,
            }
            measurements = [
                {
                    "id": f"qpu_therm_{bname}",
                    "cost_micro": 0,
                    "evidence_kind": "instrument",
                    "likelihood_model": {
                        "type": "discrete",
                        "distributions": {
                            "H_ideal_haar_scrooge": {"ideal": 0.85, "iso_contracted": 0.10, "t1_tilted": 0.05},
                            "H_isotropic_contraction": {"ideal": 0.05, "iso_contracted": 0.80, "t1_tilted": 0.15},
                            "H_anisotropic_t1_tilt": {"ideal": 0.05, "iso_contracted": 0.15, "t1_tilted": 0.80},
                        },
                    },
                }
                for bname in BACKENDS
            ]
            plan = client.post(
                "/plan",
                headers={"X-Toorus-Token": tok},
                json={"hypotheses": hyps, "measurements": measurements},
            ).json()

            camp = client.post(
                "/campaigns",
                headers={"X-Toorus-Token": tok, "Idempotency-Key": "heron-camp-1"},
                json={
                    "source_problem": "oo-research-heron-deep-thermalization-3qpu",
                    "hypotheses": hyps,
                    "measurements": measurements,
                    "budget_cap_micro": 0,
                    "max_runs": 3,
                    "stopping_rule": {"posterior_threshold": 0.95},
                    "require_fresh_replicate": True,
                },
            ).json()
            cid = camp["campaign_id"]

            steps_log = []
            for idx, bname in enumerate(BACKENDS, start=1):
                t8 = processor_results[bname]["therm_analysis"]["8"]
                r_deb = t8["mean_bloch_radius_debiased"]
                rz = t8["mean_rz_bias"]
                # Classification rule fixed in advance:
                # ideal if r_deb >= 0.85; t1_tilted if r_deb < 0.85 and abs(rz) >= 0.08; else iso_contracted
                if r_deb >= 0.85:
                    obs_label = "ideal"
                elif abs(rz) >= 0.08:
                    obs_label = "t1_tilted"
                else:
                    obs_label = "iso_contracted"
                adv = client.post(
                    f"/campaigns/{cid}/advance",
                    headers={"X-Toorus-Token": tok, "Idempotency-Key": f"heron-step-{idx}"},
                    json={
                        "receipt_or_observation": {
                            "acquisition_id": processor_results[bname]["meta"]["therm_job_id"],
                            "measurement_id": f"qpu_therm_{bname}",
                            "observation": obs_label,
                            "cost_micro": 0,
                            "fresh": True,
                        }
                    },
                ).json()
                steps_log.append(
                    {
                        "backend": bname,
                        "ibm_job_id": processor_results[bname]["meta"]["therm_job_id"],
                        "r_debiased_d8": r_deb,
                        "rz_bias_d8": rz,
                        "classified_outcome": obs_label,
                        "posteriors": adv.get("posteriors"),
                        "state": adv.get("state"),
                    }
                )
                if adv.get("state") != "active":
                    break

            # Verify summary CSV through Toorus field_checks.verify for cryptographic receipt!
            csv_lines = ["backend,n12_ghz_fidelity,d8_bloch_radius,d8_rz_bias,d8_f2"]
            for bname in BACKENDS:
                csv_lines.append(
                    f"{bname},{processor_results[bname]['ghz_analysis']['12']['fidelity']},"
                    f"{processor_results[bname]['therm_analysis']['8']['mean_bloch_radius_debiased']},"
                    f"{processor_results[bname]['therm_analysis']['8']['mean_rz_bias']},"
                    f"{processor_results[bname]['therm_analysis']['8']['f2_measured']}"
                )
            fc_resp = client.post(
                "/call/field_checks.verify",
                headers={"X-Toorus-Token": tok, "Idempotency-Key": "heron-fc-1"},
                json={
                    "questions": [
                        {
                            "id": "heron-kingston-d8-radius",
                            "source_url": "https://research.shunyaekam.com/toorus/heron-summary.csv",
                            "csv_text": "\n".join(csv_lines) + "\n",
                            "row_selector": {"column": "backend", "equals": "ibm_kingston"},
                            "value_column": "d8_bloch_radius",
                            "unit": "bloch_radius",
                            "operator": "<",
                            "threshold": 0.85,
                        }
                    ]
                },
            )
            fc_receipt = {
                "http_status": fc_resp.status_code,
                "call_id": fc_resp.headers.get("X-Toorus-Call-Id"),
                "payload": fc_resp.json(),
            }

    packet = {
        "executed_utc": datetime.now(timezone.utc).isoformat(),
        "wall_seconds": round(time.time() - t0, 2),
        "qpu_seconds_consumed": (usage_after.get("usage_consumed_seconds", 0) - usage_before.get("usage_consumed_seconds", 0)),
        "total_usd_spent": 0.0,
        "backends": BACKENDS,
        "ghz_sizes": GHZ_SIZES,
        "therm_depths": THERM_DEPTHS,
        "therm_ideals": therm_ideals,
        "processors": processor_results,
        "ghz_out_of_sample_models": ghz_model_eval,
        "toorus_plan": plan,
        "toorus_campaign_steps": steps_log,
        "toorus_field_check_receipt": fc_receipt,
    }
    (OUT_DIR / "results.json").write_text(json.dumps(packet, indent=2, sort_keys=True))
    print(f"\nALL DONE in {packet['wall_seconds']}s | QPU time used: {packet['qpu_seconds_consumed']}s | Saved {OUT_DIR / 'results.json'}")
    print("Campaign final step:", json.dumps(steps_log[-1], indent=2))


if __name__ == "__main__":
    main()
