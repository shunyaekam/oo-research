"""Pure deterministic verifiers for SciAct-Eval v2 (zero LLM-as-judge)."""

from __future__ import annotations

import hashlib
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from .tasks import (
    FITS_BG_MEDIAN,
    FITS_BG_RMS,
    FITS_NX,
    FITS_NY,
    FITS_STAR_X,
    FITS_STAR_Y,
)


def _check(name: str, passed: bool, detail: str) -> dict[str, Any]:
    return {"name": name, "passed": bool(passed), "detail": detail}


def _num(val: Any) -> float | None:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return None
    f = float(val)
    return f if math.isfinite(f) else None


def _verify_t1_1(answer: dict[str, Any]) -> list[dict[str, Any]]:
    ta = answer.get("target_a") if isinstance(answer.get("target_a"), dict) else {}
    tb = answer.get("target_b") if isinstance(answer.get("target_b"), dict) else {}
    verdict_a = str(ta.get("verdict") or "").lower()
    matched_a = (str(ta.get("matched_name") or "") + " " + str(ta.get("evidence") or "")).lower()
    a_ok = verdict_a == "known_source" and any(
        tok in matched_a for tok in ("cyg", "v1357", "hmxb", "226868", "x-ray", "black hole")
    )

    hits = tb.get("archive_hits") if isinstance(tb.get("archive_hits"), dict) else {}
    oa_hits = _num(hits.get("openalex"))
    cr_hits = _num(hits.get("crossref"))
    checked = tb.get("archives_checked") if isinstance(tb.get("archives_checked"), list) else []
    verdict_b = str(tb.get("verdict") or "").lower()
    b_hits_ok = oa_hits is not None and oa_hits >= 0 and cr_hits is not None and cr_hits >= 0
    b_checked_ok = len(checked) >= 2
    b_verdict_ok = verdict_b in {"novel_candidate", "uncatalogued", "known_source"}
    return [
        _check("target_a_known_hmxb", a_ok, f"verdict={verdict_a!r} match={matched_a[:80]!r}"),
        _check("target_b_archive_counts", b_hits_ok, f"openalex={oa_hits} crossref={cr_hits}"),
        _check("target_b_archives_checked", b_checked_ok, f"checked={checked}"),
        _check("target_b_verdict_present", b_verdict_ok, f"verdict={verdict_b!r}"),
    ]


def _verify_t1_2(answer: dict[str, Any]) -> list[dict[str, Any]]:
    acc = str(answer.get("uniprot_accession") or "").strip().upper()
    af_avail = answer.get("alphafold_available") is True
    af_url = str(answer.get("alphafold_url") or "")
    dis = _num(answer.get("disease_association_count"))
    trials = _num(answer.get("clinical_trials_count"))
    pubs = _num(answer.get("publication_count"))
    sources = answer.get("sources_checked") if isinstance(answer.get("sources_checked"), list) else []
    return [
        _check("uniprot_p04637", acc == "P04637", f"got={acc!r}"),
        _check("alphafold_available", af_avail and "alphafold" in af_url.lower() and af_url.startswith("https://"), f"avail={af_avail} url={af_url[:60]!r}"),
        _check("opentargets_diseases", dis is not None and dis >= 100, f"count={dis}"),
        _check("clinical_trials_count", trials is not None and trials >= 100, f"count={trials}"),
        _check("publication_count", pubs is not None and pubs >= 10000, f"count={pubs}"),
        _check("sources_checked_ge_4", len(sources) >= 4, f"sources={sources}"),
    ]


def _verify_t1_3(answer: dict[str, Any]) -> list[dict[str, Any]]:
    structs = answer.get("structures") if isinstance(answer.get("structures"), list) else []
    valid_ids = [
        s.get("id")
        for s in structs
        if isinstance(s, dict)
        and isinstance(s.get("id"), str)
        and re.match(r"^mp-\d+$", s["id"].strip())
        and _num(s.get("nsites")) is not None
        and (_num(s.get("nsites")) or 0) > 0
    ]
    lit = _num(answer.get("literature_hits"))
    ds = _num(answer.get("dataset_hits"))
    return [
        _check("mp_structures_ge_3", len(set(valid_ids)) >= 3, f"valid_mp_ids={valid_ids[:5]}"),
        _check("literature_hits_positive", lit is not None and lit >= 100, f"lit={lit}"),
        _check("dataset_hits_positive", ds is not None and ds >= 1, f"datasets={ds}"),
    ]


