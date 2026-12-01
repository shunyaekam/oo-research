# Observability gives an integer full-rank test

For an adjacency quantum walk on a connected distance-regular graph of positive diameter d, the average mixing matrix has full rank if and only if the following integer matrix has row rank d over the rationals. This statement assumes the array comes from the stated graph. It is also a conditional test on arrays of unknown realizability.

Let B be the (d+1)-by-(d+1) distance quotient with lower diagonal c_i, main diagonal a_i and upper diagonal b_i. Its row sum is k. Let o be the row of all ones. Use rows

    o(B−kI), o(B−kI)B, …, o(B−kI)B^(d−1).

**Proof.** B has distinct eigenvalues k and θ_1 through θ_d. The right eigenvector u(θ) whose first coordinate is 1 is the cosine sequence. On this adjacency eigenspace the uniform sum of normalized distance matrices acts by o u(θ). Its kernel equals the kernel of the average mixing matrix by the positive Schur-square identity in the [distance-rank note](README.md). The principal eigenspace survives since o u(k)=d+1.

Multiply the displayed row matrix on the right by the eigenvector basis. Its principal column vanishes. Column i for each remaining θ_i is the Vandermonde column (1,θ_i,…,θ_i^(d−1)) multiplied by (θ_i−k)o u(θ_i). Distinct eigenvalues give linearly independent Vandermonde columns. Row rank d is therefore equivalent to survival of every nonprincipal mode. A nonzero d-rowed minor modulo any prime certifies a nonzero integer minor. A modular failure is inconclusive. The exact polynomial checker resolves those cases. This uses the classical walk-matrix rank argument from control theory. [Godsil](https://arxiv.org/abs/1010.3231) · [Liu and Siemons](https://arxiv.org/abs/1911.00062)

**Reproduce the engineering measurement.** From this directory run `python3 bench_observability.py` with SymPy 1.14. It compares modular certificates with the existing rational calculation on every distinct stored array, then alternates both methods six times on the same 319 primitive arrays with setup included. File loading and the agreement test sit outside the timed region. See the [raw timings](observability-bench.json). Every primitive array in this timing set was already certified. This measures checker time on that workload. It gives no estimate of time to a new theorem or time to board acceptance.

The [all-diameter result](modular-rank.md) explains why certain infinite families must pass a modular test without finite enumeration.

An independent review reconstructed the Vandermonde proof and checked the modulus restrictions. At primes that divide none of the c_i, the row-rank certificate is equivalent to the reverse-polynomial gcd certificate. At a prime dividing some c_j in a realized array, integrality of the layer sizes forces an earlier b_i to vanish modulo that prime. The two disjoint closed blocks of the quotient then each contribute a left k-eigenvector, preventing this modular rank test from succeeding. Selecting a different prime or the rational fallback preserves the one-sided proof rule.
