"""Audit the diameter-three scanner's candidate records by quotient matrices."""
import argparse
from collections import Counter
from fractions import Fraction
from pathlib import Path

from sympy import Matrix, eye


def classify(row):
    k, b1, b2, c2, c3, x = row
    assert 2 <= k <= 512 and -k <= x < k
    assert 1 <= b2 <= b1 < k and 1 <= c2 <= c3 <= k and b2 + c2 <= k
    k2, remainder2 = divmod(k * b1, c2)
    k3, remainder3 = divmod(k2 * b2, c3)
    assert remainder2 == remainder3 == 0
    valencies = (1, k, k2, k3)

    a1, a2, a3 = k - b1 - 1, k - b2 - c2, k - c3
    B = Matrix([[0, k, 0, 0], [1, a1, b1, 0], [0, c2, a2, b2], [0, 0, c3, a3]])
    identity = eye(4)
    distance2 = (B * B - a1 * B - k * identity) / c2
    distance3 = (B * distance2 - b1 * B - a2 * distance2) / c3

    cosine = [Fraction(1), Fraction(x, k), Fraction(x * (x - a1) - k, k * b1)]
    cosine.append(-sum(cosine))
    vector = Matrix(cosine)
    assert B * vector == x * vector
    if any(len((distance - valency * identity).nullspace()) > 1
           for distance, valency in zip((B, distance2, distance3), valencies[1:])):
        return "disconnected_relation"

    squared_norm = sum(ki * ui**2 for ki, ui in zip(valencies, cosine))
    if (Fraction(sum(valencies)) / squared_norm).denominator != 1:
        return "nonintegral_multiplicity"

    if sum(cosine[i] * B[i, i] for i in range(4)):
        return "nonzero_first_trace_moment"
    return "unresolved"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidates", type=Path, help="stdout of the C++ scanner at 512")
    args = parser.parse_args()
    rows = [tuple(map(int, line.split())) for line in args.candidates.read_text().splitlines()]
    assert len(rows) == len(set(rows)) == 26_213
    counts = Counter(map(classify, rows))
    for label, count in sorted(counts.items()):
        print(f"{label}: {count}")
    assert counts == {
        "disconnected_relation": 12_567,
        "nonintegral_multiplicity": 13_465,
        "nonzero_first_trace_moment": 181,
    }


if __name__ == "__main__":
    main()
