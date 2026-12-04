# PHYS-21473 independent audit

I obtain **2** for the coefficient in `1 + m² L_corr²` within the two-derivative, one-loop-potential effective theory of Baykara, Robbins and Sethi. The coefficient in `m² L_tree²` is **9/4**. The small-coupling formula (5.66) prints 1, while the multitrace calculation (5.71) and Appendix D.1 (D.17) print 2 for the same `(ell, ellhat)=(1,1)`, `lambda_7` branch and the same corrected AdS radius and tree-level coupling. Replacing the corrected radius by the tree radius would produce 9/4, so cannot account for 1. The source's square-root relation for the conformal dimensions immediately following (5.71) also uses 2.

Primary sources

- [Baykara, Robbins and Sethi, arXiv:2212.02557v2](https://arxiv.org/abs/2212.02557v2)
- [v2 TeX and Mathematica source bundle](https://arxiv.org/src/2212.02557v2)
- [Eberhardt et al., Appendix C for the general low-harmonic gauge issue](https://arxiv.org/abs/1701.03552)

## Fixed flux

Let L0 denote the tree AdS radius and measure length in L0 units. Write b for the tree inverse-square radius of the first sphere in these units and 1−b for the second. Set x=λg_s²L0²/α′. Section 2’s fixed-magnetic-flux background equations imply

```text
a = L0²/L_corr² = 1−x/4
b_c = b+x/4
c_c = 1−b+x/4
A = a−x/2
B = b_c+x/2
C = c_c+x/2
```

All equations here are through O(x), with A,B,C the inverse-square flux scales. For example, fixed n5 gives B=b_c³/b²=b_c+x/2, which fixes b_c′=1/4. Curvature satisfies a=b_c+c_c−3x/4. At fixed electric charge the coupling shifts as in the source Eq. tagged `eq:gcirc`, with g_s,corr²=g_s²[1+O(x)] at fixed finite flux ratio, so λg_s,corr²L0²/α′=x+O(x²). One can implement the derivative by multiplying the one-loop potential by a continuous bookkeeping parameter at fixed charges, or recover the same derivative along the large-n1 branch at fixed magnetic fluxes.

## Five-field physical pencil from the action

I used the action `eq:FullD9Action` directly. Its useful equations are the trace-adjusted Einstein equation

```text
R_MN+2∇_M∇_N φ−H_MAB H_N^AB/4+Λ exp(2φ)g_MN=0
```

and the two-form equation `d(exp(−2φ)*H)=0`. The scalar harmonics at ell=1 satisfy ∇_a∇_bY=−b_c g_abY and its hatted counterpart, so both internal traceless Hessians vanish. There are three scalar diffeomorphism parameters (one gradient per factor) and they act on the scalar gradient-gradient mixed metric entries via the sums of their corresponding parameters. The 3×3 coefficient matrix of pairwise sums has determinant −2, so the three mixed entries can all be set to zero with no residual scalar diffeomorphism of this form. The diagonal metric traces are M,N,P and the AdS traceless metric is F times the traceless Hessian of the scalar mode. For the two-form, two combinations of the three gradient gauge parameters remove two mixed scalar components, with the mixed field equation setting the remaining gauge-invariant three-factor H component to zero. The three diagonal two-form sectors are dual to gradients as in Appendix B. Here U,V,W are the **gradient coefficients multiplied by their own inverse flux length**, hence the corresponding scaled divergences are sU, −pV, −qW with p=3b_c, q=3c_c, s=m²L0².

Define K=p+q, Z=4φ−3(M+N+P), and D=2(s−3a)F/3 so that the double divergence of the traceless AdS tensor is sD. The three mixed Einstein equations imply

```text
Z=−N−P+2V+2W
D=−M+N−2U−2V
P=N−2V+2W
```

In particular the generic-sector constraint `3M+N+3P−4φ=0` cannot be imposed merely by dividing the vanishing first-sphere traceless Hessian equation by its harmonic coefficient. The symmetric gauge gives a direct low-harmonic reduction.

The three trace rows E0,E1,E2 are twice the linearized Einstein traces with the background metric. Let t=(M,N,P), h=(U,V,W), k=(s,−p,−q), σ=(−1,1,1), and γ=(A,B,C). The exact entries before expanding the background follow from these rows and the two-form rows J0,J1:

```text
E_i=[2k_i−3(s−K)+24 σ_i γ_i+6x] t_i
    +2sD δ_i0 + k_i Z −12 σ_i k_i h_i +3x[Z+3(M+N+P)]
J_i=(K−s)h_i+γ_i(Z+6t_i).
```

Use x=ΛL0² in these rows before the expansion, then substitute ΛL0²=x+O(x²) for the requested derivative. In row order E0,E1,E2,J0,J1 and column order M,N,U,V,W the resulting exact first-order pencil P(s,x) is

```text
[ -3s-15+75x/2        12x                           8s           -6x                          18x                    ]
[ 9x                  24b-3s+81x/2+9                0            24b                           18x                    ]
[ 9x                 -24b-3s+81x/2+33               0            48b+6s-63x-66                -72b-6s+81x+90           ]
[ 6-9x/2             -2+3x/2                        3-s+3x/2     4-3x                         0                       ]
[ 0                   4b+3x                         0            4b-s+9x/2+3                  0                       ]
```

The second-sphere two-form equation J2 is J1+(E2−E1)/6. The dilaton row (in the normalization of the replay) is E1/3−2J1. The AdS traceless row is (−2E0+2E1−12J0−12J1)/(4s+3x−12). The denominator is finite around the BF root. These identities were checked exactly in the symbolic replay. The mass matrix in the same basis is `−(∂_s P)^−1 P(0,x)` if a standard eigenvalue problem is preferred.

At x=0 the determinant is `−54(s−15)(s−3)(s+1)(s−3−12b)(s−15+12b)`. The BF root s=−1 is simple for 0<b<1 and corresponds to `lambda_7` in the paper. Independent right and left null vectors at this root are

```text
r = (−2/3, 0, 1, 0, 0)^T
l = (−1/2, −1/6, 0, −1, 1)^T
l^T P_x r = 9
l^T P_s r = −4
s′(0)=−(l^T P_x r)/(l^T P_s r)=9/4.
```

Then `1+s/a = (9/4−1/4)x+O(x²)=2x+O(x²)`. It is important here that `s(0)=−1`, so the radius correction subtracts 1/4. Replay the direct calculation with `python3 independent.py`.

## Notebook check

The supplementary notebook’s “Plotting the BF - saturating tachyon” subsection explicitly uses ell=ellhat=1, fixes n5=n5h=1000, solves for the string-frame background at each n1, and computes eigenvalues of `matrixcomp ScriptL^2`. Saved output of `ListPlot@plotvals` is binary-packed. I decoded its seventh point series, the one tending to −1. This avoids the hand-spliced `tachyonvals` code and reads the directly computed series immediately before that splice. With `x=λ(1000/2)1000²√(2000)/(4πn1)` and notebook `λ=0.000022991174271160088*(2π)^6/2`, the last data points give

| log10 n1 | m² L_corr² | (1+m² L_corr²)/x |
|---:|---:|---:|
| 14.5 | −0.9999920400072068 | 1.99998698 |
| 15 | −0.9999974828180538 | 1.99999589 |
| 16 | −0.9999997482813405 | 1.99999958 |

This is corroboration from the authors’ saved numerical result at equal magnetic flux, while the direct pencil proves the coefficient at general finite positive magnetic fluxes. I did not rerun the complete xAct notebook. The analysis concerns the EFT specified by the v2 paper, including the large-radius approximation and its particular one-loop potential.
