"""Integer controls for the two-matching proof, including extra vertices and degeneracy."""
from itertools import combinations
from math import prod


def verify(v, k, weights):
    vertices = list(map(frozenset, combinations(range(v), k)))
    root = vertices[0]
    outer = sorted(set(range(v)) - root)
    edges = [list(zip(sorted(root), outer[offset:offset+k])) for offset in (0, 1)]
    columns = [[prod(int(a in t) - int(b in t) for a,b in matching) for t in vertices]
               for matching in edges]
    assert [x*y for x,y in zip(*columns)] == [int(t == root) for t in vertices]
    scalar = None
    for f in columns:
        hf = [sum(weights[len(t & u)]*x for u,x in zip(vertices,f)) for t in vertices]
        assert hf == [hf[0]*x for x in f]
        if scalar is not None:
            assert scalar == hf[0]
        scalar = hf[0]


if __name__ == "__main__":
    for v in range(3, 12):
        for k in range(1, (v-1)//2 + 1):
            for weights in ([1]+[0]*k, [1]*(k+1), [(-2)**s for s in range(k+1)]):
                verify(v, k, weights)
    print("All matching, eigenvalue and singleton-support controls passed.")
