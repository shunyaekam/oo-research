"""Compare exact null-factor checks on the same frozen primitive parameter arrays."""
import json
import platform
from statistics import median
from time import perf_counter

from scan_arrays import ROOT, cosine_polynomials, schur_square_null_factor, trace_null_factor


def benchmark():
    rows = json.loads((ROOT / "results.json").read_text())["primitive"]
    start = perf_counter()
    cases = [cosine_polynomials(row["b"], row["c"]) for row in rows]
    setup = perf_counter() - start
    seconds = {"direct": [], "distance": []}
    for repeat in range(3):
        outputs = {}
        for mode in (["direct", "distance"] if repeat % 2 == 0 else ["distance", "direct"]):
            start = perf_counter()
            if mode == "direct":
                outputs[mode] = [schur_square_null_factor(k, u, f) for k, u, f in cases]
            else:
                outputs[mode] = [trace_null_factor(u, f) for _, u, f in cases]
            seconds[mode].append(perf_counter() - start)
        assert outputs["direct"] == outputs["distance"]
    return dict(cases=len(cases), repeats=3, machine=platform.machine(), python=platform.python_version(),
                shared_polynomial_setup_seconds=setup, rank_check_seconds=seconds,
                ratio_of_medians=median(seconds["direct"]) / median(seconds["distance"]))


if __name__ == "__main__":
    print(json.dumps(benchmark(), indent=2))
