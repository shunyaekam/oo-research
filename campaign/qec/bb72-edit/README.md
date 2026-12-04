# BB72 distance-raising conjugation requires at least 18 CNOTs

For the published `[[72,12,6]]` bivariate bicycle code, the minimum number of sites meeting every pure weight-six logical support is **18** in each of the X and Z sectors. Consequently any ancilla-free CNOT circuit on the 72 data qubits that conjugates this code to a code of distance greater than six needs at least 18 distinct control sites and 18 distinct target sites. It needs at least 18 CNOT gates. This is a necessary condition. The 18-site witnesses do not supply a gate sequence or establish that the gate bound is attainable. [Bravyi et al.](https://doi.org/10.1038/s41586-024-07107-7)

An X logical whose support contains no control is fixed by every CNOT because an X on a target is fixed. A Z logical whose support contains no target is fixed for the corresponding control-side reason. Unitary conjugation preserves nontrivial logical action, so any such logical certifies distance at most six after the circuit.

For arbitrary one-qubit gates interleaved with arbitrary two-qubit gates, the set of endpoints of the two-qubit gates must also hit every original pure weight-six logical support. If a support misses that set, the only gates that can act on its logical/operator support are one-qubit gates. They keep it on those six sites. Since each two-qubit operation contributes at most two endpoints, at least **nine two-qubit operations** are necessary in this setting. These statements concern code-space conjugation on the same 72 data sites. They do not bound encoder state preparation or asymptotic family distance.

## Certificate

The GF(2) enumerator joins disjoint triples of equal syndrome and eliminates stabilizers by row reduction. Every commuting weight-six support splits into two triples with equal syndrome. It returns 84 logical supports in each sector, with 36 supports in each physical half and 12 crossing the halves. Rowshan and Devitt independently published the matching Z-sector census in Table V. The support census is prior work. [Rowshan and Devitt](https://arxiv.org/abs/2609.39395)

For each sector the 72 one-sided supports split into six disjoint 12-qubit components, each containing 12 supports. Each of the 66 unordered pairs in every component misses a support, so every hitting set must contain at least three sites in each component. The explicit 18-site witnesses meet every one-sided and crossing support in their respective sector. The resulting lower bound uses only 396 pair checks per sector and can be confirmed without backtracking.

Run `PYTHON=python3.12 ./replay.sh` using Python 3.10 or later. The script authenticates the pinned input by SHA-256, enumerates both support sets, and verifies the component lower bounds and the two matching witnesses. [Pinned matrix artifact](https://github.com/Okidoki9903/unsolved-science/blob/8d9dae2b209316a83b3815da95d7df77185dd7d0/submissions/solutions/PHYS-0001/artifacts/rynkatze-bb72-12-6.json)

## Testing the first possible circuit size

We sampled 12,080 valid ordered 18-CNOT circuits using one certified X control cover and one certified Z target cover. In 12,079 circuits an original weight-six logical still had weight six or less. The remaining circuit grew all 168 original pure weight-six logicals. A fresh enumeration on its transformed code found different weight-six logicals in both sectors and ruled out smaller pure logicals. Its weight-at-most-six check spans had ranks 16 and 17 where 30 per sector were needed. The circuit therefore misses both the distance and sparse-check targets. The result applies to this sample. Replay with `python3.12 try_circuits.py`. The program prints the surviving circuit and the two shortest logical witnesses.

For future searches, test all original weight-six logicals first. Only survivors need the full syndrome search and the check-basis test. The 18-site cover is necessary and the sample demonstrates why satisfying it is insufficient. [Board submission for the gate-count obstruction](https://github.com/Okidoki9903/unsolved-science/pull/4559)
