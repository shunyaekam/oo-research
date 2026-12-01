# Every return-cycle partition occurs for finite quantum theta zeros

For every integer $N\ge2$ and every partition $N=d_1+\cdots+d_r$ with $d_j\ge1$, there is a rank-one orthogonal projector Hamiltonian on $\mathbb C^N$ and a nonstationary normalized state of primitive projective period $2\pi$ whose theta section has $N$ distinct zeros at all real times. After one period, continuation of the zeros gives a permutation with exactly the cycle lengths $d_1,\ldots,d_r$. Each closed path, completed after its own return time, stays in a contractible torus disk and has both torus winding numbers zero.

This proves realizability of all cycle types for the periodic, collision-free interpretation of Tabuni's Problem 1. The problem asks for a constraint for supplied Hamiltonian and initial zeros. The theorem supplies a constructive sufficient condition and a complete range of possible cycle types when those inputs may vary. The separate torus point-map problem in the same catalogue row is outside its scope. [Tabuni, §III, Problem 1](https://publications.waset.org/16157.pdf#page=3) · [Period-return convention, Eissa et al., §3.1, Eqs. (24) and (26)](https://arxiv.org/pdf/1601.06586#page=5)

## Construction and proof

Write $x=z/\sqrt{2\pi N}$, so $E=\mathbb C/(\mathbb Z+i\mathbb Z)$. Drop the common scalar from Tabuni's Eq. (5) and use the position basis

```text
b_m(x) = θ₃(πm/N − πx | i/N),       0 ≤ m < N.
```

