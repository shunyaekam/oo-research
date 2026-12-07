"""Offline replay from IBM joint histograms or a deterministic synthetic acquisition."""

import argparse
import json
import sys
import tempfile
from collections import Counter
from functools import lru_cache
from importlib.metadata import version
from pathlib import Path

import numpy as np
from protocol import (
    DEVICES,
    HERE,
    LAB,
    NAMES,
    SEED,
    canonical,
    design,
    digest,
    offline,
    save_raw,
    write_file,
)
from tomography import PAULI, analyze, outcomes


@lru_cache
def probabilities(state, late, axes, mask, theta):
    """Independent forward fixture in the computational basis, including physical masks."""
    graph = np.array([1, 1, 1, -1]) / 2
    tilted = np.array([np.sqrt(3) / 2, 0.5])
    plus = np.ones(2) / np.sqrt(2)
    psi = np.kron(tilted, tilted) if state == "B" else graph
    if state == "extra_CZ_foil":
        psi = np.kron(plus, plus)
    pair = np.outer(psi, psi)
    if len(axes) == 2:
        unitary = np.kron(*(PAULI[p] for p in mask))
        rho = unitary @ pair @ unitary.conj().T
    else:
        sp = np.array([np.cos(theta / 2), np.sin(theta / 2)])
        spectator = np.outer(sp, sp)
        if late:
            pair = 0.18 * pair + 0.82 * np.eye(4) / 4
            spectator = 0.80 * spectator + 0.20 * np.eye(2) / 2
        rho = np.kron(pair, spectator)
    u = np.eye(1)
    for ax in axes:
        # Eigenvector columns in +,- order.
        _, vec = np.linalg.eigh(PAULI[ax])
        u = np.kron(u, vec[:, ::-1])
    probs = np.maximum(np.diag(u.conj().T @ rho @ u).real, 0)
    return probs / probs.sum()


def synthetic(device, channel="compact"):
    n = {"ibm_fez": 50, "ibm_kingston": 47, "ibm_marrakesh": 48}[device]
    pairs = [[2 * j, 2 * j + 1] for j in range(50)]
    triples = [s + [100 + j] for j, s in enumerate(pairs[:n])]
    rows = design(device, pairs, triples, channel)
    theta = DEVICES[device][1]
    rng = np.random.default_rng([SEED, list(DEVICES).index(device), 310])
    for row in rows:
        cols = []
        for j, axes in enumerate(row["axes"]):
            mask = row["masks"][j] if row["masks"] else "II"
            p = probabilities(row["state"], row["late"], axes, mask, theta)
            ids = rng.choice(len(p), size=row["shots"], p=p)
            cols.extend((ids >> s) & 1 for s in reversed(range(len(axes))))
        arr = (48 + np.stack(cols[::-1], axis=1)).astype("u1")
        strings, counts = np.unique(arr.view(f"S{len(cols)}"), return_counts=True)
        row["counts"] = {s.decode(): int(c) for s, c in zip(strings, counts)}
    return {
        "schema": 1,
        "backend": device,
        "kind": "synthetic",
        "status": "complete",
        "channel": channel,
        "theta": theta,
        "pairs": pairs,
        "triples": triples,
        "seed": SEED,
        "rows": rows,
        "job_id": None,
    }


