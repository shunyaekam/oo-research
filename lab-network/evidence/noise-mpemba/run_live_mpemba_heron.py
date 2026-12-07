"""Acquire the Mpemba controls. --dry-run is entirely local. --live submits Open Plan jobs."""

import argparse
import base64
import io
import itertools
import json
import math
import zlib
from collections import Counter
from datetime import date, datetime, timezone
from importlib.metadata import version
from pathlib import Path

import numpy as np
from protocol import (
    DEVICES,
    HERE,
    SEED,
    canonical,
    design,
    digest,
    offline,
    save_raw,
    write_file,
)
from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister, qpy, transpile
from scipy.optimize import Bounds, LinearConstraint, milp

# Planning envelope from the previous IBM campaign. The per-shot allowance is
# in addition to the ISA critical path, with a floor covering reset/repetition.
JOB_LIMIT = 60
TOTAL_LIMIT = 180
SHOT_ALLOWANCE = 27 / 30720


def fake_backends():
    from qiskit_ibm_runtime.fake_provider import FakeFez, FakeKingston, FakeMarrakesh

    return dict(zip(DEVICES, (FakeFez(), FakeKingston(), FakeMarrakesh())))


def layout(backend, properties):
    target = backend.target
    faulty = set(properties.faulty_qubits())
    bad_ops = {(g.gate, tuple(g.qubits)) for g in properties.faulty_gates()}
    good = {}
    for i in range(backend.num_qubits):
        if i in faulty or any(
            (op, (i,)) in bad_ops or (i,) not in target[op]
            for op in ("measure", "rz", "sx", "x")
        ):
            continue
        read = target["measure"][(i,)]
        qp = target.qubit_properties[i]
        if (
            read
            and read.error is not None
            and 0 <= read.error < 0.08
            and qp
            and qp.t1
            and qp.t1 > 0
            and qp.t2
            and qp.t2 > 0
        ):
            good[i] = (read.error, qp.t2)
    bad_edges = {qs for _, qs in bad_ops if len(qs) == 2}
    costs = {}
    for edge, op in sorted(target["cz"].items()):
        if (
            all(i in good for i in edge)
            and edge not in bad_edges
            and edge[::-1] not in bad_edges
            and op
            and op.duration
            and op.error is not None
            and 0 <= op.error < 0.035
        ):
            cost = op.error + sum(good[i][0] for i in edge)
            key = tuple(sorted(edge))
            costs[key] = min(costs.get(key, (math.inf, ())), (cost, edge))
    edges = sorted(costs.values())
    if not edges or len(good) < 3:
        raise ValueError(f"{backend.name}: insufficient calibrated operational sites")
    inc = np.zeros((backend.num_qubits + 1, len(edges)))
    for j, (_, edge) in enumerate(edges):
        inc[list(edge), j] = 1
    inc[-1] = 1
    # A lost pair costs more than the sum of all calibration penalties.
    # Sorted incidence columns and the fixed solver order break residual ties.
    fit = milp(
        [c - 100 + i * 1.0e-9 for i, (c, _) in enumerate(edges)],
        integrality=np.ones(len(edges)),
        bounds=Bounds(0, 1),
        constraints=LinearConstraint(inc, 0, [1] * backend.num_qubits + [50]),
        options={"mip_rel_gap": 0.0},
    )
    if not fit.success:
        raise ValueError(f"native matching failed: {fit.message}")
    pairs = [list(edge) for (_, edge), x in zip(edges, fit.x) if x > 0.5]
    n = min(len(pairs), len(good) // 3)
    used = set(itertools.chain.from_iterable(pairs[:n]))
    spectators = sorted(good.keys() - used, key=lambda i: (-good[i][1], i))
    triples = [pair + [i] for pair, i in zip(pairs[:n], spectators)]
    return pairs, triples


def sites_circuit(sites, meas=False):
    q = QuantumRegister(len(sites), "q")
    return (
        QuantumCircuit(q, ClassicalRegister(len(sites), "meas"))
        if meas
        else QuantumCircuit(q)
    )


def pauli(qc, op, i):
    if op in "YZ":
        qc.rz(np.pi, i)
    if op in "XY":
        qc.x(i)


def body(device, row, slots):
    w = len(slots[0])
    qc = sites_circuit(list(itertools.chain.from_iterable(slots)))
    angle = DEVICES[device][1]
    for j in range(len(slots)):
        a = w * j
        if row["state"] == "B":
            qc.ry(np.pi / 3, a)
            qc.ry(np.pi / 3, a + 1)
        else:
            qc.h(a)
            qc.h(a + 1)
            qc.cz(a, a + 1)
        if w == 3:
            qc.ry(angle, a + 2)
    qc.barrier()
    if row["state"] == "extra_CZ_foil":
        for a in range(0, qc.num_qubits, 3):
            qc.cz(a, a + 1)
        qc.barrier()
    d = row["cycles"]
    if d:
        for i in range(2, qc.num_qubits, 3):
            qc.h(i)
        qc.barrier()
        streams = [
            np.random.default_rng([SEED, j, 0, 571]).integers(64, size=d)
            for j in range(len(slots))
        ]

        def frame(t):
            for j, stream in enumerate(streams):
                for k, shift in enumerate((4, 2, 0)):
                    p = "IXYZ"[(stream[t] >> shift) & 3]
                    i = 3 * j + k
                    pauli(qc, p, i)
                    if p in "IZ":
                        qc.delay(8, i, unit="dt")
            qc.barrier()

        for t in range(d):
            frame(t)
            for _ in range(2):
                for a in range(0, qc.num_qubits, 3):
                    qc.cz(a, a + 1)
                qc.barrier()
            frame(t)
        for i in range(2, qc.num_qubits, 3):
            qc.h(i)
        qc.barrier()
    return qc


def readout(row, sites):
    qc = sites_circuit(sites, meas=True)
    if row["masks"] is not None:
        for i, p in enumerate("".join(row["masks"])):
            pauli(qc, p, i)
        qc.barrier()
    for i, axis in enumerate("".join(row["axes"])):
        if axis == "Y":
            qc.sdg(i)
        if axis != "Z":
            qc.h(i)
    qc.measure(range(len(sites)), range(len(sites)))
    return qc


def lower(qc, backend, sites):
    isa = transpile(
        qc,
        target=backend.target,
        initial_layout=sites,
        optimization_level=0,
        routing_method="none",
        seed_transpiler=SEED,
    )
    if isa.layout.final_index_layout() != sites:
        raise ValueError("transpiler moved physical sites")
    return isa


def archive_block(isa):
    stream = io.BytesIO()
    qpy.dump(isa, stream)
    data = stream.getvalue()
    return {
        "qpy_sha256": digest(data),
        "qpy_zlib_base64": base64.b64encode(zlib.compress(data)).decode(),
    }


def audit_isa(isa, backend, expected, measured):
    edges = Counter()
    measurement = {}
    for inst in isa.data:
        op = inst.operation.name
        if op == "barrier":
            continue
        qubits = tuple(isa.find_bit(q).index for q in inst.qubits)
        if not backend.target.instruction_supported(operation_name=op, qargs=qubits):
            raise ValueError(f"unsupported native instruction {op} {qubits}")
        if op == "cz":
            edges[qubits] += 1
        if op == "measure":
            measurement[isa.find_bit(inst.clbits[0]).index] = qubits[0]
    if edges != expected or measurement != dict(enumerate(measured)):
        raise ValueError("native CZ multiplicity or classical bit map changed")


def block_key(row):
    if row["protocol"] == 1:
        return row["state"]
    if row["state"] == "extra_CZ_foil":
        return "foil"
    return f"echo_{row['cycles']}"


def json_cal(obj):
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    raise TypeError(type(obj).__name__)


def compile_plan(device, backend, channel, live=False):
    properties = backend.properties()
    pairs, triples = layout(backend, properties)
    rows = design(device, pairs, triples, channel)
    config = backend.configuration()
    rep = config.default_rep_delay
    if rep is None or not math.isfinite(rep) or rep < 0:
        raise ValueError("missing repetition-delay calibration")
    blocks, records = {}, {}
    for row in rows:
        slots = pairs if row["protocol"] == 1 else triples
        sites = list(itertools.chain.from_iterable(slots))
        key = block_key(row)
        cz = (row["state"] != "B") + 2 * row["cycles"] + (key == "foil")
        if key not in blocks:
            isa = lower(body(device, row, slots), backend, sites)
            audit_isa(
                isa, backend, Counter({tuple(s[:2]): cz for s in slots if cz}), []
            )
            blocks[key] = isa
            records[key] = archive_block(isa) if live else None
        tail = lower(readout(row, sites), backend, sites)
        audit_isa(tail, backend, Counter(), sites)
        isa = tail.compose(blocks[key], front=True)
        isa.name = f"mpemba_{row['id']}"
        duration = isa.estimate_duration(backend.target, unit="s")
        row.update(
            body=key,
            duration_s=duration,
            native_cz=len(slots) * cz,
            native_counts=dict(isa.count_ops()),
        )
        row["estimated_shot_seconds"] = row["shots"] * (
            duration + max(rep, SHOT_ALLOWANCE)
        )
        if live:
            row["readout"] = archive_block(tail)

    # Group PUBs by identical shot count (required by qiskit-ibm-runtime ExecutorSampler)
    # and respect device max_experiments per job, retaining randomized order within jobs.
    max_pubs = config.max_experiments or len(rows)
    by_shots = {}
    for i, r in enumerate(rows):
        by_shots.setdefault(r["shots"], []).append(i)
    batches = []
    estimates = []
    for shots_val in sorted(by_shots, reverse=True):
        idxs = by_shots[shots_val]
        n_chunks = math.ceil(len(idxs) / max_pubs)
        sub_batches = [[] for _ in range(n_chunks)]
        sub_est = [1.5] * n_chunks
        for i in sorted(idxs, key=lambda idx: -rows[idx]["estimated_shot_seconds"]):
            j = min(
                (j for j, g in enumerate(sub_batches) if len(g) < max_pubs),
                key=lambda j: sub_est[j],
            )
            sub_batches[j].append(i)
            sub_est[j] += rows[i]["estimated_shot_seconds"]
        batches.extend(sub_batches)
        estimates.extend(sub_est)
    jobs = [
        {
            "indices": sorted(group),
            "shots": rows[group[0]]["shots"],
            "estimated_s": s,
            "cap_s": min(28, max(math.ceil(s) + 15, 20)),
        }
        for group, s in zip(batches, estimates)
    ]
    if sum(job["cap_s"] for job in jobs) > JOB_LIMIT:
        raise ValueError(f"{device}: aggregate execution caps exceed {JOB_LIMIT}s")
    packet = {
        "schema": 1,
        "kind": "live" if live else "offline_compile",
        "backend": device,
        "pairs": pairs,
        "triples": triples,
        "seed": SEED,
        "channel": channel,
        "theta": DEVICES[device][1],
        "rows": rows,
        "bodies": records,
        "repetitions_delay_s": rep,
        "estimated_seconds": sum(estimates),
        "jobs": jobs,
        "software": {
            p: version(p) for p in ("qiskit", "qiskit-ibm-runtime", "numpy", "scipy")
        },
        "calibration": json.loads(json.dumps(properties.to_dict(), default=json_cal)),
    }
    return packet, blocks


def smoke(backend, isa, sites):
    """Simulate the compiled graph-pair preparation on one physical register.

    Small density matrices avoid pretending a 156-qubit statevector is feasible.
    Inject target-calibrated two-qubit depolarization and assignment errors.
    """
    from qiskit.quantum_info import DensityMatrix

    local = QuantumCircuit(2)
    for inst in isa.data:
        if inst.operation.name == "barrier":
            continue
        qs = [isa.find_bit(q).index for q in inst.qubits]
        if set(qs).issubset(sites):
            local.append(inst.operation, [sites.index(q) for q in qs])
    rho = DensityMatrix.from_instruction(local).data
    graph = np.array([1, 1, 1, -1]) / 2
    fidelity = float((graph @ rho @ graph).real)
    error = backend.target["cz"][tuple(sites)].error
    retention = max(0, 1 - 4 * error / 3)
    # Every gate is local to the pair or its spectator. Isotropic pair
    # depolarization commutes with all the unitary gates on that pair.
    retention **= local.count_ops().get("cz", 0)
    noisy = retention * rho + (1 - retention) * np.eye(4) / 4
    # The graph has X0 Z1 = +1; symmetric readout attenuates this parity.
    parity = retention * np.prod(
        [1 - 2 * backend.target["measure"][(i,)].error for i in sites]
    )
    if abs(fidelity - 1) > 1e-10 or not 0 <= parity < 1:
        raise ValueError("local calibrated smoke failed")
    return {
        "physical_pair": sites,
        "ideal_fidelity": fidelity,
        "noisy_fidelity": float((graph @ noisy @ graph).real),
        "noisy_XZ": float(parity),
    }


def budget(plans):
    estimates = [p["estimated_seconds"] for p in plans]
    if (
        len(plans) != 3
        or not all(0 < e <= JOB_LIMIT for e in estimates)
        or sum(estimates) > TOTAL_LIMIT
    ):
        raise ValueError(f"aggregate or per-job QPU preflight failed: {estimates}")


def collect(p, batch, job, path):
    """Fetch an already submitted job. This function cannot submit anything."""
    result = job.result()
    if job.job_id() != batch["job_id"] or len(result) != len(batch["indices"]):
        raise ValueError("unexpected IBM job or missing PUB result")
    for index, pub in zip(batch["indices"], result, strict=True):
        row = p["rows"][index]
        meta = pub.metadata.get("circuit_metadata", {})
        if "mpemba_id" in meta and meta["mpemba_id"] != row["id"]:
            raise ValueError("PUB order mismatch")
        counts = pub.data.meas.get_counts()
        if sum(counts.values()) != row["shots"] or pub.data.meas.num_bits != len(
            "".join(row["axes"])
        ):
            raise ValueError("unexpected shot count or register width")
        row["counts"] = counts
    batch["status"] = "complete"
    if all(j.get("status") == "complete" for j in p["jobs"]):
        p["status"] = "complete"
    save_raw(path, p)
    batch["metrics"] = job.metrics()
    save_raw(path, p)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--live", action="store_true")
    mode.add_argument(
        "--collect",
        type=Path,
        metavar="RAW_JSON",
        help="retrieve a journaled IBM job after interruption (no submission)",
    )
    parser.add_argument(
        "--channel-design", choices=("compact", "enumerated"), default="compact"
    )
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    if args.dry_run:
        offline()
        backends = fake_backends()
    else:
        from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2

        svc = QiskitRuntimeService()
        if args.collect:
            packet = json.loads(args.collect.read_bytes())
            p = packet["payload"]
            if p["kind"] != "live" or digest(canonical(p)) != packet["payload_sha256"]:
                raise ValueError("invalid live job journal")
            for batch in p["jobs"]:
                if batch.get("job_id") and batch.get("status") != "complete":
                    collect(p, batch, svc.job(batch["job_id"]), args.collect)
            print(f"{args.collect}: {p['status']}")
            return
        open_ids = sorted(
            i["crn"] for i in svc.instances() if i["plan"].lower() == "open"
        )
        if not open_ids:
            raise ValueError("no free Open Plan instance")
        instance = (
            svc.active_instance() if svc.active_instance() in open_ids else open_ids[0]
        )
        backends = {d: svc.backend(d, instance=instance) for d in DEVICES}
        starting_balance = svc.usage().get("usage_remaining_seconds", 0)
        if (
            svc.active_instance() != instance
            or not math.isfinite(starting_balance)
            or starting_balance < TOTAL_LIMIT
        ):
            raise ValueError("free instance or remaining seconds could not be verified")
    args.out.mkdir(parents=True, exist_ok=True)
    plans = []
    for d, backend in backends.items():
        if args.live and (args.out / f"raw_{d}.json").exists():
            raise FileExistsError(
                f"existing {d} acquisition; choose a fresh --out directory"
            )
        p, blocks = compile_plan(d, backend, args.channel_design, args.live)
        p["smoke"] = smoke(backend, blocks["A"], p["pairs"][0])
        p["echo_smoke"] = smoke(
            backend, blocks[f"echo_{DEVICES[d][0]}"], p["triples"][0][:2]
        )
        if args.dry_run:
            p["calibration_sha256"] = digest(canonical(p.pop("calibration")))
            del p["bodies"]
        print(
            f"{d} pairs={len(p['pairs'])} triples={len(p['triples'])} "
            f"circuits={len(p['rows'])} shots={sum(r['shots'] for r in p['rows'])} "
            f"estimated={p['estimated_seconds']:.3f}s",
            flush=True,
        )
        print(
            "pub id / shots / native CZ:",
            [(r["id"], r["shots"], r["native_cz"]) for r in p["rows"]],
            flush=True,
        )
        plans.append(p)
        del blocks
    budget(plans)
    print(
        f"All-backend estimate {sum(p['estimated_seconds'] for p in plans):.3f}s",
        flush=True,
    )
    if args.dry_run:
        name = (
            "dry_run.json"
            if args.channel_design == "compact"
            else "dry_run_enumerated.json"
        )
        write_file(args.out / name, canonical(plans) + b"\n")
        return

    pending_caps = sum(j["cap_s"] for p in plans for j in p["jobs"])
    for p in plans:
        d = p["backend"]
        path = args.out / f"raw_{d}.json"
        p.update(
            status="prepared",
            job_id=None,
            open_instance=instance,
            free_seconds_at_preflight=starting_balance,
        )
        # Reserve the path before submission. Never overwrite a prior job ID.
        with path.open("xb"):
            pass
        save_raw(path, p)
        prefixes = {k: load_block(b) for k, b in p["bodies"].items()}
        for batch in p["jobs"]:
            options = {
                "max_execution_time": batch["cap_s"],
                "execution": {
                    "rep_delay": p["repetitions_delay_s"],
                    "init_qubits": True,
                    "meas_type": "classified",
                },
                "dynamical_decoupling": {"enable": False},
                "twirling": {"enable_gates": False, "enable_measure": False},
            }
            balance = svc.usage().get("usage_remaining_seconds", 0)
            if (
                svc.active_instance() != instance
                or not math.isfinite(balance)
                or balance < pending_caps
                or max(0, starting_balance - balance) + pending_caps > TOTAL_LIMIT
            ):
                raise ValueError("free quota check failed before submission")
            sampler = SamplerV2(mode=backends[d], options=options)
            pubs = []
            for index in batch["indices"]:
                row = p["rows"][index]
                isa = load_block(row["readout"]).compose(
                    prefixes[row["body"]], front=True
                )
                isa.name = f"mpemba_{row['id']}"
                isa.metadata = {"mpemba_id": row["id"]}
                pubs.append((isa, None, row["shots"]))
            job = sampler.run(pubs)
            batch.update(
                job_id=job.job_id(),
                status="submitted",
                options=options,
                free_seconds_before_submission=balance,
                submitted_utc=datetime.now(timezone.utc).isoformat(),
            )
            p.update(job_id=p["jobs"][0]["job_id"], status="submitted")
            print(
                f"{d} job={batch['job_id']} circuits={len(pubs)} (ID, shots, CZ) "
                f"{[(p['rows'][i]['id'], p['rows'][i]['shots'], p['rows'][i]['native_cz']) for i in batch['indices']]}",
                flush=True,
            )
            save_raw(path, p)
            collect(p, batch, job, path)
            pending_caps -= batch["cap_s"]


def load_block(block):
    data = zlib.decompress(base64.b64decode(block["qpy_zlib_base64"]))
    if digest(data) != block["qpy_sha256"]:
        raise ValueError("ISA block checksum mismatch")
    return qpy.load(io.BytesIO(data))[0]


if __name__ == "__main__":
    main()
