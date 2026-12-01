"""Compare two exact full-rank decisions on identical arrays, including setup and fallback."""
import json
import platform
from statistics import median
from time import perf_counter

from observability import observed_mod_prime
from scan_arrays import ONE, ROOT, cosine_polynomials, source_arrays, trace_null_factor


def exact(b, c):
    _, u, f = cosine_polynomials(b, c)
    return trace_null_factor(u, f) == ONE


def hybrid(b, c):
    return observed_mod_prime(b, c) or exact(b, c)


def main():
    _, catalogue = source_arrays()
    # Frozen primitive subset for timing, full catalogue for the agreement test.
    rows = json.loads((ROOT / "results.json").read_text())["primitive"]
    timed = [(r["b"], r["c"]) for r in rows]
    controls = [([2, 1], [1, 2], False), ([3, 2, 1], [1, 2, 3], False),
                ([3, 2], [1, 1], True), ([1], [1], False), ([2], [1], True)]
    for b, c, expected in controls:
        assert hybrid(b, c) == exact(b, c) == expected
    hits = 0
    for b, c in catalogue:
        certified = observed_mod_prime(b, c)
        baseline = exact(b, c)
        if certified and not baseline:
            raise AssertionError((b, c))
        hits += certified
    timings = {"exact": [], "hybrid": []}
    for i in range(6):
        methods = [("exact", exact), ("hybrid", hybrid)]
        for name, method in (methods if i % 2 == 0 else reversed(methods)):
            started = perf_counter()
            decisions = [method(b, c) for b, c in timed]
            elapsed = perf_counter() - started
            assert all(decisions)
            timings[name].append(elapsed)
    print(json.dumps(dict(python=platform.python_version(), machine=platform.machine(),
                          catalogue=len(catalogue), modular_certificates=hits, false_positives=0,
                          primitive_cases=len(timed), primitive_certificates=sum(observed_mod_prime(*bc) for bc in timed),
                          prime=65521, wall_seconds=timings,
                          speedup=median(timings["exact"]) / median(timings["hybrid"])), indent=2))


if __name__ == "__main__":
    main()
