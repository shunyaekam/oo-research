"""Checks use the real Qiskit classical register, native fake targets and Toorus ASGI app."""

import itertools
import json
import os
import subprocess
import sys
from collections import Counter
from functools import reduce
from pathlib import Path

import numpy as np
import pytest
from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
from qiskit.primitives import StatevectorSampler
from qiskit.quantum_info import Operator, Statevector

ROOT = Path(__file__).resolve().parents[2]
SUITE = ROOT / "lab-network/evidence/noise-mpemba"
sys.path.insert(0, str(SUITE))
import protocol
import run_live_mpemba_heron as runner
import tomography as tomo


def pure(v):
    return np.outer(v, v.conj())


def twirl(rho, rates):
    # Independent reference in the Kraus representation, without Pauli projection.
    result = np.zeros_like(rho, dtype=complex)
    for mask in itertools.product("IXYZ", repeat=len(rates)):
        u = reduce(np.kron, [tomo.PAULI[p] for p in mask])
        prob = np.prod(
            [(1 + 3 * r) / 4 if p == "I" else (1 - r) / 4 for p, r in zip(mask, rates)]
        )
        result += prob * (u @ rho @ u.conj().T)
    return result


@pytest.mark.parametrize(
    "rates", [[0.6], [0.6, 0.6], [0.37, 0.83, 0.6], [0.25, 0.5, 0.75, 1.0]]
)
def test_exact_support_scaling(rates):
    rng = np.random.default_rng(45)
    v = rng.normal(size=2 ** len(rates)) + 1j * rng.normal(size=2 ** len(rates))
    rho = pure(v / np.linalg.norm(v))
    a, b = tomo.statistics(rho), tomo.statistics(twirl(rho, rates))
    for key in tomo.support_groups(len(rates)):
        multiplier = np.prod([rates[int(i)] ** 2 for i in key[2:]])
        assert abs(b[key] - multiplier * a[key]) < 1e-15


@pytest.mark.parametrize("late", [False, True])
def test_exact_spectra_and_contrasts(late):
    a = pure(np.array([1.0, 1, 1, -1]) / 2)
    v = np.array([np.sqrt(3) / 2, 0.5])
    b = pure(np.kron(v, v))
    if late:
        a, b = (twirl(r, [0.6, 0.6]) for r in (a, b))
        ordinary = [[0.16, 0.16, 0.16, 0.52], [0.04, 0.16, 0.16, 0.64]]
        pinched = [[0.16, 0.25, 0.25, 0.34], [0.1225, 0.16, 0.295, 0.4225]]
    else:
        ordinary = [[0, 0, 0, 1]] * 2
        pinched = [[0, 0.25, 0.25, 0.5], [0, 1 / 16, 3 / 8, 9 / 16]]
    for i, r in enumerate((a, b)):
        np.testing.assert_allclose(
            np.linalg.eigvalsh(r), ordinary[i], atol=8e-16, rtol=0
        )
        np.testing.assert_allclose(
            np.linalg.eigvalsh(tomo.pinch(r)), pinched[i], atol=8e-16, rtol=0
        )
    x, y = tomo.statistics(a), tomo.statistics(b)
    expected = (
        [-0.1467428931, -0.1402816149, -0.135]
        if late
        else [0.206336433, 0.1749806743, -0.375]
    )
    np.testing.assert_allclose(
        [x[k] - y[k] for k in protocol.NAMES], expected, atol=1e-9
    )


@pytest.mark.parametrize(("hot", "word"), [(0, "001"), (1, "010"), (2, "100")])
def test_sampler_meas_endianness(hot, word):
    qc = QuantumCircuit(QuantumRegister(3, "q"), ClassicalRegister(3, "meas"))
    qc.x(hot)
    qc.measure(range(3), range(3))
    pub = StatevectorSampler(seed=5).run([qc], shots=32).result()[0]
    counts = pub.data.meas.get_counts()
    assert counts == {word: 32}
    bits, freq = tomo.outcomes({"counts": counts, "axes": ["ZZZ"], "shots": 32})
    assert freq.tolist() == [32]
    assert np.flatnonzero(bits[0, 0] == -1).tolist() == [hot]


