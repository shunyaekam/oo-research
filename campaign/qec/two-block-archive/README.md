# Dihedral two-block CSS code audit

This follow-on to [oo-research issue #26](https://github.com/shunyaekam/oo-research/issues/26) checks dihedral groups D_m of order 2m for 3 ≤ m ≤ 18. The code length is n = 4m. The dimension filter is k ≥ 12 and 6k ≥ n. The distance target is at least seven and the check weight is at most six.

| Support sizes | Translation-reduced pairs | Dimension-qualified | Connected among qualified | Verified logical of weight at most six |
| --- | ---: | ---: | ---: | ---: |
| 3+3 | 146,292 | 540 | 0 | 540 |
| 2+3 | 19,272 | 360 | 0 | 360 |
| 2+4 | 165,570 | 17,803 | 11,815 | 17,803 |
| Total | 331,134 | 18,703 | 11,815 | 18,703 |

The count is exhaustive within the specified group orders and support splits with a noncommuting pair in at least one normalized support. Counts are for support pair representatives under independent left translations. Further code equivalences can identify different representatives. A noncommuting support does not establish inequivalence to every presentation over an abelian group.

For 3+3, the qualified (n,k) frequencies are 18 at (36,12), 24 at (48,16), 30 at (60,20), 432 at (72,12), and 36 at (72,24). All 540 split into components of 12 or 24 qubits. There are 107, 369, and 64 exhibited logicals of weight two, four, and six respectively. These are frequencies of rejection certificates. They do not give the minimum distance of each code.

## Construction and certificates

A group element written r^i s^j has label i+mj, where 0 ≤ i < m and j is zero or one. At group position x, the regular permutation operators are L_a x = ax and R_b x = xb^-1. Sum distinct left permutations into A and distinct right permutations into B over GF(2). The check matrices are H_X = [A | B] and H_Z = [B^T | A^T]. The actions commute across sides, so the CSS checks commute. Both matrix row weights and the total qubit degree equal the sum of the support weights. The CSS dimension is n - rank(H_X) - rank(H_Z).

For a support S, choose the lexicographically smallest sorted set a^-1 S over a in S. Any left translation that puts the identity in the translated support is indexed by such an a. Hence these are representatives of all translation orbits. For permutation operators P and Q implementing the two normalizations, apply the common column permutation diag(Q^-1,P^-1) in both check matrices and the row permutation PQ in H_X. Because A commutes with Q and B commutes with P, this produces the check matrices for A' = PA and B' = QB. Reversing the two support sizes is covered by exchanging the qubit blocks and relabeling the group coordinates by inversion, which interchanges the regular actions.

The rank sieve uses integer bit-packed GF(2) row elimination. Enumerate every coordinate subset of size at most three and pair subsets with the same syndrome and different classes modulo the opposite stabilizer rowspace. The symmetric difference is a nontrivial logical of weight at most six. Any logical of that weight admits such a split. The separate Python checker reconstructs every candidate, checks both ranks, row weights, CSS commutation, exact witness validity and Tanner connectivity, and enumerates all raw supports to reconstruct the translation orbit counts.

Controls include repetition codes of distance six and seven, a trivial quotient, the toric CSS [[18,2,3]] code, and Bravyi et al.'s [[72,12,6]] code. For the latter, the control independently verifies the dimension and finds a weight-six witness with no logical of weight at most five in either CSS sector.

## Archive and board comparison

The [earlier board dead end in PR #636](https://github.com/Okidoki9903/unsolved-science/pull/636) examined regular abelian 3+3 supports. [Lin and Pryadko, 2024](https://arxiv.org/html/2306.16400) characterized disconnected two-block codes through double cosets and enumerated connected codes of these weights over a wider range of groups and sizes. [Lee, 2026](https://arxiv.org/html/2610.13880) ran a broader thresholded weight-six census with connectivity checks. The present local sweep supplies an independent fixed-threshold and connectivity audit. It yielded zero record candidates.

The archive checker parses the two [Lin–Pryadko deposits](https://github.com/QEC-pages/2BGA-codes), comprising 1,586 abelian rows and 71,051 nonabelian rows. Distances below are reported in the archive. The table filter is independent of the local dihedral calculation and does not recertify archived distances or code equivalence.

| Comparison | Size, rate, dimension and weight-qualified rows | At distance target | Highest reported distance among qualified rows |
| --- | ---: | ---: | ---: |
| n≤72, k≥12, rate≥1/6, weight≤6, d≥7 | 368 | 0 | 6 |
| n≤144, k≥12, rate≥1/12, weight≤6, d≥13 | 6,984 | 0 | 10 |
| n≤144, rate≥0.15, weight≤6, d≥7 | 3,712 | 0 | 6 |

At the first threshold the two best deposit rows are weight-six [[72,12,6]] codes on SmallGroup(36,14) and SmallGroup(36,11). At the second threshold the strongest deposit row is weight-six [[144,12,10]] on SmallGroup(72,13). The published [[144,12,12]] BB benchmark is outside the abelian archive's length cap of 100. Both published BB references are in [Bravyi et al., Table 3](https://arxiv.org/html/2308.07915). The deposited enumeration concerns connected codes and its length cap differs across the two group families.

## Replay

Compile with a C++17 compiler with unsigned 128-bit integer support, such as Clang or GCC. Python uses only the standard library.

    c++ -std=c++17 -O3 -Wall -Wextra search_weighted.cpp -o search_weighted
    ./search_weighted 3 3 > results-33.log
    ./search_weighted 2 3 > results-23.log
    ./search_weighted 2 4 > results-24.log
    python3 verify.py results-33.log 3 3
    python3 verify.py results-23.log 2 3
    python3 verify.py results-24.log 2 4

For the independent published table screen, use the two zip files from the linked archive and run the command below.

    python3 archive_screen.py abelian.zip nonabelian.zip

[Portable sweep and verifier](oo-dihedral-dec04-replay.tar.gz). The connected-code comparisons reproduce the scope of earlier published enumerations. The archive screen uses reported distances. [Original deposited tables](https://github.com/QEC-pages/2BGA-codes/tree/403d194c3f98f0cadc236aecbc4a8b6139ccf23c)
