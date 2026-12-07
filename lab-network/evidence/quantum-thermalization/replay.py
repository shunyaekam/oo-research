"""Deterministic offline replay of the live 3-QPU IBM Heron experiment through Toorus 0.3.0.

Verifies the archived hardware counts against their SHA-256 hashes. Uses the archived
GHZ fidelities and thermalization analysis to recompute the ideal-subtracted +Z anisotropy,
isotropic contraction bound, Toorus Bayesian plan, campaign posteriors, and field-check receipts.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from pathlib import Path

from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parents[3]
LAB = ROOT / "lab-network"
OUT_DIR = LAB / "evidence" / "quantum-thermalization"
sys.path.insert(0, str(LAB))

from engine import Settings, create_app


def sha256_json(obj) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def replay() -> dict:
    packet = json.loads((OUT_DIR / "results.json").read_text())
    backends = packet["backends"]
    ideals = packet["therm_ideals"]

    # Verify raw hardware bitstring SHA-256 checksums for all 3 processors
    verified_hashes = {}
    for bname in backends:
        raw_path = OUT_DIR / f"raw_{bname}.json"
        raw = json.loads(raw_path.read_text())
        ghz_sha = sha256_json(raw["ghz_counts"])
        therm_sha = sha256_json(raw["therm_counts"])
        assert ghz_sha == packet["processors"][bname]["ghz_counts_sha256"], f"GHZ hash mismatch on {bname}"
        assert therm_sha == packet["processors"][bname]["therm_counts_sha256"], f"Therm hash mismatch on {bname}"
        verified_hashes[bname] = {
            "ghz_job_id": raw["ghz_job_id"],
            "therm_job_id": raw["therm_job_id"],
            "ghz_counts_sha256": ghz_sha,
            "therm_counts_sha256": therm_sha,
        }

    # Compute ideal-subtracted anisotropy d_rz and exact isotropic F^(2) floor (1 + r^4/3)/4
    therm_summary = {}
    for bname in backends:
        per_depth = {}
        for dep in ("1", "2", "4", "6", "8"):
            t = packet["processors"][bname]["therm_analysis"][dep]
            id_ = ideals[dep]
            r = t["mean_bloch_radius_debiased"]
            drz = round(t["mean_rz_bias"] - id_["mean_rz_ideal"], 5)
            f2_iso_floor = round(0.25 * (1.0 + (r ** 4) / 3.0), 5)
            per_depth[dep] = {
                "f2_measured": t["f2_measured"],
                "f2_ideal": id_["f2_ideal"],
                "f2_haar_exact": round(1.0 / 3.0, 5),
                "f2_isotropic_contracted_floor": f2_iso_floor,
                "below_pure_haar_bound": bool(t["f2_measured"] < 1.0 / 3.0),
                "mean_bloch_radius_debiased": r,
                "mean_rz_measured": t["mean_rz_bias"],
                "mean_rz_ideal": round(id_["mean_rz_ideal"], 5),
                "delta_rz_vs_ideal": drz,
                "bath_pt_measured": t["bath_pt_measured"],
                "bath_pt_ideal": round(id_["bath_pt_ratio_ideal"], 5),
            }
        therm_summary[bname] = per_depth

    # Run Toorus 0.3.0 Bayesian EIG Planner + Closed-Loop Campaign using ideal-subtracted d_rz!
    with tempfile.TemporaryDirectory() as td:
        app = create_app(Settings(data_dir=Path(td), billing_mode="test"))
        with TestClient(app) as client:
            tok = client.post(
                "/orgs",
                headers={"Idempotency-Key": "heron-replay-org-123456789012345678901234567890"},
                json={"name": "oo-research-heron-replay"},
            ).json()["token"]

            hyps = {
                "H_ideal_haar_scrooge": 1.0 / 3.0,
                "H_isotropic_contraction": 1.0 / 3.0,
                "H_anisotropic_t1_tilt": 1.0 / 3.0,
            }
            measurements = [
                {
                    "id": f"qpu_therm_{bname}",
                    "cost_micro": 0,
                    "evidence_kind": "instrument",
                    "likelihood_model": {
                        "type": "discrete",
                        "distributions": {
                            "H_ideal_haar_scrooge": {"ideal": 0.85, "iso_contracted": 0.10, "t1_tilted": 0.05},
                            "H_isotropic_contraction": {"ideal": 0.05, "iso_contracted": 0.80, "t1_tilted": 0.15},
                            "H_anisotropic_t1_tilt": {"ideal": 0.05, "iso_contracted": 0.15, "t1_tilted": 0.80},
                        },
                    },
                }
                for bname in backends
            ]
            plan = client.post(
                "/plan",
                headers={"X-Toorus-Token": tok},
                json={"hypotheses": hyps, "measurements": measurements},
            ).json()

            camp = client.post(
                "/campaigns",
                headers={"X-Toorus-Token": tok, "Idempotency-Key": "heron-replay-camp"},
                json={
                    "source_problem": "oo-research-heron-deep-thermalization-3qpu",
                    "hypotheses": hyps,
                    "measurements": measurements,
                    "budget_cap_micro": 0,
                    "max_runs": 3,
                    "stopping_rule": {"posterior_threshold": 0.95},
                    "require_fresh_replicate": True,
                },
            ).json()
            cid = camp["campaign_id"]

            steps = []
            for idx, bname in enumerate(backends, start=1):
                d8 = therm_summary[bname]["8"]
                r_deb = d8["mean_bloch_radius_debiased"]
                drz = d8["delta_rz_vs_ideal"]
                if r_deb >= 0.85:
                    obs = "ideal"
                elif abs(drz) >= 0.08:
                    obs = "t1_tilted"
                else:
                    obs = "iso_contracted"
                adv = client.post(
                    f"/campaigns/{cid}/advance",
                    headers={"X-Toorus-Token": tok, "Idempotency-Key": f"heron-replay-step-{idx}"},
                    json={
                        "receipt_or_observation": {
                            "acquisition_id": verified_hashes[bname]["therm_job_id"],
                            "measurement_id": f"qpu_therm_{bname}",
                            "observation": obs,
                            "cost_micro": 0,
                            "fresh": True,
                        }
                    },
                ).json()
                steps.append(
                    {
                        "backend": bname,
                        "ibm_job_id": verified_hashes[bname]["therm_job_id"],
                        "r_debiased_d8": r_deb,
                        "delta_rz_vs_ideal_d8": drz,
                        "f2_d8": d8["f2_measured"],
                        "classified_outcome": obs,
                        "posteriors": adv["hypotheses"],
                        "state": adv["state"],
                    }
                )
                if adv["state"] != "active":
                    break

            # Verify summary table through Toorus field_checks.verify using exact schema!
            csv_lines = ["backend,n12_ghz_fidelity,d8_bloch_radius,d8_delta_rz,d8_f2"]
            for bname in backends:
                d8 = therm_summary[bname]["8"]
                f12 = packet["processors"][bname]["ghz_analysis"]["12"]["fidelity"]
                csv_lines.append(
                    f"{bname},{f12},{d8['mean_bloch_radius_debiased']},{d8['delta_rz_vs_ideal']},{d8['f2_measured']}"
                )
            csv_text = "\n".join(csv_lines) + "\n"
            fc_resp = client.post(
                "/call/field_checks.verify",
                headers={"X-Toorus-Token": tok, "Idempotency-Key": "heron-replay-fc"},
                json={
                    "questions": [
                        {
                            "question": f"{bname} depth-8 F^(2) drops below pure Haar lower bound 1/3",
                            "evidence": "recorded_value",
                            "source": "https://research.shunyaekam.com/toorus/heron-summary.csv",
                            "csv_text": csv_text,
                            "match": {"backend": bname},
                            "column": "d8_f2",
                            "unit": "frame_potential",
                            "op": "lt",
                            "threshold": 0.33333,
                        }
                        for bname in backends
                    ]
                    + [
                        {
                            "question": f"{bname} 12-qubit GHZ fidelity exceeds genuine entanglement bound 0.5",
                            "evidence": "recorded_value",
                            "source": "https://research.shunyaekam.com/toorus/heron-summary.csv",
                            "csv_text": csv_text,
                            "match": {"backend": bname},
                            "column": "n12_ghz_fidelity",
                            "unit": "fidelity",
                            "op": "gt",
                            "threshold": 0.5,
                        }
                        for bname in backends
                    ]
                },
            )
            assert fc_resp.status_code == 200, fc_resp.text
            fc_receipt = {
                "http_status": fc_resp.status_code,
                "call_id": fc_resp.headers.get("X-Toorus-Call-Id"),
                "payload": fc_resp.json(),
            }

    packet["verified_raw_hashes"] = verified_hashes
    packet["therm_summary_vs_ideal"] = therm_summary
    packet["toorus_plan"] = plan
    packet["toorus_campaign_steps"] = steps
    packet["toorus_field_check_receipt"] = fc_receipt
    packet["engine_source_sha256"] = {
        str(path.relative_to(LAB)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted((LAB / "engine").rglob("*.py"))
    }
    return packet


if __name__ == "__main__":
    p = replay()
    (OUT_DIR / "results.json").write_text(json.dumps(p, indent=2, sort_keys=True) + "\n")
    print("Replayed 3-QPU Heron discovery cleanly!")
    receipts = p["toorus_field_check_receipt"]["payload"]["receipts"]
    print(
        "Field checks:",
        p["toorus_field_check_receipt"]["http_status"],
        "passed:",
        sum(1 for r in receipts if r.get("comparison_holds") is True),
        "/",
        len(receipts),
    )
    print("Final campaign step:", json.dumps(p["toorus_campaign_steps"][-1], indent=2))
