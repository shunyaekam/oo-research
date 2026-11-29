"""Independent replay of issue 24. Requires z3-solver. Uses no lab verifier."""
from itertools import combinations, product
import json
from pathlib import Path

from z3 import Int, Solver, Sum, unsat


def pauli(word):
    x = sum(1 << i for i, p in enumerate(word) if p in "XY")
    z = sum(1 << i for i, p in enumerate(word) if p in "ZY")
    return x, z


def anticommutes(a, b):
    return ((a[0] & b[1]).bit_count() + (a[1] & b[0]).bit_count()) % 2


def witness(words):
    rows = list(map(pauli, words))
    assert len(rows) == 8 and all(len(w) == 12 and set(w) <= set("IXYZ") for w in words)
    assert not any(anticommutes(a, b) for a, b in combinations(rows, 2))
    span = {(0, 0)}
    for x, z in rows:
        span |= {(x ^ a, z ^ b) for a, b in span}
    assert len(span) == 256
    logicals = []
    for weight in range(1, 5):
        count = 0
        for sites in combinations(range(12), weight):
            for letters in product("XYZ", repeat=weight):
                word = ["I"] * 12
                for i, p in zip(sites, letters):
                    word[i] = p
                e = pauli(word)
                count += e not in span and not any(anticommutes(e, g) for g in rows)
        logicals.append(count)
    weights = sorted((x | z).bit_count() for x, z in rows)
    assert logicals[:3] == [0, 0, 0] and logicals[3] > 0
    assert sum(weights) == 54 and max(weights) <= 7
    return weights, logicals


def transform_column(j):
    # Coefficients of (1+3t)^(12-j) (1-t)^j, obtained by multiplication.
    coefficients = [1]
    for factor in [3] * (12-j) + [-1] * j:
        coefficients = [a + factor*b for a, b in
                        zip(coefficients + [0], [0] + coefficients)]
    return coefficients


def lighter_basis(cap):
    a = [Int(f"group_{i}") for i in range(13)]
    b = [Int(f"basis_{i}") for i in range(cap + 1)]
    s = Solver()
    s.set(timeout=20000)
    s.add(a[0] == 1, Sum(a) == 256, *(x >= 0 for x in a))
    even = Sum(a[::2])
    s.add((even == 256) | (even == 128))
    s.add(b[0] == 0, Sum(b) == 8, Sum([j*x for j,x in enumerate(b)]) <= 53)
    for j,x in enumerate(b):
        s.add(0 <= x, x <= a[j])
    for i, row in enumerate(zip(*(transform_column(j) for j in range(13)))):
        normal = Sum([c*x for c,x in zip(row,a)])
        shadow = Sum([(-1)**j*c*x for j,(c,x) in enumerate(zip(row,a))])
        s.add(shadow >= 0, normal == 256*a[i] if i < 4 else normal >= 256*a[i])
    return s.check()


if __name__ == "__main__":
    words = json.loads(Path(__file__).with_name("twelve-four.json").read_text())["generators"]
    weights, logicals = witness(words)
    status = lighter_basis(7)
    if status != unsat:
        raise ValueError(f"Lower bound unresolved: {status}")
    print("basis weights:", weights, "logical counts:", logicals, "total <= 53:", status)