def test_statevector_tomography():
    rows = []
    for spec in protocol.design("ibm_fez", [[0, 1]], [[0, 1, 2]]):
        if spec["protocol"] != 1 or spec["late"]:
            continue
        circuit = runner.body("ibm_fez", spec, [[0, 1]])
        full = runner.readout(spec, [0, 1]).compose(circuit, front=True)
        probs = Statevector.from_instruction(
            full.remove_final_measurements(inplace=False)
        ).probabilities()
        weights = np.rint(1e8 * probs).astype(int)
        rows.append(
            {
                **spec,
                "shots": int(weights.sum()),
                "counts": {f"{i:02b}": int(w) for i, w in enumerate(weights) if w},
            }
        )
    result = tomo.analyze(rows, 1, 10, np.random.default_rng(5))
    a, b = result["states"]
    assert a["observables"]["delta_S2"] == pytest.approx(np.log(8 / 3), abs=1e-7)
    assert a["observables"]["C1"] == pytest.approx(0, abs=1e-8)
    assert b["observables"]["delta_S2"] == pytest.approx(
        -np.log((1 + 36 + 81) / 256), abs=1e-6
    )
    p = np.array([1 / 16, 3 / 8, 9 / 16])
    assert b["observables"]["delta_S1"] == pytest.approx(-p @ np.log(p), abs=1e-6)
    assert b["observables"]["C1"] == pytest.approx(3 / 8, abs=1e-6)


def test_echo_unitary_and_diagnostic():
    row = {"state": "marginals", "cycles": 0}
    early = runner.body("ibm_fez", row, [[0, 1, 2]])
    late = runner.body("ibm_fez", {**row, "cycles": 20}, [[0, 1, 2]])
    assert Operator(late).equiv(Operator(early))
    foil = runner.body("ibm_fez", {**row, "state": "extra_CZ_foil"}, [[0, 1, 2]])
    foil.h(0)
    assert Statevector.from_instruction(foil).probabilities([0])[0] == pytest.approx(
        1.0
    )


def test_physical_pauli_mixture():
    sites = [[2 * j, 2 * j + 1] for j in range(50)]
    for row in protocol.design("ibm_fez", sites, [[0, 1, 2]]):
        if row["masks"]:
            axis = row["axes"][0]
            counts = Counter(
                tuple(p != "I" and p != b for p, b in zip(word, axis))
                for word in row["masks"]
            )
            assert counts == {
                (False, False): 32,
                (False, True): 8,
                (True, False): 8,
                (True, True): 2,
            }
    exact = protocol.design("ibm_fez", sites, [[0, 1, 2]], "enumerated")
    rows = [
        r for r in exact if r["state"] == "B" and r["late"] and r["axes"][0] == "XY"
    ]
    assert len(rows) == 16
    assert sum(r["shots"] for r in rows) == 400
    for r in rows:
        assert all(r["shots"] == 4 * 7 ** mask.count("I") for mask in r["masks"])
    for slot in range(len(sites)):
        assert len({r["masks"][slot] for r in rows}) == 16


def test_gradient_matches_finite_differences():
    rng = np.random.default_rng(17)
    for protocol_id, size in ((1, 30), (2, 18)):
        coeff = rng.normal(0, 0.32, size=size)
        h = rng.normal(size=size)
        g, kink = tomo.jacobian(coeff, protocol_id)
        assert not kink
        plus, minus = (tomo.gaps(coeff + d * h, protocol_id) for d in (1e-6, -1e-6))
        for k in g:
            assert g[k] @ h == pytest.approx((plus[k] - minus[k]) / 2e-6, abs=1e-6)


def test_correlated_copies_keep_shot_se():
    # Identical copies within each physical shot must confer zero gain in precision.
    rows = [
        r
        for r in protocol.design("ibm_fez", [[0, 1]], [[0, 1, 2]])
        if r["protocol"] == 1 and not r["late"]
    ]
    for r in rows:
        r.update(shots=100, counts={"00": 35, "01": 25, "10": 18, "11": 22})
    doubled = [
        {
            **r,
            "axes": r["axes"] * 2,
            "counts": {s + s: n for s, n in r["counts"].items()},
        }
        for r in rows
    ]
    a, b = (
        tomo.analyze(rr, 1, 100, np.random.default_rng(42)) for rr in (rows, doubled)
    )
    for k in protocol.NAMES:
        for key in ("value", "shot_bootstrap_se", "shot_delta_method_se"):
            assert a["metrics"][k][key] == pytest.approx(
                b["metrics"][k][key], abs=1e-12
            )
        assert b["metrics"][k]["register_sd"] == 0