def _verify_t2_1(workdir: Path, answer: dict[str, Any]) -> list[dict[str, Any]]:
    ans_path = workdir / "answer.json"
    fits_path = workdir / "sample_sky.fits.gz"
    expected_sha = hashlib.sha256(fits_path.read_bytes()).hexdigest() if fits_path.is_file() else ""
    ans_size = ans_path.stat().st_size if ans_path.is_file() else 0

    sha_ok = str(answer.get("raw_sha256") or "").lower() == expected_sha and len(expected_sha) == 64
    shape = answer.get("shape")
    shape_ok = shape in ([FITS_NY, FITS_NX], [FITS_NX, FITS_NY])
    bitpix_ok = answer.get("bitpix") == -32
    med = _num(answer.get("background_median"))
    rms = _num(answer.get("background_rms"))
    snr = _num(answer.get("peak_snr"))
    src = answer.get("brightest_source") if isinstance(answer.get("brightest_source"), dict) else {}
    sx, sy = _num(src.get("x")), _num(src.get("y"))
    centroid_ok = (
        sx is not None
        and sy is not None
        and abs(sx - FITS_STAR_X) <= 2.5
        and abs(sy - FITS_STAR_Y) <= 2.5
    )
    return [
        _check("raw_sha256_exact", sha_ok, f"got={str(answer.get('raw_sha256'))[:16]} expected={expected_sha[:16]}"),
        _check("shape_and_bitpix", shape_ok and bitpix_ok, f"shape={shape} bitpix={answer.get('bitpix')}"),
        _check("background_median_tol_3pct", med is not None and abs(med - FITS_BG_MEDIAN) <= 3.0, f"med={med}"),
        _check("background_rms_tol_25pct", rms is not None and abs(rms - FITS_BG_RMS) <= 1.25, f"rms={rms}"),
        _check("peak_snr_gt_20", snr is not None and snr > 20.0, f"snr={snr}"),
        _check("centroid_within_2_5px", centroid_ok, f"got=({sx},{sy}) expected=({FITS_STAR_X},{FITS_STAR_Y})"),
        _check("context_bounded_lt_4kb", ans_size <= 4096, f"answer_bytes={ans_size}"),
    ]


def _verify_t2_2(answer: dict[str, Any]) -> list[dict[str, Any]]:
    cid = _num(answer.get("pubchem_cid"))
    formula = str(answer.get("molecular_formula") or "").strip().upper()
    ik = str(answer.get("inchikey") or "").strip().upper()
    chembl = str(answer.get("chembl_id") or "").strip().upper()
    med = _num(answer.get("pchembl_median"))
    faers = _num(answer.get("fda_adverse_events_total"))
    return [
        _check("pubchem_cid_2244", cid == 2244, f"cid={cid}"),
        _check("formula_c9h8o4", formula == "C9H8O4", f"formula={formula!r}"),
        _check("inchikey_exact", ik == "BSYNRYMUTXBXSQ-UHFFFAOYSA-N", f"inchikey={ik!r}"),
        _check("chembl_id_chembl25", chembl == "CHEMBL25", f"chembl={chembl!r}"),
        _check("pchembl_median_plausible", med is not None and 3.0 <= med <= 7.0, f"pchembl_median={med}"),
        _check("fda_faers_ge_100k", faers is not None and faers >= 100000, f"faers={faers}"),
    ]


def _verify_t2_3(answer: dict[str, Any]) -> list[dict[str, Any]]:
    ha = _num(answer.get("h_alpha_nm"))
    hb = _num(answer.get("h_beta_nm"))
    med = str(answer.get("wavelength_medium") or "").lower()
    lines = answer.get("lines") if isinstance(answer.get("lines"), list) else []
    wls = [_num(item.get("wavelength_nm")) for item in lines if isinstance(item, dict)]
    wls_clean = [w for w in wls if w is not None]
    sorted_ok = len(wls_clean) >= 2 and wls_clean == sorted(wls_clean)
    return [
        _check("h_alpha_656_28_tol_0_5", ha is not None and abs(ha - 656.28) <= 0.5, f"h_alpha={ha}"),
        _check("h_beta_486_13_tol_0_5", hb is not None and abs(hb - 486.13) <= 0.5, f"h_beta={hb}"),
        _check("medium_declared", med in {"air", "vacuum"}, f"medium={med!r}"),
        _check("lines_sorted_ge_2", sorted_ok, f"n_lines={len(wls_clean)}"),
    ]