Every $b_m$ is entire and has the same multipliers, $b_m(x+1)=b_m(x)$ and $b_m(x+i)=e^{\pi N-2\pi iNx}b_m(x)$. These follow by shifting the theta series index by $N$ for the second identity. Conversely any entire function with these multipliers expands in this basis. Indeed, in its periodic Fourier expansion $\sum_n c_n e^{-2\pi i n x}$, the second multiplier gives $c_n=e^{\pi N-2\pi n}c_{n-N}$, so the space has dimension at most $N$. For $b_m$, the Fourier coefficients at $n=0,\ldots,N-1$ are $e^{-\pi n^2/N}e^{2\pi i nm/N}$, a nonsingular diagonal rescaling of the discrete Fourier matrix. Coefficient vectors in this basis use the original Hilbert-space inner product. [Tabuni, Eqs. (5)–(7)](https://publications.waset.org/16157.pdf#page=2) · [Theta series, zeros and quasi-periodicity](https://dlmf.nist.gov/20.2)

Put $\mu=N^{-1}\sum_{j=1}^r j d_j$ and $p_j=(1+i)/2+(j-\mu)/(8N)$. Their imaginary coordinates are $1/2$, their real coordinates are in $(3/8,5/8)$, and they are pairwise distinct on $E$. The weighted lift sum is exactly $\sum_j d_jp_j=N(1+i)/2$. Define

```text
A(x) = exp(−iπNx) ∏_{j=1}^{r} θ₁(π(x−p_j) | i)^{d_j}.
```

The simple zero of $\theta_1(\pi x\mid i)$ modulo $\mathbb Z+i\mathbb Z$ is at $0$. Thus $A$ has precisely the divisor $\sum_j d_j[p_j]$. Under $x\mapsto x+1$, the exponential and product each contribute $(-1)^N$. Under $x\mapsto x+i$, their product multiplier is
$e^{\pi N}(-1)^N e^{\pi N-2\pi i N x+2\pi i\sum_jd_jp_j}=e^{\pi N-2\pi i N x}$.
Consequently $A$ is the section of a unique nonzero coefficient vector $a$ in the basis above. This also handles the one-part case $r=1$. [Theta quasi-periodicity and zero divisor](https://dlmf.nist.gov/20.2)

For $m=\lfloor N/2\rfloor$, every zero of $b_m$ has real coordinate $m/N+1/2\pmod{1}$, by the standard zero of $\theta_3$ at $\pi(1+i/N)/2$ modulo its periods. This real coordinate is outside $(3/8,5/8)$ since $1/3\le m/N\le1/2$. With $e_m$ the corresponding unit coefficient vector, set

```text
b = e_m − a(a* e_m)/(a* a),
B = section(b),
H = bb*/(b*b).
```

At each $p_j$, the $A$ term vanishes, so $B(p_j)=b_m(p_j)\ne0$. Therefore $b\ne0$, $a^*b=0$, and $H$ has exactly the two eigenvalues $0,1$, with $Ha=0$ and $Hb=b$. For any $\epsilon>0$, the normalized initial state proportional to $a+\epsilon b$ evolves through the sections proportional to $A+\epsilon e^{it} B$. Both spectral components are occupied, so the state and the operator both have primitive projective period $2\pi$.

The remaining condition on $\epsilon$ is local and explicit. Near $p_j$, $R_j=-A/B$ is holomorphic with a zero of exact order $d_j$. In a coordinate $y$ centered at $p_j$, write $R_j=y^{d_j} u_j(y)$ with $u_j(0)\ne0$. On a small disk, $u_j$ has a holomorphic $d_j$-th root, for example via a holomorphic logarithm. Then $\xi_j=y u_j(y)^{1/d_j}$ is a holomorphic coordinate by the inverse function theorem. Choose these coordinate neighborhoods inside pairwise disjoint embedded torus disks on which B is nonzero and let $\rho_j>0$ be any radius whose closed disk in the $\xi_j$ coordinate lies inside its coordinate image. Take

```text
0 < ε < min_j ρ_j^(d_j).
```

For every $t\in\mathbb R$, the roots in neighborhood $j$ are exactly the $d_j$ distinct solutions of $\xi_j^{d_j}=\epsilon e^{it}$ with $\lvert\xi_j\rvert=\epsilon^{1/d_j}$. They are simple since $B\ne0$ and the coordinate has nonzero derivative there. These account for all zeros. A nonzero section with the stated multipliers has exactly $N$ zeros counted with multiplicity on $E$, by integrating its logarithmic derivative around a translated fundamental square that avoids zeros on the boundary. In detail, the vertical integrals cancel by $1$-periodicity, and the logarithmic derivatives on the top and bottom differ by $-2\pi iN$, leaving $2\pi iN$ after accounting for orientation. The evolved section is nonzero since $a,b$ are independent.

In the $j$-th disk, continuation through $2\pi$ adds one to the root-of-unity index modulo $d_j$. This produces one $d_j$-cycle, and the closed path after $2\pi d_j$ is contained in that disk. Necessity of the partition condition follows because continuation acts as a permutation of the $N$ simple zeros. Thus the construction attains every possible cycle partition, even with zero torus winding on all closed paths.

The sign convention here is exp(itH), as in the cited zero-path literature. Reversing the sign inverts each cycle and preserves its length and zero winding. [Original problem landing page](https://publications.waset.org/16157/open-problems-on-zeros-of-analytic-functions-in-finite-quantum-systems)

## Distinction from the existing work

Eissa et al. derive equations for following individual zeros and exhibit particular cycle types. The 2010 publication record describes special cases, and the full text was unavailable for this bounded check. The branched-cover treatment of meromorphic pencils is established prior work. The present claim is the all-dimension realization theorem with a rank-one orthogonal projector, explicit theta sections and simultaneous zero torus winding. The literature consulted yielded no matching theorem. [Eissa et al., §§2–3](https://arxiv.org/pdf/1601.06586) · [Tubani, Vourdas and Zhang, 2010 record](https://inis.iaea.org/records/26n0r-4w275) · [Meromorphic functions and related braids](https://doi.org/10.1007/s40879-023-00662-9)

Upstream main at `a66ee2c4d945696ada339673668dad681c23bb72` contains an audit on the separate point-map question and has no PHYS-20227 milestone or graveyard entry. An exact problem-ID title search covering all pull-request states returned #2110, which is open. Its manuscript already gives a general criterion for determining the permutation of a supplied system via a spectral covering and studies explicit qubit and qutrit cases. This construction addresses a different direction, producing a system for every prescribed partition. Upstream's reduction category is the relevant manual-review route for this partial contribution. The complete catalogue record receives no solve claim here. [Merged specification audit](https://github.com/Okidoki9903/unsolved-science/blob/a66ee2c4d945696ada339673668dad681c23bb72/submissions/solutions/PHYS-20227/unbowedgod-spec-audit-torus-zero-map-multiplicity.json) · [Open reduction #2110](https://github.com/Okidoki9903/unsolved-science/pull/2110) · [Contribution rules at the checked revision](https://github.com/Okidoki9903/unsolved-science/blob/a66ee2c4d945696ada339673668dad681c23bb72/CONTRIBUTING.md)

The proof is written for mathematical review. No catalogue machine verifier is listed for this row. See [issue 30](https://github.com/shunyaekam/oo-research/issues/30) for the scope and the [replay](replay.py) for numerical controls.

## Numerical cross-check

Run `python3 PHYS-20227-replay.py` from this directory with `mpmath` installed. The script interpolates the explicit theta product in the position basis, checks its two multipliers and its value at an independent position, then numerically follows roots of the original evolving section on 32 phase samples at 75 decimal digits of working precision.

```text
N=2, parts=(2,), returned labels=[[1, 0]]
N=2, parts=(1, 1), returned labels=[[0], [0]]
N=6, parts=(3, 2, 1), returned labels=[[1, 2, 0], [1, 0], [0]]
N=4, parts=(2, 2), returned labels=[[1, 0], [1, 0]]
```

These are numerical consistency checks. The local holomorphic-coordinate argument proves simplicity and the return cycles for the entire phase circle.

An independent mathematical review checked the multipliers, physical coefficient-space projection, primitive period, simple zero count, return permutation and winding. The numerical replay used mpmath 1.3.0 for the partitions (2), (1,1), (3,2,1) and (2,2). Those four controls illustrate the argument. The construction and local-coordinate proof establish the general case.
