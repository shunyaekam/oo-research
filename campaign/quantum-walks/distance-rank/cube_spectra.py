"""Compare closed mixing spectra with exact adjacency-projector calculations."""
from fractions import Fraction
from itertools import combinations
from math import comb


def balance(size):
    return Fraction(comb(size, size // 2), 2**size) if size % 2 == 0 else Fraction(0)


def predicted(kind, n, mask):
    s = mask.bit_count()
    if s == 0:
        return Fraction(1)
    a, b = balance(s), balance(n - s)
    if kind == "folded":
        if s == n:
            return 2 * a if n % 4 == 0 else Fraction(0)
        return a
    if kind == "halved":
        return a + b - a * b
    # Here mask and its complement represent the same character.
    return a + b - (2 * a * b if n % 4 == 0 else 0)


def verify(kind, n):
    import sympy as sp

    full = 2**n - 1
    folded = kind != "halved"
    halved = kind != "folded"

    def representative(v):
        return min(v, v ^ full) if folded else v

    vertices = sorted({representative(v) for v in range(2**n)
                       if not halved or v.bit_count() % 2 == 0})
    generators = {representative(sum(1 << i for i in indices))
                  for indices in combinations(range(n), 2 if halved else 1)}
    neighbors = {v: [representative(v ^ g) for g in generators] for v in vertices}
    # Recover the true adjacency spectrum from the graph's distance partition.
    layers = {0: 0}
    frontier = {0}
    while frontier:
        next_layer = {w for v in frontier for w in neighbors[v] if w not in layers}
        layers.update({w: 1 + layers[next(iter(frontier))] for w in next_layer})
        frontier = next_layer
    assert len(layers) == len(vertices)
    rows = {}
    diameter = max(layers.values())
    for v in vertices:
        row = tuple(sum(layers[w] == i for w in neighbors[v]) for i in range(diameter + 1))
        assert rows.setdefault(layers[v], row) == row
    q = sp.Matrix([rows[i] for i in range(diameter + 1)])
    spectrum = sorted(q.eigenvals())
    assert len(spectrum) == diameter + 1
    column = sp.eye(diameter + 1)[:, 0]
    mixing = sp.zeros(diameter + 1, 1)
    for theta in spectrum:
        p = column
        for other in spectrum:
            if theta != other:
                p = (q * p - other * p) / (theta - other)
        assert q * p == theta * p
        mixing += p.multiply_elementwise(p)
    assert sum(mixing[layers[v]] for v in vertices) == 1
    characters = [t for t in range(2**n)
                  if (not folded or t.bit_count() % 2 == 0)
                  and (not halved or t < (full ^ t))]
    assert len(characters) == len(vertices)
    # The mixing matrix is translation invariant, so its first column suffices.
    # Group equal character weights and layer/sign counts for efficient replay.
    rank = 0
    for t in characters:
        by_layer = [0] * (diameter + 1)
        for v in vertices:
            by_layer[layers[v]] += (-1)**((t & v).bit_count() % 2)
        actual = sum(int(count) * value for count, value in zip(by_layer, mixing))
        assert actual == predicted(kind, n, t), (kind, n, t, actual)
        rank += int(bool(actual))
    expected_rank = len(vertices)
    if kind == "folded" and n % 4 == 2:
        expected_rank -= 1
    if kind == "halved" and n % 2 == 0:
        expected_rank //= 2
    assert rank == expected_rank
    return len(vertices), rank


def verify_detuning(n, epsilon):
    """Build the site Hamiltonian and average its actual projectors as full matrices."""
    import sympy as sp

    full = 2**n - 1
    size = 2**(n - 1)
    adjacency = sp.zeros(size)
    for site in range(size):
        for i in range(n):
            dest = site ^ (1 << i)
            adjacency[site, min(dest, dest ^ full)] += 1 + (epsilon if i == 0 else 0)
    assert adjacency == adjacency.T
    identity = sp.eye(size)
    eigenvalues = list(adjacency.eigenvals())
    mixing = sp.zeros(size)
    for theta in eigenvalues:
        projector = identity
        for other in eigenvalues:
            if theta != other:
                projector = projector * (adjacency - other * identity) / (theta - other)
        mixing += projector.multiply_elementwise(projector)
    assert mixing.rank() == (size // 2 if epsilon else size)
    for site in range(size):
        assert (mixing[:, site] == mixing[:, site ^ 1]) == bool(epsilon)
    for t in range(2**n):
        if t.bit_count() % 2:
            continue
        wave = sp.Matrix([(-1)**((t & v).bit_count() % 2) for v in range(size)])
        expected = 0 if epsilon and t & 1 else balance(t.bit_count())
        assert mixing * wave == expected * wave


if __name__ == "__main__":
    total = cases = 0
    for family, start in [("folded", 3), ("halved", 3), ("folded-halved", 6)]:
        for dimension in range(start, 11, 2 if family == "folded-halved" else 1):
            size, rank = verify(family, dimension)
            print(f"{family:14} n={dimension:2} vertices={size:3} rank={rank:3}")
            total += size
            cases += 1
    print(f"{cases} graphs, {total} character eigenvalues checked exactly")
    for n in [3, 5]:
        for epsilon in [0, Fraction(-1, 5), Fraction(1, 5), Fraction(1, 101)]:
            verify_detuning(n, epsilon)
    print("8 weighted site-matrix replays matched ranks, paired columns and all modes")