def run_offline(script, args, tmp_path):
    # Also catch an attempted call during module import, before CLI dispatch.
    (tmp_path / "sitecustomize.py").write_text(
        "import sys\ndef offline(event, args):\n"
        "    if event in ('socket.connect','socket.getaddrinfo','socket.sendto'):\n"
        "        raise RuntimeError(event)\nsys.addaudithook(offline)\n"
    )
    return subprocess.run(
        [sys.executable, str(SUITE / script), *args],
        cwd=ROOT,
        check=True,
        env={**os.environ, "PYTHONPATH": str(tmp_path)},
        capture_output=True,
        text=True,
    )


def test_dry_run_native_targets(tmp_path):
    run_offline(
        "run_live_mpemba_heron.py", ["--dry-run", "--out", str(tmp_path)], tmp_path
    )
    plans = json.loads((tmp_path / "dry_run.json").read_text())
    backends = runner.fake_backends()
    runner.budget(plans)
    assert sum(p["estimated_seconds"] for p in plans) < 75
    assert sum(batch["cap_s"] for p in plans for batch in p["jobs"]) <= 180
    for p in plans:
        backend = backends[p["backend"]]
        assert 40 <= len(p["triples"]) <= 50
        assert len(p["rows"]) == 63
        assert sorted(i for batch in p["jobs"] for i in batch["indices"]) == list(
            range(len(p["rows"]))
        )
        assert sum(batch["cap_s"] for batch in p["jobs"]) <= 60
        for batch in p["jobs"]:
            assert 0 < batch["cap_s"] <= 28
            assert {p["rows"][i]["shots"] for i in batch["indices"]} == {batch["shots"]}
        assert p["smoke"]["ideal_fidelity"] > p["smoke"]["noisy_fidelity"]
        for s in p["pairs"] + p["triples"]:
            assert tuple(s[:2]) in backend.target["cz"]
        for row in p["rows"]:
            pairs = p["pairs"] if row["protocol"] == 1 else p["triples"]
            cz = (
                (row["state"] != "B")
                + 2 * row["cycles"]
                + (row["state"] == "extra_CZ_foil")
            )
            assert row["native_counts"].get("cz", 0) == len(pairs) * cz
    runner.budget([{**p, "estimated_seconds": 60} for p in plans])
    with pytest.raises(ValueError, match="QPU preflight failed"):
        runner.budget([{**plans[0], "estimated_seconds": 61}, *plans[1:]])


def test_fault_exclusion(monkeypatch):
    backend = runner.fake_backends()["ibm_fez"]
    props = backend.properties()
    pairs, _ = runner.layout(backend, props)
    bad = pairs[0][0]
    monkeypatch.setattr(props, "faulty_qubits", lambda: [bad])
    pairs, triples = runner.layout(backend, props)
    assert all(bad not in s for s in pairs + triples)
    assert (pairs, triples) == runner.layout(backend, props)


def test_replay_synthetic_end_to_end(tmp_path):
    args = ["--synthetic", "--out", str(tmp_path), "--bootstrap", "100"]
    run_offline("replay.py", args, tmp_path)
    first = (tmp_path / "results.json").read_bytes()
    p = json.loads(first)
    assert len([k for k in p["source_sha256"] if k.startswith("engine/")]) == 20
    assert len(p["raw_file_sha256"]) == 3
    assert p["kind"] == "synthetic"
    assert p["toorus"]["field_check_http"] == 200
    assert p["toorus"]["plan"]["next_measurement"] == "bare_X0"
    assert len(p["toorus"]["receipts"]) == 45
    assert all(r["comparison_holds"] is True for r in p["toorus"]["receipts"])
    assert all(
        r["P1"]["endpoint_pattern_passed"]
        and r["P2"]["endpoint_pattern_passed"]
        and r["bare_X"]["passed"]
        for r in p["processors"].values()
    )
    assert "Synthetic replay" in (tmp_path / "REPORT.md").read_text()
    run_offline("replay.py", args, tmp_path)
    assert (tmp_path / "results.json").read_bytes() == first


