"""Replay the modular test and independent rational rank checks."""
import argparse
import json
from pathlib import Path

from sympy import Poly, QQ, Symbol, primerange

X = Symbol("x")
ONE = Poly(1, X, domain=QQ)
ZERO = Poly(0, X, domain=QQ)
VAR = Poly(X, X, domain=QQ)


def intersection_data(b_values, c_values):
    b = (*b_values, 0)
    c = (0, *c_values)
    k = b[0]
    a = tuple(k - bi - ci for bi, ci in zip(b, c))
    assert c[1] == 1 and min(a) >= 0
    return a, b, c


def reduce_polynomial(polynomial, p):
    coefficients = []
    for rational in polynomial.all_coeffs():
        num, den = rational.as_numer_denom()
        coefficients.append(int(num) * pow(int(den), -1, p) % p)
    return Poly.from_list(coefficients, X, modulus=p)


def modular_factor(b_values, c_values, p):
    a, b, c = intersection_data(b_values, c_values)
    d = len(a) - 1
    assert all(ci % p for ci in c[1:])
    x = Poly(X, X, modulus=p)
    previous = Poly(1, X, modulus=p)
    determinant = x - a[0]
    for i in range(1, d + 1):
        previous, determinant = determinant, (
            (x - a[i]) * determinant - b[i - 1] * c[i] * previous
        )
    nonprincipal = determinant.exquo(x - b[0])
    terminal, next_terminal = Poly(1, X, modulus=p), Poly(0, X, modulus=p)
    total = terminal
    for i in range(d, 0, -1):
        terminal, next_terminal = (
            ((x - a[i]) * terminal - b[i] * next_terminal)
            .mul_ground(pow(c[i], -1, p)),
            terminal,
        )
        total += terminal
    return nonprincipal.gcd(total)


def rational_factor(b_values, c_values):
    a, b, c = intersection_data(b_values, c_values)
    d = len(a) - 1
    previous, current = ZERO, ONE
    total = current
    for i in range(d):
        previous, current = current, (
            (VAR - a[i]) * current - c[i] * previous
        ).mul_ground(QQ(1, b[i]))
        total += current
    characteristic = ((VAR - a[d]) * current - c[d] * previous).monic()
    return characteristic.gcd(total)


def classical_array(d, base, alpha, beta):
    qints = [0]
    for _ in range(d):
        qints.append(1 + base * qints[-1])
    b = tuple((qints[d] - qints[i]) * (beta - alpha * qints[i]) for i in range(d))
    c = tuple(qints[i] * (1 + alpha * qints[i - 1]) for i in range(1, d + 1))
    return b, c


def halved_array(n, q):
    b, c = classical_array(n, q, 0, 1)
    divisor = c[1]
    assert all(b[i] * b[i + 1] % divisor == 0 for i in range(0, n - 1, 2))
    assert all(c[i] * c[i + 1] % divisor == 0 for i in range(0, n - 1, 2))
    return (
        tuple(b[i] * b[i + 1] // divisor for i in range(0, n - 1, 2)),
        tuple(c[i] * c[i + 1] // divisor for i in range(0, n - 1, 2)),
    )


def verify_examples():
    count = 0
    for q, p in [(2, 2), (3, 3), (4, 2), (5, 5), (9, 3)]:
        for d in range(2, 11):
            examples = [
                classical_array(d, q, q, q * sum(q**j for j in range(d))),
                classical_array(d, q, q, q * sum(q**j for j in range(d + 1))),
                classical_array(d, q, 0, q),
                classical_array(d, q, 0, q**2),
                classical_array(d, q**2, 0, q),
                classical_array(d, q**2, 0, q**3),
                halved_array(2 * d, q),
                halved_array(2 * d + 1, q),
            ]
            for b, c in examples:
                assert modular_factor(b, c, p).degree() == 0
                assert rational_factor(b, c).degree() == 0
                count += 1
            b, c = classical_array(d, q, 0, 1)
            expected = VAR + b[0] if d % 2 else ONE
            assert rational_factor(b, c) == expected
            assert modular_factor(b, c, p) == reduce_polynomial(expected, p)
            count += 1

    # Singular four-cycle and cube, with a prime eligible for the generic modular test.
    for b, c, p, degree in [((2, 1), (1, 2), 3, 1), ((3, 2, 1), (1, 2, 3), 5, 2)]:
        factor = rational_factor(b, c)
        assert factor.degree() == degree
        assert modular_factor(b, c, p).rem(reduce_polynomial(factor, p)).is_zero
        count += 1
    return count


def verify_catalogue(path):
    results = json.loads(path.read_text())
    certified = 0
    prime_counts = {}
    for row in results["primitive"]:
        b, c = row["b"], row["c"]
        for p in primerange(2, 32):
            if all(ci % p for ci in c) and modular_factor(b, c, p).degree() == 0:
                assert rational_factor(b, c).degree() == 0
                prime_counts[p] = prime_counts.get(p, 0) + 1
                certified += 1
                break
    print(f"Modular certification through prime 31: {certified}/{len(results['primitive'])}")
    print(f"First certifying primes: {prime_counts}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogue", type=Path, help="Campaign distance-rank/results.json")
    args = parser.parse_args()
    print(f"Replayed {verify_examples()} family examples and singular controls.")
    if args.catalogue:
        verify_catalogue(args.catalogue)
