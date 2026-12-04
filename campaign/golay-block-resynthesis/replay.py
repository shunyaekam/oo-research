"""Search exact Clifford recircuits on at most four wires of saved Golay encoders."""
import argparse
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys

import stim

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("repo", type=Path)
parser.add_argument("--last", type=int, default=808)
parser.add_argument("--max-width", type=int, default=4)
parser.add_argument("--max-block", type=int, default=6)
parser.add_argument("--context", action="store_true")
args = parser.parse_args()
sys.path[:0] = [str(args.repo / "checks" / "golay"), str(args.repo)]

from checks.golay_certificate import check, example
from graph_inputs import g, target_sim
from graph_replay import controlled_pauli, inverse_axes, signed_forward
from stim_witness import export

AXIS = {"X": 1, "Z": 2, "Y": 3}
NAMES = {v: k for k, v in AXIS.items()}

def digest(data):
    return sha256(data).hexdigest()

def input_bytes(schedules):
    return "".join(f"{label} {len(schedule)}\n" +
                   "".join(f"{a} {b} {AXIS[p]} {AXIS[q]}\n" for a,b,p,q in schedule)
                   for label, schedule in schedules.items()).encode()

def simulator_tableau(circuit):
    return stim.Tableau.from_circuit(circuit + stim.Circuit("I 22"))

def add_gates(circuit, gates):
    for gate in gates:
        controlled_pauli(circuit, *gate)

def rows_bytes(paulis):
    rows = [sum({"I": 0, "X": 1, "Z": 2, "Y": 3}["IXYZ"[pauli[q]]] << (2*q)
                for q in range(23)) for pauli in paulis]
    return (" ".join(map(str, rows)) + "\n").encode()

def context_circuit(wires, s, v):
    changes = stim.Circuit()
    for mask in [s, v, s ^ v] if v else [s]:
        term = "*".join(f"{NAMES[mask >> (2*i) & 3]}{q}"
                        for i, q in enumerate(wires) if mask >> (2*i) & 3)
        changes += stim.Circuit("SPP " + term)
    return changes

def replace(schedule, positions, replacement, context=None):
    wires = sorted({q for i in positions for q in schedule[i][:2]})
    original = context_circuit(wires, *context) if context else stim.Circuit()
    change = stim.Circuit()
    add_gates(original, [schedule[i] for i in positions])
    add_gates(change, replacement)
    correction = simulator_tableau(original).then(simulator_tableau(change).inverse())
    local = stim.Circuit()
    for q in range(23):
        x, z = correction.x_output(q), correction.z_output(q)
        if x.weight != 1 or z.weight != 1 or not x[q] or not z[q]:
            raise ArithmeticError("Input correction must consist of free single-qubit Cliffords")
        one_x, one_z = x[q:q+1], z[q:q+1]
        one_x.sign, one_z.sign = x.sign, z.sign
        one = stim.Tableau.from_conjugated_generators(xs=[one_x], zs=[one_z])
        for operation in one.to_circuit():
            local.append(operation.name, [q for _ in operation.targets_copy()], operation.gate_args_copy())
    if simulator_tableau(local + change) != simulator_tableau(original):
        raise ArithmeticError("Signed block replays differently")
    inverse = stim.Circuit()
    add_gates(inverse, schedule[:positions[0]])
    inverse += local + change
    add_gates(inverse, [gate for i, gate in enumerate(schedule) if i>positions[0] and i not in positions])
    return inverse

baseline = example()
baseline_result = check(baseline)
schedules = {"published": g.seed_schedule()}
target = target_sim().canonical_stabilizers()
sources = {"published": digest(g.SEED.read_bytes())}
duplicates = []
excluded = []
seen = {tuple(tuple(x) for x in schedules["published"]): "published"}
for index in range(args.last + 1):
    label = f"{index:06d}"
    path = args.repo / "campaign/golay-graphs" / (label + ".json")
    raw = path.read_bytes()
    entry = json.loads(raw)
    sources[label] = digest(raw)
    if entry["cost"] != 44:
        excluded.append([label, entry["cost"]])
        continue
    text = entry["forward_stim"]
    if digest(text.encode()) != entry["forward_sha256"]:
        raise ArithmeticError(f"Graph receipt integrity check failed in {label}")
    forward = stim.Circuit(text)
    sim = stim.TableauSimulator()
    sim.do(forward)
    if sim.canonical_stabilizers() != target:
        raise ArithmeticError(f"Signed Stim replay failed in {label}")
    axes = [tuple((a,b,p,q) if a<b else (b,a,q,p)) for a,b,p,q in inverse_axes(forward)]
    if len(axes) != 44:
        raise ArithmeticError(f"Wrong two-qubit count in {label}")
    key = tuple(axes)
    if key in seen:
        duplicates.append([label, seen[key]])
    else:
        schedules[label] = axes
        seen[key] = label

