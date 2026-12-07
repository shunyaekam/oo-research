"""Joint-shot tomography. Pauli words and tensor factors run in increasing slot-site order."""

import itertools
from functools import lru_cache, reduce

import numpy as np
from protocol import NAMES
from scipy.special import xlogy

PAULI = {
    "I": np.eye(2),
    "X": np.array([[0, 1], [1, 0]]),
    "Y": np.array([[0, -1j], [1j, 0]]),
    "Z": np.diag([1, -1]),
}


@lru_cache
def basis(n):
    words = ["".join(w) for w in itertools.product("IXYZ", repeat=n)]
    matrices = np.array([reduce(np.kron, (PAULI[p] for p in w)) for w in words])
    return words[1:], matrices[1:]


def linear(coeff, n):
    return (np.eye(2**n) + np.einsum("...k,kij->...ij", coeff, basis(n)[1])) / 2**n


def project(rho):
    vals, u = np.linalg.eigh(rho)
    shift = np.max(
        (np.cumsum(vals[..., ::-1], axis=-1) - 1) / np.arange(1, vals.shape[-1] + 1),
        axis=-1,
        keepdims=True,
    )
    weights = np.maximum(vals - shift, 0)
    return (u * weights[..., None, :]) @ u.conj().swapaxes(-2, -1)


def pinch(rho):
    charge = np.array([i.bit_count() for i in range(rho.shape[-1])])
    return rho * (charge[:, None] == charge)


def entropy(rho):
    vals = np.maximum(np.linalg.eigvalsh(rho), 0)
    return -xlogy(vals, vals).sum(axis=-1)


def support_groups(n):
    words, _ = basis(n)
    return {
        "C_" + "".join(map(str, s)): [
            i
            for i, w in enumerate(words)
            if tuple(j for j, p in enumerate(w) if p != "I") == s
        ]
        for k in range(1, n + 1)
        for s in itertools.combinations(range(n), k)
    }


def statistics(rho):
    d = rho.shape[-1]
    n = d.bit_length() - 1
    dr = pinch(rho)

    def purity(r):
        return np.sum(abs(r) ** 2, axis=(-2, -1))

    coeff = np.einsum("...ij,kji->...k", rho - dr, basis(n)[1]).real
    supports = {
        key: (coeff[..., inds] ** 2).sum(axis=-1) / d
        for key, inds in support_groups(n).items()
    }
    return dict(
        delta_S2=np.log(purity(rho) / purity(dr)),
        delta_S1=entropy(dr) - entropy(rho),
        C1=sum(supports[f"C_{i}"] for i in range(n)),
        **supports,
    )


def marginals(coeff, protocol):
    a = project(linear(coeff[..., :15], 2))
    b = project(linear(coeff[..., 15:], 2 if protocol == 1 else 1))
    if protocol == 2:
        a, b = np.kron(a, np.eye(2) / 2), np.kron(np.eye(4) / 4, b)
    return a, b


def gaps(coeff, protocol):
    a, b = (statistics(r) for r in marginals(coeff, protocol))
    return {k: a[k] - b[k] for k in a}


def projection_tangent(raw, directions):
    """Fréchet derivative of the trace-simplex projection on a fixed active face."""
    x, u = np.linalg.eigh(raw)
    tau = max((np.cumsum(x[::-1]) - 1) / np.arange(1, len(x) + 1))
    y = np.maximum(x - tau, 0)
    active = y > 1e-12
    h = u.conj().T @ directions @ u
    dx = x[:, None] - x
    slopes = np.divide(
        y[:, None] - y,
        dx,
        out=np.broadcast_to(active.astype(float), dx.shape).copy(),
        where=abs(dx) > 1e-12,
    )
    deriv = h * slopes
    indices = np.flatnonzero(active)
    deriv[:, indices, indices] -= h[:, indices, indices].mean(axis=1)[:, None]
    return u @ deriv @ u.conj().T, bool(np.min(abs(x - tau)) < 1e-9)


def metric_derivatives(r, h):
    def log_support(m):
        v, u = np.linalg.eigh(m)
        return (u * np.log(np.where(v > 1e-12, v, 1))) @ u.conj().T

    dr = pinch(r)
    grad2 = 2 * (r / (abs(r) ** 2).sum() - dr / (abs(dr) ** 2).sum())
    grad1 = log_support(r) - pinch(log_support(dr))

    def dot(g):
        return np.einsum("ij,kji->k", g, h).real

    n = r.shape[0].bit_length() - 1
    mats = basis(n)[1]
    coeff = np.einsum("ij,kji->k", r - dr, mats).real
    result = {}
    for key, inds in support_groups(n).items():
        g = np.einsum("k,kij->ij", coeff[inds], mats[inds]) * (2 / len(r))
        result[key] = dot(g - pinch(g))
    return dict(
        delta_S2=dot(grad2),
        delta_S1=dot(grad1),
        C1=sum(result[f"C_{i}"] for i in range(n)),
        **result,
    )


