"""Replay a component-and-pair certificate for the exact BB72 hitting number."""
import itertools
import json
from pathlib import Path

ROOT = Path(__file__).parent
HITTING_SETS = {
    "X": [0, 1, 2, 3, 4, 5, 18, 19, 20, 36, 39, 42, 45, 48, 51, 54, 60, 69],
    "Z": [0, 3, 6, 9, 12, 15, 18, 24, 30, 36, 37, 38, 39, 40, 41, 55, 57, 59],
}


def components(edges):
    adjacency = {v: set() for v in set().union(*edges)}
    for edge in edges:
        for vertex in edge:
            adjacency[vertex].update(edge)
    unseen = set(adjacency)
    result = []
    while unseen:
        first = min(unseen)
        unseen.remove(first)
        component = [first]
        for vertex in component:
            children = adjacency[vertex] & unseen
            component.extend(sorted(children))
            unseen -= children
        result.append(set(component))
    return result


def main():
    data = json.loads((ROOT / "logical-supports.json").read_text())
    report = {}
    for sector, words in sorted(data.items()):
        supports = [set(word) for word in words]
        assert len(supports) == 84 and all(len(edge) == 6 for edge in supports)
        one_sided = [edge for edge in supports if len({v // 36 for v in edge}) == 1]
        assert len(one_sided) == 72
        groups = components(one_sided)
        assert len(groups) == 6 and set().union(*groups) == set(range(72))
        certificate = []
        for group in groups:
            group_edges = [edge for edge in one_sided if edge <= group]
            assert len(group) == 12 and len(group_edges) == 12
            for pair in itertools.combinations(group, 2):
                assert any(edge.isdisjoint(pair) for edge in group_edges)
            certificate.append({"qubits": sorted(group), "supports": len(group_edges),
                                "pairs_checked": len(list(itertools.combinations(group, 2)))})
        witness = HITTING_SETS[sector]
        assert len(set(witness)) == 18 and all(not edge.isdisjoint(witness) for edge in supports)
        report[sector] = {"supports": len(supports), "one_sided_supports": len(one_sided),
                          "components": certificate, "minimum_hitting_sites": 18,
                          "hitting_set": witness}
    (ROOT / "hitting-result.json").write_text(json.dumps(report, indent=2) + "\n")
    print("Verified exact X and Z hitting numbers of 18 using six components each.")


if __name__ == "__main__":
    main()
