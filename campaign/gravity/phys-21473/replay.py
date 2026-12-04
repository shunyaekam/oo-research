#!/usr/bin/env python3
"""Recompute the (1,1) mode of arXiv:2212.02557v2 with exact arithmetic.

Run with Python 3 and SymPy. An optional path to the authors' notebook
enables the cached-plot control, requiring no Wolfram software.
"""
import argparse
import base64
import hashlib
import re
import struct
import zlib
from pathlib import Path

import mpmath as mp
import sympy as sp


def factor_matrix(matrix):
    return matrix.applyfunc(sp.factor)


def reduce_fluctuation_equations():
    """Project the trace-reversed Einstein, dilaton and B equations."""
    third = sp.Rational(1, 3)
    half = sp.Rational(1, 2)
    a, b, c, e, z = sp.symbols("a b c e z")
    m, n, p, phi, u, v, w, h = sp.symbols("M N P Phi u v w h")
    sphere_laplacian, hat_laplacian = 3 * b, 3 * c
    wave = z - sphere_laplacian - hat_laplacian
    total_trace = 3 * (m + n + p)
    divergence_multiplier = 2 * z / 3 - 2 * a

    # Weighted divergences of U, V, W in the paper's notation.
    ads_flux = z * u
    sphere_flux = sphere_laplacian * v
    hat_flux = hat_laplacian * w

    mixed = (
        h - 2*m - 2*n - 3*p + 4*phi + 2*u + 2*v,
        h - 2*m - 3*n - 2*p + 4*phi + 2*u + 2*w,
        -3*m - 2*n - 2*p + 4*phi + 2*v + 2*w,
    )
    gauge = sp.solve(mixed, (v, w, h))

    def trace(metric, laplacian, curvature, sign, flux, double_divergence=0):
        return (
            -half * wave * metric
            - laplacian * total_trace / 6
            + third * (laplacian * metric + double_divergence)
            + 2 * third * laplacian * phi
            - 2 * sign * flux
            + (4 * curvature + 3 * e) * metric
            + 2 * e * phi
        )

    equations = {
        "ads_trace": trace(m, z, -a, -1, ads_flux, z*h),
        "sphere_trace": trace(n, -sphere_laplacian, b, 1, sphere_flux),
        "hat_trace": trace(p, -hat_laplacian, c, 1, hat_flux),
        "ads_flux": -wave*u + (a-e/2)*(3*m-3*n-3*p+4*phi),
        "sphere_flux": -wave*v - (b+e/2)*(-3*m+3*n-3*p+4*phi),
        "hat_flux": -wave*w - (c+e/2)*(-3*m-3*n+3*p+4*phi),
        "dilaton": (
            -wave*phi
            + (z*(2*m+3*n+3*p) - sphere_laplacian*(3*m+2*n+3*p)
               - hat_laplacian*(3*m+3*n+2*p))/4
            + (-ads_flux+sphere_flux+hat_flux)/2
            - z*h/4 - 3*e*(m+n+p)/4
        ),
        "ads_traceless": (
            (z/3+sphere_laplacian+hat_laplacian)*h
            - divergence_multiplier*(m+3*n+3*p-4*phi)
        ),
    }
    basis = (m, n, p, phi, u)

    def pencil(keys):
        reduced = [equations[key].subs(gauge, simultaneous=True) for key in keys]
        return sp.linear_eq_to_matrix(reduced, basis)[0]

    chosen = ("sphere_trace", "hat_trace", "ads_flux", "sphere_flux", "ads_traceless")
    reduced = pencil(chosen)
    kinetic = reduced.diff(z)
    assert kinetic.det() == sp.Rational(1, 4)
    mass = factor_matrix(-kinetic.inv() * reduced.subs(z, 0))

    # Verify every projected equation on the same first-order system.
    all_rows = pencil(equations)
    assert all_rows.diff(z, 2) == sp.zeros(8, 5)
    assert factor_matrix(all_rows.subs(z, 0) + all_rows.diff(z)*mass) == sp.zeros(8, 5)
    return (a, b, c, e), mass