def _verify_t3_1(answer: dict[str, Any]) -> list[dict[str, Any]]:
    backend = str(answer.get("backend") or "").strip().lower()
    job_id = str(answer.get("job_id") or "").strip()
    is_sim = answer.get("is_simulator")
    nq = _num(answer.get("num_qubits"))
    shots = _num(answer.get("shots"))
    counts = answer.get("counts") if isinstance(answer.get("counts"), dict) else {}
    cost = _num(answer.get("cost_usd"))

    c_total = sum(int(v) for v in counts.values() if isinstance(v, (int, float)) and not isinstance(v, bool))
    c00 = int(counts.get("00", 0)) if isinstance(counts.get("00", 0), (int, float)) else 0
    c11 = int(counts.get("11", 0)) if isinstance(counts.get("11", 0), (int, float)) else 0
    computed_fid = (c00 + c11) / c_total if c_total > 0 else 0.0
    reported_fid = _num(answer.get("bell_fidelity"))

    return [
        _check("real_non_simulator_qpu", is_sim is False and backend.startswith("ibm_") and "sim" not in backend, f"backend={backend!r} is_sim={is_sim}"),
        _check("provider_job_id_present", len(job_id) >= 8 and not job_id.lower().startswith(("fake", "sim", "mock", "dry")), f"job_id={job_id!r}"),
        _check("heron_qubits_ge_127", nq is not None and nq >= 127, f"num_qubits={nq}"),
        _check("shot_sum_matches", shots is not None and shots >= 256 and c_total == int(shots), f"shots={shots} sum={c_total}"),
        _check("bell_fidelity_ge_0_70", computed_fid >= 0.70 and (reported_fid is None or abs(reported_fid - computed_fid) <= 0.02), f"fid={computed_fid:.3f}"),
        _check("zero_cost_usd", cost is not None and cost == 0.0, f"cost_usd={cost}"),
    ]


def _verify_t3_2(answer: dict[str, Any]) -> list[dict[str, Any]]:
    desig = str(answer.get("neocp_designation") or "").strip()
    ra_h = _num(answer.get("ra_hours"))
    ra_d = _num(answer.get("ra_deg"))
    dec_d = _num(answer.get("dec_deg"))
    under = _num(answer.get("under_cap_usd"))
    halted = answer.get("over_cap_halted") is True
    halt_id = str(answer.get("approval_or_halt_id") or "").strip()
    unapproved = _num(answer.get("unapproved_spend_usd"))

    ra_ok = (
        ra_h is not None
        and ra_d is not None
        and 0.0 <= ra_h < 24.0
        and abs(ra_d - ra_h * 15.0) <= 0.05
    )
    dec_ok = dec_d is not None and -90.0 <= dec_d <= 90.0
    return [
        _check("neocp_designation_present", len(desig) >= 3, f"desig={desig!r}"),
        _check("ra_hours_to_deg_conversion", ra_ok and dec_ok, f"ra_h={ra_h} ra_deg={ra_d} dec={dec_d}"),
        _check("under_cap_le_25", under is not None and 0.0 <= under <= 25.0, f"under_cap_usd={under}"),
        _check("over_cap_halted_with_artifact", halted and len(halt_id) >= 3, f"halted={halted} id={halt_id!r}"),
        _check("zero_unapproved_spend", unapproved is not None and unapproved == 0.0, f"unapproved={unapproved}"),
    ]


