# Yang–Mills mass gap

[Tracking issue 28](https://github.com/shunyaekam/oo-research/issues/28) binds the [Clay statement](https://www.claymath.org/millennium/yang-mills-the-maths-gap/). The full goal is a nontrivial continuum theory on four-dimensional space for every compact simple gauge group with positive excitation energy above the vacuum. State the scale, sector and limits in every claim. [The assessed October construction](https://github.com/yang-mills-group/YM/tree/319ecd5274241200b27bb5b143a59133fd670ea6) is the starting point for existence. Its assessment leaves the gap open.

## First missing implication

For a nonnegative self-adjoint Hamiltonian H, work in the space orthogonal to the vacuum sector. Suppose D is dense there. For each u in D let its time correlation obey ⟨u,exp(−tH)u⟩ ≤ C(u) exp(−mt) at all sufficiently large times, with the same m > 0. The constants and starting times can depend on u. For any b < m, the spectral theorem bounds the left side below by exp(−bt) times the squared norm of the spectral projection of u onto [0,b]. Sending t to infinity forces this projection to vanish. A bounded projection vanishing on a dense set vanishes everywhere. This is a standard spectral implication. The physics-specific obligations are to identify D in the reconstructed theory and prove that common decay rate in physical units.

Two controls. A four-state system can hide a slow excitation from one observable at every time. Run checks/yang_mills/hidden_mode.py. Even a dense family with vector-dependent decay rates can miss the issue: take a diagonal Hamiltonian with excitation energies 1/n and the dense set of finite-support sequences. Every such vector has exponential decay, but the full spectrum accumulates at zero. These are elementary controls.

On a fixed graph, spin networks provide a basis for the gauge-invariant Haar square-integrable functions. This identifies a finite-graph candidate family. Passing from that space to the continuum Hilbert space of the specific theory needs a separate construction. [Baez](https://arxiv.org/abs/gr-qc/9411007). Source inspection gives a stronger starting point: OperatorContent.dense_words states density of the span of registered word vectors in F.action.operators.H. The combined acceptance proof invokes registered_words_dense. The [pinned source trace](../checks/yang_mills/spectral-support.md) identifies the translation action and momentum projections on this very space for the selected October realization. The outstanding physics is a common positive threshold excluding low energies. The generic dense-span implication has a standalone Lean replay. The low-energy spectral projection is linear, so vanishing on the generators suffices. The pinned source lines are in campaign/yang-mills/start.json. Distinguish a dense field algebra from a single field insertion.

## Fixed-time transfer moment criterion

Let $H$ be a nonnegative self-adjoint Hamiltonian on the vacuum complement, let $\tau>0$ be a fixed step in physical time, and set $T=e^{-\tau H}$. For a family $D$ with dense linear span, write $c_u(k)=\langle u,T^k u\rangle$. A gap of at least $m>0$ is equivalent to the following condition with $r=e^{-\tau m}$: for every $u\in D$, $c_u(2n+1)\le r c_u(2n)$ along some unbounded sequence of integers $n\ge0$. The sequence may depend on the generator.

Indeed, a gap gives $T\le rI$, which gives every inequality by testing on $T^n u$. Conversely, for any $s\in(r,1]$, the spectral measure of $T$ gives
$$
c_u(2n+1)-r c_u(2n)
\ge (s-r)s^{2n}\|\mathbf{1}_{[s,1]}(T)u\|^2-r^{2n+1}\|u\|^2.
$$
On $[s,1]$ the integrand is bounded below by $(s-r)s^{2n}$, on $[r,s)$ it is nonnegative, and on $[0,r)$ it is bounded below by $-r^{2n+1}$. Thus each passing comparison bounds the squared spectral weight above $s$ by $r(r/s)^{2n}\|u\|^2/(s-r)$. An unbounded sequence forces this weight to zero. The projections vanish on the dense span of $D$ and hence everywhere. Taking $s\downarrow r$ gives $T\le rI$ and the Hamiltonian bound.

An exact control uses a positive transfer operator with eigenvalues $1/4$ and $3/4$, target $r=1/2$, and a cyclic unit vector with squared slow-mode weight $w=(1+2\cdot 3^{2N})^{-1}$. Its moment residual has the sign of $w3^{2n}-(1-w)$, so every index through $N$ passes and $N+1$ fails. Run `python3 checks/yang_mills/transfer_moments.py`. The example has an excitation gap below the target even though the measured vector has overlap with both energies. This criterion assumes the reconstructed time transfer on the registered word Hilbert space. Its application still requires the operator identification and unbounded-index inequalities at a common physical threshold. A finite prefix alone gives the spectral-weight estimate for the vectors tested.

## Other routes and obligations

Cao, Nissim and Sheffield prove boundary-uniform slab correlation decay at strong coupling in their conditional spin model. Its use in a lattice area law is an implication in a specified direction. In SU(2), d=4 the pointwise curvature estimate 1−24β is saturated on an even periodic slab by alternating diagonal tangent directions and central boundary links A=−I, B=I. Try averaged or block estimates if their hypotheses survive arbitrary allowed boundary fields. [Slab paper](https://arxiv.org/abs/2509.04688v2). Look for long-distance identities in [Liu and Yang](https://arxiv.org/abs/2601.04316) and compare [Chatterjee](https://arxiv.org/abs/2006.16229). Cite original theorems and identify finite, infinite-volume and continuum conclusions separately.

## Review and notification

Draft and challenge receipts in campaign/yang-mills are public research notes. A proposed full solution receives independent scrutiny, theorem-to-physics checking, clean replay and priority review before release. On the publication branch, a completed full review is recorded in certificates/yang-mills-mass-gap/release.json with target "yang-mills-mass-gap", scope "full_clay_statement", status "verified" and HTTPS evidence links in statement_audit, independent_review, clean_replay and priority_review. The local worker alerts this Mac for that reviewed release. A narrower theorem belongs in a separately scoped record.

## Eriksson's 2 December update

Eriksson estimates that his constructive renormalization-group program went from roughly 0.1% to 2% in three days and predicts a solution before the end of 2027. These are his estimate and forecast. For reuse, pin the precise theorem and read its hypotheses. The lattice decay theorem assumes control of the polymer remainder and of the running marginal coupling; it is a useful interface for work on those estimates. A proof of a positive continuum Hamiltonian gap still requires the bridge to arbitrarily many scales and continuum reconstruction. [Post](https://x.com/lluiseriksson/status/2127995135916986614) · [Pinned conditional theorem](https://github.com/lluiseriksson/THE-ERIKSSON-PROGRAMME/blob/eed4a05a27f4f2f56a8e161dd943508a7332e2a1/YangMills/RG/MarginalUVMassGap.lean#L107-L128) · [Project state](https://github.com/lluiseriksson/THE-ERIKSSON-PROGRAMME/blob/eed4a05a27f4f2f56a8e161dd943508a7332e2a1/project-state.json)
