# Golay 43-CNOT search by Clifford block replacement

The search used the published preparation and the signed 44-CNOT graph circuits in receipts 000000 through 000808 at revision `0d4a8288`. Receipts 000490 and 000563 have cost 45 and were excluded. Duplicate normalized inverse schedules were removed. Stim 1.16.0 checked the signed graph circuits against the cyclic 23-qubit logical zero before the search. The recorded input includes 806 distinct schedules.

The search tried blocks of two through six entanglers on at most four wires. It selected subsequences that could be brought together by moving each selected gate left across intervening omitted gates on disjoint wires or with matching axes on shared wires. For each block it looked for a strictly shorter exact Clifford implementation. It then tried substitutions that preserve the stabilizer state entering that block. The search found no shortening. The best signed certificate remained the 44-CNOT control, which passes all 23 generator checks in the repository verifier.

| Measurement | Count |
|---|---:|
| Movable blocks | 361,066 |
| Distinct normalized block words | 4,335 |
| Blocks with a stabilizer supported on their wires | 183,627 |
| State-dependent coset proposals, including repeats | 65,173,513 |
| Verified 43-CNOT preparations | 0 |

## Why the checks work

A binary Clifford matrix maps each input wire's X and Z into a two-dimensional Pauli span. The three nonzero vectors of that span determine the block's equivalence class under independent input Cliffords up to signs. Appending a controlled Pauli acts on each of these spans by left multiplication. All free single-wire Cliffords can be moved to the input by changing the axes of controlled Paulis. The C++ program uses breadth-first search to enumerate the cosets reachable at depth four and one inverse transition to test depth five. It keeps the generating word for each reached class. The Python exporter recovers and verifies the exact signed local correction with Stim.

For each contextual test the program finds the subgroup of stabilizers confined to the block wires by eliminating the outside coordinates of every input stabilizer row. For any nonzero member `s` and Pauli `v` commuting with it, the binary transformation `x ↦ x + ⟨v,x⟩s + ⟨s,x⟩v` preserves the incoming binary stabilizer group. Every input stabilizer row restricts to a Pauli commuting with `s`, so the change either leaves the row alone or adds the full stabilizer `s`. The transvection about `s` also preserves the group. The program tests these transformations individually and checks whether the adjusted block admits a strictly shorter word. A candidate must still produce a signed forward circuit passing both Stim and the independent repository checker. The exhaustion applies to these specific movable blocks and transformations. The general 43-CNOT problem remains open.

## Replay

Run from the lab repository using Bash or Zsh. The original input revision was `0d4a8288`. Use C++17, Python and Stim 1.16.0. The first command compiles the search. The replay checks a three-entangler SWAP and a cancellation as unitary fixtures, and a removable CNOT in a CNOT chain on a product state as a contextual fixture.

```sh
repo=$(git rev-parse --show-toplevel)
work=$(mktemp -d)
cp "$repo/campaign/golay-block-resynthesis/"{resynthesis.cpp,replay.py} "$work/"
cd "$work"
c++ -std=c++17 -O3 resynthesis.cpp -o resynthesis
uv run --with stim==1.16.0 python replay.py "$repo" --context
(cd "$repo" && python3 -m checks.golay_certificate "$work/best.json")
```

`result.json` records the exact revision, source SHA-256 hashes, normalized input SHA-256, fixtures, search counts and verifier result. The replay generates `schedules.txt` in the temporary directory. Omit `--context` to repeat the unitary-only comparison.
