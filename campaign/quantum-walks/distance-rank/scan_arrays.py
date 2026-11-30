"""Exact polynomial certificates for average-mixing rank, using SymPy."""
import argparse
from collections import Counter
from pathlib import Path
import json
import re

from sympy import Poly, QQ, Symbol

X = Symbol("x")
ONE = Poly(1, X, domain=QQ)
ZERO = Poly(0, X, domain=QQ)
VAR = Poly(X, X, domain=QQ)
ENTRY = re.compile(r"i\(([0-9, ]+);([0-9, ]+)\)")
ROOT = Path(__file__).resolve().parent


def cosine_polynomials(b, c):
    d = len(b)
    assert d == len(c) and c[0] == 1
    k = b[0]
    b = (*b, 0)
    c = (0, *c)
    valencies = [1]
    cosines = [ONE]
    previous = ZERO
    for i in range(d + 1):
        a = k - b[i] - c[i]
        assert a >= 0
        residual = (VAR - a) * cosines[i] - c[i] * previous
        if i < d:
            previous = cosines[i]
            cosines.append(residual.mul_ground(QQ(1, b[i])))
            divisor, remainder = divmod(valencies[i] * b[i], c[i + 1])
            assert remainder == 0
            valencies.append(divisor)
    f = residual.monic()
    assert f.eval(k) == 0 and f.gcd(f.diff()) == ONE
    return valencies, cosines, f


def schur_square_null_factor(valencies, cosines, f):
    coefficients = [ZERO for _ in cosines]
    for k_i, u_i in zip(valencies, cosines):
        square = (u_i * u_i).rem(f)
        for (j,), coeff in square.terms():
            coefficients[j] += (k_i * coeff) * u_i
    factor = f
    for coefficient in coefficients:
        factor = factor.gcd(coefficient)
        if factor == ONE:
            break
    return factor


def trace_null_factor(cosines, f):
    return f.gcd(sum(cosines, ZERO))


def exact_actual_rank(valencies, cosines, null_factor):
    order = sum(valencies)
    if null_factor == ONE:
        return order
    normalizer = sum((k_i * u_i**2 for k_i, u_i in zip(valencies, cosines)), ZERO)
    multiplicity = order * normalizer.invert(null_factor)
    dimension = null_factor.degree()
    removed = sum((multiplicity * VAR**j).rem(null_factor).nth(j)
                  for j in range(dimension))
    assert removed.is_Integer and 0 < removed < order
    return int(order - removed)


def source_arrays():
    labelled = {"IA3P", "IA4P", "IA5P", "IA6P", "IA7P"}
    sources = {}
    for source in sorted((ROOT / "catalogue").glob("IA*")):
        for line_number, line in enumerate(source.read_text().splitlines(), 1):
            if not line.strip():
                continue
            entry = ENTRY.fullmatch(line.strip())
            if entry is None:
                raise ValueError((source.name, line_number, line))
            array = tuple(tuple(map(int, side.split(","))) for side in entry.groups())
            sources.setdefault(array, []).append([source.name, line_number])
    return labelled, sources


def controls():
    for b, c, degrees, expected_rank in [
        ((2, 1), (1, 2), 1, 2),  # C4
        ((3, 2), (1, 3), 0, 6),  # K3,3
        ((2, 1), (1, 1), 0, 5),  # C5
        ((3, 2), (1, 1), 0, 10),  # Petersen
        ((3, 2, 1), (1, 2, 3), 2, 4),  # Q3
    ]:
        k, u, f = cosine_polynomials(b, c)
        factor = trace_null_factor(u, f)
        assert factor == schur_square_null_factor(k, u, f)
        assert factor.degree() == degrees
        assert exact_actual_rank(k, u, factor) == expected_rank


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "results.json")
    args = parser.parse_args()
    controls()
    labelled, sources = source_arrays()
    results = []
    for (b, c), references in sources.items():
        valencies, cosines, f = cosine_polynomials(b, c)
        disconnected = [i for i, u_i in enumerate(cosines) if i and
                        f.gcd(u_i - 1).degree() > 1]
        if disconnected:
            assert not any(source in labelled for source, line in references)
            continue
        factor = trace_null_factor(cosines, f)
        assert factor == schur_square_null_factor(valencies, cosines, f)
        results.append({
            "b": b, "c": c, "order": sum(valencies),
            "null_factor": str(factor.as_expr()),
            "characteristic_polynomial": str(f.as_expr()),
            "rank": exact_actual_rank(valencies, cosines, factor),
            "sources": references,
        })
    summary = {
        "source_rows": sum(map(len, sources.values())),
        "unique_arrays": len(sources),
        "primitive_arrays": len(results),
        "imprimitive_arrays": len(sources) - len(results),
        "primitive_by_diameter": dict(sorted(Counter(len(row["b"]) for row in results).items())),
        "singular_primitive_arrays": [row for row in results if row["null_factor"] != "1"],
        "largest_primitive_order": max(row["order"] for row in results),
    }
    print(json.dumps(summary, indent=2))
    args.out.write_text(json.dumps({"summary": summary, "primitive": results}, indent=2) + "\n")


if __name__ == "__main__":
    main()
