"""Exact control for the fixed-time transfer moment criterion."""
from fractions import Fraction as F


def moment(t, slow_weight):
    """Correlation of a cyclic unit vector in a two-energy space."""
    return (1 - slow_weight) * F(1, 4)**t + slow_weight * F(3, 4)**t


def residual(n, slow_weight):
    return moment(2*n + 1, slow_weight) - F(1, 2) * moment(2*n, slow_weight)


def check(last_index):
    # A nonzero slow component remains invisible to any prescribed prefix.
    slow_weight = F(1, 1 + 2 * 3**(2*last_index))
    assert all(residual(n, slow_weight) < 0 for n in range(last_index + 1))
    assert residual(last_index + 1, slow_weight) > 0
    return slow_weight


if __name__ == "__main__":
    for last_index in (0, 1, 5, 10, 25):
        weight = check(last_index)
        print(f"indices 0–{last_index} pass, index {last_index + 1} fails, "
              f"slow spectral weight {weight}")