def validate(raw, device, kind):
    if (raw["kind"], raw["backend"], raw["status"], raw["schema"]) != (
        kind,
        device,
        "complete",
        1,
    ):
        raise ValueError("wrong source, device, schema or incomplete acquisition")
    if raw["seed"] != SEED or raw["theta"] != DEVICES[device][1]:
        raise ValueError("protocol parameter mismatch")
    for slots, w in ((raw["pairs"], 2), (raw["triples"], 3)):
        flat = [q for slot in slots for q in slot]
        if (
            not slots
            or any(len(s) != w for s in slots)
            or len(flat) != len(set(flat))
            or any(type(q) is not int or q < 0 for q in flat)
        ):
            raise ValueError("invalid physical layout")
    expected = design(device, raw["pairs"], raw["triples"], raw["channel"])
    if len(expected) != len(raw["rows"]):
        raise ValueError("incomplete endpoint suite")
    for spec, row in zip(expected, raw["rows"], strict=True):
        if any(row[k] != v for k, v in spec.items()):
            raise ValueError(f"frozen manifest mismatch on PUB {spec['id']}")
    if kind == "live":
        from run_live_mpemba_heron import block_key, load_block

        if not raw["job_id"] or not raw["calibration"]:
            raise ValueError("missing IBM acquisition provenance")
        prefix = {k: load_block(b) for k, b in raw["bodies"].items()}
        jobs = raw["jobs"]
        if (
            not jobs
            or any(j.get("status") != "complete" or not j.get("job_id") for j in jobs)
            or sorted(i for j in jobs for i in j["indices"])
            != list(range(len(expected)))
        ):
            raise ValueError("incomplete job-to-PUB manifest")
        edge_counts = {
            k: Counter(
                tuple(c.find_bit(q).index for q in i.qubits)
                for i in c.data
                if i.operation.name == "cz"
            )
            for k, c in prefix.items()
        }
        for row in raw["rows"]:
            key = block_key(row)
            slots = raw["pairs"] if row["protocol"] == 1 else raw["triples"]
            sites = [q for slot in slots for q in slot]
            tail = load_block(row["readout"])
            bit_map = {
                tail.find_bit(i.clbits[0]).index: tail.find_bit(i.qubits[0]).index
                for i in tail.data
                if i.operation.name == "measure"
            }
            count = len(slots) * (
                (row["state"] != "B") + 2 * row["cycles"] + (key == "foil")
            )
            if (
                key != row["body"]
                or row["native_cz"] != count
                or edge_counts[key]
                != Counter({tuple(s[:2]): count // len(slots) for s in slots if count})
                or tail.count_ops().get("cz", 0)
                or bit_map != dict(enumerate(sites))
            ):
                raise ValueError("compiled manifest mismatch")


def diagnostic(rows, rng, repeats):
    # Apply the equal-prior midpoint to calibrated foil and endpoint controls.
    # Retain within-shot correlations. The conservative Hoeffding bound remains
    # nonzero for a perfect foil, unlike a plug-in binomial/bootstrap SE.
    result = {}
    for row in rows:
        bits, freq = outcomes(row)
        x = (1 + bits[:, :, 0].mean(axis=1)) / 2
        n = row["shots"]
        p = freq / n
        mean = float(p @ x)
        draws = rng.multinomial(n, p, size=repeats) @ x / n
        radius = np.sqrt(np.log(3 / 0.01) / (2 * n))  # three one-sided tests per device
        foil = row["state"] == "extra_CZ_foil"
        key = "foil" if foil else "late" if row["late"] else "early"
        result[key] = {
            "p_plus": mean,
            "raw_shot_se": float(np.sqrt(p @ (x - mean) ** 2 / (n - 1))),
            "shot_bootstrap_se": float(np.std(draws, ddof=1)),
            "register_sd": float((p @ ((1 + bits[:, :, 0]) / 2)).std(ddof=1))
            if bits.shape[1] > 1
            else None,
            "one_sided_bound": float(
                max(0, mean - radius) if foil else min(1, mean + radius)
            ),
            "passed": bool(mean - radius > 0.75 if foil else mean + radius < 0.75),
        }
    result["passed"] = all(r["passed"] for r in result.values())
    return result


def process(raw, repeats):
    rng = np.random.default_rng([SEED, list(DEVICES).index(raw["backend"]), 717])
    result = {
        "job_id": raw["job_id"],
        "circuits": len(raw["rows"]),
        "physical_shots": sum(r["shots"] for r in raw["rows"]),
        "bare_X": diagnostic(
            [r for r in raw["rows"] if r["state"] in ("bare_X", "extra_CZ_foil")],
            rng,
            repeats,
        ),
    }
    result["channel_design"] = raw["channel"]
    if raw["kind"] == "live":
        result["job_ids"] = [j["job_id"] for j in raw["jobs"]]
        result["estimated_seconds"] = raw["estimated_seconds"]
    for protocol in (1, 2):
        arm = {}
        samples = {False: [], True: []}
        for late in (False, True):
            rows = [
                r
                for r in raw["rows"]
                if r["protocol"] == protocol
                and r["late"] == late
                and r["state"] in ("A", "B", "marginals")
            ]
            arm["late" if late else "early"] = analyze(
                rows, protocol, repeats, rng, samples[late] if protocol == 1 else None
            )
        if protocol == 1:
            residuals = {}
            for i, prep in enumerate("AB"):
                residuals[prep] = {}
                for key in ("C_0", "C_1", "C_01", "C1"):
                    factor = 0.6 ** (4 if key == "C_01" else 2)
                    early, late = [
                        arm[ep]["states"][i]["observables"][key]
                        for ep in ("early", "late")
                    ]
                    delta = samples[True][i][key] - factor * samples[False][i][key]
                    residuals[prep][key] = {
                        "late_minus_scaled_early": late - factor * early,
                        "theorem_factor": factor,
                        "conditional_bootstrap_se": float(delta.std(ddof=1)),
                    }
            arm["support_scaling_residuals"] = residuals
        checks, precision = {}, []
        for endpoint in ("early", "late"):
            for name in NAMES:
                m = arm[endpoint]["metrics"][name]
                sign = 1 if name != "C1" and endpoint == "early" else -1
                checks[f"{endpoint}_{name}"] = bool(sign * m["value"] > 0)
                if name != "C1":
                    precision.append(sign * (m["conditional_signal_over_se"] or 0) > 20)
        arm["point_signs"] = checks
        arm["all_entropy_endpoints_above_20_sampling_se"] = all(precision)
        arm["endpoint_pattern_passed"] = all(checks.values()) and (
            protocol == 1 or result["bare_X"]["passed"]
        )
        result[f"P{protocol}"] = arm
    return result


def toorus(processors):
    sys.path.insert(0, str(LAB))
    from engine import Settings, __version__, create_app
    from starlette.testclient import TestClient

    if __version__ != "0.3.0":
        raise ValueError(f"expected Toorus 0.3.0, found {__version__}")
    csv = "row,value\n"
    checks = []
    for device, r in processors.items():
        for protocol in ("P1", "P2"):
            for endpoint in ("early", "late"):
                for metric in NAMES:
                    key = f"{device}_{protocol}_{endpoint}_{metric}"
                    value = r[protocol][endpoint]["metrics"][metric]["value"]
                    csv += f"{key},{value:.17g}\n"
                    op = "gt" if endpoint == "early" and metric != "C1" else "lt"
                    checks.append(
                        (key, op, 0, "nats" if metric != "C1" else "HS_norm_squared")
                    )
        for endpoint in ("early", "late", "foil"):
            key = f"{device}_bare_X_{endpoint}"
            csv += f"{key},{r['bare_X'][endpoint]['one_sided_bound']:.17g}\n"
            checks.append(
                (key, "gt" if endpoint == "foil" else "lt", 0.75, "probability")
            )
    csv_hash = digest(csv.encode())
    questions = [
        {
            "question": f"{key} {op} {threshold}?",
            "evidence": "recorded_value",
            "source": "https://example.invalid/mpemba-endpoints.csv",
            "csv_text": csv,
            "match": {"row": key},
            "column": "value",
            "unit": unit,
            "op": op,
            "threshold": threshold,
            "expected_sha256": csv_hash,
        }
        for key, op, threshold, unit in checks
    ]
    opts = [
        {
            "id": m,
            "cost_micro": 0,
            "evidence_kind": "instrument",
            "likelihood_model": {
                "type": "discrete",
                "distributions": {
                    "coherent_CZ": {"plus": c, "minus": 1 - c},
                    "dephased": {"plus": 0.5, "minus": 0.5},
                },
            },
        }
        for m, c in (("graph_bit", 0.5), ("bare_X0", 1.0))
    ]
    with (
        tempfile.TemporaryDirectory() as td,
        TestClient(create_app(Settings(data_dir=Path(td)))) as client,
    ):
        org = client.post(
            "/orgs",
            json={"name": "mpemba-offline"},
            headers={"Idempotency-Key": "mpemba-offline-local-12345678901234567890"},
        )
        org.raise_for_status()
        headers = {"X-Toorus-Token": org.json()["token"]}
        plan = client.post(
            "/plan",
            headers=headers,
            json={
                "hypotheses": {"coherent_CZ": 0.5, "dephased": 0.5},
                "measurements": opts,
            },
        )
        plan.raise_for_status()
        resp = client.post(
            "/call/field_checks.verify",
            headers={**headers, "Idempotency-Key": "mpemba-fc"},
            json={"questions": questions},
        )
        resp.raise_for_status()
        payload = resp.json()
    receipts = payload["receipts"]
    if (
        payload["counts"]["checked"] != len(questions)
        or any(
            r["sha256"] != csv_hash or r["origin"] != "caller_supplied_table"
            for r in receipts
        )
        or plan.json()["next_measurement"] != "bare_X0"
    ):
        raise ValueError("incomplete table receipt or unexpected planner choice")
    # Preserve the scientific receipt fields. Engine timestamps and random request
    # IDs describe this invocation and would make identical evidence non-replayable.
    return {
        "version": __version__,
        "plan": plan.json(),
        "field_check_http": resp.status_code,
        "receipts": receipts,
        "csv": csv,
        "csv_sha256": csv_hash,
    }


def report(p):
    synth = p["kind"] == "synthetic"
    lines = [
        "# Noise-induced reversal of quantum entropy asymmetry",
        "",
        (
            "**Synthetic replay.** All three data sets were generated locally. Hardware observations remain pending."
            if synth
            else "**IBM hardware replay.** Every row below comes from an archived SamplerV2 joint histogram."
        ),
        "",
        (
            "The experiment asks whether two preparations trade places when ranked by entropy asymmetry. The one-site witness measures "
            "transverse polarization on a common Hilbert space. Independent uniform depolarization multiplies "
            "its squared norm by λ². More generally each exact-support component C_S scales by the product of "
            "the squared retentions on its sites. This statement concerns the specified channel family."
        ),
        "",
        (
            "P1 prepares A = CZ|++⟩ and B = [Ry(π/3)|0⟩]⊗² on each selected pair. Pinching removes coherence between different excitation numbers and retains "
            "the 01–10 coherence. The pure graph state's pinched purity is 3/8, giving ΔS₂ = ln(8/3). "
            "The exact A−B contrasts (ΔS₂, ΔS₁, C¹) are (+0.20634, +0.17498, −0.37500) at retention 1 "
            "and (−0.14674, −0.14028, −0.13500) at retention 3/5."
        ),
        "",
        "## Observable and exact channel identity",
        "",
        (
            r"Write $D\rho$ for the state after pinching in total excitation number. The observables are "
            r"$\Delta S_2 = \ln[\mathrm{Tr}(\rho^2)/\mathrm{Tr}((D\rho)^2)]$ and "
            r"$\Delta S_1 = S(D\rho) - S(\rho)$. Define "
            r"$C_S = 2^{-n} \sum |\mathrm{Tr}[P(\rho - D\rho)]|^2$, "
            r"summing over Pauli words whose nonidentity sites are exactly $S$. "
            r"$C^{(k)}$ is the sum of $C_S$ over supports of size $k$."
        ),
        "",
        (
            "A common Z rotation mixes X and Y on an occupied site and preserves each exact support. "
            "Averaging those rotations gives D, so pinching commutes with projection onto each support. "
            "Product depolarization multiplies every coefficient on support S by the same product of local retentions. "
            "Squaring gives the scaling law above. At common positive uniform retention the sign of a strict "
            r"A−B gap in $C^{(k)}$ is preserved. Unequal rates can change the ordering of a sum across different supports."
        ),
        "",
        "## Endpoint estimates",
        "",
        (
            "Entries give A minus B ± one whole-shot bootstrap standard error. Entropies use natural logarithms. "
            "The final column gives the smallest signed entropy margin divided by its sampling SE at that endpoint."
        ),
        "",
        "| Processor | Protocol | Endpoint | ΔS₂ | ΔS₁ | C¹ | Margin/SE |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for dev, result in p["processors"].items():
        for arm in ("P1", "P2"):
            for ep in ("early", "late"):
                m = result[arm][ep]["metrics"]
                scores = [
                    (m[n]["conditional_signal_over_se"] or 0)
                    * (1 if ep == "early" else -1)
                    for n in NAMES[:2]
                ]
                entries = [
                    f"{m[n]['value']:+.4f} ± {m[n]['shot_bootstrap_se']:.2g}"
                    for n in NAMES
                ]
                lines.append(
                    " | ".join([f"| {dev}", arm, ep, *entries, f"{min(scores):.1f} |"])
                )
    lines += ["", "## Diagnostic and decisions", ""]
    for dev, r in p["processors"].items():
        x = r["bare_X"]
        gates = [k for k in ("P1", "P2") if r[k]["endpoint_pattern_passed"]]
        lines.append(
            f"- {dev} gave bare-X plus fractions {x['early']['p_plus']:.3f} early, "
            f"{x['late']['p_plus']:.3f} late and {x['foil']['p_plus']:.3f} with an extra CZ. "
            f"The coherent-foil check {'passed' if x['passed'] else 'failed'}. "
            f"The endpoint gate passed for {', '.join(gates) or 'neither protocol'}."
        )
    lines += [
        "",
        (
            "P1 compares A and B on identical pairs. Compact mode samples physical Pauli gates with "
            "probabilities (0.7, 0.1, 0.1, 0.1) per site. Randomization is stratified across copies. "
            "When the copy count is a multiple of 25, the ensemble realizes the exact joint distribution of measurement flips "
            "in its assigned basis for identical preparations. A fixed physical pair receives one mask per "
            "setting. Enumerated mode applies all 16 masks to every pair at every late setting with exact "
            "product weights. Both modes include the actual preparation, pulses and readout in a live result."
        ),
        "",
        (
            "P2 compares the graph-pair marginal tensored with I/2 and the spectator marginal tensored "
            "with I/4. The logical echo is identity, while the spectator is stored in a rotated basis. "
            "A residual extra CZ converts the ideal graph to |++⟩. At late times the foil predicts bare-X "
            "plus probability 1 and a fully dephased pair predicts 1/2. The control requires early and late "
            "upper bounds below 0.75 and a prepared foil lower bound above 0.75. The bounds use independent "
            "physical shots and a one-sided Hoeffding correction over three controls per processor."
        ),
        "",
        (
            "For each setting the estimator resamples whole measured strings, preserving pair–spectator "
            "and cross-register correlations. It averages Pauli coefficients with equal register weight, "
            "projects each linear estimate onto the positive trace-one simplex, then computes entropies. "
            "The JSON includes analytic delta-method SEs from the joint shot covariance, bootstrap bias, "
            "pointwise percentile intervals and the spread of individual-register contrasts. A projection "
            "kink can make a first-order SE undefined. The register SD includes finite-shot and mask "
            "variation. Bootstrap SEs condition on the calibration and realized masks. Signal/SE is a "
            "precision diagnostic. Drift, SPAM, projection bias and mask-by-site interactions can affect "
            "the signs. The endpoint gates use point signs and the separate foil criterion. The JSON also gives "
            "the P1 residual C_S(late) − (3/5)²ˡ C_S(early) for each state, with l the size of S. "
            "A joint histogram retains within-shot correlations but loses the chronological shot order."
        ),
        "",
        (
            "The synthetic P2 fixture retains 18% of the graph signal and 80% of the spectator signal "
            "at the late endpoint. It exercises the inference pipeline under a specified alternative. A live "
            "endpoint pattern would establish a finite observation on these marginals."
            if synth
            else "The live endpoint pattern is a finite observation on these marginals. "
            "Attributing the echo result to a specific noise mechanism would require independent controls for "
            "calibration drift and readout. Thermal relaxation, priority and an independently reviewed discovery "
            "certificate remain open."
        ),
        "",
        "## Acquisition and replay",
        "",
        (
            "The compact design uses 36 same-site circuits at 512 shots and 27 echo or diagnostic circuits at 160 shots on each processor. "
            "Fez and Marrakesh use 120 echo cycles and θ = π/2. Kingston uses 240 cycles and θ = 1.35. "
            "Each cycle sandwiches two native CZ gates between identical three-site Pauli frames, for 240–480 native CZ gates "
            "per pair in the echo alone. The spectator needs no connecting edge."
        ),
        "",
        (
            "The runner estimates each circuit from its compiled target duration plus the larger of the configured repetition "
            "delay and the historical 27 s per 30,720 shots allowance. Each batch uses a single shot count and adds "
            "1.5 seconds to the estimate. Each job has an execution cap of at most 28 seconds. `JOB_LIMIT=60` bounds "
            "the sum of estimates and the sum of job caps per processor. `TOTAL_LIMIT=180` bounds the total estimate "
            "across all three processors. Before submission the runner also checks that Open Plan usage so far plus "
            "the remaining job caps stays within 180 seconds and that the remaining free quota covers those caps."
        ),
        "",
        (
            "For hardware acquisition, use `--live --out RUN` on the runner. Adding `--channel-design enumerated` "
            "selects exhaustive same-site injection (306 P1 circuits, 400 weighted late shots per state and basis). "
            "The runner selects an Open Plan instance and saves each job ID before waiting. "
            "Use `--collect RUN/raw_BACKEND.json` to retrieve a submitted job after an interruption. "
            "Each live archive contains ordered PUB indices, calibration properties, compressed QPY bodies and readouts, "
            "and full classical-register counts. Decode each circuit by prepending its named body to its readout. "
            "Use `replay.py --raw-dir RUN --out RUN` to regenerate the hardware table. Synthetic input files can be "
            "regenerated and retained with `--synthetic --keep-synthetic-raw`."
        ),
        "",
        "From the repository root run",
        "",
        "```sh",
        ".venv/bin/python lab-network/evidence/noise-mpemba/run_live_mpemba_heron.py --dry-run",
        ".venv/bin/python lab-network/evidence/noise-mpemba/replay.py"
        + (" --synthetic" if synth else "")
        + (
            " --channel-design enumerated"
            if synth
            and next(iter(p["processors"].values()))["channel_design"] == "enumerated"
            else ""
        )
        + (
            f" --bootstrap {p['bootstrap_repetitions']}"
            if p["bootstrap_repetitions"] != 1000
            else ""
        ),
        "```",
        "",
        (
            f"The analysis used {p['bootstrap_repetitions']} bootstrap replicates per setting. "
            f"Toorus {p['toorus']['version']} selected bare X and returned HTTP {p['toorus']['field_check_http']}. "
            f"{sum(r['comparison_holds'] is True for r in p['toorus']['receipts'])} of "
            f"{len(p['toorus']['receipts'])} field checks passed on caller-supplied numbers. "
            "The input hashes, source hashes, receipts "
            "and per-register estimates are in [results.json](results.json)."
        ),
    ]
    if not synth:
        lines += ["", "### IBM acquisition records", ""]
        for dev, r in p["processors"].items():
            lines.append(
                f"- {dev} used {r['channel_design']} injection, {r['circuits']} circuits "
                f"and {r['physical_shots']} shots in IBM jobs {', '.join(r['job_ids'])}."
            )
    lines += [
        "",
        "## Related work",
        "",
        (
            "- Ares, Murciano and Calabrese introduced entanglement asymmetry as a measure of symmetry breaking "
            "and used it to exhibit a quantum Mpemba reversal. "
            "[Nature Communications 14, 2036 (2023)](https://doi.org/10.1038/s41467-023-37747-8)"
        ),
        (
            "- Zhao and Hou showed how random telegraph noise can induce or suppress a quantum Mpemba effect "
            "by changing relaxation modes in open systems. "
            "[Communications Physics 9, 192 (2026)](https://doi.org/10.1038/s42005-026-02645-0)"
        ),
    ]
    return "\n".join(lines) + "\n"


def read_raw(path):
    data = path.read_bytes()
    envelope = json.loads(data)
    raw = envelope["payload"]
    if digest(canonical(raw)) != envelope["payload_sha256"]:
        raise ValueError(f"{path.name} payload checksum mismatch")
    return raw, digest(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--synthetic", action="store_true")
    parser.add_argument(
        "--channel-design",
        choices=("compact", "enumerated"),
        help="Pauli assignment for synthetic input generation",
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        help="directory containing three complete live raw archives",
    )
    parser.add_argument("--out", type=Path)
    parser.add_argument(
        "--keep-synthetic-raw",
        action="store_true",
        help="retain reproducible synthetic input histograms under the output directory",
    )
    parser.add_argument("--bootstrap", type=int, default=1000)
    args = parser.parse_args()
    offline()
    if (
        args.bootstrap < 2
        or (args.synthetic and args.raw_dir)
        or ((args.channel_design or args.keep_synthetic_raw) and not args.synthetic)
    ):
        parser.error(
            "need at least two bootstrap draws and exactly one acquisition source"
        )
    kind = "synthetic" if args.synthetic else "live"
    out = args.out or HERE
    existing = out / "results.json"
    if (
        args.synthetic
        and existing.exists()
        and json.loads(existing.read_bytes()).get("kind") == "live"
    ):
        parser.error(
            "this output contains live results; choose a separate --out for the synthetic fixture"
        )
    hashes, processors = {}, {}
    with tempfile.TemporaryDirectory() as td:
        for device in DEVICES:
            raw_dir = Path(td) if args.synthetic else args.raw_dir or HERE
            if args.keep_synthetic_raw:
                raw_dir = out / "synthetic-inputs"
            path = raw_dir / f"raw_{device}.json"
            if args.synthetic:
                save_raw(path, synthetic(device, args.channel_design or "compact"))
            raw, hashes[path.name] = read_raw(path)
            validate(raw, device, kind)
            processors[device] = process(raw, args.bootstrap)
    sources = {
        str(f.relative_to(LAB)): digest(f.read_bytes())
        for f in sorted(
            [
                *(LAB / "engine").rglob("*.py"),
                LAB / "field_checks.py",
                *HERE.glob("*.py"),
            ]
        )
    }
    packet = {
        "kind": kind,
        "processors": processors,
        "raw_file_sha256": hashes,
        "bootstrap_seed": SEED,
        "bootstrap_repetitions": args.bootstrap,
        "source_sha256": sources,
        "software": {
            k: version(k)
            for k in ("numpy", "scipy", "qiskit", "qiskit-ibm-runtime", "toorus")
        },
        "design_source_sha256": {
            ".runtime/toorus-empirical-ripper-report.md": "042dbf864a2d7d07c13f07532c2bfd384371f73908840754eccca4eaed2d440e",
            ".runtime/sim_toorus_ripper.py": "091334caf18eb6e8c4e93df53508840ffaaf2ffbe10b0983ec08142f3c0b23f9",
            ".runtime/toorus-empirical-ripper-results.json": "1c1c95d037616c7b0c05aa320a827dbe977181d949267ad4d4efb84808475a77",
        },
        "toorus": toorus(processors),
    }
    write_file(
        out / "results.json",
        json.dumps(packet, indent=2, sort_keys=True, allow_nan=False).encode() + b"\n",
    )
    write_file(out / "REPORT.md", report(packet).encode())
    print(
        f"{kind} replay: {out / 'REPORT.md'}; Toorus HTTP {packet['toorus']['field_check_http']}"
    )


if __name__ == "__main__":
    main()