def jacobian(coeff, protocol):
    derivs, flags = [], []
    for ix, (v, n) in enumerate(
        ((coeff[:15], 2), (coeff[15:], 2 if protocol == 1 else 1))
    ):
        raw = linear(v, n)
        h, boundary = projection_tangent(raw, basis(n)[1] / 2**n)
        r = project(raw)
        if protocol == 2:
            if ix == 0:
                r, h = np.kron(r, np.eye(2) / 2), np.kron(h, np.eye(2) / 2)
            else:
                r, h = np.kron(np.eye(4) / 4, r), np.kron(np.eye(4) / 4, h)
        derivs.append(metric_derivatives(r, h))
        flags.append(boundary)
    a, b = derivs
    return {k: np.r_[a[k], -b[k]] for k in a}, any(flags)


def outcomes(row):
    """Column i is classical bit meas[i]. Spaces/multiple registers are rejected."""
    counts = row["counts"]
    strings = sorted(counts)
    width = len("".join(row["axes"]))
    if not strings or any(len(s) != width or set(s) - {"0", "1"} for s in strings):
        raise ValueError("invalid binary meas register")
    if any(type(counts[s]) is not int or counts[s] <= 0 for s in strings):
        raise ValueError("invalid multiplicity")
    freq = np.array([counts[s] for s in strings])
    if freq.sum() != row["shots"]:
        raise ValueError("shot total mismatch")
    b = np.frombuffer("".join(strings).encode(), dtype=np.uint8).reshape(-1, width)
    return (1 - 2 * (b[:, ::-1].astype(np.int8) - 48)).reshape(
        len(freq), len(row["axes"]), -1
    ), freq


def features(row, protocol):
    """Per-slot matched coefficients and site lists for each PUB."""
    w = 2 if protocol == 1 else 3
    words = basis(2)[0]
    observables = (
        words + words
        if w == 2
        else [s + "I" for s in words] + ["II" + s for s in "XYZ"]
    )
    for k, word in enumerate(observables):
        if protocol == 1 and (k < 15) != (row["state"] == "A"):
            continue
        sites = [i for i, p in enumerate(word) if p != "I"]
        slots = np.array(
            [
                j
                for j, ax in enumerate(row["axes"])
                if all(ax[i] == word[i] for i in sites)
            ],
            dtype=int,
        )
        if len(slots):
            yield k, slots, sites


def analyze(rows, protocol, repetitions, rng, control_draws=None):
    k = len(rows[0]["axes"])
    f = 30 if protocol == 1 else 18
    total = np.zeros((k, f))
    specs = [list(features(row, protocol)) for row in rows]
    for row, terms in zip(rows, specs):
        for index, slots, _ in terms:
            total[slots, index] += row["shots"]
    if np.any(total == 0):
        raise ValueError("incomplete tomography at a physical site")
    individual = np.zeros_like(total)
    draws = np.zeros((repetitions, f))
    covariance = np.zeros((f, f))
    for row, terms in zip(rows, specs):
        bits, freq = outcomes(row)
        shots = row["shots"]
        cluster = np.zeros((len(freq), f))
        for index, slots, sites in terms:
            parity = bits[:, slots, sites[0]]
            for i in sites[1:]:
                parity = parity * bits[:, slots, i]
            denom = total[slots, index]
            individual[slots, index] += (freq @ parity) / denom
            cluster[:, index] = (parity / denom).sum(axis=1) * shots / k
        p = freq / shots
        centered = cluster - p @ cluster
        covariance += (centered.T * p) @ centered / (shots - 1)
        counts = rng.multinomial(shots, p, size=repetitions)
        draws += (counts @ cluster) / shots
    coeff = individual.mean(axis=0)
    obs, regs = (gaps(c, protocol) for c in (coeff, individual))
    boot_a, boot_b = [statistics(r) for r in marginals(draws, protocol)]
    boot = {k: boot_a[k] - boot_b[k] for k in obs}
    if control_draws is not None:
        control_draws.extend([boot_a, boot_b])
    gradients, boundary = jacobian(coeff, protocol)
    metrics = {}
    for name, estimate in obs.items():
        g = gradients[name]
        se = float(boot[name].std(ddof=1))
        metrics[name] = {
            "value": float(estimate),
            "shot_bootstrap_se": se,
            "shot_delta_method_se": None
            if boundary
            else float(np.sqrt(max(0, g @ covariance @ g))),
            "bootstrap_bias": float(boot[name].mean() - estimate),
            "bootstrap_99pct": np.quantile(boot[name], [0.005, 0.995]).tolist(),
            "register_sd": float(regs[name].std(ddof=1)) if k > 1 else None,
            "conditional_signal_over_se": float(estimate / se) if se else None,
        }
    states = []
    for r in marginals(coeff, protocol):
        states.append(
            {
                "real": r.real.tolist(),
                "imag": r.imag.tolist(),
                "observables": {k: float(v) for k, v in statistics(r).items()},
            }
        )
    return {
        "metrics": metrics,
        "registers": k,
        "states": states,
        "linear_pauli_means": coeff.tolist(),
        "projection_at_kink": boundary,
        "per_register_gaps": {n: regs[n].tolist() for n in NAMES},
    }
