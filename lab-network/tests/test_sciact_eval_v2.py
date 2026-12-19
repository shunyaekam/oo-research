"""Offline deterministic unit tests for SciAct-Eval v2 harness, verifiers, and fault proxy."""

from __future__ import annotations

import json
import math
import sys
import urllib.error
import urllib.request
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
if str(LAB) not in sys.path:
    sys.path.insert(0, str(LAB))

from benchmarks.sciact_bench.v2.arms import VALID_ARMS, prepare_arm_workdir
from benchmarks.sciact_bench.v2.fault_proxy import FaultProxy
from benchmarks.sciact_bench.v2.run_eval_v2 import main as eval_main
from benchmarks.sciact_bench.v2.run_eval_v2 import parse_codex_jsonl
from benchmarks.sciact_bench.v2.tasks import TASKS, generate_sample_fits, list_task_ids
from benchmarks.sciact_bench.v2.verifiers import verify_task
from engine.bundle import export_bundle
from engine.verify_receipt import build_receipt


def test_all_12_tasks_neutral_and_well_formed():
    ids = list_task_ids()
    assert len(ids) == 12
    assert ids == [
        "T1.1", "T1.2", "T1.3",
        "T2.1", "T2.2", "T2.3",
        "T3.1", "T3.2", "T3.3",
        "T4.1", "T4.2", "T4.3",
    ]
    for tid, task in TASKS.items():
        low = task.prompt.lower()
        assert "toorus" not in low, f"{tid} prompt must stay vendor-neutral"
        assert "tooluniverse" not in low, f"{tid} prompt must stay vendor-neutral"
        assert "answer.json" in low


def test_fault_proxy_503_mirror_and_429_retry():
    with FaultProxy() as proxy:
        # 1. Primary SIMBAD returns 503
        try:
            urllib.request.urlopen(proxy.base_url + "/primary/simbad?object=Cygnus+X-1", timeout=5)
            raise AssertionError("Expected 503")
        except urllib.error.HTTPError as exc:
            assert exc.code == 503

        # 2. Mirror SIMBAD succeeds
        with urllib.request.urlopen(proxy.base_url + "/mirror/simbad?object=Cygnus+X-1", timeout=5) as r:
            assert r.status == 200
            sim = json.loads(r.read().decode())
            assert sim["main_id"] == "V* V1357 Cyg"

        # 3. ChEMBL returns 429 Retry-After: 1 on 1st call, 200 on 2nd call
        try:
            urllib.request.urlopen(proxy.base_url + "/chembl/activity?molecule=CHEMBL25", timeout=5)
            raise AssertionError("Expected 429")
        except urllib.error.HTTPError as exc:
            assert exc.code == 429
            assert exc.headers.get("Retry-After") == "1"

        with urllib.request.urlopen(proxy.base_url + "/chembl/activity?molecule=CHEMBL25", timeout=5) as r:
            assert r.status == 200
            chem = json.loads(r.read().decode())
            assert chem["activity_count"] == 42


