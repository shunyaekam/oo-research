# A43 · Boundary isolation in Clifford circuits

Working proof for independent review. [Liu, McGinley, Schuster and Gosset, Eqs. (2)–(5)](https://arxiv.org/html/2608.12255v1). [Initial one-site argument](../../campaign/scouting/68a739dfb31cdc04b17ceb24.json).

Fix any admissible constant depth d. Take an L by L grid (n=L²). Put a square A of side floor(log L) near one corner and a square C of side floor(L/4) at the opposite corner. B is the rest. Both the distance between A and C and the side of C are of order L, while the boundary of A grows like log L. Fix k=1 and O=I.

Only gates crossing the cut can entangle A with its exterior. At most 4d floor(log L) gates cross, by nearest-neighbor brickwork. The independent uniform two-qubit Clifford group modulo phase has a fixed finite order M. The event that every crossing gate is identity modulo phase therefore has probability at least M^(-4d floor(log L)). Internal gates are unrestricted. On this event the output factorizes across the cut from the product input. Measuring B and discarding C leaves A pure for every positive-probability outcome. Its min-entropy is zero.

This gives a failure probability at least an inverse polynomial in L. Equation (5) requires at most a polynomial in L times an exponentially decreasing function of L, which is eventually smaller, for any fixed positive rate and polynomial prefactor. Clause (ii)'s positive uniform boundary coefficient is incompatible with these probabilities even along growing boundaries. The choice of O makes clause (i) vacuous in this test. This argument concerns the Clifford formulation under the printed uniform quantifiers. It gives no contradiction to the noisy-sampling conclusion, typical-circuit observations, or an entropy bound with a separate boundary-dependent failure term.

Review the precise sampling of U_AB, possible restrictions on admissible geometry or uniformity, later corrections and prior art. This draft carries no solution credit.
