"""Offline deterministic replay test for the live 3-QPU IBM Heron discovery."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOD_PATH = ROOT / "evidence" / "quantum-thermalization" / "replay.py"


def test_heron_3qpu_discovery_offline_replay():
    spec = importlib.util.spec_from_file_location("heron_replay", MOD_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    recorded = json.loads(MOD_PATH.with_name("results.json").read_text())
    packet = mod.replay()
    assert recorded["engine_source_sha256"] == packet["engine_source_sha256"]
    assert set(packet["verified_raw_hashes"]) == {"ibm_kingston", "ibm_fez", "ibm_marrakesh"}

    # All 3 processors verified genuine 12-qubit entanglement and F^(2) < 1/3 at d=8
    for bname in packet["backends"]:
        assert packet["processors"][bname]["ghz_analysis"]["12"]["genuine_n_partite_entangled"] is True
        assert packet["therm_summary_vs_ideal"][bname]["8"]["below_pure_haar_bound"] is True
        assert packet["ghz_out_of_sample_models"][bname]["rmse_indep_exp"] < packet["ghz_out_of_sample_models"][bname]["rmse_zero_param_calib"]

    # Toorus closed-loop Bayesian campaign converged on H_isotropic_contraction > 0.95
    final = packet["toorus_campaign_steps"][-1]
    assert final["state"] == "converged"
    assert final["posteriors"]["H_isotropic_contraction"] > 0.95

    # All 6 Toorus field_checks.verify receipts held
    fc = packet["toorus_field_check_receipt"]
    assert fc["http_status"] == 200
    receipts = fc["payload"]["receipts"]
    assert len(receipts) == 6
    assert all(r["comparison_holds"] is True for r in receipts)
