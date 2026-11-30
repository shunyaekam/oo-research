"""Audit integer root candidates and test the bounded diameter-three scan."""
import argparse
from collections import Counter
from pathlib import Path
from subprocess import run

from scan_arrays import cosine_polynomials, schur_square_null_factor, trace_null_factor


def candidates_from_program(binary, bound):
    result = run([binary, str(bound)], check=True, capture_output=True, text=True)
    candidates = [tuple(map(int, line.split())) for line in result.stdout.splitlines()]
    assert len(set(candidates)) == len(candidates)
    return candidates, result.stderr.strip()


def small_independent_sweep(bound):
    """Directly evaluate every integer in the adjacency eigenvalue interval."""
    by_array = set()
    for k in range(2, bound + 1):
        for b1 in range(1, k):
            for b2 in range(1, b1 + 1):
                for c2 in range(1, k - b2 + 1):
                    for c3 in range(c2, k + 1):
                        if k * b1 % c2 == 0 and (k * b1 // c2) * b2 % c3 == 0:
                            by_array.add((k, b1, b2, c2, c3))
    candidates = set()
    for k, b1, b2, c2, c3 in by_array:
        _, u, f = cosine_polynomials((k, b1, b2), (1, c2, c3))
        for x in range(-k, k):
            if f.eval(x) == 0 and sum(p.eval(x) for p in u) == 0:
                candidates.add((k, b1, b2, c2, c3, x))
    return candidates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--bound", type=int, default=128)
    args = parser.parse_args()
    candidates, log_line = candidates_from_program(args.binary.resolve(), args.bound)
    control_bound = min(args.bound, 8)
    assert {row for row in candidates if row[0] <= control_bound} == small_independent_sweep(control_bound)
    counts = Counter()
    for k, b1, b2, c2, c3, x in candidates:
        valencies, u, f = cosine_polynomials((k, b1, b2), (1, c2, c3))
        assert f.eval(x) == 0 and sum(p.eval(x) for p in u) == 0
        if any(f.gcd(p - 1).degree() > 1 for p in u[1:]):
            counts["disconnected_relation"] += 1
            continue
        multiplicity = sum(valencies) / sum(ki * p.eval(x)**2 for ki, p in zip(valencies, u))
        if not multiplicity.is_Integer:
            counts["nonintegral_multiplicity"] += 1
            continue
        if trace_null_factor(u, f) != schur_square_null_factor(valencies, u, f):
            counts["inconsistent_schur_and_trace_factors"] += 1
            continue
        counts["unresolved"] += 1
        print(k, b1, b2, c2, c3, x, multiplicity)
    print(log_line)
    print(f"Independent direct-evaluation control through valency {control_bound}")
    for label, count in sorted(counts.items()):
        print(f"{label}: {count}")
    assert sum(counts.values()) == len(candidates)
    assert counts["unresolved"] == 0


if __name__ == "__main__":
    main()
