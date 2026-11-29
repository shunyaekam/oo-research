"""Factor shared parities on both sides of a systematic Golay encoder."""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from checks.golay_certificate import check

def synthesize(rng):
    wires = list(range(23))
    rng.shuffle(wires)
    poly = sum(1 << i for i in (0, 2, 4, 5, 6, 10, 11))
    rows = [(poly ^ (poly << 1)) << i for i in range(11)]
    pivots = []
    for wire in wires:
        rank = len(pivots)
        pivot = next((i for i in range(rank,11) if rows[i] >> wire & 1), None)
        if pivot is None:
            continue
        rows[rank], rows[pivot] = rows[pivot], rows[rank]
        for i in range(11):
            if i != rank and rows[i] >> wire & 1:
                rows[i] ^= rows[rank]
        pivots.append(wire)
    outputs = [w for w in wires if w not in pivots]
    parities = [sum(((r >> w) & 1) << i for i,r in enumerate(rows)) for w in outputs]
    # Row moves change the output basis, column moves change the input basis.
    # Undo both after preparing the reduced systematic superposition. The
    # input labels are uniform, so no initial input-basis circuit is needed.
    undo = []
    while True:
        columns = [sum(((p >> i) & 1) << j for j,p in enumerate(parities)) for i in range(11)]
        moves = []
        for side, words in enumerate((parities, columns)):
            for i,a in enumerate(words):
                for j,b in enumerate(words):
                    if i != j:
                        saving = b.bit_count() - (a^b).bit_count() - 1
                        if saving > 0:
                            moves.append((saving,side,i,j))
        if not moves:
            break
        gain = max(m[0] for m in moves)
        _,side,i,j = rng.choice([m for m in moves if m[0]==gain])
        if side == 0:
            parities[j] ^= parities[i]
            undo.append(["CX",outputs[i],outputs[j]])
        else:
            parities = [p ^ (((p >> i)&1)<<j) for p in parities]
            undo.append(["CX",pivots[j],pivots[i]])
    gates = [["H",w] for w in pivots]
    gates.extend(["CX",pivots[i],w] for w,p in zip(outputs,parities) for i in range(11) if p >> i & 1)
    return {"gates":gates + undo[::-1]}

if __name__ == "__main__":
    hist = {}
    best = None
    for seed in range(128):
        obj = synthesize(random.Random(seed))
        result = check(obj)
        if not result["target_prepared"]:
            raise ValueError(f"Signed verification failed at seed {seed}")
        cost = result["cnot_count"]
        hist[cost] = hist.get(cost,0)+1
        if best is None or cost < best["count"]:
            best = dict(count=cost,seed=seed)
        if cost <= 43:
            best["witness"] = obj
            break
    print(json.dumps(dict(histogram=hist,best=best),sort_keys=True))
