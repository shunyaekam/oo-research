#!/usr/bin/env python3
"""Validate all TOORUS 0.3.0 launch-kit manifests, package metadata, and cross-references."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover
    tomllib = None

DIST_DIR = Path(__file__).resolve().parent
TOORUS_DIR = DIST_DIR.parent
EXPECTED_VERSION = "0.3.0"
CANONICAL_HOST = "toorus.shunyaekam.com"
CANONICAL_BASE = f"https://{CANONICAL_HOST}"
CANONICAL_MCP = f"{CANONICAL_BASE}/mcp"
LEGACY_HOSTS = ("api.research.shunyaekam.com", "research.shunyaekam.com")
EXPECTED_ENDPOINTS = 1642
EXPECTED_FREE_REST = 1473

MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def _load_yaml_minimal(text: str) -> dict[str, Any]:
    """Parse YAML via PyYAML if installed, else verify basic key structure."""
    try:
        import yaml  # type: ignore[import-untyped]
    except ImportError:
        # Fallback parser for basic top-level scalars when PyYAML isn't installed.
        data: dict[str, Any] = {}
        for line in text.splitlines():
            if not line or line.startswith((" ", "#", "\t")):
                continue
            if ":" in line:
                k, v = line.split(":", 1)
                data[k.strip()] = v.strip().strip('"').strip("'")
        return data
    loaded = yaml.safe_load(text)
    if not isinstance(loaded, dict):
        raise TypeError("smithery.yaml root must be a YAML mapping")
    return loaded


def _load_toml(path: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    if tomllib is not None:
        return tomllib.loads(raw)
    # Fallback regex check on Python <3.11.
    version_match = re.search(r'^version\s*=\s*"([^"]+)"', raw, re.MULTILINE)
    name_match = re.search(r'^name\s*=\s*"([^"]+)"', raw, re.MULTILINE)
    deps_match = re.search(r"dependencies\s*=\s*\[(.*?)\]", raw, re.DOTALL)
    return {
        "project": {
            "name": name_match.group(1) if name_match else "",
            "version": version_match.group(1) if version_match else "",
            "dependencies": [deps_match.group(1).strip()] if deps_match else [],
        }
    }


def _check_no_legacy_hosts(label: str, text: str, errors: list[str]) -> None:
    for host in LEGACY_HOSTS:
        if host in text:
            errors.append(f"{label}: contains legacy host {host!r} (expected {CANONICAL_HOST!r})")


def _check_md_links(path: Path, errors: list[str]) -> int:
    text = path.read_text(encoding="utf-8")
    checked = 0
    for target in MD_LINK_RE.findall(text):
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        rel = target.split("#", 1)[0].strip()
        if not rel:
            continue
        resolved = (path.parent / rel).resolve()
        checked += 1
        if not resolved.exists():
            errors.append(f"{path.name}: broken relative link {target!r}")
    return checked


def main() -> int:
    errors: list[str] = []
    checks: list[str] = []

    # 1. toorus/server.json
    server_json_path = TOORUS_DIR / "server.json"
    server_raw = server_json_path.read_text(encoding="utf-8")
    server = json.loads(server_raw)
    if server.get("version") != EXPECTED_VERSION:
        errors.append(f"server.json: version {server.get('version')!r} != {EXPECTED_VERSION!r}")
    if server.get("websiteUrl") != CANONICAL_BASE:
        errors.append(f"server.json: websiteUrl {server.get('websiteUrl')!r} != {CANONICAL_BASE!r}")
    pkgs = {p.get("registryType"): p for p in server.get("packages", [])}
    if pkgs.get("pypi", {}).get("identifier") != "toorus":
        errors.append("server.json: missing pypi package 'toorus'")
    if pkgs.get("npm", {}).get("identifier") != "@toorus/mcp":
        errors.append("server.json: missing npm package '@toorus/mcp'")
    if pkgs.get("pypi", {}).get("version") != EXPECTED_VERSION:
        errors.append("server.json: pypi package version mismatch")
    if pkgs.get("npm", {}).get("version") != EXPECTED_VERSION:
        errors.append("server.json: npm package version mismatch")
    remotes = server.get("remotes", [])
    if not remotes or remotes[0].get("url") != CANONICAL_MCP:
        errors.append(f"server.json: remote[0].url must be {CANONICAL_MCP!r}")
    _check_no_legacy_hosts("server.json", server_raw, errors)
    checks.append("server.json")

    # 2. toorus/pkg-pypi/pyproject.toml
    pyproject_path = TOORUS_DIR / "pkg-pypi" / "pyproject.toml"
    pyproject_raw = pyproject_path.read_text(encoding="utf-8")
    pyproject = _load_toml(pyproject_path)
    proj = pyproject.get("project", {})
    if proj.get("name") != "toorus":
        errors.append(f"pyproject.toml: name {proj.get('name')!r} != 'toorus'")
    if proj.get("version") != EXPECTED_VERSION:
        errors.append(f"pyproject.toml: version {proj.get('version')!r} != {EXPECTED_VERSION!r}")
    if not (TOORUS_DIR / "pkg-pypi" / "src" / "toorus_cli" / "cli.py").is_file():
        errors.append("pkg-pypi: missing src/toorus_cli/cli.py")
    if not (TOORUS_DIR / "pkg-pypi" / "src" / "toorus_cli" / "mcp_bridge.py").is_file():
        errors.append("pkg-pypi: missing src/toorus_cli/mcp_bridge.py")
    _check_no_legacy_hosts("pkg-pypi/pyproject.toml", pyproject_raw, errors)
    checks.append("pkg-pypi/pyproject.toml")

    # 3. toorus/pkg-npm/package.json
    pkg_json_path = TOORUS_DIR / "pkg-npm" / "package.json"
    pkg_json_raw = pkg_json_path.read_text(encoding="utf-8")
    pkg_json = json.loads(pkg_json_raw)
    if pkg_json.get("name") != "@toorus/mcp":
        errors.append(f"package.json: name {pkg_json.get('name')!r} != '@toorus/mcp'")
    if pkg_json.get("version") != EXPECTED_VERSION:
        errors.append(f"package.json: version {pkg_json.get('version')!r} != {EXPECTED_VERSION!r}")
    if pkg_json.get("dependencies"):
        errors.append(f"package.json: expected zero runtime dependencies, got {pkg_json['dependencies']}")
    if not (TOORUS_DIR / "pkg-npm" / "bin" / "toorus-mcp.mjs").is_file():
        errors.append("pkg-npm: missing bin/toorus-mcp.mjs")
    _check_no_legacy_hosts("pkg-npm/package.json", pkg_json_raw, errors)
    checks.append("pkg-npm/package.json")

    # 4. Distribution JSON manifests
    for fname in ("glama.json", "clawhub.json", "skills_sh.json", "a2a_card_submission.json"):
        path = DIST_DIR / fname
        raw = path.read_text(encoding="utf-8")
        obj = json.loads(raw)
        ver = obj.get("version") or obj.get("agent", {}).get("version")
        if ver != EXPECTED_VERSION:
            errors.append(f"{fname}: version {ver!r} != {EXPECTED_VERSION!r}")
        if CANONICAL_MCP not in raw:
            errors.append(f"{fname}: missing canonical MCP URL {CANONICAL_MCP!r}")
        if str(EXPECTED_ENDPOINTS) not in raw:
            errors.append(f"{fname}: missing endpoint count {EXPECTED_ENDPOINTS}")
        if str(EXPECTED_FREE_REST) not in raw:
            errors.append(f"{fname}: missing free REST count {EXPECTED_FREE_REST}")
        _check_no_legacy_hosts(fname, raw, errors)
        # Check referenced local entry point files.
        for key in ("entryPoint", "skillFile"):
            if key in obj and not (DIST_DIR / obj[key]).is_file():
                errors.append(f"{fname}: missing referenced file {obj[key]!r}")
        checks.append(fname)

    # 5. smithery.yaml
    smithery_path = DIST_DIR / "smithery.yaml"
    smithery_raw = smithery_path.read_text(encoding="utf-8")
    smithery = _load_yaml_minimal(smithery_raw)
    if str(smithery.get("version")) != EXPECTED_VERSION:
        errors.append(f"smithery.yaml: version {smithery.get('version')!r} != {EXPECTED_VERSION!r}")
    if CANONICAL_MCP not in smithery_raw:
        errors.append(f"smithery.yaml: missing canonical MCP URL {CANONICAL_MCP!r}")
    if str(EXPECTED_ENDPOINTS) not in smithery_raw or str(EXPECTED_FREE_REST) not in smithery_raw:
        errors.append("smithery.yaml: missing expected endpoint counts (1642 / 1473)")
    _check_no_legacy_hosts("smithery.yaml", smithery_raw, errors)
    checks.append("smithery.yaml")

    # 6. Markdown docs & relative links
    total_links = 0
    for md_name in ("README.md", "SKILL_SCIENTIST.md", "LAUNCH_PLAYBOOK.md"):
        md_path = DIST_DIR / md_name
        md_raw = md_path.read_text(encoding="utf-8")
        _check_no_legacy_hosts(md_name, md_raw, errors)
        if CANONICAL_BASE not in md_raw:
            errors.append(f"{md_name}: missing canonical URL {CANONICAL_BASE!r}")
        total_links += _check_md_links(md_path, errors)
        checks.append(md_name)

    if errors:
        print("FAIL: launch kit verification failed", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(
        f"OK: verified {len(checks)} artifacts ({', '.join(checks)}), "
        f"{total_links} relative links, version={EXPECTED_VERSION}, "
        f"base={CANONICAL_BASE}, tools={EXPECTED_ENDPOINTS}/{EXPECTED_FREE_REST}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
