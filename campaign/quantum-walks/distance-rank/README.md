# Average mixing rank from the distance relations

This is a partial result for Open Problem 4.2 of [Coutinho and Guo](https://doi.org/10.1515/spma-2024-0025), numbered 4.1 in [arXiv v1](https://arxiv.org/html/2404.02236v1#S4). It gives an exact criterion in any symmetric association scheme, proves the conjecture for primitive graphs of diameter two, and checks a published catalogue for higher diameter. Literature priority remains unverified.

## A distance-uniform Markov kernel

Let $A_0=I,A_1,\ldots,A_d$ be the symmetric relation matrices of an association scheme on $N$ vertices. They are disjoint zero-one matrices whose sum is $J$. The valency of $A_i$ is $k_i$. Let $E_0,\ldots,E_d$ be the orthogonal projectors of its Bose–Mesner algebra, with $m_j=\operatorname{rank} E_j$, and write $E_j=\sum_i e_{ij}A_i$.

For a real Hamiltonian in the scheme algebra with distinct eigenvalues on the projectors, the infinite-time average mixing matrix is $M=\sum_j E_j\circ E_j$, where $\circ$ denotes entrywise product. In particular, this holds for adjacency in a distance-regular graph. The normalized projectors $E_j/\sqrt{m_j}$ and normalized relation matrices $A_i/\sqrt{Nk_i}$ are two orthonormal bases of the same space in the Frobenius inner product. Squared change-of-basis entries sum to one along each row, so

$$
\sum_j \frac{e_{ij}^2}{m_j}=\frac1{Nk_i}.
$$

Disjoint support of the $A_i$ gives

$$
\sum_j \frac{E_j\circ E_j}{m_j}
=\frac1N\sum_{i=0}^{d}\frac{A_i}{k_i}.
$$

Godsil gives this identity in the proof of Theorem 8.1 and credits Koppinen for the underlying tensor identity. The orthonormal-basis argument above gives a direct derivation for the symmetric case. [Godsil, Average Mixing of Continuous Quantum Walks](https://arxiv.org/pdf/1103.2578#page=16)

Each summand is positive semidefinite by the Schur product theorem. Their sum has kernel equal to the intersection of their kernels for any positive weights. Thus $M$ has exactly the same kernel as

$$
U=\frac1{d+1}\sum_{i=0}^{d}\frac{A_i}{k_i}.
$$

The matrix $U$ is a positive-semidefinite Markov kernel. One step samples a distance uniformly and then samples a vertex uniformly at that distance. In a scheme without an underlying distance interpretation, the same statement uses relation classes.

If $U$ has full rank, so does the average mixing matrix for every real Hamiltonian in the scheme algebra. Degenerate eigenvalues merge several $E_j$ into one projector. Expanding the Schur square of each merged projector retains the original Schur squares and adds positive-semidefinite cross terms.

Schur multiplication by $E_h$ on the scheme algebra has trace $\sum_i e_{ih}$ in the relation basis and $\sum_j q_{hj}^j/N$ in the projector basis. The Frobenius triple product gives $m_jq_{hj}^j=m_hq_{jj}^h$. Thus the trace is a positively weighted sum of the diagonal Krein parameters that determine the action of $M$ on $E_h$. Standard parameter definitions are in [Godsil's association scheme notes](https://www.math.uwaterloo.ca/~cgodsil/pdfs/assoc2.pdf).

## Diameter two and the complete multipartite boundary

Let $G$ be a primitive strongly regular graph and let $k,\ell$ be the valencies of $G$ and its complement. Both are at least two. For a nonprincipal adjacency eigenvalue $x$, the eigenvalue of $3U$ is

$$
1 + \frac{x}{k}+\frac{-1-x}{\ell}.
$$

The two nonidentity terms are the normalized eigenvalues of the graph and its complement. If both are negative, their weighted sum, with weights $k,\ell$, is $-1$. Their ordinary sum is at least $-1/\min(k,\ell)$, so the eigenvalue above is positive. If either term is nonnegative, the other is strictly greater than $-1$. Both relation graphs are connected and nonbipartite. A connected bipartite diameter-two graph is complete bipartite, whose complement is disconnected. The principal $U$-eigenvalue is one, so the average mixing matrix has full rank.

A connected imprimitive strongly regular graph is complete multipartite with $r\ge2$ parts each of size $s\ge2$. Its complement is disconnected and strongly regular, so the components of the complement are cliques of a common size. The two nonprincipal adjacency eigenvalues are $0,-s$, with multiplicities $r(s-1),r-1$, and $k=(r-1)s,\ \ell=s-1$. Substitution gives $3U_0=1-1/(s-1)$ and $3U_{-s}=2-1/(r-1)$. Mixing is full rank if $s\ge3$. If $s=2$, its rank is $r$.

In diameter one, a complete graph on at least three vertices has full rank. The sole nontrivial distance relation for $K_2$ is connected, so under the all-distance-relations-connected definition $K_2$ is a literal boundary exception. Its average mixing matrix is $J_2/2$ and has rank one. Coutinho and Guo explicitly say “on more than two vertices” in their lead-in about complete graphs, consistent with an intended order-at-least-three question.

## Rational replay

For $\{b_0,\ldots,b_{d-1};c_1,\ldots,c_d\}$, put $b_d=c_0=0$, $a_i=b_0-b_i-c_i$, and $k_0=1$, $k_{i+1}=k_i b_i/c_{i+1}$. Set $u_{-1}=0,u_0=1$ and compute the cosine polynomials by

$$
b_i u_{i+1}(x)=(x-a_i)u_i(x)-c_i u_{i-1}(x)\qquad(0\le i<d).
$$

Let $f(x)$ be the monic normalization of $(x-a_d)u_d(x)-c_d u_{d-1}(x)$. For a realized graph its distinct roots are the adjacency eigenvalues, and $k_i u_i(x)$ is the eigenvalue of $A_i$ in the eigenspace for $x$. The graph is primitive precisely when $\gcd(f,u_i-1)=x-b_0$ for every $i>0$. This follows from the connectedness criterion for a regular undirected graph using its valency eigenvalue. The singular eigenspaces of the adjacency walk are exactly the roots of

$$
\gcd\left(f,\ \sum_{i=0}^d u_i\right).
$$

The replay independently obtains the same factor for every primitive input by expanding $\sum_i k_i u_i(x)u_i(y)^2\bmod f(y)$ and taking the gcd of its coefficients in $y$ with $f(x)$. At $x,y$ equal to adjacency eigenvalues, this polynomial is the eigenvalue of $E_y\circ E_y$ on $E_x$, up to the strictly positive factor $m_y^2/N^2$. Simultaneous zero is equivalent to zero of the positive-semidefinite sum. Controls include a singular square and cube, and full-rank pentagon, Petersen graph, and complete bipartite graph $K_{3,3}$.

Run from this directory with Python 3 and SymPy 1.14.

    python3 scan_arrays.py

The input files from [Brouwer's machine-readable BCN and extended tables](https://aeb.win.tue.nl/drg/drgtables.html) are $IA3P,IA4P,IA5P,IA6P,IA7P,IA8,\ldots,IA13,IA4a,IA5a,IA6b,\ldots,IA17b$. The current per-file counts differ from the page's historical counts for some original files. The replay reads the actual text and reports 5,550 rows, 5,476 distinct arrays, 319 primitive arrays, and zero singular primitive arrays. There are 185, 75, 18, 21, 11, 7, 1, and 1 primitive arrays of diameters 3 through 10, respectively. The largest hypothetical order among the primitive arrays is 65,536. Many catalogue arrays have unknown or disproven realizability. Each full-rank certificate applies conditionally to every graph realizing its array.

For primitive diameter-three graphs, the [integer obstruction](diameter-three.md) shows that a singularity must occur at one integer adjacency eigenvalue and checks all intersection arrays through a fixed valency bound. The question above that bound remains open.

## Input provenance and related work

The catalogue snapshot was retrieved on 2026-11-30. [SHA-256 digests](catalogue/SHA256SUMS) pin every input file. From this directory, verify the snapshot with:

    shasum -a 256 -c catalogue/SHA256SUMS

Each file comes from the corresponding link in Brouwer's catalogue. To reload the current source files into a separate directory and compare them to this snapshot, run the following commands with Bash or Zsh:

    mkdir -p reload
    for name in IA{3,4,5,6,7}P IA{8,9,10,11,12,13} IA{4,5}a IA{6,7,8,9,10,11,12,13,14,15,16,17}b; do
        curl -fsS "https://aeb.win.tue.nl/drg/$name" -o "reload/$name" || break
        cmp "catalogue/$name" "reload/$name" || break
    done

Eriksson gives formulas for the Cesàro mixing entries and studies uniformization of strongly regular graphs. Kang's work derives the same normalized restricted projector entries used in our diameter-two argument and recalls the cocktail-party classification for strongly cospectral vertex pairs. The rank statement here classifies the entire kernel. Our checks of these sources found related formulas and classifications. They leave broader literature priority unresolved. [Eriksson, v1](https://airr.science/papers/ARR-2026-0W80EN2QVQ8HDSED/versions/v1/), [Kang, On Entries of Spectral Decompositions and Applications](https://arxiv.org/html/2610.27498v1#S5), [Kang, Moment Methods for Uniform Average Mixing on Strongly Regular Graphs](https://arxiv.org/html/2610.10017v1).

The [cube-family spectra](cube-spectra.md) give exact ranks at arbitrary dimension and show how a single directional change in an odd folded cube halves the number of independent long-time signals.
