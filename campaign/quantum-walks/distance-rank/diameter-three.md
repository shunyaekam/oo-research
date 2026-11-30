# An integer obstruction in diameter three

For [Coutinho and Guo's Problem 4.1](https://arxiv.org/html/2404.02236v1#S4), tracked in [issue 27](https://github.com/shunyaekam/oo-research/issues/27), a primitive distance-regular graph of diameter three can have a singular average mixing matrix only at one nonprincipal adjacency eigenvalue. That eigenvalue must be an integer. This allows a bounded exhaustive check of all possible intersection arrays, including arrays absent from the published catalogue. Higher valencies and diameters remain open.

## At least two nonprincipal modes survive

Let (E_0=J/N,E_1,ldots,E_d) be the orthogonal projectors of a primitive symmetric association scheme. Each (E_h) has constant strictly positive diagonal (m_h/N), where (m_h) is its rank. Write ((E_h)_{uv}=(m_h/N) u_i(h)) when ((u,v)) belongs to relation (i). Thus (u_0(h)=1). For (h>0), primitivity gives (u_i(h)
eq 1) for all (i>0). Indeed (u_i(h)) is the eigenvalue of the (i)-th relation matrix on (E_h), divided by the valency of that relation. A connected regular graph has a simple valency eigenvalue.

For any real Hamiltonian in the scheme algebra with distinct eigenvalues on the (E_h), the time-averaged mixing matrix is (sum_h E_hcirc E_h). It acts on each (E_h) by a scalar, as do its positive semidefinite summands. A zero scalar in the sum therefore implies a zero scalar for each summand. Its principal mode survives, since the matrix is stochastic.

Suppose exactly one nonprincipal mode (E_j) survives. Then (E_jcirc E_j) lies in (operatorname{span}(E_0,E_j)). Comparing its entries on each relation shows that every (u_i(j)) satisfies a single monic quadratic (t^2-alpha t-eta=0). One root is 1. Because none of the nonidentity cosines is 1, all of them equal the other root. This puts (E_j) in (operatorname{span}(I,J)), and the conditions (E_j^2=E_j), (E_jJ=0), and (E_j
eq 0) give (E_j=I-J/N). If (dgeq 2), this contradicts the existence of another nonprincipal idempotent.

If no nonprincipal mode survives, apply the same argument to any (E_j), (j>0), since (E_jcirc E_j) then lies in (operatorname{span}(E_0)). Thus at least two nonprincipal modes survive for every primitive symmetric scheme with (dgeq 2).

For diameter three, there can be at most one singular mode. The [distance-polynomial criterion](README.md#rational-replay) identifies the singular eigenvalues with the roots of a gcd over (mathbb Q) between the four-eigenvalue adjacency polynomial and the sum of the cosine polynomials. Since the adjacency polynomial is squarefree, a nontrivial gcd in diameter three is a linear factor over (mathbb Q). Its root is a rational eigenvalue of an integer adjacency matrix, hence an integer.

## An all-valency case

Write the three nonidentity valencies in increasing order (aleq bleq c), with their corresponding cosines (s_a,s_b,s_c) at a nonprincipal eigenvalue. The weighted cosine sum gives (a s_a+b s_b+c s_c=-1), so

[
1+s_a+s_b+s_c=1-rac1c+left(1-rac ac
ight)s_a+left(1-rac bc
ight)s_b.
]

In a primitive scheme on at least three vertices, every nonidentity relation is connected and nonbipartite. For if one were bipartite, its normalized eigenvalue (-1) would have a rank-one projector proportional to the outer product of its two-coloring sign vector. That projector lies in the scheme algebra, so each relation consists wholly of same-color or wholly of opposite-color pairs. The graph is regular and its two color classes have equal size. Some nonidentity relation therefore contains the pairs within a class and is disconnected, a contradiction.

Consequently (s_a,s_b>-1). When (cleq a+b-1), the displayed expression is positive. If a coefficient of a cosine is positive, the expression is strictly greater than ((a+b-c-1)/c); if both coefficients vanish, it is (1-1/c>0). This gives full rank at arbitrary adjacency valency when the largest of the three relation valencies is smaller than the sum of the other two.

## Finite check

The array is ({k,b_1,b_2;1,c_2,c_3}), with relation valencies (1,k,k_2,k_3). The checker enumerates the elementary necessary bounds (2leq k), (1leq b_2leq b_1<k), (1leq c_2leq c_3leq k), and (b_2+c_2leq k), keeping all arrays with integral (k_2=kb_1/c_2) and (k_3=k_2b_2/c_3). The monotonicity of (b_i) and (c_i) follows by choosing consecutive vertices along a geodesic from a fixed vertex. A neighbor on a shortest path to the farther vertex is also one step closer to that fixed vertex if it was already one step closer from the nearer vertex. Likewise a neighbor one step further from the farther vertex is one step further from the nearer vertex. More explicitly, for vertices (u,v) at distance (i+1) choose (w) adjacent to (u) at distance (i) from (v). Every neighbor of (v) at distance (i-1) from (w) is at distance (i) from (u), giving (c_ileq c_{i+1}). Every neighbor of (v) at distance (i+2) from (u) is at distance (i+1) from (w), giving (b_igeq b_{i+1}).

An integer singular adjacency eigenvalue (x) satisfies both (sum_i u_i(x)=0) and (sum_i k_i u_i(x)=0), the latter because (sum_i A_i=J). Subtracting these equations with coefficient (k_3) eliminates (u_3). Substituting (u_0=1, u_1=x/k, kb_1u_2=x^2-(k-b_1-1)x-k) gives the integer quadratic

[
(k_3-k_2)(x^2-(k-b_1-1)x-k)+(k_3-k)b_1x+(k_3-1)kb_1=0.
]

If the quadratic and linear coefficients both vanish, (k_3=k_2=k), and the remaining constant is strictly positive. The C++ sweep checks the exact integer discriminant or the linear case, then tests the full cosine sum and the degree-four adjacency equation in integers. A separate symbolic replay checks every emitted candidate and independently scans the smallest valencies by direct evaluation of all possible integer eigenvalues. It excludes arrays with a disconnected distance relation, a nonintegral proposed eigenvalue multiplicity, or a discrepancy between the trace and Schur-square null factors. The multiplicity formula follows by summing the squares of one projector row, which equals its diagonal entry by idempotence. The equality of both factors for a realizable array is established by the [distance-polynomial criterion](README.md#rational-replay).

Run with a C++17 compiler supporting 128-bit integers and Python with SymPy 1.14.

```sh
c++ -O3 -std=c++17 diameter_three.cpp -o /tmp/scan_d3
python3 verify_diameter_three.py /tmp/scan_d3 --bound 512
```

The [saved replay](diameter-three-results.txt) checks 5,583,362,419 arrays through adjacency valency 512. Its 26,213 integer candidate pairs are excluded by disconnected relations (12,567), nonintegral multiplicities (13,465), or incompatible Schur-square and trace factors (181). Thus every primitive diameter-three graph of adjacency valency at most 512 has full-rank average mixing.

The previously checked [Johnson-family theorem](../johnson-rank.md) and catalogue sweep have different scopes. A priority check beyond the previously reviewed related work is pending.
