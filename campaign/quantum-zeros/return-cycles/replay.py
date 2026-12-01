"""Numerical cross-check of the theta construction in the companion proof."""

import mpmath as mp


def check_partition(parts, steps):
    dimension = sum(parts)
    mass_center = mp.mpf(sum(j * size for j, size in enumerate(parts))) / dimension
    centers = [
        (1 + mp.j) / 2 + (j - mass_center) / (8 * dimension)
        for j in range(len(parts))
    ]
    theta1_nome = mp.exp(-mp.pi)
    theta3_nome = mp.exp(-mp.pi / dimension)

    def basis(m, x):
        return mp.jtheta(3, mp.pi * (mp.mpf(m) / dimension - x), theta3_nome)

    def section_a(x):
        return mp.exp(-mp.j * mp.pi * dimension * x) * mp.fprod(
            mp.jtheta(1, mp.pi * (x - center), theta1_nome) ** size
            for center, size in zip(centers, parts)
        )

    # Interpolate in Tabuni's basis at a separate grid of real positions.
    samples = [mp.mpf(k) / dimension for k in range(dimension)]
    values = mp.matrix([[basis(m, x) for m in range(dimension)] for x in samples])
    a = mp.lu_solve(values, mp.matrix([section_a(x) for x in samples]))
    m = dimension // 2
    projection = a[m].conjugate() / mp.fsum(abs(value) ** 2 for value in a)

    def section_b(x):
        return basis(m, x) - projection * section_a(x)

    probe = mp.mpc("0.31", "0.21")
    reconstruction = mp.fsum(a[index] * basis(index, probe) for index in range(dimension))
    assert abs(reconstruction - section_a(probe)) < mp.mpf("1e-55")
    assert abs(section_a(probe + 1) / section_a(probe) - 1) < mp.mpf("1e-55")
    expected = mp.exp(mp.pi * dimension - 2 * mp.pi * mp.j * dimension * probe)
    assert abs(section_a(probe + mp.j) / section_a(probe) / expected - 1) < mp.mpf("1e-55")

    coefficients = [
        -mp.diff(section_a, center, size) / (mp.factorial(size) * section_b(center))
        for center, size in zip(centers, parts)
    ]
    disk_radius = mp.mpf(1) / (32 * dimension)
    epsilon = min(abs(c) * (disk_radius / 8) ** size for c, size in zip(coefficients, parts))

    def solve(seed, phase, center):
        equation = lambda x: section_a(x) + epsilon * phase * section_b(x)
        zero = mp.findroot(equation, seed, solver="newton", tol=mp.mpf("1e-60"))
        assert abs(equation(zero)) < mp.mpf("1e-55")
        assert abs(zero - center) < disk_radius
        return zero

    returned = []
    for center, size, coefficient in zip(centers, parts, coefficients):
        seed = mp.root(epsilon / coefficient, size)
        initial = [
            solve(center + seed * mp.expjpi(mp.mpf(2 * index) / size), 1, center)
            for index in range(size)
        ]
        roots = initial
        for step in range(1, steps + 1):
            phase = mp.expjpi(mp.mpf(2 * step) / steps)
            roots = [solve(root, phase, center) for root in roots]
            assert all(
                abs(roots[i] - roots[j]) > mp.mpf("1e-45")
                for j in range(size)
                for i in range(j)
            )
        labels = [min(range(size), key=lambda index: abs(root - initial[index])) for root in roots]
        assert all(abs(root - initial[label]) < mp.mpf("1e-45") for root, label in zip(roots, labels))
        assert labels == [((index + 1) % size) for index in range(size)]
        returned.append(labels)
    print(f"N={dimension}, parts={parts}, returned labels={returned}")


if __name__ == "__main__":
    mp.mp.dps = 75
    for example in [(2,), (1, 1), (3, 2, 1), (2, 2)]:
        check_partition(example, steps=32)
