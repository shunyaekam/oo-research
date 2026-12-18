"""Standalone reproducibility bundle exporter and offline verifier."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import platform
import shlex
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .verify_receipt import (
    REQUIRED_FIELDS,
    SCHEMA_VERSION,
    canonical_json,
    verify_receipt,
)

BUNDLE_SCHEMA_VERSION = "toorus.repro_bundle.v1"
TOORUS_VERSION = "0.3.0"
MANIFEST_FILENAME = "checksums.sha256"
REQUIRED_BUNDLE_FILES = (
    "receipt.json",
    "commands.sh",
    "env.lock.json",
    "report.md",
    "verify.py",
)

# Standalone, zero-dependency stdlib-only verifier written into every bundle.
_STANDALONE_VERIFY_SCRIPT = f'''#!/usr/bin/env python3
"""Zero-dependency verifier for a Toorus reproducibility bundle."""

from __future__ import annotations

import hashlib
import hmac
import json
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = {SCHEMA_VERSION!r}
REQUIRED_FIELDS = {REQUIRED_FIELDS!r}
REQUIRED_BUNDLE_FILES = {REQUIRED_BUNDLE_FILES!r}
MANIFEST_FILENAME = {MANIFEST_FILENAME!r}


def _canonical_json(obj: Any) -> str:
    return json.dumps(
        obj,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
        ensure_ascii=False,
    )


def _sha256_canonical(obj: Any) -> str:
    return hashlib.sha256(_canonical_json(obj).encode("utf-8")).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _is_safe_relpath(name: str) -> bool:
    if not name or name.startswith(("/", "\\\\")):
        return False
    parts = Path(name).parts
    if not parts or any(part in ("", ".", "..") for part in parts):
        return False
    return not Path(name).is_absolute()


def _parse_manifest(manifest_path: Path) -> tuple[dict[str, str], list[str]]:
    errors: list[str] = []
    entries: dict[str, str] = {{}}
    raw = manifest_path.read_text(encoding="utf-8")
    if "\\r" in raw:
        errors.append("manifest must use LF line endings only")
        return entries, errors
    for lineno, line in enumerate(raw.split("\\n"), start=1):
        if not line:
            continue
        if "  " not in line:
            errors.append(f"malformed manifest line {{lineno}}")
            continue
        expected, rel = line.split("  ", 1)
        expected = expected.strip().lower()
        if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
            errors.append(f"invalid sha256 on manifest line {{lineno}}")
            continue
        if not _is_safe_relpath(rel):
            errors.append(f"unsafe path on manifest line {{lineno}}: {{rel}}")
            continue
        if rel in entries:
            errors.append(f"duplicate manifest entry: {{rel}}")
            continue
        entries[rel] = expected
    if not entries:
        errors.append("manifest is empty")
    return entries, errors


def _verify_receipt_obj(receipt: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(receipt, dict):
        return ["receipt.json must contain a JSON object"]
    if receipt.get("schema_version") != SCHEMA_VERSION:
        errors.append(
            f"schema_version mismatch: expected {{SCHEMA_VERSION!r}}, "
            f"got {{receipt.get('schema_version')!r}}"
        )
    missing = [field for field in REQUIRED_FIELDS if field not in receipt]
    if missing:
        errors.append(f"missing required receipt fields: {{', '.join(missing)}}")
        return errors

    try:
        computed_in = _sha256_canonical(receipt["inputs"])
        if not hmac.compare_digest(computed_in, str(receipt["input_sha256"])):
            errors.append("input_sha256 mismatch")
    except (TypeError, ValueError) as exc:
        errors.append(f"input_sha256 error: {{exc}}")

    try:
        computed_out = _sha256_canonical(receipt["outputs"])
        if not hmac.compare_digest(computed_out, str(receipt["output_sha256"])):
            errors.append("output_sha256 mismatch")
    except (TypeError, ValueError) as exc:
        errors.append(f"output_sha256 error: {{exc}}")

    try:
        unsigned = {{k: v for k, v in receipt.items() if k != "receipt_sha256"}}
        computed_receipt = _sha256_canonical(unsigned)
        if not hmac.compare_digest(computed_receipt, str(receipt["receipt_sha256"])):
            errors.append("receipt_sha256 mismatch")
    except (TypeError, ValueError) as exc:
        errors.append(f"receipt_sha256 error: {{exc}}")

    return errors


def main() -> int:
    bundle_dir = Path(__file__).resolve().parent
    manifest_path = bundle_dir / MANIFEST_FILENAME
    errors: list[str] = []
    files_checked = 0

    if manifest_path.is_symlink() or not manifest_path.is_file():
        print(f"FAIL: missing or symlinked {{MANIFEST_FILENAME}}", file=sys.stderr)
        return 1

    try:
        entries, manifest_errors = _parse_manifest(manifest_path)
        errors.extend(manifest_errors)
    except (OSError, UnicodeDecodeError) as exc:
        print(f"FAIL: could not read {{MANIFEST_FILENAME}}: {{exc}}", file=sys.stderr)
        return 1

    for req in REQUIRED_BUNDLE_FILES:
        if req not in entries:
            errors.append(f"required file missing from manifest: {{req}}")

    expected_names = set(entries) | {{MANIFEST_FILENAME}}
    for child in sorted(bundle_dir.rglob("*")):
        rel_child = child.relative_to(bundle_dir).as_posix()
        if child.is_symlink():
            errors.append(f"symlink not permitted in bundle: {{rel_child}}")
            continue
        if child.is_dir():
            errors.append(f"unexpected directory in bundle: {{rel_child}}")
            continue
        if rel_child not in expected_names:
            errors.append(f"unexpected unhashed file in bundle: {{rel_child}}")

    for rel, expected in sorted(entries.items()):
        target = bundle_dir / rel
        if target.is_symlink():
            errors.append(f"symlink not permitted: {{rel}}")
            continue
        try:
            resolved = target.resolve(strict=True)
        except OSError:
            errors.append(f"missing file: {{rel}}")
            continue
        if not resolved.is_relative_to(bundle_dir) or not target.is_file():
            errors.append(f"invalid or escaped file path: {{rel}}")
            continue
        try:
            actual = _sha256_file(target)
        except OSError as exc:
            errors.append(f"unreadable file {{rel}}: {{exc}}")
            continue
        files_checked += 1
        if not hmac.compare_digest(actual, expected):
            errors.append(f"checksum mismatch: {{rel}}")

    receipt_path = bundle_dir / "receipt.json"
    receipt: Any = None
    if receipt_path.is_symlink() or not receipt_path.is_file():
        errors.append("missing file: receipt.json")
    else:
        try:
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            errors.append(f"invalid receipt.json: {{exc}}")
        else:
            errors.extend(_verify_receipt_obj(receipt))

    raw_path = bundle_dir / "raw_payload.json"
    if "raw_payload.json" in entries and raw_path.is_file() and not raw_path.is_symlink() and isinstance(receipt, dict):
        try:
            raw_obj = json.loads(raw_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            errors.append(f"invalid raw_payload.json: {{exc}}")
        else:
            if isinstance(raw_obj, dict) and "empirical_receipt" in raw_obj:
                try:
                    if not hmac.compare_digest(
                        _canonical_json(raw_obj["empirical_receipt"]),
                        _canonical_json(receipt),
                    ):
                        errors.append("raw_payload.json empirical_receipt mismatch with receipt.json")
                except (TypeError, ValueError) as exc:
                    errors.append(f"raw_payload.json canonicalization error: {{exc}}")

    controls_passed = True
    if isinstance(receipt, dict) and isinstance(receipt.get("negative_controls"), list):
        controls_passed = all(
            not (isinstance(c, dict) and c.get("passed") is False)
            for c in receipt["negative_controls"]
        )

    if errors:
        result = {{
            "verified": False,
            "controls_passed": controls_passed,
            "files_checked": files_checked,
            "errors": errors,
        }}
        if "--json" in sys.argv[1:]:
            print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
        else:
            print("FAIL: reproducibility bundle verification failed", file=sys.stderr)
            for err in errors:
                print(f"  - {{err}}", file=sys.stderr)
        return 1

    result = {{
        "verified": True,
        "controls_passed": controls_passed,
        "files_checked": files_checked,
        "errors": [],
    }}
    if "--json" in sys.argv[1:]:
        print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    else:
        suffix = "" if controls_passed else " (note: negative controls recorded failure)"
        print(f"OK: verified {{files_checked}} files and receipt hashes{{suffix}}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _is_safe_relpath(name: str) -> bool:
    if not name or name.startswith(("/", "\\")):
        return False
    parts = Path(name).parts
    if not parts or any(part in ("", ".", "..") for part in parts):
        return False
    return not Path(name).is_absolute()


def _md_cell(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "yes" if value else "no"
    text = str(value).replace("\r", " ").replace("\n", " ").replace("|", "\\|")
    return text.strip() or "—"


def _controls_passed(receipt: dict[str, Any]) -> bool:
    controls = receipt.get("negative_controls")
    if not isinstance(controls, list):
        return True
    return all(
        not (isinstance(item, dict) and item.get("passed") is False)
        for item in controls
    )


def _safe_replay_argv(receipt: dict[str, Any]) -> list[str]:
    """Construct a shell-safe argv strictly from structured receipt fields."""
    endpoint_id = str(receipt.get("endpoint_id") or "").replace("\r", "").replace("\n", "").strip()
    argv = ["toorus", "call", endpoint_id]
    inputs = receipt.get("inputs")
    if isinstance(inputs, dict) and inputs:
        argv.extend(["--json", canonical_json(inputs)])
    return argv


def _safe_fence(text: str) -> str:
    """Return a backtick fence strictly longer than any backtick run in text."""
    longest = 0
    current = 0
    for ch in text:
        if ch == "`":
            current += 1
            longest = max(longest, current)
        else:
            current = 0
    return "`" * max(3, longest + 1)


def _render_commands_sh(receipt: dict[str, Any], base_url: str = "") -> str:
    safe_argv = _safe_replay_argv(receipt)
    safe_exec_cmd = " ".join(shlex.quote(arg) for arg in safe_argv)

    raw_replay = receipt.get("replay_command")
    if isinstance(raw_replay, str) and raw_replay.strip():
        display_replay = " ".join(raw_replay.replace("\r", " ").replace("\n", " ").split())
    else:
        display_replay = safe_exec_cmd

    clean_base = base_url.replace("\r", "").replace("\n", "").strip()

    lines = [
        "#!/bin/sh",
        "set -eu",
        "",
        'BUNDLE_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)',
        'cd "$BUNDLE_DIR"',
        "",
    ]
    if clean_base:
        lines.append(f"export TOORUS_URL=${{TOORUS_URL:-{shlex.quote(clean_base)}}}")
        lines.append("")
    lines.extend(
        [
            "python3 -I verify.py",
            "",
            'if [ "${TOORUS_REPLAY:-0}" = "1" ]; then',
            f"  {safe_exec_cmd}",
            "else",
            f"  printf 'Replay command: %s\\n' {shlex.quote(display_replay)}",
            "  printf 'Set TOORUS_REPLAY=1 to execute structured live replay.\\n'",
            "fi",
            "",
        ]
    )
    return "\n".join(lines)


def _render_report_md(
    receipt: dict[str, Any],
    receipt_check: dict[str, Any],
    *,
    base_url: str = "",
) -> str:
    endpoint_id = _md_cell(receipt.get("endpoint_id"))
    created_at = _md_cell(receipt.get("created_at"))
    evidence_kind = _md_cell(receipt.get("evidence_kind"))
    claim_scope = _md_cell(receipt.get("claim_scope"))
    receipt_sha = _md_cell(receipt.get("receipt_sha256"))
    input_sha = _md_cell(receipt.get("input_sha256"))
    output_sha = _md_cell(receipt.get("output_sha256"))
    replay_cmd = str(
        receipt.get("replay_command")
        or " ".join(shlex.quote(arg) for arg in _safe_replay_argv(receipt))
    ).replace("\r", " ").replace("\n", " ").strip()
    fence = _safe_fence(replay_cmd)

    controls_ok = _controls_passed(receipt)
    if not receipt_check.get("verified"):
        status_label = "UNVERIFIED"
    elif not controls_ok:
        status_label = "INTEGRITY_OK (NEGATIVE CONTROLS FAILED)"
    else:
        status_label = "VERIFIED"
    boundary = receipt.get("claim_boundary")
    if isinstance(boundary, dict):
        boundary_verified = _md_cell(boundary.get("verified"))
        boundary_unverified = _md_cell(
            boundary.get("unverified") or boundary.get("unestablished")
        )
    elif isinstance(boundary, str):
        boundary_verified = _md_cell(boundary)
        boundary_unverified = "—"
    else:
        boundary_verified = "—"
        boundary_unverified = "—"

    lines = [
        f"# Reproducibility Bundle: {endpoint_id}",
        "",
        f"- **Status:** {status_label}",
        f"- **Endpoint:** `{endpoint_id}`",
        f"- **Created At (UTC):** `{created_at}`",
        f"- **Evidence Kind:** `{evidence_kind}`",
        f"- **Schema Version:** `{_md_cell(receipt.get('schema_version'))}`",
        f"- **Claim Scope:** {claim_scope}",
        f"- **receipt_sha256:** `{receipt_sha}`",
        f"- **input_sha256:** `{input_sha}`",
        f"- **output_sha256:** `{output_sha}`",
    ]
    if base_url.strip():
        lines.append(f"- **Base URL:** `{_md_cell(base_url.strip())}`")

    lines.extend(
        [
            "",
            "## Claim Boundary",
            "",
            f"- **Verified:** {boundary_verified}",
            f"- **Unverified / Unestablished:** {boundary_unverified}",
            "",
            "## Negative Controls",
            "",
        ]
    )

    controls = receipt.get("negative_controls")
    if isinstance(controls, list) and controls:
        lines.extend(
            [
                "| Control | Passed | Detail |",
                "| --- | --- | --- |",
            ]
        )
        for item in controls:
            if isinstance(item, dict):
                name = _md_cell(item.get("name") or item.get("check") or "control")
                passed = _md_cell(item.get("passed"))
                detail = _md_cell(item.get("detail") or item.get("reason") or item.get("summary"))
            else:
                name = _md_cell(item)
                passed = "—"
                detail = "—"
            lines.append(f"| {name} | {passed} | {detail} |")
    else:
        lines.append("No negative controls recorded.")

    lines.extend(["", "## Provider References", ""])
    provider_refs = receipt.get("provider_refs")
    if isinstance(provider_refs, list) and provider_refs:
        lines.extend(
            [
                "| Provider | URL | Reference |",
                "| --- | --- | --- |",
            ]
        )
        for ref in provider_refs:
            if isinstance(ref, dict):
                provider = _md_cell(ref.get("provider") or ref.get("name") or "—")
                url = _md_cell(ref.get("url") or ref.get("endpoint") or "—")
                extra = _md_cell(
                    ref.get("id")
                    or ref.get("version")
                    or ref.get("release")
                    or ref.get("citation")
                    or ref.get("note")
                )
            else:
                provider = _md_cell(ref)
                url = "—"
                extra = "—"
            lines.append(f"| {provider} | {url} | {extra} |")
    else:
        lines.append("No provider references recorded.")

    lines.extend(
        [
            "",
            "## Verification & Replay",
            "",
            "For untrusted bundles, verify with your installed `toorus bundle --verify <dir>` or `sha256sum -c checksums.sha256` before running embedded scripts.",
            "",
            "Verify bundle checksums and receipt integrity offline (isolated mode, zero dependencies):",
            "",
            "```sh",
            "python3 -I verify.py",
            "```",
            "",
            "Recorded replay command:",
            "",
            f"{fence}sh",
            replay_cmd,
            fence,
            "",
        ]
    )
    return "\n".join(lines)


def _write_text(path: Path, content: str, *, mode: int | None = None) -> None:
    if path.is_symlink():
        raise ValueError(f"Refusing to overwrite symlink: {path}")
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o644 if mode is None else mode)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)
    if mode is not None:
        os.chmod(path, mode)


def export_bundle(
    receipt: dict[str, Any],
    out_dir: str | Path,
    *,
    raw_payload: dict[str, Any] | None = None,
    base_url: str = "",
    allow_unverified: bool = False,
) -> dict[str, Any]:
    """Export a self-contained, tamper-evident reproducibility bundle directory."""
    receipt_check = verify_receipt(receipt)
    if not receipt_check["verified"] and not allow_unverified:
        failed = [
            check["name"]
            for check in receipt_check.get("checks", [])
            if not check.get("passed", False)
        ]
        detail = ", ".join(failed) if failed else "unknown verification failure"
        raise ValueError(
            f"Refusing to export unverified/tampered receipt ({detail}). "
            "Pass allow_unverified=True to override."
        )

    bundle_dir = Path(out_dir)
    bundle_dir.mkdir(parents=True, exist_ok=True)

    env_lock: dict[str, Any] = {
        "bundle_schema_version": BUNDLE_SCHEMA_VERSION,
        "schema_version": receipt.get("schema_version") or SCHEMA_VERSION,
        "toorus_version": TOORUS_VERSION,
        "exported_at": _utc_now_iso(),
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "platform": platform.platform(),
    }
    if base_url.strip():
        env_lock["base_url"] = base_url.strip()

    written_files: list[str] = []

    _write_text(bundle_dir / "receipt.json", canonical_json(receipt) + "\n")
    written_files.append("receipt.json")

    if raw_payload is not None:
        _write_text(bundle_dir / "raw_payload.json", canonical_json(raw_payload) + "\n")
        written_files.append("raw_payload.json")

    _write_text(
        bundle_dir / "commands.sh",
        _render_commands_sh(receipt, base_url=base_url),
        mode=0o755,
    )
    written_files.append("commands.sh")

    _write_text(bundle_dir / "env.lock.json", canonical_json(env_lock) + "\n")
    written_files.append("env.lock.json")

    _write_text(
        bundle_dir / "report.md",
        _render_report_md(receipt, receipt_check, base_url=base_url),
    )
    written_files.append("report.md")

    _write_text(bundle_dir / "verify.py", _STANDALONE_VERIFY_SCRIPT, mode=0o755)
    written_files.append("verify.py")

    manifest_lines = [
        f"{_sha256_file(bundle_dir / name)}  {name}" for name in sorted(written_files)
    ]
    manifest_path = bundle_dir / MANIFEST_FILENAME
    _write_text(manifest_path, "\n".join(manifest_lines) + "\n")

    return {
        "bundle_dir": str(bundle_dir.resolve()),
        "files": sorted([*written_files, MANIFEST_FILENAME]),
        "checksums_sha256": _sha256_file(manifest_path),
        "receipt_sha256": receipt.get("receipt_sha256"),
        "verified": receipt_check["verified"],
        "endpoint_id": receipt.get("endpoint_id"),
        "claim_scope": receipt.get("claim_scope"),
        "schema_version": receipt.get("schema_version"),
    }


def _parse_manifest(manifest_path: Path) -> tuple[dict[str, str], list[dict[str, str]]]:
    entries: dict[str, str] = {}
    errors: list[dict[str, str]] = []
    raw = manifest_path.read_text(encoding="utf-8")
    if "\r" in raw:
        errors.append({"file": MANIFEST_FILENAME, "error": "manifest must use LF line endings only"})
        return entries, errors
    for lineno, line in enumerate(raw.split("\n"), start=1):
        if not line:
            continue
        if "  " not in line:
            errors.append(
                {
                    "file": MANIFEST_FILENAME,
                    "error": f"malformed line {lineno}",
                }
            )
            continue
        expected, rel = line.split("  ", 1)
        expected = expected.strip().lower()
        if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
            errors.append(
                {
                    "file": MANIFEST_FILENAME,
                    "error": f"invalid sha256 on line {lineno}",
                }
            )
            continue
        if not _is_safe_relpath(rel):
            errors.append(
                {
                    "file": MANIFEST_FILENAME,
                    "error": f"unsafe path on line {lineno}: {rel}",
                }
            )
            continue
        if rel in entries:
            errors.append(
                {
                    "file": MANIFEST_FILENAME,
                    "error": f"duplicate entry: {rel}",
                }
            )
            continue
        entries[rel] = expected
    if not entries:
        errors.append({"file": MANIFEST_FILENAME, "error": "manifest is empty"})
    return entries, errors


def verify_bundle(bundle_dir: str | Path) -> dict[str, Any]:
    """Verify checksums.sha256 and receipt integrity for an exported bundle directory."""
    root = Path(bundle_dir)
    missing: list[str] = []
    mismatches: list[dict[str, str]] = []
    files_checked = 0
    receipt_check: dict[str, Any] | None = None
    controls_passed = True

    if root.is_symlink() or not root.is_dir():
        return {
            "verified": False,
            "controls_passed": False,
            "files_checked": 0,
            "mismatches": [],
            "missing": [MANIFEST_FILENAME, *REQUIRED_BUNDLE_FILES],
            "receipt_check": None,
        }

    resolved_root = root.resolve()
    manifest_path = root / MANIFEST_FILENAME
    manifest_ok = True
    entries: dict[str, str] = {}

    if manifest_path.is_symlink():
        manifest_ok = False
        mismatches.append({"file": MANIFEST_FILENAME, "error": "symlink not permitted"})
    elif not manifest_path.is_file():
        missing.append(MANIFEST_FILENAME)
        manifest_ok = False
    else:
        try:
            entries, manifest_errors = _parse_manifest(manifest_path)
            if manifest_errors:
                manifest_ok = False
                mismatches.extend(manifest_errors)
        except (OSError, UnicodeDecodeError) as exc:
            manifest_ok = False
            mismatches.append({"file": MANIFEST_FILENAME, "error": str(exc)})

    for req in REQUIRED_BUNDLE_FILES:
        if req not in entries and manifest_path.is_file() and not manifest_path.is_symlink():
            manifest_ok = False
            missing.append(req)

    # Reject any unexpected/unhashed files, directories, or symlinks inside the bundle.
    expected_names = set(entries) | {MANIFEST_FILENAME}
    for child in sorted(root.rglob("*")):
        rel_child = child.relative_to(root).as_posix()
        if child.is_symlink():
            mismatches.append({"file": rel_child, "error": "symlink not permitted in bundle"})
            continue
        if child.is_dir():
            mismatches.append({"file": rel_child, "error": "unexpected directory in bundle"})
            continue
        if rel_child not in expected_names:
            mismatches.append({"file": rel_child, "error": "unexpected unhashed file in bundle"})

    for rel, expected in sorted(entries.items()):
        target = root / rel
        if target.is_symlink():
            mismatches.append({"file": rel, "error": "symlink not permitted"})
            continue
        try:
            resolved_target = target.resolve(strict=True)
        except OSError:
            if rel not in missing:
                missing.append(rel)
            continue
        if not resolved_target.is_relative_to(resolved_root) or not target.is_file():
            mismatches.append({"file": rel, "error": "path escapes bundle directory"})
            continue
        try:
            actual = _sha256_file(target)
        except OSError as exc:
            mismatches.append({"file": rel, "error": str(exc)})
            continue
        files_checked += 1
        if not hmac.compare_digest(actual, expected):
            mismatches.append(
                {"file": rel, "expected": expected, "actual": actual}
            )

    receipt_path = root / "receipt.json"
    receipt_obj: Any = None
    if receipt_path.is_symlink() or not receipt_path.is_file():
        if "receipt.json" not in missing:
            missing.append("receipt.json")
    else:
        try:
            receipt_obj = json.loads(receipt_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            receipt_check = {
                "verified": False,
                "integrity_ok": False,
                "error": f"invalid receipt.json: {exc}",
            }
        else:
            receipt_check = verify_receipt(receipt_obj)
            if isinstance(receipt_obj, dict):
                controls_passed = _controls_passed(receipt_obj)

    raw_path = root / "raw_payload.json"
    if (
        "raw_payload.json" in entries
        and raw_path.is_file()
        and not raw_path.is_symlink()
        and isinstance(receipt_obj, dict)
    ):
        try:
            raw_obj = json.loads(raw_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            mismatches.append({"file": "raw_payload.json", "error": f"invalid JSON: {exc}"})
        else:
            if isinstance(raw_obj, dict) and "empirical_receipt" in raw_obj:
                try:
                    if not hmac.compare_digest(
                        canonical_json(raw_obj["empirical_receipt"]),
                        canonical_json(receipt_obj),
                    ):
                        mismatches.append(
                            {
                                "file": "raw_payload.json",
                                "error": "empirical_receipt does not match receipt.json",
                            }
                        )
                except (TypeError, ValueError) as exc:
                    mismatches.append({"file": "raw_payload.json", "error": str(exc)})

    verified = bool(
        manifest_ok
        and not missing
        and not mismatches
        and receipt_check is not None
        and receipt_check.get("verified") is True
    )

    return {
        "verified": verified,
        "controls_passed": controls_passed,
        "files_checked": files_checked,
        "mismatches": mismatches,
        "missing": missing,
        "receipt_check": receipt_check,
    }
