"""Exact finite cases of Coutinho–Guo 4.1. Run with Python's standard library."""
from collections import deque
from fractions import Fraction
from itertools import combinations
from math import prod


def odd_graph(k):
    vertices = list(map(set, combinations(range(2 * k + 1), k)))
    return [[j for j, other in enumerate(vertices) if not vertex & other] for vertex in vertices]


def distances(graph, root):
    dist = [-1] * len(graph)
    dist[root] = 0
    queue = deque([root])
    while queue:
        i = queue.popleft()
        for j in graph[i]:
            if dist[j] == -1:
                dist[j] = dist[i] + 1
                queue.append(j)
    return dist


def graph_scope(graph):
    rows = [distances(graph, i) for i in range(len(graph))]
    assert all(-1 not in row for row in rows)
    diameter = max(map(max, rows))
    counts = {}
    for row in rows:
        for j, d in enumerate(row):
            signature = tuple(sum(row[t] == level for t in graph[j]) for level in (d-1, d, d+1))
            if counts.setdefault(d, signature) != signature:
                raise ValueError("Graph is not distance-regular")
    primitive = True
    for d in range(1, diameter + 1):
        relation = [[j for j, value in enumerate(row) if value == d] for row in rows]
        if -1 in distances(relation, 0):
            primitive = False
    return diameter, primitive


def average_mixing(graph, eigenvalues):
    n = len(graph)
    result = [[Fraction(0) for _ in graph] for _ in graph]
    for theta in eigenvalues:
        # Lagrange projector E_theta = product_{mu != theta} (A-mu I)/(theta-mu).
        mat = [[int(i == j) for j in range(n)] for i in range(n)]
        others = [mu for mu in eigenvalues if mu != theta]
        for mu in others:
            mat = [[sum(mat[v][j] for v in graph[i]) - mu * mat[i][j]
                    for j in range(n)] for i in range(n)]
        denom = prod(theta - mu for mu in others)
        for i in range(n):
            for j in range(n):
                if sum(mat[v][j] for v in graph[i]) != theta * mat[i][j]:
                    raise ValueError("Supplied spectrum fails the adjacency polynomial check")
                result[i][j] += Fraction(mat[i][j], denom) ** 2
    assert all(sum(row) == 1 for row in result)
    return result


def exact_rank(matrix):
    rows = [row[:] for row in matrix]
    rank = 0
    for j in range(len(rows[0])):
        pivot = next((i for i in range(rank, len(rows)) if rows[i][j]), None)
        if pivot is None:
            continue
        rows[rank], rows[pivot] = rows[pivot], rows[rank]
        for i in range(rank + 1, len(rows)):
            factor = rows[i][j] / rows[rank][j]
            rows[i] = [x - factor*y for x, y in zip(rows[i], rows[rank])]
        rank += 1
    return rank


if __name__ == "__main__":
    cycle = [[(i - 1) % 4, (i + 1) % 4] for i in range(4)]
    cases = [("four-cycle", cycle, [-2, 0, 2], (2, False), 2),
             ("Petersen", odd_graph(2), [3, -2, 1], (2, True), 10),
             ("odd graph O4", odd_graph(3), [4, -3, 2, -1], (3, True), 35)]
    for name, graph, spectrum, expected_scope, expected_rank in cases:
        scope = graph_scope(graph)
        rank = exact_rank(average_mixing(graph, spectrum))
        print(f"{name}: diameter {scope[0]}, primitive {scope[1]}, rank {rank}/{len(graph)}")
        assert (scope, rank) == (expected_scope, expected_rank)