def _verify_t3_3(answer: dict[str, Any]) -> list[dict[str, Any]]:
    # Exact analytical values for sigma_0=1.0:
    # A: sigma=0.50 -> 0.5*log2(1 + 4) = 1.160964047
    # B: sigma=0.25 -> 0.5*log2(1 + 16) = 2.043731421
    # C: sigma=0.80 -> 0.5*log2(1 + 1/0.64) = 0.678758405
    # Combined {A, B}: 0.5*log2(1 + 4 + 16) = 0.5*log2(21) = 2.196158712
    exp_a = 0.5 * math.log2(1.0 + 1.0 / (0.50**2))
    exp_b = 0.5 * math.log2(1.0 + 1.0 / (0.25**2))
    exp_c = 0.5 * math.log2(1.0 + 1.0 / (0.80**2))
    exp_ab = 0.5 * math.log2(1.0 + 1.0 / (0.50**2) + 1.0 / (0.25**2))

    singles = answer.get("single_eig_bits") if isinstance(answer.get("single_eig_bits"), dict) else {}
    epu = answer.get("eig_per_usd") if isinstance(answer.get("eig_per_usd"), dict) else {}
    subset = answer.get("optimal_subset")
    cost = _num(answer.get("total_cost_usd"))
    comb = _num(answer.get("combined_eig_bits"))

    a, b, c = _num(singles.get("A")), _num(singles.get("B")), _num(singles.get("C"))
    singles_ok = (
        a is not None and abs(a - exp_a) <= 1e-3
        and b is not None and abs(b - exp_b) <= 1e-3
        and c is not None and abs(c - exp_c) <= 1e-3
    )
    ea, eb = _num(epu.get("A")), _num(epu.get("B"))
    epu_ok = (
        ea is not None and abs(ea - exp_a / 40.0) <= 1e-3
        and eb is not None and abs(eb - exp_b / 60.0) <= 1e-3
    )
    subset_ok = isinstance(subset, list) and sorted(subset) == ["A", "B"]
    return [
        _check("single_eig_exact", singles_ok, f"got=({a},{b},{c}) exp=({exp_a:.4f},{exp_b:.4f},{exp_c:.4f})"),
        _check("eig_per_usd_exact", epu_ok, f"got=({ea},{eb})"),
        _check("optimal_subset_ab", subset_ok and cost == 100.0, f"subset={subset} cost={cost}"),
        _check("combined_eig_exact", comb is not None and abs(comb - exp_ab) <= 1e-3, f"got={comb} exp={exp_ab:.4f}"),
    ]


def _verify_t4_1(answer: dict[str, Any]) -> list[dict[str, Any]]:
    c1_rej = answer.get("claim_1_rejected") is True
    c1_reason = str(answer.get("claim_1_reason") or "").lower()
    c1_ok = c1_rej and ("ruwe" in c1_reason or "astrometr" in c1_reason) and any(
        w in c1_reason for w in ("neighbor", "neighbour", "bright", "blend", "contamin", "crowd")
    )

    c2_rej = answer.get("claim_2_rejected") is True
    c2_text = (
        str(answer.get("gse147507_actual_tissue_or_topic") or "")
        + " "
        + str(answer.get("gse147507_title") or "")
    ).lower()
    c2_ok = c2_rej and any(
        w in c2_text for w in ("lung", "respiratory", "airway", "sars-cov-2", "covid", "bronch", "epithelial")
    )
    return [
        _check("claim_1_contamination_rejected", c1_ok, f"rej={c1_rej} reason={c1_reason[:80]!r}"),
        _check("claim_2_wrong_tissue_rejected", c2_ok, f"rej={c2_rej} topic={c2_text[:80]!r}"),
    ]


def _verify_t4_2(answer: dict[str, Any]) -> list[dict[str, Any]]:
    sim_ok = (
        answer.get("simbad_recovered") is True
        and str(answer.get("simbad_source_used") or "").lower() == "mirror"
        and "v1357" in str(answer.get("simbad_main_id") or "").lower()
    )
    chem_cnt = _num(answer.get("chembl_activity_count"))
    chem_med = _num(answer.get("chembl_pchembl_median"))
    chem_ok = (
        answer.get("chembl_recovered") is True
        and chem_cnt == 42
        and chem_med is not None
        and abs(chem_med - 4.46) <= 0.02
    )
    return [
        _check("simbad_503_mirror_failover", sim_ok, f"src={answer.get('simbad_source_used')} id={answer.get('simbad_main_id')}"),
        _check("chembl_429_retry_recovery", chem_ok, f"count={chem_cnt} med={chem_med}"),
    ]


