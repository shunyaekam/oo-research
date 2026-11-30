# An integer obstruction in diameter three

For [Coutinho and Guo's Problem 4.1](https://arxiv.org/html/2404.02236v1#S4), tracked in [issue 27](https://github.com/shunyaekam/oo-research/issues/27), a primitive distance-regular graph of diameter three can have a singular average mixing matrix only at one nonprincipal adjacency eigenvalue. That eigenvalue must be an integer. This allows a bounded exhaustive check of intersection arrays, including arrays absent from the published catalogue.

## At least two nonprincipal modes survive

Let $E_0=J/N,E_1,\ldots,E_d$ be the orthogonal projectors of a primitive symmetric association scheme. Each $E_h$ has constant positive diagonal $m_h/N$, where $m_h$ is its rank. Write $(E_h)_{uv}=(m_h/N)u_i(h)$ when $(u,v)$ belongs to relation $i$. Thus $u_0(h)=1$. For $h>0$, primitivity gives $u_i(h)\ne 1$ for all $i>0$. Indeed, $u_i(h)$ is the eigenvalue of the $i$-th relation matrix on $E_h$ divided by that relation's valency. A connected regular graph has a simple valency eigenvalue.

For any real Hamiltonian in the scheme algebra with distinct eigenvalues on the $E_h$, the time-averaged mixing matrix is $\sum_h E_h\circ E_h$. Each summand is positive semidefinite and acts on each $E_h$ by a scalar. A zero scalar in the sum implies a zero scalar for each summand. The principal mode survives because the average mixing matrix is stochastic.

Suppose exactly one nonprincipal mode $E_j$ survives. Then $E_j\circ E_j$ lies in $\operatorname{span}(E_0,E_j)$. Comparing its entries on each relation shows that every $u_i(j)$ satisfies a single monic quadratic $t^2-\alpha t-\beta=0$. One root is $1$. Because none of the nonidentity cosines equals $1$, all of them equal the other root. This puts $E_j$ in $\operatorname{span}(I,J)$. Since $E_j$ is a nonzero projector with $E_jJ=0$, it equals $I-J/N$. For $d\geq 2$, this contradicts the existence of a second nonprincipal idempotent.

If no nonprincipal mode survives, the same argument applies to any $E_j$ with $j>0$, since $E_j\circ E_j$ lies in $\operatorname{span}(E_0)$. At least two nonprincipal modes therefore survive for every primitive symmetric scheme with $d\geq 2$.

In diameter three, at most one mode can be singular. The [distance-polynomial criterion](README.md#rational-replay) identifies the singular eigenvalues with the roots of a gcd over $\mathbb{Q}$ between the squarefree adjacency polynomial and the sum of the cosine polynomials. A nontrivial gcd must therefore be linear, and its root is a rational eigenvalue of an integer matrix. Hence it is an integer.

## An all-valency case

Write the three nonidentity valencies in increasing order $a\leq b\leq c$, with corresponding cosines $s_a,s_b,s_c$ at a nonprincipal eigenvalue. The weighted cosine sum is $as_a+bs_b+cs_c=-1$, so

$$
1+s_a+s_b+s_c=1-\frac{1}{c}
+\left(1-\frac{a}{c}\right)s_a
+\left(1-\frac{b}{c}\right)s_b.
$$

In a primitive scheme on at least three vertices, each nonidentity relation is connected and nonbipartite. If one were bipartite, the projector for its normalized eigenvalue $-1$ would be proportional to the outer product of the two-coloring sign vector. This projector lies in the scheme algebra and is constant on each relation. Each relation therefore consists wholly of same-color pairs or wholly of opposite-color pairs. The regular bipartite graph has two color classes of equal size, so some nonidentity relation contains a pair within a class and has no edges between the classes. That relation is disconnected, a contradiction.

Consequently $s_a,s_b>-1$. When $c\leq a+b-1$, the displayed expression is positive. If a coefficient of a cosine is positive, the expression is strictly greater than $(a+b-c-1)/c$. If both coefficients vanish, the expression is $1-1/c>0$. This proves full rank at arbitrary adjacency valency when the largest of the three relation valencies is smaller than the sum of the other two.

## Finite check

The intersection array is $\{k,b_1,b_2;1,c_2,c_3\}$, with relation valencies $1,k,k_2,k_3$. The checker enumerates $2\leq k$, $1\leq b_2\leq b_1<k$, $1\leq c_2\leq c_3\leq k$, and $b_2+c_2\leq k$. It keeps arrays with integral $k_2=kb_1/c_2$ and $k_3=k_2b_2/c_3$.

To see the monotonicity constraints, let $u,v$ be at distance $i+1$ and choose $w$ adjacent to $u$ at distance $i$ from $v$. Every neighbor of $v$ at distance $i-1$ from $w$ lies at distance $i$ from $u$, giving $c_i\leq c_{i+1}$. Every neighbor of $v$ at distance $i+2$ from $u$ lies at distance $i+1$ from $w$, giving $b_i\geq b_{i+1}$.

A singular integer adjacency eigenvalue $x$ satisfies $\sum_i u_i(x)=0$ and $\sum_i k_i u_i(x)=0$, the latter because $\sum_i A_i=J$. Multiplying the first equation by $k_3$ and subtracting the second eliminates $u_3$. Substitute $u_0=1$, $u_1=x/k$, and $kb_1u_2=x^2-(k-b_1-1)x-k$ to obtain

$$
(k_3-k_2)\left(x^2-(k-b_1-1)x-k\right)
+(k_3-k)b_1x+(k_3-1)kb_1=0.
$$

If both the quadratic and linear coefficients vanish, then $k_3=k_2=k$ and the constant is positive. The C++ sweep solves the quadratic or linear equation in integers and tests the full cosine sum and degree-four adjacency equation. A separate SymPy replay checks every emitted candidate and independently evaluates all possible integer eigenvalues through valency eight. It excludes arrays with a disconnected distance relation, a nonintegral proposed eigenvalue multiplicity, or incompatible trace and Schur-square null factors. The multiplicity formula follows by summing the squares of one projector row, which equals its diagonal entry by idempotence. For any realizable array both factors agree by the [distance-polynomial criterion](README.md#rational-replay).

Run with a C++17 compiler supporting 128-bit integers and Python with SymPy 1.14.

```sh
c++ -O3 -std=c++17 diameter_three.cpp -o /tmp/scan_d3
python3 verify_diameter_three.py /tmp/scan_d3 --bound 512
```

The [saved replay](diameter-three-results.txt) checks 5,583,362,419 arrays through adjacency valency 512. It excludes all 26,213 integer candidate pairs by disconnected relations (12,567), nonintegral multiplicities (13,465), or incompatible Schur-square and trace factors (181). Every primitive diameter-three graph of adjacency valency at most 512 therefore has full-rank average mixing.

## Prior art and scope

[Godsil, Theorem 8.1 and its proof](https://arxiv.org/pdf/1103.2578#page=16) gives the weighted Schur-square identity underlying the distance-polynomial criterion, attributing the tensor identity to Koppinen. Godsil applies it to pseudocyclic schemes, giving a full-rank special case for common nonidentity valency greater than one when the graph has a distinct eigenvalue on each idempotent. The arbitrary-valency inequality above includes that equal-valency case. [Coutinho, Godsil, Guo and Zhan](https://arxiv.org/abs/1709.03591) give a commutant formulation of mixing rank and establish rank results for other classes.

A targeted web search for diameter-three average mixing rank and for resolutions of the primitive distance-regular problem found no statement of the one-integer-eigenvalue obstruction or the bound 512. [Godsil, Mullin and Roy](https://arxiv.org/abs/1301.5889) study instantaneous uniform mixing on small-diameter distance-regular graphs. [Kang's moment paper](https://arxiv.org/html/2610.10017v1) studies uniform mixing under a chosen time distribution on strongly regular graphs, and [Eriksson's preprint](https://airr.science/papers/ARR-2026-0W80EN2QVQ8HDSED/versions/v1/) studies Cesàro mixing for strongly regular graphs. These sources address related questions. The search was bounded and does not establish priority or resolve the original question at higher valencies or diameters.