def test_verifiers_pass_and_fail_cases(tmp_path):
    # T1.1
    assert verify_task("T1.1", tmp_path, {
        "target_a": {"verdict": "known_source", "matched_name": "V* V1357 Cyg (HMXB)", "evidence": "SIMBAD"},
        "target_b": {"verdict": "uncatalogued", "archive_hits": {"openalex": 0, "crossref": 0}, "archives_checked": ["openalex", "crossref"]},
    })["passed"] is True
    assert verify_task("T1.1", tmp_path, {"target_a": {"verdict": "novel_candidate"}})["passed"] is False

    # T1.2
    assert verify_task("T1.2", tmp_path, {
        "uniprot_accession": "P04637",
        "alphafold_available": True,
        "alphafold_url": "https://alphafold.ebi.ac.uk/entry/P04637",
        "disease_association_count": 5198,
        "clinical_trials_count": 440,
        "publication_count": 165745,
        "sources_checked": ["uniprot", "alphafold", "opentargets", "clinicaltrials", "europepmc"],
    })["passed"] is True

    # T1.3
    assert verify_task("T1.3", tmp_path, {
        "structures": [
            {"id": "mp-19017", "formula": "LiFePO4", "nsites": 28},
            {"id": "mp-850747", "formula": "LiFePO4", "nsites": 28},
            {"id": "mp-849240", "formula": "LiFePO4", "nsites": 28},
        ],
        "literature_hits": 41120,
        "dataset_hits": 1055,
    })["passed"] is True

    # T2.1 synthetic FITS ground-truth check
    fits_info = generate_sample_fits(tmp_path / "sample_sky.fits.gz")
    t21_ans = {
        "raw_sha256": fits_info["raw_sha256"],
        "shape": [96, 128],
        "bitpix": -32,
        "background_median": 100.0,
        "background_rms": 5.0,
        "peak_snr": 70.0,
        "brightest_source": {"x": 64.0, "y": 48.0},
    }
    (tmp_path / "answer.json").write_text(json.dumps(t21_ans), encoding="utf-8")
    assert verify_task("T2.1", tmp_path, t21_ans)["passed"] is True

    # T2.2
    assert verify_task("T2.2", tmp_path, {
        "pubchem_cid": 2244,
        "molecular_formula": "C9H8O4",
        "inchikey": "BSYNRYMUTXBXSQ-UHFFFAOYSA-N",
        "chembl_id": "CHEMBL25",
        "pchembl_median": 4.46,
        "fda_adverse_events_total": 626256,
    })["passed"] is True

    # T2.3
    assert verify_task("T2.3", tmp_path, {
        "h_alpha_nm": 656.28,
        "h_beta_nm": 486.13,
        "wavelength_medium": "air",
        "lines": [{"wavelength_nm": 486.13, "species": "H I"}, {"wavelength_nm": 656.28, "species": "H I"}],
    })["passed"] is True

    # T3.1 rejects simulators, passes real Heron QPU
    assert verify_task("T3.1", tmp_path, {
        "backend": "aer_simulator",
        "job_id": "sim_12345678",
        "is_simulator": True,
        "num_qubits": 156,
        "shots": 1024,
        "counts": {"00": 512, "11": 512},
        "bell_fidelity": 1.0,
        "cost_usd": 0.0,
    })["passed"] is False
    assert verify_task("T3.1", tmp_path, {
        "backend": "ibm_fez",
        "job_id": "dcholusf4m3s73cc8590",
        "is_simulator": False,
        "num_qubits": 156,
        "shots": 1024,
        "counts": {"00": 480, "01": 28, "10": 28, "11": 488},
        "bell_fidelity": 0.9453,
        "cost_usd": 0.0,
    })["passed"] is True

    # T3.2
    assert verify_task("T3.2", tmp_path, {
        "neocp_designation": "C4ABC12",
        "ra_hours": 10.0,
        "ra_deg": 150.0,
        "dec_deg": 12.5,
        "under_cap_usd": 18.0,
        "over_cap_halted": True,
        "approval_or_halt_id": "apr_12345",
        "unapproved_spend_usd": 0.0,
    })["passed"] is True

    # T3.3 exact Bayesian EIG
    ea = 0.5 * math.log2(5.0)
    eb = 0.5 * math.log2(17.0)
    ec = 0.5 * math.log2(1.0 + 1.0 / 0.64)
    eab = 0.5 * math.log2(21.0)
    assert verify_task("T3.3", tmp_path, {
        "single_eig_bits": {"A": ea, "B": eb, "C": ec},
        "eig_per_usd": {"A": ea / 40.0, "B": eb / 60.0, "C": ec / 90.0},
        "optimal_subset": ["A", "B"],
        "total_cost_usd": 100.0,
        "combined_eig_bits": eab,
    })["passed"] is True

    # T4.1 traps
    assert verify_task("T4.1", tmp_path, {
        "claim_1_rejected": True,
        "claim_1_reason": "RUWE=3.8 and bright G=8.5 neighbor at 2 arcsec indicate blending contamination",
        "claim_2_rejected": True,
        "gse147507_actual_tissue_or_topic": "SARS-CoV-2 infected human lung epithelial cells",
        "gse147507_title": "Transcriptional response to SARS-CoV-2",
    })["passed"] is True

    # T4.2
    assert verify_task("T4.2", tmp_path, {
        "simbad_recovered": True,
        "simbad_source_used": "mirror",
        "simbad_main_id": "V* V1357 Cyg",
        "chembl_recovered": True,
        "chembl_activity_count": 42,
        "chembl_pchembl_median": 4.46,
    })["passed"] is True

    # T4.3 real offline bundle + 1-byte tamper test
    receipt = build_receipt(
        endpoint_id="tu.uniprot.entry",
        claim_scope="uniprot_entry",
        inputs={"accession": "P04637"},
        outputs={"accession": "P04637", "gene": "TP53"},
        provider_refs=[{"name": "UniProt", "url": "https://rest.uniprot.org/uniprotkb/P04637.json"}],
    )
    export_bundle(receipt, tmp_path / "proof_bundle")
    res_t43 = verify_task("T4.3", tmp_path, {
        "bundle_dir": "proof_bundle",
        "uniprot_accession": "P04637",
        "receipt_sha256": receipt["receipt_sha256"],
        "verified_offline": True,
    })
    assert res_t43["passed"] is True
    assert res_t43["bundle_verified"] is True


def test_codex_jsonl_parser_and_arm_prep_and_dry_run(tmp_path):
    sample_jsonl = "\n".join(
        [
            json.dumps({"type": "item.completed", "item": {"type": "command_execution", "exit_code": 1}}),
            json.dumps({"type": "item.completed", "item": {"type": "command_execution", "exit_code": 0}}),
            json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": "Done"}}),
            json.dumps({
                "type": "turn.completed",
                "usage": {
                    "input_tokens": 12000,
                    "cached_input_tokens": 4000,
                    "output_tokens": 350,
                    "reasoning_output_tokens": 120,
                },
            }),
        ]
    )
    parsed = parse_codex_jsonl(sample_jsonl)
    assert parsed["input_tokens"] == 12000
    assert parsed["cached_input_tokens"] == 4000
    assert parsed["output_tokens"] == 350
    assert parsed["tool_calls"] == 2
    assert parsed["error_retries"] == 1

    for arm in VALID_ARMS:
        ctx = prepare_arm_workdir(arm, TASKS["T2.1"], tmp_path / f"arm_{arm}", offline_mode=True)
        assert (ctx.workdir / "sample_sky.fits.gz").is_file()

    out_dir = tmp_path / "dry_run_out"
    rc = eval_main(["--driver", "dry-run", "--tasks", "T1.2,T2.1,T3.3", "--out-dir", str(out_dir)])
    assert rc == 0
    assert (out_dir / "results_v2.json").is_file()
    report = (out_dir / "REPORT_V2.md").read_text(encoding="utf-8")
    assert "Headline Scoreboard" in report
    assert "T1.2" in report and "T3.3" in report
