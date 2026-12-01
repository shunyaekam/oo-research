"""Exact sufficient test for full quantum-walk mixing rank on a distance-regular array."""


def observed_mod_prime(b, c, prime=65521):
    """True certifies full rank. False is inconclusive. Supply a prime modulus."""
    d = len(b)
    if d == 0 or len(c) != d or c[0] != 1:
        raise ValueError("Expected a positive-diameter distance-regular intersection array")
    valency = b[0]
    upper = [*b, 0]
    lower = [0, *c]
    diagonal = [valency - u - l for u, l in zip(upper, lower)]

    def step(row):
        return [(row[i] * diagonal[i]
                 + (row[i - 1] * upper[i - 1] if i else 0)
                 + (row[i + 1] * lower[i + 1] if i < d else 0)) % prime
                for i in range(d + 1)]

    # The constant right eigenvector is known to survive. Remove that column.
    row = [(value - valency) % prime for value in step([1] * (d + 1))]
    basis = {}
    for _ in range(d):
        reduced = row.copy()
        for i in range(d + 1):
            coefficient = reduced[i]
            if not coefficient:
                continue
            if i not in basis:
                inverse = pow(coefficient, -1, prime)
                basis[i] = [(x * inverse) % prime for x in reduced]
                break
            reduced = [(x - coefficient * y) % prime for x, y in zip(reduced, basis[i])]
        else:
            return False
        row = step(row)
    return True


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--b", required=True, nargs="+", type=int, help="b_0 through b_(d-1)")
    parser.add_argument("--c", required=True, nargs="+", type=int, help="c_1 through c_d")
    args = parser.parse_args()
    if observed_mod_prime(args.b, args.c):
        print("Full rank for any distance-regular graph with this array (mod 65521).")
    else:
        print("Inconclusive modulo 65521. Use the exact rational test.")
