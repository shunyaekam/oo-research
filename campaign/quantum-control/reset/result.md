# ARXP-30016, Problem 6 — exact bounded exchange cooling

**Status.** Candidate for a scoped partial result. Kurt Jacobs asks what Hamiltonians enable continuous or quasi-continuous coherent control and whether simple analytic performance expressions exist. The result below applies to passive two-mode exchange with fixed Markovian thermal loss and equal reservoir occupations. General feedback, continuously heated targets with unequal reservoir occupations, active squeezing, ancilla dimension, and experimental bandwidth constraints lie outside the claim. [Jacobs, Problem 6, p. 5](https://arxiv.org/pdf/1304.0819v3#page=5)

## Exact result

Take system mode 1, auxiliary mode 2, fixed Lindblad loss rates 0 ≤ κ₁ ≤ κ₂ with κ₂ > 0, and a common reservoir mean occupation n ≥ 0. Each mode has local dissipation κⱼ[(n+1)D[aⱼ]+nD[aⱼ†]], where D[L]ρ = LρL† − {L†L,ρ}/2. The Hamiltonian divided by ℏ is a† h(t) a, with h Hermitian, arbitrary locally integrable diagonal entries, and measurable off-diagonal entry g(t) satisfying |g(t)| ≤ G. Initial normally ordered covariance is nI + E e₁e₁†, E>0. Minimize system excess occupation at each time t over this full control class.

Write α=κ₁/2, β=κ₂/2, μ=(α+β)/2, σ=(β−α)/2, and s²=σ²−G². Then the minimal excess occupation before the first zero of X is E X(t)², where

    X(t) = exp(−μt) [cosh(st) + σ sinh(st)/s].

For s=0 the bracket is 1+σt. For s imaginary set ω=√(G²−σ²) and use cos(ωt)+σ sin(ωt)/ω. When G≤σ there is no finite zero. When G>σ the first zero is t*= [π−atan2(ω,σ)]/ω, and the minimum is zero at all later times. One protocol achieves the bound for every time at once: resonant maximal exchange until t*, then set g=0. For G=0, X(t)=exp(−αt).

For 0<G≤σ, optimal excess occupation decays asymptotically with exponent 2(μ−√(σ²−G²)), with a t² prefactor at criticality. For G>σ the system reaches the common bath occupation exactly even though residual excess may still dissipate in the auxiliary. The same protocol also minimizes the total excess occupation at every time. Before t* its value is E[X(t)²+Y(t)²], where Y(t)=G exp(−μt)sinh(st)/s with the corresponding trigonometric and critical limits. After t* it is E Y(t*)² exp(−2β(t−t*)). These are statements about the mean occupation. With n=0 an exact zero implies the system mode is in vacuum.

## Proof

Define the covariance by Cᵢⱼ=⟨aⱼ†aᵢ⟩ and K=−diag(α,β)−ih. The Lindblad equation gives C′=KC+CK†+2n diag(α,β). Consequently C−nI satisfies the homogeneous equation, and C(t)−nI=E z(t)z(t)† with z′=Kz and z(0)=e₁. We minimize |z₁|².

Let x=|z₁| and y=|z₂|. Almost everywhere, while x>0, x′≥−αx−Gy and y′≤−βy+Gx. Diagonal controls only add phase and therefore disappear from these inequalities. At y=0 the inequality holds almost everywhere because an absolutely continuous nonnegative function has derivative zero almost everywhere on its zero set. The ratio q=y/x satisfies

    q′ ≤ G(1+q²) − (β−α)q,    q(0)=0.

With zero diagonal controls and constant h₁₂=G, write z₁=X and z₂=−iY. Then X′=−αX−GY and Y′=GX−βY. The solution for X is as above. Until its first zero, X>0 and Y≥0 by integrating the equation for Y. The ratio Q=Y/X solves the comparison equation with equality. Scalar ODE comparison on each compact time interval where both denominators are positive gives q≤Q. Integrating (log x)′≥−α−Gq≥−α−GQ=(log X)′ yields x≥X. Continuity excludes a first zero of x before a first zero of X. At a finite first zero of X, switching off exchange keeps z₁=0 exactly. This proves system optimality even over variable detunings and exchange phases. For the total, write W=|z₁|²+|z₂|². The Hermitian Hamiltonian cancels from W′, so before t*, (log W)′=−2α−2(β−α)q²/(1+q²). Since β≥α, q≤Q proves that the resonant protocol also minimizes W up to t*. For every protocol (log W)′≥−2β, and the decoupled candidate attains equality after t* because its remaining excess resides solely in the auxiliary. This extends the total optimum to all later times.

## Prior art and overlap

- Xiaoting Wang, Sai Vinjanampathy, Frederick W. Strauch and Kurt Jacobs numerically optimize pulsed resonator cooling beyond the rotating-wave regime, and explicitly discuss ideal swaps and damping inhibition. [Ultra-Efficient Cooling of Resonators](https://arxiv.org/pdf/1103.5750)
- Matti Partanen and coauthors derive the same constant-coupling homogeneous two-resonator drift (Eqs. 19–24) and the critical damping threshold |κ₂−κ₁|=4g. Those static dynamics, the threshold and eigenvalues receive no novelty claim here. The variable-control comparison above is the proposed added result. [Optimized heat transfer at exceptional points in quantum circuits](https://arxiv.org/pdf/1812.02683)
- Kurt Jacobs, Hendra I. Nurdin, Frederick W. Strauch and Matthew James derive sideband cooling and measurement-based feedback performance to leading order in the good-control regime. [Comparing resolved-sideband cooling and measurement-based feedback cooling](https://arxiv.org/abs/1407.4883)
- Pan-Yu Hou, Jenny J. Wu, Stephen D. Erickson, Giorgio Zarantonello, Adam D. Brandt, Daniel C. Cole, Andrew C. Wilson, Daniel H. Slichter and Dietrich Leibfried demonstrate indirect cooling and discuss turning coupling off and using a final swap. The protocol ingredients have experimental precedents. The claim here is the pointwise global bound with first-zero expression, including arbitrary admissible detunings and exchange phases. [Indirect Cooling of Weakly Coupled Trapped-Ion Mechanical Oscillators](https://doi.org/10.1103/PhysRevX.14.021003)
- On 2026-12-02, repository searches by ARXP-30016, quantum control, sideband cooling, and exceptional point plus a direct listing of the submissions directory found merged [#1304](https://github.com/Okidoki9903/unsolved-science/pull/1304) by phase-shift-lab on the catalog schema, merged [#1967](https://github.com/Okidoki9903/unsolved-science/pull/1967) by NOELOO6 on Problems 10 and 11, and open [#3865](https://github.com/Okidoki9903/unsolved-science/pull/3865) by Okidoki9903 on a novelty relabeling overlay. The overlay touches the entry but has no control proof. The PR evidence does not show a duplicate of this Problem 6 claim. The publication search is targeted and does not establish literature priority.

The problem is by Kurt Jacobs. The derivation above was produced in this research lane; no additional model calls or external submissions were made.
