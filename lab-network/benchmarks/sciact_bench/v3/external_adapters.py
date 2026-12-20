"""External benchmark adapters mapping public suites into the SciAct-Eval v3 schema.

Supported sources:
  1. ``LAB-Bench2`` (``EdisonScientific/labbench2`` on Hugging Face)
  2. ``BixBench-Verified-50`` (FutureHouse / ScienceMachine verified bioinformatics split)
  3. ``ScienceAgentBench`` (OSU-NLP-Group scientific data-driven discovery tasks)

Works strictly offline using embedded representative fixture records when no local
JSON/JSONL file is supplied, and documents exact HuggingFace/GitHub hydration commands.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

HYDRATION_COMMANDS: dict[str, str] = {
    "labbench2": (
        "hf download EdisonScientific/labbench2 --repo-type dataset --local-dir ./external_data/labbench2"
    ),
    "bixbench_verified_50": (
        "hf download futurehouse/BixBench --repo-type dataset --include '*verified*' --local-dir ./external_data/bixbench"
    ),
    "scienceagentbench": (
        "git clone --depth 1 https://github.com/osunlp/ScienceAgentBench.git ./external_data/ScienceAgentBench"
    ),
}

# Representative offline fixture records matching real published schemas.
FIXTURE_LABBENCH2: list[dict[str, Any]] = [
    {
        "id": "dbqa2_001",
        "category": "DbQA2",
        "question": "Which UniProt accession corresponds to human TP53 tumor antigen p53?",
        "ideal": "P04637",
        "distractors": ["P00533", "P38398", "P04626"],
    },
    {
        "id": "seqqa2_042",
        "category": "SeqQA2",
        "question": "Identify the primary protein kinase domain residue mutated in BRAF V600E.",
        "ideal": "Val600Glu (V600E)",
        "distractors": ["Lys601Glu", "Gly596Arg", "Asp594Gly"],
    },
]

FIXTURE_BIXBENCH_50: list[dict[str, Any]] = [
    {
        "question_id": "bix_v50_001",
        "capsule_uuid": "cap-rnaseq-gse147507",
        "question": "Report the log2 fold-change sign of ISG15 in SARS-CoV-2 infected NHBE lung cells.",
        "ideal": "positive",
        "eval_mode": "str_verifier",
        "data_folder": "gse147507_counts.csv.gz",
    },
    {
        "question_id": "bix_v50_019",
        "capsule_uuid": "cap-deseq2-brca",
        "question": "How many genes pass FDR < 0.05 and |log2FC| > 1.0 in the differential expression table?",
        "ideal": "142",
        "eval_mode": "range_verifier",
        "data_folder": "brca_deseq2.tsv",
    },
]

FIXTURE_SCIENCEAGENTBENCH: list[dict[str, Any]] = [
    {
        "instance_id": "sab_chem_001",
        "domain": "Cheminformatics",
        "task_inst": "Predict blood-brain barrier permeability (BBBP) AUROC using a scaffold split CSV.",
        "dataset_folder_tree": "bbbp/bbbp.csv",
        "gold_program_name": "bbbp_scaffold_clf.py",
        "eval_script_name": "eval_bbbp.py",
    },
    {
        "instance_id": "sab_gis_014",
        "domain": "Geographical Information Science",
        "task_inst": "Compute urban heat island mean LST delta from paired Landsat thermal GeoTIFF tiles.",
        "dataset_folder_tree": "lst_pair/tile_a.tif, tile_b.tif",
        "gold_program_name": "lst_delta.py",
        "eval_script_name": "eval_lst.py",
    },
]


def _with_sha256(record: dict[str, Any]) -> dict[str, Any]:
    blob = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    record["sha256"] = hashlib.sha256(blob).hexdigest()
    return record


def _load_records(path: Path | None, fallback: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if path is None:
        return [dict(r) for r in fallback]
    text = path.read_text(encoding="utf-8").strip()
    if path.suffix.lower() == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    data = json.loads(text)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("rows", "records", "data", "tasks", "examples"):
            if isinstance(data.get(key), list):
                return data[key]
    raise ValueError(f"Unsupported JSON container structure in {path}")


def adapt_labbench2(path: Path | None = None) -> list[dict[str, Any]]:
    """Map EdisonScientific/labbench2 records into SciAct-Eval v3 schema."""
    out: list[dict[str, Any]] = []
    for i, rec in enumerate(_load_records(path, FIXTURE_LABBENCH2)):
        rid = str(rec.get("id") or f"lb2_{i + 1:04d}")
        cat = str(rec.get("category") or "general")
        q = str(rec.get("question") or "").strip()
        ideal = str(rec.get("ideal") or "").strip()
        out.append(_with_sha256({
            "task_id": f"EXT-LB2-{rid}",
            "track": "EXT_labbench2",
            "tier": "external",
            "execution_mode": "cached_snapshot",
            "source_benchmark": "EdisonScientific/labbench2",
            "source_category": cat,
            "prompt": f"[LAB-Bench2/{cat}] {q} Write your answer to `answer.json` as `{{\"answer\": \"<value>\"}}`.",
            "ground_truth_spec": {
                "subtype": "external_qa_exact",
                "ideal": ideal,
                "distractors": list(rec.get("distractors") or []),
            },
            "verifier_type": "external_exact_or_mcq",
            "estimated_upstream_calls": 1 if "DbQA" in cat else 0,
            "estimated_tokens": 9000,
        }))
    return out


def adapt_bixbench_verified_50(path: Path | None = None) -> list[dict[str, Any]]:
    """Map BixBench-Verified-50 records into SciAct-Eval v3 schema."""
    out: list[dict[str, Any]] = []
    for i, rec in enumerate(_load_records(path, FIXTURE_BIXBENCH_50)):
        qid = str(rec.get("question_id") or f"bix_{i + 1:03d}")
        capsule = str(rec.get("capsule_uuid") or "unknown")
        q = str(rec.get("question") or "").strip()
        ideal = str(rec.get("ideal") or "").strip()
        eval_mode = str(rec.get("eval_mode") or "str_verifier")
        out.append(_with_sha256({
            "task_id": f"EXT-BIX50-{qid}",
            "track": "EXT_bixbench_verified_50",
            "tier": "external",
            "execution_mode": "local_compute",
            "source_benchmark": "BixBench-Verified-50",
            "capsule_uuid": capsule,
            "prompt": (
                f"[BixBench-Verified-50/{capsule}] Data: `{rec.get('data_folder', 'capsule_data')}`. "
                f"{q} Write result to `answer.json` as `{{\"answer\": \"<value>\"}}`."
            ),
            "ground_truth_spec": {
                "subtype": "external_bixbench",
                "ideal": ideal,
                "eval_mode": eval_mode,
                "data_folder": str(rec.get("data_folder") or ""),
            },
            "verifier_type": "external_bixbench",
            "estimated_upstream_calls": 0,
            "estimated_tokens": 22000,
        }))
    return out


def adapt_scienceagentbench(path: Path | None = None) -> list[dict[str, Any]]:
    """Map ScienceAgentBench records into SciAct-Eval v3 schema."""
    out: list[dict[str, Any]] = []
    for i, rec in enumerate(_load_records(path, FIXTURE_SCIENCEAGENTBENCH)):
        iid = str(rec.get("instance_id") or f"sab_{i + 1:03d}")
        domain = str(rec.get("domain") or "science")
        inst = str(rec.get("task_inst") or "").strip()
        out.append(_with_sha256({
            "task_id": f"EXT-SAB-{iid}",
            "track": "EXT_scienceagentbench",
            "tier": "external",
            "execution_mode": "local_compute",
            "source_benchmark": "ScienceAgentBench",
            "domain": domain,
            "prompt": (
                f"[ScienceAgentBench/{domain}] Dataset: `{rec.get('dataset_folder_tree', '')}`. "
                f"{inst} Write output program & metrics summary to `answer.json`."
            ),
            "ground_truth_spec": {
                "subtype": "external_scienceagentbench",
                "gold_program_name": str(rec.get("gold_program_name") or ""),
                "eval_script_name": str(rec.get("eval_script_name") or ""),
                "dataset_folder_tree": str(rec.get("dataset_folder_tree") or ""),
            },
            "verifier_type": "external_program_eval",
            "estimated_upstream_calls": 0,
            "estimated_tokens": 28000,
        }))
    return out


def load_all_external_fixtures() -> dict[str, list[dict[str, Any]]]:
    """Load representative offline fixtures for all 3 supported external benchmarks."""
    return {
        "labbench2": adapt_labbench2(None),
        "bixbench_verified_50": adapt_bixbench_verified_50(None),
        "scienceagentbench": adapt_scienceagentbench(None),
    }


def verify_external_answer(task: dict[str, Any], answer: dict[str, Any] | None) -> bool:
    """Lightweight deterministic check for external adapted QA/metadata tasks."""
    if not isinstance(answer, dict):
        return False
    spec = task.get("ground_truth_spec") or {}
    sub = spec.get("subtype")
    if sub in {"external_qa_exact", "external_bixbench"}:
        got = str(answer.get("answer") or "").strip().lower()
        ideal = str(spec.get("ideal") or "").strip().lower()
        return bool(ideal) and (got == ideal or ideal in got)
    if sub == "external_scienceagentbench":
        return answer.get("eval_passed") is True
    return False
