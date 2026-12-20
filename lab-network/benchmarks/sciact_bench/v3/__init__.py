"""SciAct-Eval v3 (SciAct-Eval-1000): stratified 1,000-task scientific-action benchmark."""

from __future__ import annotations

from .generator import (
    MANIFEST_SHA256_FIELD,
    TRACK_COUNTS,
    compute_manifest_sha256,
    generate_tasks,
    load_tasks,
    write_tasks_jsonl,
)
from .verifiers import verify_task_record

__all__ = [
    "MANIFEST_SHA256_FIELD",
    "TRACK_COUNTS",
    "compute_manifest_sha256",
    "generate_tasks",
    "load_tasks",
    "verify_task_record",
    "write_tasks_jsonl",
]
