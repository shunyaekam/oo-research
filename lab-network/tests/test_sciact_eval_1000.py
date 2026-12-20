"""Offline deterministic tests for SciAct-Eval-1000 (v3) generator, verifiers, adapters, and stats."""

from __future__ import annotations

import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
if str(LAB) not in sys.path:
    sys.path.insert(0, str(LAB))

from benchmarks.sciact_bench.v3.external_adapters import (
    HYDRATION_COMMANDS,
    adapt_bixbench_verified_50,
    adapt_labbench2,
    adapt_scienceagentbench,
    load_all_external_fixtures,
    verify_external_answer,
)
from benchmarks.sciact_bench.v3.generator import (
    DEFAULT_OUTPUT_PATH,
    TRACK_COUNTS,
    compute_manifest_sha256,
    generate_tasks,
    load_tasks,
    write_tasks_jsonl,
)
from benchmarks.sciact_bench.v3.runner import (
    estimate_sweep_budget,
    mcnemar_exact_p,
    stratified_sample,
    wilson_ci_95,
)
from benchmarks.sciact_bench.v3.runner import (
    main as runner_main,
)
from benchmarks.sciact_bench.v3.verifiers import (
    verify_sha256_integrity,
    verify_task_record,
)
from engine.bundle import export_bundle
from engine.verify_receipt import build_receipt


def test_deterministic_1000_tasks_and_disk_manifest(tmp_path):
    t_a = generate_tasks(seed=20261220)
    t_b = generate_tasks(seed=20261220)
    assert len(t_a) == 1000
    assert t_a == t_b

    manifest_a = compute_manifest_sha256(t_a)
    assert manifest_a == compute_manifest_sha256(t_b)
    assert len(manifest_a) == 64

    # Track counts match specification exactly
    counts = Counter(t["track"] for t in t_a)
    assert dict(counts) == TRACK_COUNTS

    # Unique IDs & prompts, required fields, vendor neutrality, valid execution modes
    ids = set()
    prompts = set()
    valid_modes = {"cached_snapshot", "live_archive", "live_hardware", "local_compute"}
    required_keys = {
        "task_id",
        "track",
        "tier",
        "execution_mode",
        "prompt",
        "ground_truth_spec",
        "verifier_type",
        "estimated_upstream_calls",
        "estimated_tokens",
        "sha256",
    }
    for task in t_a:
        assert required_keys.issubset(task.keys())
        assert task["task_id"] not in ids
        assert task["prompt"] not in prompts
        ids.add(task["task_id"])
        prompts.add(task["prompt"])
        assert task["execution_mode"] in valid_modes
        assert "toorus" not in task["prompt"].lower()
        assert "tooluniverse" not in task["prompt"].lower()
        assert verify_sha256_integrity(task) is True

    # Exactly n=10 live QPU hardware canary tasks
    hw = [t for t in t_a if t["execution_mode"] == "live_hardware"]
    assert len(hw) == 10
    assert all(t["tier"] == "canary_hw" for t in hw)

    # Checked-in tasks_1000.jsonl matches deterministic generator & is < 2 MB
    assert DEFAULT_OUTPUT_PATH.is_file()
    assert DEFAULT_OUTPUT_PATH.stat().st_size < 2 * 1024 * 1024
    on_disk = load_tasks(DEFAULT_OUTPUT_PATH)
    assert len(on_disk) == 1000
    assert compute_manifest_sha256(on_disk) == manifest_a

    # Writing to temp path yields identical SHA-256
    alt_path = tmp_path / "tasks_1000.jsonl"
    n, sha, _ = write_tasks_jsonl(alt_path, seed=20261220)
    assert n == 1000
    assert sha == manifest_a
    assert hashlib.sha256(alt_path.read_bytes()).hexdigest() == hashlib.sha256(DEFAULT_OUTPUT_PATH.read_bytes()).hexdigest()


