"""Replay dense controls, then extend the same exact rank test with symmetry."""
from math import comb
from statistics import median
from time import perf_counter
from itertools import combinations
import json
import platform
from odd_graph_mixing import mixing
from quantum_walk_rank import average_mixing, exact_rank, odd_graph


def run():
    rows = []
    for k in (1, 2, 3, 4):
        graph = odd_graph(k)
        vertices = list(map(set, combinations(range(2*k+1), k)))
        spectrum = [(-1)**i * (k+1-i) for i in range(k+1)]
        times = [[], []]
        for repeat in range(3):
            for mode in ([0, 1] if repeat % 2 == 0 else [1, 0]):
                start = perf_counter()
                if mode == 0:
                    dense = average_mixing(graph, spectrum)
                    dense_rank = exact_rank(dense)
                else:
                    h, rank = mixing(k)
                times[mode].append(perf_counter() - start)
            assert all(dense[i][j] == h[len(v & w)] for i,v in enumerate(vertices)
                       for j,w in enumerate(vertices))
            assert rank == dense_rank
        rows.append(dict(k=k, vertices=len(vertices), rank=rank, dense_seconds=times[0],
                         symmetry_seconds=times[1], ratio_of_medians=median(times[0])/median(times[1])))
    larger = []
    for k in range(5, 33):
        start = perf_counter()
        _, rank = mixing(k)
        larger.append(dict(k=k, vertices=comb(2*k+1,k), rank=rank, seconds=perf_counter()-start))
    return dict(python=platform.python_version(), machine=platform.machine(), matched=rows, extensions=larger)


if __name__ == '__main__':
    print(json.dumps(run(), indent=2))