def test_live_journal_round_trip_without_network(tmp_path, monkeypatch):
    """Exercise submission, interrupted collection and replay using a local SDK double."""
    from types import SimpleNamespace

    import qiskit_ibm_runtime as runtime
    import replay as analysis
    from qiskit.primitives.containers import BitArray

    backends = runner.fake_backends()
    jobs = {}
    # Two real native triples are sufficient for the storage/SDK integration.
    select = runner.layout

    def small_layout(backend, properties):
        pairs, triples = select(backend, properties)
        return pairs[:2], triples[:2]

    free = SimpleNamespace(
        instances=lambda: [{"crn": "test-crn", "plan": "open"}],
        active_instance=lambda: "test-crn",
        usage=lambda: {"usage_remaining_seconds": 517},
        backend=lambda d, instance: backends[d],
        job=lambda jid: jobs[jid],
    )
    monkeypatch.setattr(runtime, "QiskitRuntimeService", lambda: free)
    monkeypatch.setattr(runner, "layout", small_layout)

    class LocalSampler:
        def __init__(self, mode, options):
            assert 0 < options["max_execution_time"] <= 28
            assert options["twirling"]["enable_measure"] is False
            self.name = mode.name

        def run(self, pubs):
            assert len({shots for _, _, shots in pubs}) == 1
            jid = f"LOCAL_ONLY_{self.name}_{len(jobs)}"
            items = []
            for circ, _, shots in pubs:
                assert [r.name for r in circ.cregs] == ["meas"]
                measured = BitArray.from_counts(
                    {"0" * circ.num_clbits: shots}, num_bits=circ.num_clbits
                )
                items.append(
                    SimpleNamespace(
                        metadata={"circuit_metadata": circ.metadata},
                        data=SimpleNamespace(meas=measured),
                    )
                )
            job = SimpleNamespace(
                job_id=lambda: jid,
                metrics=lambda: {"local_test": True},
                result=lambda: items,
            )
            jobs[jid] = job
            return job

    monkeypatch.setattr(runtime, "SamplerV2", LocalSampler)
    monkeypatch.setattr(sys, "argv", ["runner", "--live", "--out", str(tmp_path)])
    runner.main()
    assert len(jobs) == 6
    for dev in protocol.DEVICES:
        path = tmp_path / f"raw_{dev}.json"
        raw, file_hash = analysis.read_raw(path)
        assert len(file_hash) == 64
        assert {batch["shots"] for batch in raw["jobs"]} == {160, 512}
        assert all(batch["metrics"]["local_test"] for batch in raw["jobs"])
        analysis.validate(raw, dev, "live")
        assert sum(sum(r["counts"].values()) for r in raw["rows"]) == 22752

    # A journaled ID can be collected without ever calling run a second time.
    path = tmp_path / "raw_ibm_fez.json"
    raw, _ = analysis.read_raw(path)
    raw["status"] = raw["jobs"][0]["status"] = "submitted"
    for i in raw["jobs"][0]["indices"]:
        del raw["rows"][i]["counts"]
    protocol.save_raw(path, raw)
    monkeypatch.setattr(sys, "argv", ["runner", "--collect", str(path)])
    runner.main()
    raw, _ = analysis.read_raw(path)
    assert raw["status"] == "complete"
    assert len(jobs) == 6
    analysis.validate(raw, "ibm_fez", "live")
    assert not analysis.process(raw, 24)["P2"]["endpoint_pattern_passed"]

    envelope = json.loads(path.read_bytes())
    envelope["payload"]["rows"][0]["shots"] += 1
    path.write_text(json.dumps(envelope))
    with pytest.raises(ValueError, match="checksum"):
        analysis.read_raw(path)


def test_charge_exchange_and_imaginary_tomography():
    # Charge-preserving exchange contains X/Y Paulis but has no asymmetry.
    exchange = pure(np.array([0.0, 1, 1j, 0]) / np.sqrt(2))
    assert max(abs(v) for v in tomo.statistics(exchange).values()) < 1e-14
    # Positive Y on c[0], negative Z on c[1]. Neither axis nor slot can be reversed.
    rows = []
    for row in protocol.design("ibm_fez", [[0, 1]], [[0, 1, 2]]):
        if row["protocol"] != 1 or row["late"]:
            continue
        prep = QuantumCircuit(2)
        prep.h(0)
        prep.s(0)
        prep.x(1)
        rotated = runner.readout(row, [0, 1]).compose(prep, front=True)
        p = Statevector.from_instruction(
            rotated.remove_final_measurements(inplace=False)
        ).probabilities()
        counts = {
            f"{i:02b}": round(1024 * x) for i, x in enumerate(p) if round(1024 * x)
        }
        rows.append({**row, "counts": counts, "shots": 1024})
    got = tomo.analyze(rows, 1, 4, np.random.default_rng(21))["states"][0]
    expected = pure(np.kron(np.array([1, 1j]) / np.sqrt(2), [0, 1]))
    np.testing.assert_allclose(
        np.array(got["real"]) + 1j * np.array(got["imag"]), expected, atol=1e-12
    )
