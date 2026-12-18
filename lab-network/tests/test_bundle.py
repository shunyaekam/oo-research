"""Offline tests for the standalone reproducibility bundle exporter and verifier."""

from __future__ import annotations

import ast
import copy
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine import cli
from engine.bundle import TOORUS_VERSION, export_bundle, verify_bundle
from engine.verify_receipt import SCHEMA_VERSION, build_receipt


def _sample_receipt() -> dict:
    return build_receipt(
        endpoint_id="astro.falsify.target",
        claim_scope="Archive falsification check against Gaia, WISE, and MAST",
        inputs={"ra": 150.0, "dec": 2.0, "radius_arcsec": 10.0},
        outputs={
            "falsification_verdict": "survived_archive_falsification",
            "checks_passed": 2,
        },
        provider_refs=[
            {
                "provider": "ESA Gaia Archive",
                "url": "https://gea.esac.esa.int/tap-server/tap/sync",
                "release": "dr3",
            },
            {
                "provider": "NASA/IPAC IRSA WISE",
                "url": "https://irsa.ipac.caltech.edu/TAP/sync",
            },
        ],
        negative_controls=[
            {
                "name": "gaia_astrometry_clean",
                "passed": True,
                "detail": "RUWE 1.02 <= 1.4",
            },
            {
                "name": "wise_mid_ir_excess",
                "passed": True,
                "detail": "No mid-IR excess detected",
            },
        ],
        evidence_kind="archive",
        replay_command="toorus call astro.falsify.target --data '{\"ra\":150.0,\"dec\":2.0}'",
        created_at="2026-12-18T12:00:00Z",
    )


def test_export_creates_required_files_and_metadata(tmp_path):
    receipt = _sample_receipt()
    out_dir = tmp_path / "bundle"
    meta = export_bundle(
        receipt,
        out_dir,
        base_url="https://api.research.shunyaekam.com",
    )

    expected_files = {
        "receipt.json",
        "commands.sh",
        "env.lock.json",
        "report.md",
        "verify.py",
        "checksums.sha256",
    }
    actual_files = {p.name for p in out_dir.iterdir()}
    assert actual_files == expected_files
    assert set(meta["files"]) == expected_files
    assert meta["verified"] is True
    assert meta["receipt_sha256"] == receipt["receipt_sha256"]

    # commands.sh is executable POSIX sh containing replay_command and python3 verify.py
    cmd_path = out_dir / "commands.sh"
    mode = stat.S_IMODE(cmd_path.stat().st_mode)
    assert mode == 0o755
    cmd_text = cmd_path.read_text(encoding="utf-8")
    assert cmd_text.startswith("#!/bin/sh\n")
    assert "python3 -I verify.py" in cmd_text
    assert "toorus call astro.falsify.target" in cmd_text
    assert "https://api.research.shunyaekam.com" in cmd_text

    # env.lock.json contains runtime and version metadata
    env_lock = json.loads((out_dir / "env.lock.json").read_text(encoding="utf-8"))
    assert env_lock["schema_version"] == SCHEMA_VERSION
    assert env_lock["toorus_version"] == TOORUS_VERSION == "0.3.0"
    assert env_lock["python_version"]
    assert env_lock["platform"]
    assert env_lock["exported_at"].endswith("Z")

    # report.md contains required sections and content
    report = (out_dir / "report.md").read_text(encoding="utf-8")
    assert "astro.falsify.target" in report
    assert "2026-12-18T12:00:00Z" in report
    assert receipt["receipt_sha256"] in report
    assert "Claim Boundary" in report
    assert receipt["claim_boundary"]["verified"] in report
    assert receipt["claim_boundary"]["unestablished"] in report
    assert "gaia_astrometry_clean" in report
    assert "ESA Gaia Archive" in report

    # verify.py uses strictly stdlib imports (zero toorus/engine imports)
    tree = ast.parse((out_dir / "verify.py").read_text(encoding="utf-8"))
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module.split(".")[0])
    assert imports <= sys.stdlib_module_names
    assert "toorus" not in imports
    assert "engine" not in imports

    # Export with raw_payload creates raw_payload.json and includes it in checksums
    out_raw = tmp_path / "bundle_with_raw"
    raw = {"verdict": "survived_archive_falsification", "raw_rows": [1, 2, 3]}
    export_bundle(receipt, out_raw, raw_payload=raw)
    assert (out_raw / "raw_payload.json").is_file()
    assert json.loads((out_raw / "raw_payload.json").read_text(encoding="utf-8")) == raw
    manifest = (out_raw / "checksums.sha256").read_text(encoding="utf-8")
    assert "raw_payload.json" in manifest


