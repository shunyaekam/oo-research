# Weight-six basis obstruction for 74 PHYS-0001 near misses

I screened the QEC Challenge catalogue at commit `b60b1fc5a0a83fe303e61c5f769ccbea88bd0296` for entries whose reported `[[n,k,d]]` meet either of PHYS-0001's finite parameter sets before enforcing check weight. The large set requires n ≤ 144, k ≥ 12 and d > 12. The small set requires n ≤ 72, k/n ≥ 1/6 and d > 6. The sample contains 74 distinct files, of which 40 are CSS and 34 use general Pauli generators. The large set contains 23 files and the small set contains 52 files. One file belongs to both. The selection criterion uses the reported distance as a screening value, including distance upper bounds. The obstruction holds independently of each distance claim. [Pinned QEC Challenge catalogue](https://github.com/unitaryfoundation/qldpc-challenge/tree/b60b1fc5a0a83fe303e61c5f769ccbea88bd0296/codes) · [Pinned Unsolved Science frontier](https://github.com/Okidoki9903/unsolved-science/blob/8d9dae2b209316a83b3815da95d7df77185dd7d0/web/data/shards/flagship.json)

**Result.** Each of the 74 pinned stabilizer groups has zero nonidentity stabilizers of Pauli weight at most six. Therefore no generator change, coordinate permutation, or product of single-qubit Clifford gates can make any of these groups meet the weight-six requirement. A CSS stabilizer has the union of its pure-component supports, so ruling out every nonzero short word in each pure span also rules out short mixed stabilizers. The result concerns the listed groups and support-preserving changes. Ancillas, changes to the code space, and more general encodings fall outside the calculation.

## Exact check

For each input I checked commutation and reconciled the generator rank with the stored logical qubit count. Row reduction gives a linear quotient map whose kernel is the original stabilizer span. Every support of weight at most six is a union of two disjoint supports with at most three sites each. Their quotient images coincide precisely when their sum is in the stabilizer span. For each syndrome class, the differences between one representative and every other member generate all pair differences within that class. This gives the rank of the span of every stabilizer up to weight six.

For CSS inputs, the pure spans are processed separately. For general inputs, each selected site takes one of the three nonidentity Pauli labels. The C++ implementation used 102,315,631 half words across 34 inputs. Its 64-bit projection groups equal full syndromes together, and the complete binary quotient images are compared inside each collision group. This prevents hash collisions from changing the result. I cross-checked the algorithms against direct enumeration on 560 small binary examples and 144 small Pauli examples.

## Controls and prior results

- The upstream PHYS-0001 verifier independently reports the published BB72 control as `[[72,12,6]]` with exact d = 6 and maximum check weight 6. This is the existing benchmark. [Bravyi et al., Nature 2024](https://doi.org/10.1038/s41586-024-07107-7) · [Merged M1 verification](https://github.com/Okidoki9903/unsolved-science/pull/7)
- The screened `[[72,14,8]]` was published with checks of weight eight. The pinned span has rank 29 in each pure sector and no nonzero short checks. Each original check is even-weight, so the smallest nonidentity stabilizer has exactly weight eight. [Lu, Yang and Guo](https://arxiv.org/abs/2609.06572) · [Independent distance work](https://arxiv.org/abs/2611.08247)
- The screened `[[72,12,9]]` is a 2BGA construction by FarLab. Its pinned checks have weight ten, rank 30 in each sector, and no nonzero short checks. QEC Challenge lists exact code distance nine and separates it from the syndrome-extraction circuit distance. The pinned Unsolved Science verifier rejected both 72-qubit candidates at their original check weights and supplied only distance upper bounds. [QEC Challenge construction and evidence](https://qecchallenge.com/codes/72-12-9.html)
- An upstream PHYS-0001 PR studied the same kind of generator obstruction for 176- and 184-qubit pair-partition examples. Both examples fall outside the 144-qubit cap of this screen. [Prior PHYS-0001 basis study](https://github.com/Okidoki9903/unsolved-science/pull/4349)

## Replay

From the extracted offline bundle, run `PYTHON=python3.12 ./replay.sh` with Python ≥3.10 and a C++20 compiler. It validates the SHA-256 manifest, runs both small-case tests, reruns the scan, and compares the full JSON inventories. The included pinned tree and matrices let it run offline. If either cache is missing, the fetcher uses the GitHub CLI to recover the corresponding pinned public data. The largest general case stores about 195 MB of half words.

- `inputs.json` lists every matrix file and its SHA-256.
- `results.json` records both CSS sector ranks and inventories the general cases.
- `pauli-results.json` records the general stabilizer ranks and work counts.
- `official-bb72-control.json` records the upstream positive control on the pinned checker revision. The `official-reject-*.json` reports record its rejection of the original near-miss matrices.

These results rule out a specific search route. They leave both finite frontier records and the asymptotic family problem open.

[Download the offline replay](PHYS-0001-weight-six-basis-replay.tar.gz), extract it in a new directory, and run `bash replay.sh`. Bundle SHA-256: `634a604baa728f77596bf369aee3967819deeb7616e290c33c3e1eb455428379`. The bundle includes the pinned inputs, their license, human-readable code and expected outputs.