def symbolic_replay(variables, mass):
    a, b, c, e = variables
    x, ratio, z = sp.symbols("x r z")
    half = sp.Rational(1, 2)
    quarter = sp.Rational(1, 4)
    # Sphere equations at fixed magnetic flux. Their slope is +1/4.
    inverse_radius, tree_inverse = sp.symbols("k k0", positive=True)
    magnetic = inverse_radius**3/tree_inverse**2 - inverse_radius - e/2
    at_tree = {inverse_radius: tree_inverse, e: 0}
    assert -magnetic.diff(e).subs(at_tree)/magnetic.diff(inverse_radius).subs(at_tree) == quarter
    # The dilaton and background Einstein equations fix a = b + c - 3e/4.
    # Fixed electric flux gives e'(0)=1 since the shifted g_s,0^2 = g_s^2+O(x).
    bg = {a: 1-x/4, b: ratio+x/4, c: 1-ratio+x/4, e: x}
    assert sp.expand((a-b-c+3*e/4).subs(bg, simultaneous=True)) == 0
    trajectory = mass.subs(bg, simultaneous=True)
    tree = factor_matrix(trajectory.subs(x, 0))
    change = factor_matrix(trajectory.diff(x).subs(x, 0))
    tree_characteristic = (z-15)*(z-3)*(z+1)*(z-3-12*ratio)*(z-15+12*ratio)
    assert sp.expand(tree.charpoly(z).as_expr() - tree_characteristic) == 0

    right = sp.Matrix([-2*sp.Rational(1, 3), 0, 0, -half, 1])
    left = sp.Matrix([-3*quarter, -quarter, -quarter, sp.Rational(1, 3), 1])
    eigen_residual = tree + sp.eye(5)
    assert factor_matrix(eigen_residual*right) == sp.zeros(5, 1)
    assert factor_matrix(left.T*eigen_residual) == sp.zeros(1, 5)
    insertion = sp.factor(left.dot(change*right))
    overlap = left.dot(right)
    assert (insertion, overlap) == (3, sp.Rational(4, 3))
    derivative = insertion/overlap

    # Independent determinant derivative from multilinearity in the rows.
    tree_at_root = -sp.eye(5)-tree
    det_x = 0
    for index in range(5):
        replaced = tree_at_root.copy()
        replaced[index, :] = -change[index, :]
        det_x += replaced.det()
    det_z = sp.diff(tree_characteristic, z).subs(z, -1)
    assert sp.factor(-det_x/det_z) == derivative

    radius_factor = 1 / bg[a]
    corrected_derivative = derivative - radius_factor.diff(x).subs(x, 0)
    assert derivative == sp.Rational(9, 4)
    assert corrected_derivative == 2
    print("basis: (M, N, P, Phi, u)")
    print("exact mass matrix:", mass)
    print("tree mass matrix:", tree)
    print("d/dx tree-unit mass matrix:", change)
    print("tree characteristic polynomial:", tree_characteristic)
    print("left and right tree nullvectors:", left.T, right.T)
    print("tree-unit eigenvalue derivative:", derivative)
    print("corrected-radius BF-gap derivative:", corrected_derivative)

    # Control against the other four (1,1) entries of Appendix D.1 at generic
    # r. The BF branch above stays simple even at the equal-sphere crossing.
    other_roots = (sp.Integer(3), 3+12*ratio, 15-12*ratio, sp.Integer(15))
    appendix_slopes = (sp.Rational(21, 4), (53+12*ratio)/4,
                       (65-12*ratio)/4, sp.Rational(5, 2))
    for root, expected in zip(other_roots, appendix_slopes):
        residual = tree-root*sp.eye(5)
        right_root = residual.nullspace()[0]
        left_root = residual.T.nullspace()[0]
        slope = sp.factor(left_root.dot(change*right_root)/left_root.dot(right_root) + root/4)
        assert sp.factor(slope-expected) == 0
    print("Appendix D.1 generic (1,1) control slopes:", appendix_slopes)


def compare_notebook(notebook, variables, mass):
    """Read the cached BF plot and recompute its weak-coupling ordinates."""
    checksum = "d52ef9d7a1e0d1e4fb4c6e1e17fa9e09e6b865806c28f6255bcfaa453689b0e1"
    data = notebook.read_bytes()
    assert hashlib.sha256(data).hexdigest() == checksum
    plot_section = data.split(b"In[1765]:=", 1)[1]
    compressed = re.search(rb'LineBox\[CompressedData\["\s*1:([A-Za-z0-9+/=\s]+)"', plot_section)[1]
    packed = zlib.decompress(base64.b64decode(compressed))
    assert packed[:5] == b"!boRe"
    rank, count, dimensions = struct.unpack("<III", packed[5:17])
    assert (rank, count, dimensions) == (2, 1041, 2)
    points = tuple(struct.iter_unpack("<dd", packed[17:]))
    assert len(points) == count

    with mp.workdps(45):
        numeric_mass = sp.lambdify(variables, mass, "mpmath")
        lam = mp.mpf("0.000022991174271160088")*(2*mp.pi)**6/2
        for exponent in (12, 13, 14):
            t, ordinate = min(points, key=lambda point: abs(point[0]-exponent))
            assert abs(t-exponent) < 1e-12
            n1 = 10**exponent
            tree_coupling_squared = 1000**2 * mp.sqrt(2000)/(4*mp.pi*n1)
            x = 500*lam*tree_coupling_squared
            # b=c with n5=n5hat=1000 and tree values b0=c0=1/2.
            def background_eqs(b, e):
                a = 2*b-3*e/4
                return 4*b**3-b-e/2, (e/x)**2*(2*b)**6-a+e/2

            b, e = mp.findroot(background_eqs, (mp.mpf("0.5")+x/4, x))
            a = 2*b-3*e/4
            eigenvalues = mp.eig(numeric_mass(a, b, b, e), left=False, right=False)
            direct = min(eigenvalues, key=lambda value: abs(value+1))/a
            assert abs(direct-ordinate) < 1e-10
            print(f"notebook n1=10^{exponent}: mass={ordinate:.16g}, "
                  f"gap/x={float((1+ordinate)/x):.10f}, "
                  f"direct-minus-cache={float(mp.re(direct)-ordinate):.3g}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--notebook", type=Path)
    args = parser.parse_args()
    variables, mass = reduce_fluctuation_equations()
    symbolic_replay(variables, mass)
    if args.notebook:
        compare_notebook(args.notebook, variables, mass)


if __name__ == "__main__":
    main()