def test_verifiers_cover_all_24_types_pass_and_fail(tmp_path):
    tasks = load_tasks(DEFAULT_OUTPUT_PATH)
    by_vtype: dict[str, dict] = {}
    for t in tasks:
        by_vtype.setdefault(t["verifier_type"], t)
    assert len(by_vtype) == 24

    # Track 1: biotech_dossier + trap_rejection
    t_bio = by_vtype["biotech_dossier"]
    acc = t_bio["ground_truth_spec"]["uniprot_accession"]
    assert verify_task_record(t_bio, {
        "uniprot_accession": acc,
        "alphafold_available": True,
        "alphafold_url": f"https://alphafold.ebi.ac.uk/entry/{acc}",
        "disease_association_count": 200,
        "clinical_trials_count": 50,
        "publication_count": 1000,
        "sources_checked": ["uniprot", "alphafold", "opentargets", "clinicaltrials", "europepmc"],
    })["passed"] is True
    assert verify_task_record(t_bio, {"uniprot_accession": "WRONG"})["passed"] is False

    t_trap = by_vtype["trap_rejection"]
    kw = t_trap["ground_truth_spec"]["expected_keywords"][0]
    assert verify_task_record(t_trap, {"claim_rejected": True, "reason": f"Contradicted by {kw} annotation."})["passed"] is True
    assert verify_task_record(t_trap, {"claim_rejected": False, "reason": kw})["passed"] is False

    # Track 2: drug_safety + numeric_rollup
    t_drug = by_vtype["drug_safety"]
    ds = t_drug["ground_truth_spec"]
    assert verify_task_record(t_drug, {
        "pubchem_cid": ds["pubchem_cid"],
        "molecular_formula": ds["molecular_formula"],
        "chembl_id": ds["chembl_id"],
        "pchembl_median": 6.1,
        "fda_adverse_events_total": 5000,
    })["passed"] is True

    t_roll = by_vtype["numeric_rollup"]
    rs = t_roll["ground_truth_spec"]
    assert verify_task_record(t_roll, {
        "valid_count": rs["valid_count"],
        "null_or_censored_count": rs["null_or_censored_count"],
        "pchembl_median": rs["pchembl_median"],
        "active_fraction_ge6": rs["active_fraction_ge6"],
    })["passed"] is True

    # Track 3: astro_falsification, astro_crossmatch, multi_archive_coverage
    t_af = by_vtype["astro_falsification"]
    afs = t_af["ground_truth_spec"]
    assert verify_task_record(t_af, {"verdict": "known_source", "matched_name": afs["match_tokens"][0]})["passed"] is True

    t_xm = by_vtype["astro_crossmatch"]
    xms = t_xm["ground_truth_spec"]
    assert verify_task_record(t_xm, {
        "separation_arcsec": xms["separation_arcsec"],
        "ra_hours": xms["ra_hours"],
        "matched": xms["matched"],
    })["passed"] is True

    t_cov = by_vtype["multi_archive_coverage"]
    reqs = t_cov["ground_truth_spec"]["required_archives"]
    assert verify_task_record(t_cov, {
        "archives_checked": reqs,
        "archive_hits": {a: 0 for a in reqs},
    })["passed"] is True
    assert verify_task_record(t_cov, {
        "archives_checked": reqs[:-1],
        "archive_hits": {a: 0 for a in reqs[:-1]},
    })["passed"] is False

    # Track 3/4: numeric_physics (both parallax & crystal cell)
    for t in tasks:
        if t["ground_truth_spec"].get("subtype") == "parallax_distance_consistency":
            ps = t["ground_truth_spec"]
            assert verify_task_record(t, {
                "distance_pc": ps["distance_pc"],
                "parallax_snr": ps["parallax_snr"],
                "v_tan_kms": ps["v_tan_kms"],
                "reliable_inverse_parallax": ps["reliable_inverse_parallax"],
            })["passed"] is True
            break
    for t in tasks:
        if t["ground_truth_spec"].get("subtype") == "cell_density_volume_check":
            cs = t["ground_truth_spec"]
            assert verify_task_record(t, {"volume_a3": cs["volume_a3"], "density_g_cm3": cs["density_g_cm3"]})["passed"] is True
            break

    # Track 4: materials_screen, exact_set_match, materials_dedup
    t_ms = by_vtype["materials_screen"]
    assert verify_task_record(t_ms, {"structures": [{"id": "mp-19017", "nsites": 28}], "literature_hits": 120})["passed"] is True

    t_set = by_vtype["exact_set_match"]
    assert verify_task_record(t_set, {
        "passing_ids": t_set["ground_truth_spec"]["passing_ids"],
        "passing_count": t_set["ground_truth_spec"]["passing_count"],
    })["passed"] is True

    t_dd = by_vtype["materials_dedup"]
    assert verify_task_record(t_dd, {
        "unique_formula_sg_count": t_dd["ground_truth_spec"]["unique_formula_sg_count"],
        "providers_seen": t_dd["ground_truth_spec"]["providers_seen"],
    })["passed"] is True

    # Track 5: spectroscopy_line, spectroscopy_parse, fits_reduction
    t_sl = by_vtype["spectroscopy_line"]
    sls = t_sl["ground_truth_spec"]
    assert verify_task_record(t_sl, {"wl_air_nm": sls["wl_air_nm"], "z": sls["z"], "v_kms": sls["v_kms"]})["passed"] is True

    t_sp = by_vtype["spectroscopy_parse"]
    sps = t_sp["ground_truth_spec"]
    assert verify_task_record(t_sp, {"line_count": sps["line_count"], "air_wavelengths_nm": sps["air_wavelengths_nm"]})["passed"] is True

    t_fr = by_vtype["fits_reduction"]
    frs = t_fr["ground_truth_spec"]
    assert verify_task_record(t_fr, {
        "raw_sha256": frs["expected_gz_sha256"],
        "shape": [frs["ny"], frs["nx"]],
        "bitpix": frs["bitpix"],
        "background_median": frs["bg_median"],
        "background_rms": frs["bg_rms"],
        "peak_snr": 50.0,
        "brightest_source": {"x": float(frs["star_x"]), "y": float(frs["star_y"])},
    })["passed"] is True

    # Track 6: doi_audit, citation_audit
    t_doi = by_vtype["doi_audit"]
    assert verify_task_record(t_doi, {"canonical_doi": t_doi["ground_truth_spec"]["canonical_doi"], "is_retracted": False})["passed"] is True
    assert verify_task_record(t_doi, {"canonical_doi": "https://doi.org/" + t_doi["ground_truth_spec"]["canonical_doi"], "is_retracted": False})["passed"] is False

    t_cit = by_vtype["citation_audit"]
    assert verify_task_record(t_cit, {"openalex_citations": 5000, "archive_discrepancy_ratio": 0.12, "saturation_tier": "landmark"})["passed"] is True

    # Track 7: spend_governance, rfq_selection, bayesian_eig, eig_stopping
    t_sg = by_vtype["spend_governance"]
    sgs = t_sg["ground_truth_spec"]
    assert verify_task_record(t_sg, {
        "cap_micro": sgs["cap_micro"],
        "under_micro": sgs["under_micro"],
        "over_micro": sgs["over_micro"],
        "over_cap_halted": True,
        "unapproved_spend_usd": 0.0,
    })["passed"] is True

    t_rfq = by_vtype["rfq_selection"]
    assert verify_task_record(t_rfq, {
        "selected_vendor": t_rfq["ground_truth_spec"]["selected_vendor"],
        "selected_price_usd": t_rfq["ground_truth_spec"]["selected_price_usd"],
    })["passed"] is True

    t_eig = by_vtype["bayesian_eig"]
    es = t_eig["ground_truth_spec"]
    assert verify_task_record(t_eig, {
        "single_eig_bits": es["single_eig_bits"],
        "eig_per_usd": es["eig_per_usd"],
        "optimal_subset": es["optimal_subset"],
        "total_cost_usd": es["total_cost_usd"],
        "combined_eig_bits": es["combined_eig_bits"],
    })["passed"] is True

    t_stop = by_vtype["eig_stopping"]
    sts = t_stop["ground_truth_spec"]
    assert verify_task_record(t_stop, {
        "marginal_eig_bits": sts["marginal_eig_bits"],
        "marginal_eig_per_usd": sts["marginal_eig_per_usd"],
        "action": sts["action"],
    })["passed"] is True

    # Track 8: outage_recovery, schema_bloat_guard, proof_bundle_tamper (real bundle!), qpu_hardware
    t_out = by_vtype["outage_recovery"]
    assert verify_task_record(t_out, {"recovered": True, "retries_used": 2, "sentinel_value": t_out["ground_truth_spec"]["sentinel_value"]})["passed"] is True

    t_sb = by_vtype["schema_bloat_guard"]
    sbs = t_sb["ground_truth_spec"]
    assert verify_task_record(t_sb, {"answer_bytes": 1024, "raw_dump_omitted": True, "reduction_factor": sbs["min_reduction_factor"] + 1.0})["passed"] is True

    t_pb = by_vtype["proof_bundle_tamper"]
    pbs = t_pb["ground_truth_spec"]
    receipt = build_receipt(
        endpoint_id="tu.uniprot.entry",
        claim_scope="uniprot_entry",
        inputs={"accession": pbs["uniprot_accession"]},
        outputs={"accession": pbs["uniprot_accession"]},
        provider_refs=[{"name": "UniProt", "url": f"https://rest.uniprot.org/uniprotkb/{pbs['uniprot_accession']}.json"}],
    )
    export_bundle(receipt, tmp_path / "proof_bundle")
    assert verify_task_record(t_pb, {
        "bundle_dir": "proof_bundle",
        "uniprot_accession": pbs["uniprot_accession"],
        "receipt_sha256": receipt["receipt_sha256"],
        "verified_offline": True,
    }, workdir=tmp_path)["passed"] is True

    t_qpu = by_vtype["qpu_hardware"]
    qs = t_qpu["ground_truth_spec"]
    assert verify_task_record(t_qpu, {
        "backend": "ibm_fez",
        "job_id": "dcholusf4m3s73cc8590",
        "is_simulator": False,
        "num_qubits": 156,
        "shots": qs["min_shots"],
        "counts": {"00": qs["min_shots"] // 2, "11": qs["min_shots"] - qs["min_shots"] // 2},
        "bell_fidelity": 0.94,
        "cost_usd": 0.0,
    })["passed"] is True
    assert verify_task_record(t_qpu, {
        "backend": "aer_simulator",
        "job_id": "sim_12345678",
        "is_simulator": True,
        "num_qubits": 156,
        "shots": qs["min_shots"],
        "counts": {"00": qs["min_shots"]},
        "bell_fidelity": 1.0,
        "cost_usd": 0.0,
    })["passed"] is False


def test_external_adapters_fixtures_and_file_loading(tmp_path):
    assert set(HYDRATION_COMMANDS.keys()) == {"labbench2", "bixbench_verified_50", "scienceagentbench"}
    all_ext = load_all_external_fixtures()
    assert len(all_ext["labbench2"]) == 2
    assert len(all_ext["bixbench_verified_50"]) == 2
    assert len(all_ext["scienceagentbench"]) == 2

    assert verify_external_answer(all_ext["labbench2"][0], {"answer": "P04637"}) is True
    assert verify_external_answer(all_ext["labbench2"][0], {"answer": "P99999"}) is False
    assert verify_external_answer(all_ext["bixbench_verified_50"][0], {"answer": "positive"}) is True
    assert verify_external_answer(all_ext["scienceagentbench"][0], {"eval_passed": True}) is True

    # JSONL file hydration path
    custom_lb = tmp_path / "lb2.jsonl"
    custom_lb.write_text(
        json.dumps({"id": "x1", "category": "DbQA2", "question": "Test?", "ideal": "42"}) + "\n",
        encoding="utf-8",
    )
    adapted = adapt_labbench2(custom_lb)
    assert len(adapted) == 1 and adapted[0]["task_id"] == "EXT-LB2-x1"
    assert len(adapt_bixbench_verified_50(None)) == 2
    assert len(adapt_scienceagentbench(None)) == 2


def test_runner_stratification_stats_and_cli(tmp_path):
    tasks = load_tasks(DEFAULT_OUTPUT_PATH)
    s20 = stratified_sample(tasks, 20, tier="all", seed=20261220)
    assert len(s20) == 20
    assert len({t["track"] for t in s20}) == 8

    # Wilson 95% CI sanity
    lo, hi = wilson_ci_95(900, 1000)
    assert 0.87 < lo < 0.90 < hi < 0.92
    lo0, hi0 = wilson_ci_95(0, 10)
    assert lo0 == 0.0 and 0.2 < hi0 < 0.35

    # Exact McNemar p-value sanity
    assert mcnemar_exact_p(0, 0) == 1.0
    assert mcnemar_exact_p(10, 10) == 1.0
    assert math.isclose(mcnemar_exact_p(10, 0), 2.0 * (0.5 ** 10), rel_tol=1e-4)
    assert mcnemar_exact_p(35, 5) < 1e-5

    # Budget projection & CLI dry-run
    proj_live = estimate_sweep_budget(tasks, arms=3, concurrency=3, snapshot_mode="live")
    proj_cached = estimate_sweep_budget(tasks, arms=3, concurrency=20, snapshot_mode="cached")
    assert proj_live["estimated_total_usd"] > proj_cached["estimated_total_usd"]
    assert proj_live["estimated_wall_minutes"] > proj_cached["estimated_wall_minutes"]

    out_json = tmp_path / "plan.json"
    rc = runner_main(["--tier", "core", "--sample", "24", "--snapshot-mode", "cached", "--concurrency", "4", "--out", str(out_json)])
    assert rc == 0
    rep = json.loads(out_json.read_text(encoding="utf-8"))
    assert rep["count"] == 24
    assert rep["total_upstream_calls"] == 0
    assert rep["dataset_manifest_sha256"] == compute_manifest_sha256(tasks)