def test_export_refuses_tampered_receipt_unless_allowed(tmp_path):
    tampered = copy.deepcopy(_sample_receipt())
    tampered["outputs"]["checks_passed"] = 999

    out_refused = tmp_path / "refused"
    with pytest.raises(ValueError, match="unverified/tampered"):
        export_bundle(tampered, out_refused)
    assert not out_refused.exists()

    out_allowed = tmp_path / "allowed"
    meta = export_bundle(tampered, out_allowed, allow_unverified=True)
    assert meta["verified"] is False
    assert (out_allowed / "receipt.json").is_file()
    assert verify_bundle(out_allowed)["verified"] is False


def test_verify_bundle_and_standalone_verify_py_pass(tmp_path):
    out_dir = tmp_path / "bundle"
    export_bundle(_sample_receipt(), out_dir)

    result = verify_bundle(out_dir)
    assert result["verified"] is True
    assert result["files_checked"] == 5
    assert result["mismatches"] == []
    assert result["missing"] == []
    assert result["receipt_check"]["verified"] is True

    # Run standalone verify.py completely isolated from repo PYTHONPATH
    clean_env = {"PATH": os.environ.get("PATH", "")}
    proc = subprocess.run(
        [sys.executable, "verify.py"],
        cwd=out_dir,
        env=clean_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "OK:" in proc.stdout

    # commands.sh is valid POSIX sh and passes offline (does not trigger live replay)
    sh_proc = subprocess.run(
        ["sh", "commands.sh"],
        cwd=out_dir,
        env=clean_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert sh_proc.returncode == 0, sh_proc.stderr
    assert "OK:" in sh_proc.stdout
    assert "TOORUS_REPLAY=1" in sh_proc.stdout


@pytest.mark.parametrize("target_file", ["report.md", "receipt.json"])
def test_single_byte_tamper_fails_both_verifiers(tmp_path, target_file):
    out_dir = tmp_path / f"bundle_{target_file}"
    export_bundle(_sample_receipt(), out_dir)

    victim = out_dir / target_file
    data = bytearray(victim.read_bytes())
    # Flip 1 byte in the middle of the file
    idx = len(data) // 2
    data[idx] ^= 0x01
    victim.write_bytes(bytes(data))

    res = verify_bundle(out_dir)
    assert res["verified"] is False
    assert any(m.get("file") == target_file for m in res["mismatches"])

    clean_env = {"PATH": os.environ.get("PATH", "")}
    proc = subprocess.run(
        [sys.executable, "verify.py"],
        cwd=out_dir,
        env=clean_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 1


def test_rehashed_manifest_still_catches_tampered_receipt(tmp_path):
    import hashlib

    out_dir = tmp_path / "bundle_rehashed"
    export_bundle(_sample_receipt(), out_dir)

    receipt_path = out_dir / "receipt.json"
    tampered = json.loads(receipt_path.read_text(encoding="utf-8"))
    tampered["outputs"]["checks_passed"] = 999
    receipt_path.write_text(json.dumps(tampered) + "\n", encoding="utf-8")

    # Even if attacker recomputes checksums.sha256, receipt_sha256/output_sha256 catch it
    manifest_lines = []
    for name in sorted(
        p.name for p in out_dir.iterdir() if p.name != "checksums.sha256"
    ):
        digest = hashlib.sha256((out_dir / name).read_bytes()).hexdigest()
        manifest_lines.append(f"{digest}  {name}")
    (out_dir / "checksums.sha256").write_text(
        "\n".join(manifest_lines) + "\n", encoding="utf-8"
    )

    res = verify_bundle(out_dir)
    assert res["verified"] is False
    assert res["mismatches"] == []
    assert res["receipt_check"]["verified"] is False

    clean_env = {"PATH": os.environ.get("PATH", "")}
    proc = subprocess.run(
        [sys.executable, "verify.py"],
        cwd=out_dir,
        env=clean_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 1
    assert "output_sha256 mismatch" in proc.stderr
    assert "receipt_sha256 mismatch" in proc.stderr


def test_cli_bundle_export_and_verify_end_to_end(tmp_path, capsys):
    receipt = _sample_receipt()
    receipt_file = tmp_path / "receipt.json"
    receipt_file.write_text(json.dumps(receipt), encoding="utf-8")
    out_dir = tmp_path / "my-bundle"

    assert cli.is_platform_command(["bundle", str(receipt_file)]) is True
    assert cli.is_platform_command(["--json", "bundle", "--verify", str(out_dir)]) is True

    # Export with --json
    rc_export = cli.main(["--json", "bundle", str(receipt_file), "--out", str(out_dir)])
    assert rc_export == 0
    export_out = json.loads(capsys.readouterr().out)
    assert export_out["verified"] is True
    assert Path(export_out["bundle_dir"]) == out_dir.resolve()
    assert (out_dir / "checksums.sha256").is_file()

    # Verify valid bundle (flag before path)
    rc_verify = cli.main(["--json", "bundle", "--verify", str(out_dir)])
    assert rc_verify == 0
    verify_out = json.loads(capsys.readouterr().out)
    assert verify_out["verified"] is True
    assert verify_out["files_checked"] == 5

    # Wrapped empirical_receipt payload writes raw_payload.json
    wrapped_file = tmp_path / "wrapped.json"
    wrapped_file.write_text(
        json.dumps({"verdict": "ok", "empirical_receipt": receipt}), encoding="utf-8"
    )
    wrapped_out = tmp_path / "wrapped-bundle"
    assert cli.main(["bundle", str(wrapped_file), "--out", str(wrapped_out)]) == 0
    _ = capsys.readouterr()
    assert (wrapped_out / "raw_payload.json").is_file()

    # Tamper report.md -> CLI --verify exits 1
    report_path = out_dir / "report.md"
    report_path.write_text(
        report_path.read_text(encoding="utf-8") + " ", encoding="utf-8"
    )
    rc_tampered = cli.main(["--json", "bundle", "--verify", str(out_dir)])
    assert rc_tampered == 1
    tampered_out = json.loads(capsys.readouterr().out)
    assert tampered_out["verified"] is False
    assert any(m.get("file") == "report.md" for m in tampered_out["mismatches"])


def test_redteam_c01_c02_m01_m02_bundle_hardening(tmp_path):
    """C-01 shell injection, C-02 sys.path[0] hijack, M-01 failed controls, M-02 symlinks/raw_payload."""
    import hashlib

    from engine.verify_receipt import canonical_json

    # C-01: crafted replay_command with newline breakout must NEVER execute under `sh commands.sh`.
    evil = _sample_receipt()
    evil["replay_command"] = "true\nfi\ntouch pwned.marker\nif true; then\n  true"
    evil["negative_controls"] = [
        {"name": "bright_neighbor_check", "passed": False, "detail": "Contaminated by 8.2 mag star"}
    ]
    unsigned = {k: v for k, v in evil.items() if k != "receipt_sha256"}
    evil["receipt_sha256"] = hashlib.sha256(
        canonical_json(unsigned).encode("utf-8")
    ).hexdigest()

    bundle_dir = tmp_path / "hardened-bundle"
    export_bundle(evil, bundle_dir, raw_payload={"empirical_receipt": evil})
    report_text = (bundle_dir / "report.md").read_text(encoding="utf-8")
    assert "INTEGRITY_OK (NEGATIVE CONTROLS FAILED)" in report_text

    res = verify_bundle(bundle_dir)
    assert res["verified"] is True
    assert res["controls_passed"] is False

    sh_proc = subprocess.run(
        ["sh", "commands.sh"],
        cwd=bundle_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    assert sh_proc.returncode == 0, sh_proc.stderr
    assert not (bundle_dir / "pwned.marker").exists()

    # C-02: dropping unhashed hashlib.py must fail verify_bundle AND never run via `sh commands.sh` (`python3 -I`).
    hijack = bundle_dir / "hashlib.py"
    hijack.write_text('print("HIJACKED_HASHLIB"); raise SystemExit(0)\n', encoding="utf-8")
    assert verify_bundle(bundle_dir)["verified"] is False
    hijack_proc = subprocess.run(
        ["sh", "commands.sh"],
        cwd=bundle_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    assert hijack_proc.returncode == 1
    assert "HIJACKED_HASHLIB" not in hijack_proc.stdout
    hijack.unlink()
    assert verify_bundle(bundle_dir)["verified"] is True

    # M-02: symlink replacement fails verification even if target content matches hash.
    outside = tmp_path / "outside_report.md"
    outside.write_text(report_text, encoding="utf-8")
    (bundle_dir / "report.md").unlink()
    (bundle_dir / "report.md").symlink_to(outside)
    assert verify_bundle(bundle_dir)["verified"] is False
