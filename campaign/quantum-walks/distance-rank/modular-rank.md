# A modular full-rank criterion for distance-regular graphs

The average mixing matrix has full rank for Grassmann and twisted Grassmann graphs, dual polar graphs with parameter \(e>0\), half dual polar graphs, and Ustimenko graphs, in arbitrary diameter. The result applies to every graph with any of their intersection arrays. A modular argument also gives the exact rank for the bipartite dual polar and Hemmeter arrays. These are partial results for [Coutinho and Guo, Open Problem 4.2](https://doi.org/10.1515/spma-2024-0025), numbered 4.1 in [arXiv v1](https://arxiv.org/html/2404.02236v1#S4).

## Modular certificate

Let \(G\) be a distance-regular graph of diameter \(d\ge 2\), with intersection numbers \(b_i,c_i,a_i=k-b_i-c_i\), valency \(k=b_0\), and endpoints \(c_0=b_d=0\). Let \(L\) be the intersection matrix with diagonal \(a_i\), subdiagonal \(c_i\), and superdiagonal \(b_i\), indexed from 0. Put
\[
F(x)=\frac{\det(xI-L)}{x-k}.
\]
Fix a prime \(p\) that divides none of \(c_1,\ldots,c_d\). Work in \(\mathbb Z_{(p)}[x]\), where denominators coprime to \(p\) are allowed. Define
\[
r_{d+1}=0,\quad r_d=1,\qquad
c_i r_{i-1}=(x-a_i)r_i-b_i r_{i+1}\quad (i=d,d-1,\ldots,1),\qquad
R(x)=\sum_{i=0}^d r_i(x).
\]

**Theorem.** If the reductions of \(F\) and \(R\) modulo \(p\) are coprime, then the average mixing matrix has full rank. In particular, it has full rank if \(p\mid b_{d-1}\) and \(F(x)\equiv (x-a_d)^d\pmod p\).

**Proof.** Let \(A_i\) be the adjacency matrix of the distance-\(i\) relation, of valency \(k_i\), with \(A_0=I\) and \(k_0=1\). The usual distance-polynomial recurrence gives \(A_i\) as a polynomial of degree \(i\) in \(A=A_1\). The span of the \(A_i\) is therefore the adjacency algebra, of dimension \(d+1\). On that algebra left multiplication by \(A\) in its distance-matrix basis has matrix \(L\). Consequently the roots of its characteristic polynomial are exactly the distinct adjacency eigenvalues, and \(F\) removes the principal eigenvalue \(k\).

On the \(\theta\)-eigenspace, let \(u_i(\theta)\) denote the scalar of \(A_i/k_i\). The same recurrence using \(k_{i+1}c_{i+1}=k_i b_i\) gives
\[
c_i u_{i-1}=(\theta-a_i)u_i-b_i u_{i+1}.
\]
The boundary \(u_0=1\) implies \(u_d\ne 0\), since otherwise the reversed recurrence would give \(u_i=0\) for every \(i\). Thus \(r_i(\theta)=u_i(\theta)/u_d(\theta)\).

Write \(E_j\) for the orthogonal adjacency projectors, \(m_j\) for their ranks, and \(N=|V(G)|\). Godsil's weighted Schur-square identity gives
\[
\frac1N\sum_{i=0}^{d}\frac{A_i}{k_i}
   =\sum_{j=0}^d \frac{E_j\circ E_j}{m_j}.
\]
Indeed, the \(A_i/\sqrt{Nk_i}\) and \(E_j/\sqrt{m_j}\) are two orthonormal bases in the Frobenius inner product, and the sum of the squared coefficients in each row of the change of basis equals one. The Schur product theorem makes each summand positive semidefinite. Since \(\widehat M=\sum_j E_j\circ E_j\), this identity gives the same kernel for \(\widehat M\) and \(\sum_i A_i/k_i\). A nonprincipal eigenspace is in the kernel exactly when \(R(\theta)=0\). The principal eigenspace survives because \(\sum_i u_i(k)=d+1\).

If \(R(\theta)=0\) for a root of \(F\), its monic minimal polynomial over \(\mathbb Q\) has integer coefficients because \(\theta\) is an algebraic integer. It divides both \(F\) and \(R\) over \(\mathbb Q\). Since monic division preserves \(\mathbb Z_{(p)}[x]\), its reduction remains a common divisor of positive degree. This contradicts coprimality. For the stated sufficient condition, the recurrence at \(x=a_d\) first gives \(r_{d-1}\equiv 0\), then \(r_{d-2}\equiv 0\) using \(b_{d-1}\equiv0\). Induction gives all earlier \(r_i\equiv 0\), so \(R(a_d)\equiv1\). ∎

The same argument gives a mode-by-mode test when the adjacency eigenvalues are integers. For any \(\theta\) with \(R(\theta)\not\equiv0\pmod p\), its entire eigenspace survives.

## Classical parameters and unbounded families

For classical parameters \((d,b,\alpha,\beta)\), set \([i]_b=1+b+\cdots+b^{i-1}\) for \(i\ge1\) and \([0]_b=0\). The intersection numbers are
\[
 b_i=([d]_b-[i]_b)(\beta-\alpha[i]_b),\qquad
 c_i=[i]_b(1+\alpha[i-1]_b).
\]
Suppose \(b\) is an integer divisible by \(p\), both \(\alpha,\beta\) belong to \(\mathbb Z_{(p)}\), and write \(\bar\alpha,\bar\beta\) for their reductions. For \(i\ge1\), all \(b_i\equiv0\), and \(c_1=1\) and \(c_i\equiv 1+\bar\alpha\) for \(i\ge2\). Also \(k\equiv\bar\beta\). The leading two-by-two block of \(L\) is
\(\left(\begin{smallmatrix}0&\bar\beta\\1&\bar\beta-1\end{smallmatrix}\right)\)
modulo \(p\), and the remaining block is lower triangular with all diagonal entries
\(\lambda=\bar\beta-1-\bar\alpha\). Thus
\[
\overline F(x)=(x+1)(x-\lambda)^{d-1}.
\]
If \(\bar\alpha\ne-1\), then \(R(\lambda)\equiv1\) by the reversed recurrence. At the other root put \(z=(\bar\alpha-\bar\beta)/(1+\bar\alpha)\). Then
\[
\overline R(-1)=\sum_{t=0}^{d-2}z^t+(1-\bar\beta)z^{d-1}.
\]
To obtain this expression, apply the recurrence at \(x=-1\) with \(b_i=0\) in the residue field. For \(i\ge1\), it gives \(r_i=z^{d-i}\), and the final step gives \(r_0=-\bar\beta r_1\). In particular, **if \(\bar\alpha=\bar\beta\ne-1\), the average mixing matrix has full rank**. The displayed expression also certifies arrays where \(\bar\alpha\ne\bar\beta\) and \(\overline R(-1)\ne0\).

The following family parameters and identities give the stated applications.

- **Grassmann and twisted Grassmann.** For \(J_q(n,d)\) with \(n\ge2d\), \((b,\alpha,\beta)=(q,q,q[n-d]_q)\). The twisted graph \(\widetilde J_q(2d+1,d)\) has the same intersection array as \(J_q(2d+1,d)\). Both meet the criterion at the characteristic of \(\mathbb F_q\). [Brouwer et al., Section 1.3](https://doi.org/10.1016/j.jctb.2018.04.005), [van Dam and Koolen](https://doi.org/10.1007/s00222-005-0442-3)
- **Dual polar, \(e>0\).** The parameters are \((b,\alpha,\beta)=(q,0,q^e)\) with \(e\in\{1/2,1,3/2,2\}\), where \(q\) is a square in the half-integer cases. Again \(\bar\alpha=\bar\beta=0\) in the characteristic of \(\mathbb F_q\). [Brouwer et al., Sections 1.3 and 6](https://doi.org/10.1016/j.jctb.2018.04.005)
- **Half dual polar and Ustimenko.** These are halved graphs of the bipartite dual polar and Hemmeter graphs, respectively. Both parent arrays have the form \((n,q,0,1)\), with \(b_j=q^j[n-j]_q\) and \(c_j=[j]_q\). On either half the distance is half the parent distance and adjacency is the restriction of its distance-two relation. The halved graph has \(b'_i=b_{2i}b_{2i+1}/c_2\) when \(2i+2\le n\), and \(c'_i=c_{2i}c_{2i-1}/c_2\) for \(i\ge1\). To see this, count two-step paths that move two layers away from or toward a fixed vertex, and divide by the number \(c_2\) of common neighbors of a pair at parent distance two. The same two-step count determines the remaining within-layer count by regularity. Thus \(b'_i\equiv0\) including \(b'_0\), and \(c'_i\equiv1\) in the characteristic of \(\mathbb F_q\). The intersection matrix reduces to lower triangular with diagonal \(0,-1,\ldots,-1\), so the theorem applies directly. [Koohestani, Obata and Tanaka, Sections 6.2–6.3](https://sigma-journal.com/2021/104/)
 
In the listed full-rank families, the same congruences give \(a_1\equiv a_d\equiv-1\pmod p\), so they are neither bipartite nor antipodal. A bipartite graph has \(a_1=0\). In an antipodal graph with \(d\ge2\), any vertices at distance \(d\) lie in one antipodal class, so a neighbor of one cannot also be in that class and \(a_d=0\). All the stated families have valency greater than two for \(d\ge2\), so Smith’s theorem gives primitivity. [van Dam, Koolen and Tanaka, Theorem 2.12](https://arxiv.org/abs/1410.6294)

For diameter one these families give complete graphs of order at least three, whose nonprincipal eigenvalue of \(I+A/k\) is \(1-1/k>0\). In the families above the result is unchanged for any real Hamiltonian in the distance algebra. If some Hamiltonian eigenvalues coincide, its projectors merge adjacency projectors. The resulting Schur squares retain all the original Schur squares and add positive semidefinite cross terms.

## Exact rank for two bipartite arrays

For the bipartite dual polar graph \(D_d(q)\) and Hemmeter graph \(\operatorname{Hem}_d(q)\), the intersection parameters are \((d,q,0,1)\). In the characteristic of \(\mathbb F_q\), \(\bar\alpha=0\), \(\bar\beta=1\), \(\lambda=0\), and \(z=-1\). The formula for \(\overline R(-1)\) gives 1 for even \(d\), proving full rank in every even diameter. For odd \(d\), the ordinary adjacency eigenvalues are \([d-j]_q-[j]_q\), \(0\le j\le d\). All with \(0<j<d\) reduce to \(0=\lambda\), so their modes survive. Only \(j=d\), the eigenvalue \(-k\), remains. Its cosine sequence is \(u_i=(-1)^i\) by bipartiteness. Its sum vanishes when \(d\) is odd, and \(-k\) has multiplicity one because the graph is connected and bipartite. The rank is therefore \(N-1\) in odd diameter and \(N\) in even diameter. In diameter one the connected bipartite graph is \(K_2\), which has rank one as stated. [Brouwer et al., classical-parameter adjacency spectrum in Section 4](https://doi.org/10.1016/j.jctb.2018.04.005), [Koohestani, Obata and Tanaka, Section 6.2](https://sigma-journal.com/2021/104/)

## Priority and verification limits

Godsil's 2013 paper gives the weighted Schur-square identity used here, with a pseudocyclic-scheme application. Shimabukuro and Yoshikawa study the same modular adjacency matrix under the hypothesis \(p\nmid c_1\cdots c_d\). Their §4.1, Theorem 8 gives \(F\oplus F[x]/(x^d)\) for the modular adjacency algebra over a field \(F\) of characteristic \(p\) when all \(b_i\equiv0\) and all \(c_i\equiv1\). They explicitly list the Grassmann, positive-\(e\) dual polar, and half dual polar examples and compute the reduced characteristic polynomial \(x(x+1)^d\). The mixing result uses an additional step. The normalized reverse cosines yield the function \(R\) and its value 1 on the nonprincipal reduced root. The more general criterion also works with heterogeneous diagonal reductions, as in the bipartite calculation. [Shimabukuro and Yoshikawa, §4 and Theorem 8](https://doi.org/10.1016/j.laa.2014.10.013), [author manuscript](https://files01.core.ac.uk/download/pdf/58762998.pdf#page=8)

 Coutinho, Godsil, Guo and Zhan also show that odd-order abelian Cayley graphs have full-rank average mixing, by their unique-fixed-point criterion. The advance examined here is the modular nonvanishing test and its listed array-level consequences. The cited classical-parameter spectrum paper gives the distance eigenvalues and recurrences. It uses them for eigenvalue order and sign questions. A bounded web search for primitive distance-regular average mixing, classical parameters, modular and distance-matrix criteria, and the listed families did not locate the congruence argument or a statement of these particular array-level mixing results. Search coverage leaves priority unresolved. The conjecture in full generality remains open on this evidence. [Godsil, Theorem 8.1 proof](https://arxiv.org/pdf/1103.2578#page=16), [Coutinho et al., Lemma 13 and following discussion](https://arxiv.org/abs/1709.03591), [Brouwer et al.](https://doi.org/10.1016/j.jctb.2018.04.005)

Run `python3 verify_modular.py` with SymPy 1.14 to replay the independent forward rational gcd and reverse modular gcd checks on 405 family examples and two singular controls. The optional `--catalogue /path/to/distance-rank/results.json` also checks the existing campaign catalogue and certifies all 319 primitive arrays with primes at most 19. This rechecks previously certified array instances. The algebraic proof supplies the unbounded statements. See the [replay log](replay.txt).

The [observability test](observability.md) uses an integer matrix and avoids constructing rational cosine polynomials.
