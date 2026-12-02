"""Numerical checks for the closed form and arbitrary piecewise-constant controls."""
import math
import numpy as np
from scipy.linalg import expm

rng = np.random.default_rng(30016)
cases = 0
for alpha, beta, bound in ((0.0, 2.0, 0.0), (0.0, 2.0, 0.5),
                           (0.5, 2.5, 1.0), (0.5, 2.5, 1.7),
                           (1.0, 1.0, 1.5), (0.0, 2.0, 1.01)):
    sigma = (beta-alpha)/2
    mu = (beta+alpha)/2
    s = np.lib.scimath.sqrt(sigma**2-bound**2)
    if bound > sigma:
        omega = math.sqrt(bound**2-sigma**2)
        stop = (math.pi-math.atan2(omega, sigma))/omega
    else:
        stop = math.inf
    drift = np.array([[-alpha, -1j*bound], [-1j*bound, -beta]])
    for t in (0.02, 0.3, 1.0, 3.0, 6.0, 25.0):
        horizon = min(t, stop)
        bracket = (1+sigma*horizon if s == 0 else
                   np.cosh(s*horizon)+sigma*np.sinh(s*horizon)/s)
        optimum = float(np.real(np.exp(-mu*horizon)*bracket))
        candidate = expm(drift*horizon)[:, 0]
        assert abs(candidate[0]-optimum) < 2e-13
        candidate[1] *= np.exp(-beta*(t-horizon))
        optimum_total = np.linalg.norm(candidate)
        if t >= stop:
            assert abs(optimum) < 2e-13
            optimum = 0.0
        for _ in range(40):
            z = np.array([1, 0], dtype=complex)
            for dt in t*rng.dirichlet(np.ones(8)):
                g = bound*rng.uniform()*np.exp(1j*rng.uniform(-np.pi, np.pi))
                d1, d2 = rng.uniform(-10, 10, 2)
                matrix = np.array([[-alpha-1j*d1, -1j*g],
                                   [-1j*g.conjugate(), -beta-1j*d2]])
                z = expm(matrix*dt)@z
            assert abs(z[0])+2e-13 >= optimum
            assert np.linalg.norm(z)+2e-13 >= optimum_total
            cases += 1
print(f"36 closed-form checks and {cases} bounded switching comparisons passed.")
