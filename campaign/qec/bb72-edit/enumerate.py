"""Enumerate the pure minimum-weight BB72 logical supports exactly."""
from collections import defaultdict
from itertools import combinations
import json
from pathlib import Path

ROOT = Path(__file__).parent


def add_row(basis, row):
    while row:
        pivot = row.bit_length() - 1
        if pivot not in basis:
            basis[pivot] = row
            break
        row ^= basis[pivot]


def residue(basis, row):
    for pivot in sorted(basis, reverse=True):
        if row & (1 << pivot):
            row ^= basis[pivot]
    return row


def to_support(word):
    return [i for i in range(word.bit_length()) if word & (1 << i)]


def logical_supports(checks, stabilizers):
    n = len(checks[0])
    columns = [sum(row[i] << j for j, row in enumerate(checks)) for i in range(n)]
    basis = {}
    for row in stabilizers:
        add_row(basis, sum(bit << i for i, bit in enumerate(row)))

    triples = defaultdict(list)
    for i, j, k in combinations(range(n), 3):
        syndrome = columns[i] ^ columns[j] ^ columns[k]
        triples[syndrome].append((1 << i) | (1 << j) | (1 << k))

    supports = set()
    for group in triples.values():
        for left, right in combinations(group, 2):
            if not left & right and residue(basis, union := left | right):
                supports.add(union)
    return sorted(supports)


def main():
    data = json.loads((ROOT / "bb72-source.json").read_text())
    x = logical_supports(data["H_Z"], data["H_X"])
    z = logical_supports(data["H_X"], data["H_Z"])
    result = {sector: sorted(map(to_support, words)) for sector, words in [("X", x), ("Z", z)]}
    print({sector: len(supports) for sector, supports in result.items()})
    (ROOT / "logical-supports.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
