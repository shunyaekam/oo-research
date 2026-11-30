"""Exact average mixing for KG(2k+1,k) using the intersection size with one root."""
from fractions import Fraction
from math import comb, prod


def adjacent(column):
    """A neighbor omits one element of the complement of the current k-set."""
    k = len(column) - 1
    return [(s + 1) * column[k - s] + ((k - s) * column[k - s - 1] if s < k else 0)
            for s in range(k + 1)]


def mixing(k):
    if k < 1:
        raise ValueError("k must be positive")
    n = comb(2 * k + 1, k)
    counts = [comb(k, s) * comb(k + 1, k - s) for s in range(k + 1)]
    spectrum = [(-1)**i * (k + 1 - i) for i in range(k + 1)]
    projectors = []
    for theta in spectrum:
        column = [0] * k + [1]
        others = [mu for mu in spectrum if mu != theta]
        for mu in others:
            column = [a - mu * x for a, x in zip(adjacent(column), column)]
        assert adjacent(column) == [theta * x for x in column]
        scale = prod(theta - mu for mu in others)
        projectors.append([Fraction(x, scale) for x in column])
    assert list(map(sum, zip(*projectors))) == [0] * k + [1]
    h = [sum(x*x for x in values) for values in zip(*projectors)]
    assert sum(c*x for c, x in zip(counts, h)) == 1
    rank = 0
    for p in projectors:
        multiplicity = n * p[k]
        assert multiplicity.denominator == 1 and multiplicity > 0
        eigenvalue = sum(c*x*y for c, x, y in zip(counts, p, h)) / p[k]
        assert eigenvalue >= 0
        if eigenvalue:
            rank += int(multiplicity)
    return h, rank
