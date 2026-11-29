"""Finite Fock projections of phase-locked rotation-symmetric optical cats."""
from math import exp, factorial, pi, sqrt
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from three_level_search import quantities


def screen():
    w,h = quantities((1,), (1,), 512, 384)
    if max(abs(w-(4*exp(-0.5)-1)), abs(h-pi/2)) > 0.0003:
        raise ArithmeticError("Normalization control failed")
    results = []
    for order in (3,4,5):
        for sector in range(order):
            levels = tuple(range(sector,25,order))
            for amplitude in (1.5,2.0,2.5):
                c = [amplitude**n / sqrt(factorial(n)) for n in levels]
                ratios = []
                for radial,angular in ((256,192),(512,384)):
                    w,h = quantities(levels,c,radial,angular)
                    ratios.append(w/h)
                results.append((max(ratios),order,sector,amplitude,ratios))
    print("states:",len(results),"largest ratio on either grid:",max(results),
          "above one on either grid:",sum(row[0]>1 for row in results))

if __name__ == "__main__":
    screen()
