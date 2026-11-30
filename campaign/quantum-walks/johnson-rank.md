# When a quantum walk preserves every starting probability in its time average

Research note for [tracking issue 27](https://github.com/shunyaekam/oo-research/issues/27). Research-branch family theorem. A separate GPT-6.2 Sol reviewer checked the range argument, repeated eigenvalues, and the middle-slice boundary. Priority remains open.

Start a particle at a randomly chosen vertex and let it walk for a time sampled uniformly from an increasingly long interval. The average mixing matrix sends the initial distribution over starting vertices to the final distribution. Full rank means two different initial distributions can always be told apart from their exact average outputs. This concerns classical mixtures of localized starting states and exact probabilities. Measurement cost and numerical stability require separate bounds.

## Statement

Fix integers $k\geq1$ and $v\geq2k+1$. The vertices are all $k$-subsets of a $v$-element set. Let the real Hamiltonian satisfy $H_{ST}=h(|S\cap T|)$ for any real function $h$. Then its infinite-time average mixing matrix $M$ is positive definite. This includes adjacency walks on Johnson graphs and on odd graphs. It establishes a family case of Coutinho and Guo's primitive distance-regular graph question. The source numbers it 4.1 in [arXiv v1](https://arxiv.org/html/2404.02236v1#S4) and 4.2 in the [journal version](https://doi.org/10.1515/spma-2024-0025).

## Proof

For each real eigenvalue $t$ of $H$, let $E_t$ be its orthogonal projector. Time averaging the squared moduli of the entries of $\exp(iuH)$ kills the phases with distinct eigenvalues. Thus $M=\sum_t E_t\circ E_t$, where $\circ$ denotes entrywise product. For a real orthonormal basis $q_a$ of the eigenspace, $E_t\circ E_t$ is a sum of outer products of the vectors $q_a\circ q_b$. Its range therefore contains every $f\circ g$ with $f,g$ in that eigenspace. Each summand is positive semidefinite.

Take $k$ disjoint oriented pairs $(a_i,b_i)$ and form the function on vertices

$$f(T)=\prod_{i=1}^k (1_{a_i\in T}-1_{b_i\in T}).$$

It changes sign under every flip of a paired edge. The space of functions with these signs is one-dimensional. A vertex fixed by any flip must have value zero. All other vertices take exactly one endpoint from each pair and use all $k$ slots. Independent flips act transitively on these vertices and determine every value from one. The matrix $H$ commutes with the flips. It must therefore act on this one-dimensional space by a scalar. Relabeling the underlying set carries any such oriented matching to another and commutes with $H$, so the scalar is the same for all matchings.

Fix any vertex $S=\{s_1,\ldots,s_k\}$ and choose distinct $b_0,\ldots,b_k$ outside it. Form two matchings $(s_i,b_{i-1})$ and $(s_i,b_i)$ for $1\leq i\leq k$. A vertex in both supports must take exactly one endpoint of each edge of the path

$$b_0,s_1,b_1,\ldots,s_k,b_k.$$

Membership alternates along the path. One choice requires all $k+1$ of the $b$ vertices, which exceeds the allowed size. The other choice is exactly $S$. Both functions take value $+1$ at $S$. Their entrywise product is the unit vector at $S$. This holds at every vertex, in one common eigenspace. Its Schur square has full range. Adding the other positive semidefinite terms gives a positive definite $M$.

At $v=2k$, choosing the complement permutation $C$ as Hamiltonian yields $M=(I+C)/2$. The two complementary starting vertices give identical averaged distributions. The example attains the smallest possible rank on the middle slice. To see the lower bound, arrange the $k$ inside and $k$ outside labels alternately on a cycle and take its two alternating matchings, oriented from inside to outside. A common transversal must be one bipartition class. The two matching functions multiply to $+1$ at both classes (the signs at the outside class multiply to $(-1)^{2k}$). Their product is the indicator of the complementary pair. For $k=1$ use the same edge twice. The indicators for distinct complementary pairs are independent. Thus the rank is at least half the number of vertices for every such middle-slice Hamiltonian.

## Evidence and attribution

The matching-difference functions and the alternating path product occur explicitly in [Filmus, proof of Theorem 3.2](https://arxiv.org/pdf/1406.0142#page=8), in an inner-product calculation. The time-average projector identity is developed by [Godsil](https://arxiv.org/abs/1103.2578). Here the fixed size of a vertex turns the path product into one coordinate, which gives the rank conclusion. The [integer replay](../../checks/quantum_walk_matching.py) tests the eigenvectors and singleton construction for disjointness, constant, and signed weights. We make no claim of priority for the ingredients. A separate review should check whether known formulas for the Johnson scheme's Krein parameters already imply the stated positivity directly. The parent problem covers other primitive distance-regular graphs and remains outside this argument.

The [timing and exact-rank replay](../../checks/bench_odd_graph_mixing.py) compares the old dense calculation against one row compressed by intersection size for odd graphs. For a fixed root there are only $k+1$ intersection classes. Relabeling maps any ordered pair with a given intersection size to any other such pair. Each spectral projector is a polynomial in adjacency. The code checks its eigenvalue equation and the sum-to-identity on the root column, hence on every column by transitivity. The resulting $k+1$ nonzero orthogonal projectors form a basis of the $k+1$ dimensional space of intersection kernels. Consequently $M$ acts by one scalar on each projector. Its scalar is $\mathrm{tr}(E_t M)/\mathrm{tr}(E_t)$, obtained from the common diagonal and one weighted row product. The dense control checks every entry and the rank. Three paired timings per graph measure computation only, with dense adjacency already built. [Raw runs](odd-graph-ranks.json).
