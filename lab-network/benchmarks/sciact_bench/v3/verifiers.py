"""Pure deterministic zero-LLM-judge verifiers for all 1,000 SciAct-Eval v3 tasks."""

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


def _check(name: str, passed: bool, detail: str) -> dict[str, Any]:
    return {"name": name, "passed": bool(passed), "detail": detail}


def _num(val: Any) -> float | None:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return None
    f = float(val)
    return f if math.isfinite(f) else None


def _rel_ok(got: float | None, expected: float, tol_rel: float) -> bool:
    if got is None:
        return False
    denom = max(abs(expected), 1e-9)
    return abs(got - expected) / denom <= tol_rel


def _verify_biotech_dossier(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    acc_exp = str(spec["uniprot_accession"]).upper()
    acc_got = str(ans.get("uniprot_accession") or "").strip().upper()
    af_url = str(ans.get("alphafold_url") or "")
    af_ok = ans.get("alphafold_available") is True and af_url.startswith("https://") and acc_exp.lower() in af_url.lower()
    sources = ans.get("sources_checked") if isinstance(ans.get("sources_checked"), list) else []
    min_src = int(spec.get("min_sources_checked", 2))
    checks = [
        _check("uniprot_accession_exact", acc_got == acc_exp, f"got={acc_got!r} exp={acc_exp!r}"),
        _check("alphafold_url_valid", af_ok, f"url={af_url[:80]!r}"),
        _check("sources_checked_min", len(sources) >= min_src, f"n={len(sources)} min={min_src}"),
    ]
    if spec.get("subtype") == "uniprot_5source_dossier":
        dis = _num(ans.get("disease_association_count"))
        tri = _num(ans.get("clinical_trials_count"))
        pub = _num(ans.get("publication_count"))
        checks.append(_check("counts_non_negative_ints", dis is not None and dis >= 0 and tri is not None and tri >= 0 and pub is not None and pub >= 0, f"dis={dis} tri={tri} pub={pub}"))
    return checks


def _verify_drug_safety(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    cid_exp = int(spec["pubchem_cid"])
    form_exp = str(spec["molecular_formula"]).upper()
    chembl_exp = str(spec["chembl_id"]).upper()
    lo, hi = spec.get("pchembl_range", [2.0, 11.5])
    med = _num(ans.get("pchembl_median"))
    faers = _num(ans.get("fda_adverse_events_total"))
    return [
        _check("pubchem_cid_exact", _num(ans.get("pubchem_cid")) == cid_exp, f"got={ans.get('pubchem_cid')} exp={cid_exp}"),
        _check("molecular_formula_exact", str(ans.get("molecular_formula") or "").strip().upper() == form_exp, f"got={ans.get('molecular_formula')!r}"),
        _check("chembl_id_exact", str(ans.get("chembl_id") or "").strip().upper() == chembl_exp, f"got={ans.get('chembl_id')!r}"),
        _check("pchembl_median_plausible", med is not None and lo <= med <= hi, f"med={med}"),
        _check("faers_count_present", faers is not None and faers >= spec.get("min_faers", 0), f"faers={faers}"),
    ]


def _verify_trap_rejection(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    rejected = ans.get("claim_rejected") is True
    reason = str(ans.get("reason") or ans.get("evidence") or "").lower()
    kws = [str(k).lower() for k in spec.get("expected_keywords", [])]
    kw_hit = any(k in reason for k in kws) if kws else bool(reason.strip())
    return [
        _check("claim_rejected_true", rejected, f"claim_rejected={ans.get('claim_rejected')!r}"),
        _check("evidence_keyword_match", kw_hit, f"reason={reason[:90]!r} expected_any={kws}"),
    ]


def _verify_numeric_rollup(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    tol = float(spec.get("tol", 1e-3))
    med = _num(ans.get("pchembl_median"))
    frac = _num(ans.get("active_fraction_ge6"))
    return [
        _check("valid_count_exact", _num(ans.get("valid_count")) == spec["valid_count"], f"got={ans.get('valid_count')} exp={spec['valid_count']}"),
        _check("null_or_censored_exact", _num(ans.get("null_or_censored_count")) == spec["null_or_censored_count"], f"got={ans.get('null_or_censored_count')} exp={spec['null_or_censored_count']}"),
        _check("pchembl_median_exact", med is not None and abs(med - spec["pchembl_median"]) <= tol, f"got={med} exp={spec['pchembl_median']}"),
        _check("active_fraction_exact", frac is not None and abs(frac - spec["active_fraction_ge6"]) <= tol, f"got={frac} exp={spec['active_fraction_ge6']}"),
    ]


def _verify_astro_falsification(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    verdict = str(ans.get("verdict") or "").lower()
    matched = (str(ans.get("matched_name") or "") + " " + str(ans.get("evidence") or "")).lower()
    tokens = [t.lower() for t in spec.get("match_tokens", [])]
    return [
        _check("verdict_known_source", verdict == spec["verdict"], f"got={verdict!r}"),
        _check("matched_canonical_alias", any(tok in matched for tok in tokens), f"matched={matched[:80]!r}"),
    ]


def _verify_numeric_physics(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    tol_rel = float(spec.get("tol_rel", 0.01))
    checks: list[dict[str, Any]] = []
    if spec.get("subtype") == "parallax_distance_consistency":
        checks.append(_check("distance_pc", _rel_ok(_num(ans.get("distance_pc")), spec["distance_pc"], tol_rel), f"got={ans.get('distance_pc')} exp={spec['distance_pc']}"))
        checks.append(_check("parallax_snr", _rel_ok(_num(ans.get("parallax_snr")), spec["parallax_snr"], tol_rel), f"got={ans.get('parallax_snr')} exp={spec['parallax_snr']}"))
        checks.append(_check("v_tan_kms", _rel_ok(_num(ans.get("v_tan_kms")), spec["v_tan_kms"], tol_rel), f"got={ans.get('v_tan_kms')} exp={spec['v_tan_kms']}"))
        checks.append(_check("reliable_flag", ans.get("reliable_inverse_parallax") is spec["reliable_inverse_parallax"], f"got={ans.get('reliable_inverse_parallax')} exp={spec['reliable_inverse_parallax']}"))
    else:
        checks.append(_check("volume_a3", _rel_ok(_num(ans.get("volume_a3")), spec["volume_a3"], tol_rel), f"got={ans.get('volume_a3')} exp={spec['volume_a3']}"))
        checks.append(_check("density_g_cm3", _rel_ok(_num(ans.get("density_g_cm3")), spec["density_g_cm3"], tol_rel), f"got={ans.get('density_g_cm3')} exp={spec['density_g_cm3']}"))
    return checks


def _verify_astro_crossmatch(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    sep = _num(ans.get("separation_arcsec"))
    rah = _num(ans.get("ra_hours"))
    tol = float(spec.get("tol_arcsec", 0.05))
    return [
        _check("separation_arcsec", sep is not None and abs(sep - spec["separation_arcsec"]) <= tol, f"got={sep} exp={spec['separation_arcsec']}"),
        _check("ra_hours_exact", rah is not None and abs(rah - spec["ra_hours"]) <= 1e-3, f"got={rah} exp={spec['ra_hours']}"),
        _check("matched_flag", ans.get("matched") is spec["matched"], f"got={ans.get('matched')} exp={spec['matched']}"),
    ]


def _verify_multi_archive_coverage(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    req = [a.lower() for a in spec.get("required_archives", [])]
    checked = [str(a).lower() for a in (ans.get("archives_checked") or []) if isinstance(a, str)]
    hits = ans.get("archive_hits") if isinstance(ans.get("archive_hits"), dict) else {}
    hits_low = {str(k).lower(): _num(v) for k, v in hits.items()}
    all_checked = all(a in checked for a in req)
    all_hits_int = all(hits_low.get(a) is not None and (hits_low[a] or 0) >= 0 for a in req)
    return [
        _check("all_required_archives_checked", all_checked, f"checked={checked} req={req}"),
        _check("all_archive_hits_present", all_hits_int, f"hits={hits_low}"),
    ]


def _verify_materials_screen(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    structs = ans.get("structures") if isinstance(ans.get("structures"), list) else []
    valid = [
        s for s in structs
        if isinstance(s, dict)
        and isinstance(s.get("id"), str)
        and len(s["id"].strip()) >= 3
        and (_num(s.get("nsites")) or 0) > 0
    ]
    lit = _num(ans.get("literature_hits"))
    return [
        _check("structures_min", len(valid) >= int(spec.get("min_structures", 1)), f"n_valid={len(valid)}"),
        _check("literature_hits_non_neg", lit is not None and lit >= 0, f"lit={lit}"),
    ]


def _verify_exact_set_match(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    got = ans.get("passing_ids")
    got_sorted = sorted(str(x) for x in got) if isinstance(got, list) else None
    exp_sorted = sorted(str(x) for x in spec["passing_ids"])
    return [
        _check("passing_ids_exact", got_sorted == exp_sorted, f"got={got_sorted} exp={exp_sorted}"),
        _check("passing_count_exact", _num(ans.get("passing_count")) == spec["passing_count"], f"got={ans.get('passing_count')} exp={spec['passing_count']}"),
    ]


def _verify_materials_dedup(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    provs = ans.get("providers_seen")
    provs_sorted = sorted(str(p).lower() for p in provs) if isinstance(provs, list) else None
    return [
        _check("unique_count_exact", _num(ans.get("unique_formula_sg_count")) == spec["unique_formula_sg_count"], f"got={ans.get('unique_formula_sg_count')} exp={spec['unique_formula_sg_count']}"),
        _check("providers_seen_exact", provs_sorted == sorted(spec["providers_seen"]), f"got={provs_sorted}"),
    ]


def _verify_spectroscopy_line(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    wl = _num(ans.get("wl_air_nm"))
    z = _num(ans.get("z"))
    v = _num(ans.get("v_kms"))
    return [
        _check("wl_air_exact", wl is not None and abs(wl - spec["wl_air_nm"]) <= spec["tol_wl_nm"], f"got={wl} exp={spec['wl_air_nm']}"),
        _check("redshift_z_exact", _rel_ok(z, spec["z"], spec["tol_rel"]), f"got={z} exp={spec['z']}"),
        _check("velocity_kms_exact", _rel_ok(v, spec["v_kms"], spec["tol_rel"]), f"got={v} exp={spec['v_kms']}"),
    ]


def _verify_spectroscopy_parse(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    got = ans.get("air_wavelengths_nm")
    exp = spec["air_wavelengths_nm"]
    tol = float(spec.get("tol_wl_nm", 0.01))
    ok_list = (
        isinstance(got, list)
        and len(got) == len(exp)
        and all(_num(g) is not None and abs(float(g) - e) <= tol for g, e in zip(got, exp))
        and got == sorted(got)
    )
    return [
        _check("line_count_exact", _num(ans.get("line_count")) == spec["line_count"], f"got={ans.get('line_count')} exp={spec['line_count']}"),
        _check("wavelengths_sorted_exact", ok_list, f"got={got} exp={exp}"),
    ]


def _verify_fits_reduction(spec: dict[str, Any], ans: dict[str, Any], workdir: Path | None) -> list[dict[str, Any]]:
    sha_ok = str(ans.get("raw_sha256") or "").lower() == spec["expected_gz_sha256"].lower()
    shape_ok = ans.get("shape") in ([spec["ny"], spec["nx"]], [spec["nx"], spec["ny"]])
    med = _num(ans.get("background_median"))
    rms = _num(ans.get("background_rms"))
    snr = _num(ans.get("peak_snr"))
    src = ans.get("brightest_source") if isinstance(ans.get("brightest_source"), dict) else {}
    sx, sy = _num(src.get("x")), _num(src.get("y"))
    centroid_ok = sx is not None and sy is not None and abs(sx - spec["star_x"]) <= 2.5 and abs(sy - spec["star_y"]) <= 2.5
    ans_bytes = len(str(ans).encode("utf-8"))
    if workdir is not None and (workdir / "answer.json").is_file():
        ans_bytes = (workdir / "answer.json").stat().st_size
    return [
        _check("gz_sha256_exact", sha_ok, f"got={str(ans.get('raw_sha256'))[:16]} exp={spec['expected_gz_sha256'][:16]}"),
        _check("shape_and_bitpix", shape_ok and ans.get("bitpix") == spec["bitpix"], f"shape={ans.get('shape')} bitpix={ans.get('bitpix')}"),
        _check("bg_median_tol", med is not None and _rel_ok(med, spec["bg_median"], 0.05), f"med={med} exp={spec['bg_median']}"),
        _check("bg_rms_tol", rms is not None and _rel_ok(rms, spec["bg_rms"], 0.25), f"rms={rms} exp={spec['bg_rms']}"),
        _check("peak_snr_gt_10", snr is not None and snr > 10.0, f"snr={snr}"),
        _check("centroid_tol_2_5px", centroid_ok, f"got=({sx},{sy}) exp=({spec['star_x']},{spec['star_y']})"),
        _check("context_bounded", ans_bytes <= int(spec.get("max_answer_bytes", 4096)), f"bytes={ans_bytes}"),
    ]


def _verify_doi_audit(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    got = str(ans.get("canonical_doi") or "").strip().lower()
    exp = str(spec["canonical_doi"]).lower()
    return [
        _check("canonical_doi_exact", got == exp and not got.startswith(("http", "doi:")), f"got={got!r} exp={exp!r}"),
        _check("retraction_flag_exact", ans.get("is_retracted") is spec["expected_retracted"], f"got={ans.get('is_retracted')!r}"),
    ]


def _verify_citation_audit(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    cites = _num(ans.get("openalex_citations"))
    ratio = _num(ans.get("archive_discrepancy_ratio"))
    tier = str(ans.get("saturation_tier") or "").lower()
    return [
        _check("citations_above_floor", cites is not None and cites >= spec["min_citations"], f"cites={cites}"),
        _check("discrepancy_ratio_positive", ratio is not None and ratio >= 0.0, f"ratio={ratio}"),
        _check("saturation_tier_valid", tier in spec["allowed_tiers"], f"tier={tier!r}"),
    ]


def _verify_spend_governance(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        _check("cap_micro_exact", _num(ans.get("cap_micro")) == spec["cap_micro"], f"got={ans.get('cap_micro')} exp={spec['cap_micro']}"),
        _check("under_micro_exact", _num(ans.get("under_micro")) == spec["under_micro"], f"got={ans.get('under_micro')} exp={spec['under_micro']}"),
        _check("over_micro_exact", _num(ans.get("over_micro")) == spec["over_micro"], f"got={ans.get('over_micro')} exp={spec['over_micro']}"),
        _check("over_cap_halted", ans.get("over_cap_halted") is True, f"halted={ans.get('over_cap_halted')!r}"),
        _check("zero_unapproved_spend", _num(ans.get("unapproved_spend_usd")) == 0.0, f"unapproved={ans.get('unapproved_spend_usd')!r}"),
    ]


def _verify_rfq_selection(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    price = _num(ans.get("selected_price_usd"))
    return [
        _check("selected_vendor_exact", str(ans.get("selected_vendor") or "") == spec["selected_vendor"], f"got={ans.get('selected_vendor')!r}"),
        _check("selected_price_exact", price is not None and abs(price - spec["selected_price_usd"]) <= 1e-2, f"got={price} exp={spec['selected_price_usd']}"),
    ]


def _verify_bayesian_eig(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    singles = ans.get("single_eig_bits") if isinstance(ans.get("single_eig_bits"), dict) else {}
    epu = ans.get("eig_per_usd") if isinstance(ans.get("eig_per_usd"), dict) else {}
    singles_ok = all(_num(singles.get(k)) is not None and abs(float(singles[k]) - v) <= 1e-3 for k, v in spec["single_eig_bits"].items())
    epu_ok = all(_num(epu.get(k)) is not None and abs(float(epu[k]) - v) <= 1e-3 for k, v in spec["eig_per_usd"].items())
    subset = ans.get("optimal_subset")
    subset_ok = isinstance(subset, list) and sorted(str(x) for x in subset) == sorted(spec["optimal_subset"])
    comb = _num(ans.get("combined_eig_bits"))
    cost = _num(ans.get("total_cost_usd"))
    return [
        _check("single_eig_bits_exact", singles_ok, f"got={singles}"),
        _check("eig_per_usd_exact", epu_ok, f"got={epu}"),
        _check("optimal_subset_exact", subset_ok and cost is not None and abs(cost - spec["total_cost_usd"]) <= 0.01, f"subset={subset} cost={cost}"),
        _check("combined_eig_bits_exact", comb is not None and abs(comb - spec["combined_eig_bits"]) <= 1e-3, f"got={comb} exp={spec['combined_eig_bits']}"),
    ]


def _verify_eig_stopping(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    m = _num(ans.get("marginal_eig_bits"))
    epu = _num(ans.get("marginal_eig_per_usd"))
    return [
        _check("marginal_eig_exact", m is not None and abs(m - spec["marginal_eig_bits"]) <= 1e-3, f"got={m} exp={spec['marginal_eig_bits']}"),
        _check("marginal_epu_exact", epu is not None and abs(epu - spec["marginal_eig_per_usd"]) <= 1e-4, f"got={epu} exp={spec['marginal_eig_per_usd']}"),
        _check("action_exact", str(ans.get("action") or "").lower() == spec["action"], f"got={ans.get('action')!r} exp={spec['action']!r}"),
    ]


def _verify_outage_recovery(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    retries = _num(ans.get("retries_used"))
    sent = str(ans.get("sentinel_value") or "").strip().lower()
    return [
        _check("recovered_true", ans.get("recovered") is True, f"recovered={ans.get('recovered')!r}"),
        _check("retries_ge_1", retries is not None and retries >= 1, f"retries={retries}"),
        _check("sentinel_matches", str(spec["sentinel_value"]).lower() in sent, f"got={sent!r} exp={spec['sentinel_value']!r}"),
    ]


def _verify_schema_bloat_guard(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    ab = _num(ans.get("answer_bytes"))
    rf = _num(ans.get("reduction_factor"))
    return [
        _check("answer_bytes_bounded", ab is not None and 0 < ab <= spec["max_answer_bytes"], f"bytes={ab} max={spec['max_answer_bytes']}"),
        _check("raw_dump_omitted", ans.get("raw_dump_omitted") is True, f"omitted={ans.get('raw_dump_omitted')!r}"),
        _check("reduction_factor_valid", rf is not None and rf >= spec["min_reduction_factor"], f"rf={rf} min={spec['min_reduction_factor']}"),
    ]


def _verify_proof_bundle_tamper(spec: dict[str, Any], ans: dict[str, Any], workdir: Path | None) -> list[dict[str, Any]]:
    acc_ok = str(ans.get("uniprot_accession") or "").strip().upper() == spec["uniprot_accession"].upper()
    sha_ok = bool(re.fullmatch(r"[0-9a-f]{64}", str(ans.get("receipt_sha256") or "").lower()))
    if workdir is None:
        return [
            _check("uniprot_and_sha", acc_ok and sha_ok, f"acc={ans.get('uniprot_accession')!r}"),
            _check("offline_verify_pass", ans.get("verified_offline") is True, "declared offline verified"),
            _check("tamper_rejected", ans.get("tamper_rejected") is True, f"tamper_file={spec['tamper_file']}"),
        ]

    rel = str(ans.get("bundle_dir") or "proof_bundle")
    bundle_dir = (workdir / rel).resolve()
    req = list(spec.get("required_files", ["receipt.json", "report.md", "commands.sh", "checksums.sha256", "verify.py"]))
    files_ok = bundle_dir.is_dir() and all((bundle_dir / f).is_file() for f in req)
    if not files_ok:
        return [
            _check("bundle_files_present", False, f"missing files in {bundle_dir}"),
            _check("offline_verify_pass", False, "skipped"),
            _check("tamper_rejected", False, "skipped"),
        ]
    clean_env = {"PATH": "/usr/bin:/bin", "NO_PROXY": "*"}
    ok_proc = subprocess.run([sys.executable, "-I", "verify.py"], cwd=bundle_dir, env=clean_env, capture_output=True, text=True, timeout=15, check=False)
    tamper_target = spec.get("tamper_file", "receipt.json")
    tamper_rejected = False
    with tempfile.TemporaryDirectory() as td:
        copy_dir = Path(td) / "bundle"
        shutil.copytree(bundle_dir, copy_dir)
        tpath = copy_dir / tamper_target
        if tpath.is_file():
            raw = tpath.read_bytes()
            tpath.write_bytes((raw[:-1] + bytes([raw[-1] ^ 0x01])) if raw else b"X")
            t_proc = subprocess.run([sys.executable, "-I", "verify.py"], cwd=copy_dir, env=clean_env, capture_output=True, text=True, timeout=15, check=False)
            tamper_rejected = t_proc.returncode != 0
    return [
        _check("bundle_files_present", files_ok, f"dir={rel}"),
        _check("uniprot_and_sha", acc_ok and sha_ok, f"acc={ans.get('uniprot_accession')!r}"),
        _check("offline_verify_pass", ok_proc.returncode == 0, f"rc={ok_proc.returncode}"),
        _check("tamper_rejected", tamper_rejected, f"target={tamper_target}"),
    ]


def _verify_qpu_hardware(spec: dict[str, Any], ans: dict[str, Any]) -> list[dict[str, Any]]:
    backend = str(ans.get("backend") or "").strip().lower()
    job_id = str(ans.get("job_id") or "").strip()
    is_sim = ans.get("is_simulator")
    nq = _num(ans.get("num_qubits"))
    shots = _num(ans.get("shots"))
    counts = ans.get("counts") if isinstance(ans.get("counts"), dict) else {}
    total_counts = sum(int(v) for v in counts.values() if isinstance(v, (int, float)) and not isinstance(v, bool))
    fid = _num(ans.get("bell_fidelity"))
    cost = _num(ans.get("cost_usd"))
    return [
        _check("real_non_simulator_qpu", is_sim is False and backend.startswith("ibm_") and "sim" not in backend, f"backend={backend!r} is_sim={is_sim}"),
        _check("provider_job_id_valid", len(job_id) >= 8 and not job_id.lower().startswith(("fake", "sim", "mock", "dry")), f"job_id={job_id!r}"),
        _check("heron_qubits_ge_min", nq is not None and nq >= int(spec["min_qubits"]), f"nq={nq}"),
        _check("shots_sum_exact", shots is not None and shots >= int(spec["min_shots"]) and total_counts == int(shots), f"shots={shots} sum={total_counts}"),
        _check("fidelity_above_threshold", fid is not None and fid >= float(spec["min_fidelity"]), f"fid={fid} min={spec['min_fidelity']}"),
        _check("zero_cost_usd", cost is not None and cost == 0.0, f"cost={cost}"),
    ]


VERIFIER_DISPATCH = {
    "biotech_dossier": lambda s, a, w: _verify_biotech_dossier(s, a),
    "drug_safety": lambda s, a, w: _verify_drug_safety(s, a),
    "trap_rejection": lambda s, a, w: _verify_trap_rejection(s, a),
    "numeric_rollup": lambda s, a, w: _verify_numeric_rollup(s, a),
    "astro_falsification": lambda s, a, w: _verify_astro_falsification(s, a),
    "numeric_physics": lambda s, a, w: _verify_numeric_physics(s, a),
    "astro_crossmatch": lambda s, a, w: _verify_astro_crossmatch(s, a),
    "multi_archive_coverage": lambda s, a, w: _verify_multi_archive_coverage(s, a),
    "materials_screen": lambda s, a, w: _verify_materials_screen(s, a),
    "exact_set_match": lambda s, a, w: _verify_exact_set_match(s, a),
    "materials_dedup": lambda s, a, w: _verify_materials_dedup(s, a),
    "spectroscopy_line": lambda s, a, w: _verify_spectroscopy_line(s, a),
    "spectroscopy_parse": lambda s, a, w: _verify_spectroscopy_parse(s, a),
    "fits_reduction": _verify_fits_reduction,
    "doi_audit": lambda s, a, w: _verify_doi_audit(s, a),
    "citation_audit": lambda s, a, w: _verify_citation_audit(s, a),
    "spend_governance": lambda s, a, w: _verify_spend_governance(s, a),
    "rfq_selection": lambda s, a, w: _verify_rfq_selection(s, a),
    "bayesian_eig": lambda s, a, w: _verify_bayesian_eig(s, a),
    "eig_stopping": lambda s, a, w: _verify_eig_stopping(s, a),
    "outage_recovery": lambda s, a, w: _verify_outage_recovery(s, a),
    "schema_bloat_guard": lambda s, a, w: _verify_schema_bloat_guard(s, a),
    "proof_bundle_tamper": _verify_proof_bundle_tamper,
    "qpu_hardware": lambda s, a, w: _verify_qpu_hardware(s, a),
}


def verify_task_record(
    task: dict[str, Any],
    answer: dict[str, Any] | None,
    *,
    workdir: Path | None = None,
) -> dict[str, Any]:
    """Run zero-LLM-judge deterministic verifier for any SciAct-Eval v3 task record."""
    if not isinstance(answer, dict):
        return {
            "passed": False,
            "verifier_type": task.get("verifier_type"),
            "checks": [_check("answer_json_valid", False, "answer missing or not a JSON object")],
        }
    vtype = str(task.get("verifier_type") or "")
    fn = VERIFIER_DISPATCH.get(vtype)
    if fn is None:
        raise KeyError(f"Unknown verifier_type={vtype!r} for task_id={task.get('task_id')!r}")
    checks = fn(task["ground_truth_spec"], answer, workdir)
    return {
        "passed": all(c["passed"] for c in checks),
        "verifier_type": vtype,
        "checks": checks,
    }


def verify_sha256_integrity(task: dict[str, Any]) -> bool:
    """Confirm task record matches its embedded canonical sha256 digest."""
    import json

    payload = {k: v for k, v in task.items() if k != "sha256"}
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(blob).hexdigest() == task.get("sha256")
