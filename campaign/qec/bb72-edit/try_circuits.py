"""Try BB72 changes at the proven minimum CNOT count. Standard library only."""
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
from random import Random

from hitting import HITTING_SETS

HERE = Path(__file__).resolve().parent


def image(word, gates, sector):
    for control, target in gates:
        source, dest = (control, target) if sector == "X" else (target, control)
        if word & (1 << source):
            word ^= 1 << dest
    return word


def add(basis, word):
    while word:
        pivot = word.bit_length() - 1
        if pivot not in basis:
            basis[pivot] = word
            return
        word ^= basis[pivot]


def low_weight_rank(generators):
    # Coincident remainders of half words give *all* differences in the
    # generator space of weight <=6, spanned by differences to one representative.
    basis = {}
    for g in generators:
        add(basis, g)
    syndromes = []
    for i in range(72):
        q = 1 << i
        for pivot in sorted(basis, reverse=True):
            if q & (1 << pivot):
                q ^= basis[pivot]
        syndromes.append(q)
    by_syndrome = {0: 0}
    short = {}
    for length in (1, 2, 3):
        for sites in combinations(range(72), length):
            word = syndrome = 0
            for i in sites:
                word |= 1 << i
                syndrome ^= syndromes[i]
            rep = by_syndrome.setdefault(syndrome, word)
            add(short, word ^ rep)
    return len(short)


def minimum_through_six(checks, stabilizers):
    """Inspect all same-syndrome pairs of half words; return a smallest nontrivial difference."""
    columns = [sum(((row >> i) & 1) << j for j, row in enumerate(checks)) for i in range(72)]
    basis = {}
    for g in stabilizers:
        add(basis, g)
    pivots = sorted(basis, reverse=True)
    groups = {0: [0]}
    best = None
    for size in (1, 2, 3):
        for sites in combinations(range(72), size):
            word = syndrome = 0
            for i in sites:
                word |= 1 << i
                syndrome ^= columns[i]
            group = groups.setdefault(syndrome, [])
            for other in group:
                diff = word ^ other
                if best is not None and diff.bit_count() >= best.bit_count():
                    continue
                residue = diff
                for pivot in pivots:
                    if residue & (1 << pivot):
                        residue ^= basis[pivot]
                if residue:
                    best = diff
            group.append(word)
    return [i for i in range(72) if best & (1 << i)] if best is not None else None


def main():
    rng = Random(20261204)
    entries = json.loads((HERE / 'bb72-source.json').read_text())
    logicals = {s: [sum(1 << i for i in row) for row in rows]
                for s, rows in json.loads((HERE / 'logical-supports.json').read_text()).items()}
    checks = {s: [sum(bit << i for i, bit in enumerate(row)) for row in entries['H_' + s]]
              for s in ('X', 'Z')}
    assert {low_weight_rank(gens) for gens in checks.values()} == {30}
    counts = Counter()
    rank_pairs = Counter()
    for _ in range(16000):
        controls = HITTING_SETS['X'].copy()
        targets = HITTING_SETS['Z'].copy()
        rng.shuffle(controls)
        rng.shuffle(targets)
        gates = list(zip(controls, targets))
        if any(c == t for c, t in gates):
            continue
        counts['tested'] += 1
        if any(image(v, gates, s).bit_count() <= 6 for s, rows in logicals.items() for v in rows):
            counts['has_short_logical'] += 1
            continue
        counts['passed_original_logical_screen'] += 1
        # Bound local work explicitly; every skipped survivor is reported.
        if counts['basis_tests'] >= 24:
            counts['untested_basis'] += 1
            continue
        counts['basis_tests'] += 1
        changed = {s: [image(v, gates, s) for v in checks[s]] for s in ('X', 'Z')}
        ranks = tuple(low_weight_rank(changed[s]) for s in ('X', 'Z'))
        x = minimum_through_six(changed['Z'], changed['X'])
        z = minimum_through_six(changed['X'], changed['Z'])
        print("Circuit:", gates, "shortest X/Z supports through weight six:", x, z)
        rank_pairs[ranks] += 1
        if ranks == (30, 30) and x is None and z is None:
            print("Sparse candidate requiring exact distance:", gates)
            counts['requires_distance_test'] += 1
    print(dict(sorted(counts.items())))
    print("Weight-six stabilizer ranks (X,Z):", sorted(rank_pairs.items()))


if __name__ == '__main__':
    main()
