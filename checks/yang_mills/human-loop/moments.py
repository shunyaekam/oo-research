"""Two positive spectra, tested at equal times. Python standard library for the proof."""
from fractions import Fraction
from math import log, sqrt
from pathlib import Path


def signals(steps):
    # Model A: x=exp(-E) takes either root of x² - x + 1/6 with equal weight.
    # The polynomial forces an exact recurrence for all integer-time moments.
    two_lines = [Fraction(1), Fraction(1, 2)]
    for _ in range(2, steps + 1):
        two_lines.append(two_lines[-1] - two_lines[-2] / 6)
    # Model B: x is uniform on (0,1). Integral of x^t is 1/(t+1).
    continuum = [Fraction(1, t + 1) for t in range(steps + 1)]
    return two_lines[:steps + 1], continuum


def draw(two_lines, continuum, destination):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    t = list(range(len(two_lines)))
    fig, ax = plt.subplots(figsize=(7.2, 3.8), layout="constrained")
    ax.plot(t, continuum, "o-", color="#127564", label="Energies reach down to zero")
    ax.plot(t, two_lines, "x--", color="#9b401a", label="Positive minimum energy")
    ax.axvspan(0, 3, alpha=0.08, color="black")
    ax.set(xlabel="Time (equal steps)", ylabel="Signal strength (log scale)", yscale="log",
           xticks=[0, 1, 2, 3, 4, 8, 12, 16], xlim=(-.45, 16.45))
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title("Four identical readings, two different energy spectra", loc="left")
    fig.savefig(destination, dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plot", type=Path)
    args = parser.parse_args()
    a, b = signals(16)
    assert a[:4] == b[:4] == [Fraction(1), Fraction(1, 2), Fraction(1, 3), Fraction(1, 4)]
    assert b[4] - a[4] == Fraction(1, 180)
    print("Four exact matches, including the normalization at zero time.")
    print(f"At step four: {a[4]} versus {b[4]}.")
    print(f"Lowest energies in inverse time-step units: {-log((1 + 1 / sqrt(3)) / 2):.6f} and 0 (infimum).")
    if args.plot:
        draw(a, b, args.plot)
