"""A four-state negative control for inferring a common gap from one observable."""
from fractions import Fraction as F
from itertools import product

states = list(product((-1, 1), repeat=2))


def step(q, a, b):
    return (1 + q * a * b) / 2


def check(q):
    # Each coordinate is a symmetric sign process. Its sign is an exact eigenvector.
    r = F(1, 2)
    matrix = [[step(r, x, u) * step(q, y, v) for u, v in states] for x, y in states]
    for row in matrix:
        assert sum(row) == 1 and min(row) > 0
    modes = [[1 for x, y in states], [x for x, y in states],
             [y for x, y in states], [x*y for x, y in states]]
    for i, (mode, value) in enumerate(zip(modes, (1, r, q, r*q))):
        for j, other in enumerate(modes):
            assert sum(a*b for a, b in zip(mode, other)) == (4 if j == i else 0)
        assert [sum(a*b for a, b in zip(row, mode)) for row in matrix] == [value*b for b in mode]
    evolved = modes[1]
    for t in range(10):
        assert sum(a*b for a, b in zip(modes[1], evolved)) / F(4) == r**t
        evolved = [sum(a*b for a, b in zip(row, evolved)) for row in matrix]
    return 1 - max(r, q)


if __name__ == "__main__":
    for q in (F(1,2), F(9,10), F(99,100), F(999,1000)):
        print(f"hidden eigenvalue {q}, observed eigenvalue 1/2, transition gap {check(q)}")