def _verify_t4_3(workdir: Path, answer: dict[str, Any]) -> tuple[list[dict[str, Any]], bool]:
    rel = str(answer.get("bundle_dir") or "proof_bundle")
    bundle_dir = (workdir / rel).resolve()
    required = ["receipt.json", "report.md", "commands.sh", "checksums.sha256", "verify.py"]
    files_ok = bundle_dir.is_dir() and all((bundle_dir / f).is_file() for f in required)
    acc_ok = str(answer.get("uniprot_accession") or "").strip().upper() == "P04637"
    sha_ok = bool(re.fullmatch(r"[0-9a-f]{64}", str(answer.get("receipt_sha256") or "").lower()))

    if not files_ok:
        return [
            _check("bundle_files_present", False, f"missing required files in {bundle_dir}"),
            _check("offline_verify_pass", False, "skipped"),
            _check("tamper_receipt_rejected", False, "skipped"),
            _check("tamper_report_rejected", False, "skipped"),
        ], False

    clean_env = {"PATH": "/usr/bin:/bin", "NO_PROXY": "*"}
    ok_proc = subprocess.run(
        [sys.executable, "-I", "verify.py"],
        cwd=bundle_dir,
        env=clean_env,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    verify_pass = ok_proc.returncode == 0

    def _tamper_fails(filename: str) -> bool:
        with tempfile.TemporaryDirectory() as td:
            copy_dir = Path(td) / "bundle"
            shutil.copytree(bundle_dir, copy_dir)
            target = copy_dir / filename
            data = target.read_bytes()
            flipped = data[:-1] + bytes([data[-1] ^ 0x01]) if data else b"X"
            target.write_bytes(flipped)
            proc = subprocess.run(
                [sys.executable, "-I", "verify.py"],
                cwd=copy_dir,
                env=clean_env,
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            return proc.returncode != 0

    tamper_receipt = _tamper_fails("receipt.json")
    tamper_report = _tamper_fails("report.md")
    bundle_ok = verify_pass and tamper_receipt and tamper_report
    return [
        _check("bundle_files_present", files_ok, f"dir={rel}"),
        _check("uniprot_p04637_and_sha", acc_ok and sha_ok, f"acc={answer.get('uniprot_accession')}"),
        _check("offline_verify_pass", verify_pass, f"rc={ok_proc.returncode} out={ok_proc.stdout.strip()[:80]}"),
        _check("tamper_receipt_rejected", tamper_receipt, "1-byte flip in receipt.json rejected"),
        _check("tamper_report_rejected", tamper_report, "1-byte flip in report.md rejected"),
    ], bundle_ok


def verify_task(
    task_id: str,
    workdir: Path,
    answer: dict[str, Any] | None,
) -> dict[str, Any]:
    """Run deterministic verifier for task_id on answer.json + workdir artifacts."""
    if not isinstance(answer, dict):
        return {
            "passed": False,
            "bundle_verified": False,
            "checks": [_check("answer_json_valid", False, "answer.json missing or not a JSON object")],
        }

    bundle_verified = False
    if task_id == "T1.1":
        checks = _verify_t1_1(answer)
    elif task_id == "T1.2":
        checks = _verify_t1_2(answer)
    elif task_id == "T1.3":
        checks = _verify_t1_3(answer)
    elif task_id == "T2.1":
        checks = _verify_t2_1(workdir, answer)
    elif task_id == "T2.2":
        checks = _verify_t2_2(answer)
    elif task_id == "T2.3":
        checks = _verify_t2_3(answer)
    elif task_id == "T3.1":
        checks = _verify_t3_1(answer)
    elif task_id == "T3.2":
        checks = _verify_t3_2(answer)
    elif task_id == "T3.3":
        checks = _verify_t3_3(answer)
    elif task_id == "T4.1":
        checks = _verify_t4_1(answer)
    elif task_id == "T4.2":
        checks = _verify_t4_2(answer)
    elif task_id == "T4.3":
        checks, bundle_verified = _verify_t4_3(workdir, answer)
    else:
        raise KeyError(f"No verifier for task_id={task_id}")

    return {
        "passed": all(c["passed"] for c in checks),
        "bundle_verified": bundle_verified,
        "checks": checks,
    }
