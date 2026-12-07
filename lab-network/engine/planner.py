"""Finite hypotheses, discrete observations or mixtures of univariate Gaussians.

hypotheses maps ID to prior, or is a list of {id, prior}. likelihood_model is
{type: discrete|gaussian, distributions: {ID: {outcome: p} | {mean, std}}}.
decision_utilities maps each action to a utility for every hypothesis.
"""

import math
from itertools import pairwise

from .config import EngineError, integer, string


def _number(x):
    if type(x) not in (int, float) or not math.isfinite(x):
        raise EngineError(422, "finite_number_required")
    return x


def priors(hypotheses):
    if isinstance(hypotheses, list):
        values = {string(h["id"], "id"): h["prior"] for h in hypotheses}
        if len(values) != len(hypotheses):
            raise EngineError(422, "duplicate_hypothesis")
    else:
        values = hypotheses
    if (
        not isinstance(values, dict)
        or not 2 <= len(values)
        or any(
            not isinstance(k, str) or not k or _number(v) < 0 for k, v in values.items()
        )
        or not math.isclose(math.fsum(values.values()), 1, rel_tol=0, abs_tol=1e-10)
    ):
        raise EngineError(422, "invalid_priors")
    return dict(values)


def _entropy(p):
    return -math.fsum(x * math.log2(x) for x in p if x > 0)


def _model(p, model):
    kind = model["type"]
    rows = model["distributions"]
    if set(rows) != set(p):
        raise EngineError(422, "missing_likelihoods")
    if kind == "gaussian":
        for row in rows.values():
            _number(row["mean"])
            if _number(row["std"]) <= 0:
                raise EngineError(422, "invalid_std")
    elif kind == "discrete":
        for row in rows.values():
            if (
                not isinstance(row, dict)
                or any(_number(v) < 0 for v in row.values())
                or not math.isclose(
                    math.fsum(row.values()), 1, rel_tol=0, abs_tol=1e-10
                )
            ):
                raise EngineError(422, "invalid_distribution")
    else:
        raise EngineError(422, "unsupported_likelihood")
    return kind, [rows[k] for k in p]


def _log_likelihoods(kind, rows, y):
    if kind == "discrete":
        return [
            math.log(row[str(y)]) if row.get(str(y), 0) > 0 else -math.inf
            for row in rows
        ]
    _number(y)
    logs = []
    for row in rows:
        z = (y - row["mean"]) / row["std"]
        logs.append(-0.5 * z * z - math.log(row["std"]))
    return logs


def _posterior(p, logs):
    weights = [math.log(v) + log if v else -math.inf for v, log in zip(p, logs)]
    high = max(weights)
    if high == -math.inf:
        raise EngineError(422, "impossible_observation")
    scaled = [math.exp(w - high) for w in weights]
    total = math.fsum(scaled)
    return [w / total for w in scaled]


def update_posteriors(
    hypotheses, observation, likelihood_model, posterior_threshold=0.95
):
    p = priors(hypotheses)
    if not 0 < _number(posterior_threshold) <= 1:
        raise EngineError(422, "invalid_threshold")
    kind, rows = _model(p, likelihood_model)
    logs = _log_likelihoods(kind, rows, observation)
    post = _posterior(p.values(), logs)
    factors = {}
    for i, a in enumerate(p):
        factors[a] = {}
        for j, b in enumerate(p):
            delta = logs[i] - logs[j]
            factors[a][b] = (
                None
                if math.isnan(delta)
                else ("Infinity" if delta > 709.78 else math.exp(delta))
            )
    return {
        "posteriors": dict(zip(p, post)),
        "entropy_reduction_bits": _entropy(p.values()) - _entropy(post),
        "bayes_factors": factors,
        "stop": max(post) >= posterior_threshold,
    }


def _integral(f, left, right, tol=1e-11):
    def refine(a, b, fa, fm, fb, estimate, error, depth):
        m = (a + b) / 2
        fl, fr = f((a + m) / 2), f((m + b) / 2)
        l = (m - a) * (fa + 4 * fl + fm) / 6
        r = (b - m) * (fm + 4 * fr + fb) / 6
        delta = l + r - estimate
        if not depth or abs(delta) <= 15 * error:
            return l + r + delta / 15
        return refine(a, m, fa, fl, fm, l, error / 2, depth - 1) + refine(
            m, b, fm, fr, fb, r, error / 2, depth - 1
        )

    a, m, b = f(left), f((left + right) / 2), f(right)
    return refine(left, right, a, m, b, (right - left) * (a + 4 * m + b) / 6, tol, 18)


