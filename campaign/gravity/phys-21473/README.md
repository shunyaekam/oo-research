# PHYS-21473 scalar mode calculation

For the $(1,1)$ scalar branch of the Baykara–Robbins–Sethi one-loop effective action, let $L_0=L_{\rm AdS}$ at tree level, $L_\circ=L_{{\rm AdS},\circ}$, and $x=\lambda g_s^2 L_0^2/\alpha'$. Hold the three flux integers fixed and expand about the classical solution in the loop term. The tree-level mass is $m^2L_0^2=-1$, and

$$
\left.\frac{d(m^2L_0^2)}{dx}\right|_0=\frac94,\qquad
\left.\frac{d(1+m^2L_\circ^2)}{dx}\right|_0=2.
$$

The result agrees with Eqs. (5.71) and (D.17). Equation (5.66) prints 1 as the coefficient for the same $(1,1)$, $\lambda_7$ branch, the same corrected squared AdS radius on the left, and the same tree-level expansion variable on the right. The weak-coupling lift is positive. The calculation addresses this scalar within the effective action and leaves the physical decay question of PHYS-21473 open. [Paper, arXiv:2212.02557v2](https://arxiv.org/html/2212.02557v2)

Equation numbers refer to rendered arXiv v2. In the archived LaTeX source, Eq. (5.66) is in the subsection labeled `small-gs-spectrum`, Eq. (5.71) is in `sec:multi-trace`, and Eq. (D.17) is in `small-gs-corr`. Appendix C.2 is “Equations of motion” inside the appendix labeled `sec:details-coupled`.

## Fixed-flux background and projection

Use units $L_0=1$ and write $a=L_\circ^{-2}$, $b=L_{S,\circ}^{-2}$, $c=L_{\hat S,\circ}^{-2}$ and $e=\lambda g_{s,\circ}^{2}/\alpha'$ in these units. The three squared inverse flux lengths from the background Einstein equation are $A=a-e/2$, $B=b+e/2$, $C=c+e/2$. The trace and dilaton background equations give $a=b+c-3e/4$. Magnetic flux quantization gives $b^3/b_0^2=b+e/2$ and $c^3/c_0^2=c+e/2$ with $b_0=r=|\hat n_5|/(|n_5|+|\hat n_5|)$ and $c_0=1-r$. Both magnetic inverse squared radii have derivative $1/4$ with respect to $e$. The fixed electric flux relation gives $e=x+O(x^2)$, since the shifted coupling equals the tree coupling at zero loop strength. Thus $a=1-x/4+O(x^2)$, $b=r+x/4+O(x^2)$, $c=1-r+x/4+O(x^2)$. [Sections 3.1 and 5.1, Appendix C](https://arxiv.org/html/2212.02557v2)

Take a scalar wavefunction $f$ satisfying $\square_0 f=z f$, with $z=m^2L_0^2$, and multiply by the first scalar harmonics of the two spheres. Each sphere harmonic has vanishing traceless Hessian. The three scalar diffeomorphism amplitudes shift the three mixed metric amplitudes by their three pair sums. The map has determinant of magnitude 2, so all mixed scalar metric components can be set to zero. The $M,N,P$ below are the coefficients of the metric in its three trace blocks. The AdS traceless amplitude is $Q\nabla_{\{\mu}\nabla_{\nu\}}f$, whose divergence has coefficient $h=(2z/3-2a)Q$ multiplying $\nabla_\mu f$. Keep $\Phi$ independent. The generic-mode dilaton constraint from the sphere traceless metric equation in Appendix C.3 uses a harmonic that vanishes at $(1,1)$. Use the Appendix C.2–C.3 internal gauge for the scalar mixed two-form fields. This sets the scalar parts of $C_{\mu a}$ and $E_{ai}$ to zero, and the mixed Kalb–Ramond equation removes the scalar part of $D_{\mu i}$. [Section 5.2 and Appendix C](https://arxiv.org/html/2212.02557v2)

Write the flux-weighted divergences $(\mathcal U,\mathcal V,\mathcal W)$ as $(zu,3bv,3cw)$. The mixed Einstein equations at scalar harmonic level are

$$
\begin{aligned}
0 &= h-2M-2N-3P+4\Phi+2u+2v,\\
0 &= h-2M-3N-2P+4\Phi+2u+2w,\\
0 &= -3M-2N-2P+4\Phi+2v+2w.
\end{aligned}
$$

They yield $h=(M+3N+3P-4\Phi)/2-2u$, $v=(3M+N+3P)/4-\Phi$, and $w=(3M+3N+P)/4-\Phi$. The factor $2z/3-2a$ converting $Q$ to $h$ is nonzero in a neighborhood of the tree BF root.

The replay derives the mass matrix from the two sphere Einstein traces, the AdS and first-sphere Kalb–Ramond equations, and the AdS traceless Einstein equation. The AdS traceless equation is

$$
(z/3+3b+3c)h-(2z/3-2a)(M+3N+3P-4\Phi)=0 .
$$

For each of the three blocks let $H_i$ be its metric trace coefficient, $z_i$ its scalar Laplacian eigenvalue, $k_i$ its sectional curvature, $s_i$ the sign of its squared volume form, and $\mathcal F_i$ its respective flux-weighted divergence. The trace-reversed Einstein trace divided by three is

$$
-\tfrac12(z-3b-3c)H_i-\tfrac16 z_i\,3(M+N+P)
+\tfrac13(z_i H_i+h_i^{(2)})+\tfrac23 z_i\Phi-2 s_i\mathcal F_i+(4k_i+3e)H_i+2e\Phi=0,
$$

with $h_i^{(2)}=zh$ on AdS and zero on each sphere. The replay verifies that the remaining projected equations give identically zero residuals when the matrix equation holds. [Appendix C.2](https://arxiv.org/html/2212.02557v2)

## Exact mass matrix and derivative

For $X=(M,N,P,\Phi,u)^T$, the resulting equation is $zX=T X$, with

$$
T=\begin{pmatrix}
3b+3c+2e & -4(2a-e) & -4(2a-e) & 4(8a-e)/3 & 8(b+c)\\
-6b & 3(3b+c+2e) & -6b & 4(2b+e)&0\\
-6c & -6c & 3(b+3c+2e) & 4(2c+e)&0\\
-9(b+c)/2 & -3(4a-3b+3c-4e)/2 &-3(4a+3b-3c-4e)/2&8a+9b+9c+5e&6(b+c)\\
3(2a-e)/2 & -3(2a-e)/2 & -3(2a-e)/2 &2(2a-e)&3(b+c)
\end{pmatrix}.
$$

Its tree characteristic polynomial is

$$
\det(z I-T_0)=(z-15)(z-3)(z+1)(z-3-12r)(z-15+12r).
$$

The root $z=-1$ is simple for $0<r<1$ and is the paper's tree-level $\lambda_7$. Choose right vector $R=(-2/3,0,0,-1/2,1)^T$ and left vector $J=(-3/4,-1/4,-1/4,1/3,1)^T$. The replay gives $J^TR=4/3$ and $J^T T'(0) R=3$. Their ratio is the eigenvalue derivative $9/4$. Differentiating $\det(zI-T(x))=0$ gives the same answer. The dimensionless quantity with the corrected AdS radius is $1+z/a$. Its radius contribution is the tree eigenvalue $-1$ multiplied by $+1/4$, giving a total derivative of $2$. The same matrix recovers the other four (1,1) slopes at generic $r$ in Appendix D.1. [Equations (5.64)–(5.66), (5.71), and (D.13)–(D.17)](https://arxiv.org/html/2212.02557v2)

## Notebook control and replay

Python, SymPy and mpmath suffice. With the optional original notebook, the replay decodes the cached BF plot following input cell 1765. It independently solves the fixed-flux background equations and diagonalizes the five-field matrix. At $n_5=\hat n_5=1000$ and $n_1=10^{12},10^{13},10^{14}$, the cached ratios $(1+m^2L_\circ^2)/x$ are respectively 1.9959046296, 1.9995885195, and 1.9999588323. Reconstructed masses agree with the cached ordinates within $4\times10^{-15}$ at those points. This control uses the data saved by the authors and requires only Python. [Pinned source archive containing the Mathematica file](https://arxiv.org/src/2212.02557v2)

    python3 replay.py
    tar -xf 2212.02557v2-source.tar Non-SUSY_AdS3.nb
    python3 replay.py --notebook Non-SUSY_AdS3.nb

The replay checks the notebook SHA-256 against d52ef9d7a1e0d1e4fb4c6e1e17fa9e09e6b865806c28f6255bcfaa453689b0e1.

A second derivation uses a different set of five field variables and checks the remaining row identities explicitly. The previous lab receipt already obtained the coefficient at equal flux and for a candidate pencil. This pass checks the low-harmonic constraints at unequal flux as well. [Independent derivation](audit.md) · [Symbolic replay](independent.py) · [December 2 receipt](../../scouting/continue-dc6c9f1326f69dae37b48795-challenge.json)