exe = HERE / "resynthesis"
flags = [str(exe), str(args.max_width), str(args.max_block)]
fixtures = {"swap": [(0,1,"Z","X"),(1,0,"Z","X"),(0,1,"Z","X")],
            "cancel": [(3,4,"Z","X"),(7,8,"X","X"),(3,4,"Z","X")]}
fixture_report = subprocess.check_output(flags,input=input_bytes(fixtures)).decode()
if "HIT cancel 3 0 1 2 1 7 8 1 1\n" not in fixture_report:
    raise ArithmeticError("Known SWAP and cancellation fixture failed")
if simulator_tableau(replace(fixtures["cancel"], [0,2], [])) != simulator_tableau(stim.Circuit("XCX 7 8")):
    raise ArithmeticError("Signed cancellation fixture failed")
if args.context:
    controls = {"cnot-chain-on-zero": [(0,1,"Z","X"), (1,2,"Z","X")]}
    zero = [stim.PauliString("I"*q + "Z" + "I"*(22-q)) for q in range(23)]
    flags.append("--context")
    contextual_fixture = subprocess.check_output(
        flags, input=rows_bytes(zero) + input_bytes(controls)).decode()
    if "HIT cnot-chain-on-zero 2 0 1 1" not in contextual_fixture or "CONTEXT " not in contextual_fixture:
        raise ArithmeticError("State-dependent CNOT fixture failed")
    fixture_report += contextual_fixture
data = (rows_bytes(target) if args.context else b"") + input_bytes(schedules)
(HERE / "schedules.txt").write_bytes(data)
report = subprocess.check_output(flags,input=data).decode()
(HERE / "search.log").write_text(report)
results = {"method": "exact bounded Clifford block resynthesis",
           "git_head": subprocess.check_output(["git","-C",str(args.repo),"rev-parse","HEAD"],text=True).strip(),
           "sources": sources, "source_count": len(sources), "duplicates": duplicates, "excluded": excluded,
           "schedule_count": len(schedules), "input_sha256": digest(data),
           "max_width": args.max_width, "max_block": args.max_block, "contextual": args.context, "fixture_log": fixture_report,
           "search_log": report, "best": baseline_result}
(HERE / "best.json").write_text(json.dumps(baseline, indent=2) + "\n")
for line in report.splitlines():
    fields = line.split()
    if fields[0] != "HIT":
        continue
    label, length = fields[1], int(fields[2])
    positions = list(map(int, fields[3:3+length]))
    count = int(fields[3+length])
    parsed = list(map(int, fields[4+length:4+length+4*count]))
    rest = fields[4+length+4*count:]
    context = None
    if rest:
        tag, s, v = rest
        if tag != "CONTEXT":
            raise ArithmeticError("Malformed context")
        context = (int(s), int(v))
    if len(parsed) != 4*count:
        raise ArithmeticError("Malformed result")
    replacement = [(a,b,NAMES[p],NAMES[q]) for a,b,p,q in zip(*[iter(parsed)]*4)]
    undo = replace(schedules[label], positions, replacement, context)
    witness = export(str(signed_forward(undo, 44-length+count)))
    outcome = check(witness)
    if not outcome["decisive"]:
        raise ArithmeticError("Candidate failed independent signed check")
    (HERE / "best.json").write_text(json.dumps(witness, indent=2) + "\n")
    results["best"] = outcome
(HERE / "result.json").write_text(json.dumps(results, indent=2) + "\n")
print(report, end="")
print(json.dumps(results["best"]))