def _score(p, model, utilities):
    kind, rows = _model(p, model)
    weights = list(p.values())
    actions = []
    if utilities is not None:
        if (
            not utilities
            or not isinstance(utilities, dict)
            or any(set(row) != set(p) for row in utilities.values())
        ):
            raise EngineError(422, "invalid_utilities")
        actions = [[_number(row[h]) for h in p] for row in utilities.values()]

    def best(v):
        return max(math.fsum(x * y for x, y in zip(action, v)) for action in actions)

    def expectation(fn):
        if kind == "discrete":
            total = 0.0
            for y in sorted(set().union(*rows)):
                joints = [w * r.get(y, 0) for w, r in zip(weights, rows)]
                mass = math.fsum(joints)
                if mass:
                    total += mass * fn([j / mass for j in joints])
            return total
        # Integrate each component in its own standard coordinates. Add breakpoints
        # for narrow components that a uniform mixture grid could completely miss.
        total = 0.0
        for w, row in zip(weights, rows):
            if not w:
                continue
            mu, sigma = row["mean"], row["std"]
            knots = set(range(-10, 11))
            for other in rows:
                for n in (-8, -4, -1, 0, 1, 4, 8):
                    z = (other["mean"] - mu + n * other["std"]) / sigma
                    if -10 < z < 10:
                        knots.add(z)

            def integrand(z, mu=mu, sigma=sigma):
                logs = []
                for other in rows:
                    offset = ((mu - other["mean"]) + sigma * z) / other["std"]
                    logs.append(-0.5 * offset * offset - math.log(other["std"]))
                return (
                    math.exp(-z * z / 2)
                    / math.sqrt(2 * math.pi)
                    * fn(_posterior(weights, logs))
                )

            grid = sorted(knots)
            total += w * math.fsum(
                _integral(integrand, a, b) for a, b in pairwise(grid)
            )
        return total

    eig = max(0.0, _entropy(weights) - expectation(_entropy))
    evsi = max(0.0, expectation(best) - best(weights)) if actions else None
    return eig, evsi


def plan_measurement(
    hypotheses, measurements, decision_utilities=None, min_eig_bits=1e-9
):
    p = priors(hypotheses)
    if _number(min_eig_bits) < 0 or not isinstance(measurements, list):
        raise EngineError(422, "invalid_measurements")
    options = []
    missing = []
    seen = set()
    for m in measurements:
        mid = string(m["id"], "measurement_id", 200)
        if mid in seen:
            raise EngineError(422, "duplicate_measurement")
        seen.add(mid)
        if m.get("cost_micro") is None or not m.get("likelihood_model"):
            missing.append(
                {
                    "id": mid,
                    "missing": [
                        k
                        for k in ("cost_micro", "likelihood_model")
                        if m.get(k) is None
                    ],
                }
            )
            continue
        cost = integer(m["cost_micro"], "cost_micro")
        if m.get("turnaround_hours") is not None and _number(m["turnaround_hours"]) < 0:
            raise EngineError(422, "invalid_turnaround")
        eig, evsi = _score(p, m["likelihood_model"], decision_utilities)
        options.append(
            {
                "id": mid,
                "cost_micro": cost,
                "evidence_kind": m.get("evidence_kind"),
                "turnaround_hours": m.get("turnaround_hours"),
                "eig_bits": eig,
                "eig_bits_per_usd": eig * 1e6 / cost if cost else None,
                "evsi": evsi,
                "evsi_per_usd": evsi * 1e6 / cost
                if cost and evsi is not None
                else None,
            }
        )

    def rank(o):
        informative = o["eig_bits"] >= min_eig_bits and o["eig_bits"] > 0
        free = o["cost_micro"] == 0 and informative
        first = free and o["evidence_kind"] in {
            "archive",
            "existing",
            "simulation",
            "model",
            "data",
            "non_physical",
        }
        score = o["evsi"] if decision_utilities else o["eig_bits"]
        return (
            not first,
            not free,
            -(score / max(o["cost_micro"], 1)),
            o["turnaround_hours"] if o["turnaround_hours"] is not None else math.inf,
            o["id"],
        )

    options.sort(key=rank)
    recommended = next(
        (
            o["id"]
            for o in options
            if o["eig_bits"] > 0
            and o["eig_bits"] >= min_eig_bits
            and (not decision_utilities or o["evsi"] > 0)
        ),
        None,
    )
    return {
        "ranked": options,
        "missing_inputs": missing,
        "next_measurement": recommended,
    }
