"""TOORUS Competitor War-Room Radar.

Repeatable, zero-API-key, stdlib-only CLI that polls live public signals for
well-funded startups and open-source rivals in AI-for-Science and agent
infrastructure:

  - GitHub REST API: stars, forks, open issues, pushed_at, latest release
    (plus optional recent open issues via --with-issues)
  - PyPI JSON API: latest version, release date, license/summary, Python reqs
  - npm Registry API: latest version & release date (when configured)
  - Public discovery / product endpoints: HTTP status, final URL, latency

Outputs structured JSON (--json) and/or executive Markdown (--markdown),
optionally written to --out <path>.

Gracefully handles GitHub unauthenticated rate limits (60 req/hr/IP), timeouts,
and missing releases/packages. Set GITHUB_TOKEN or GH_TOKEN in the environment
to raise the GitHub rate limit to 5,000 req/hr if needed.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

USER_AGENT = "toorus-competitor-radar/1.0 (+https://github.com/toorus)"

TOORUS_BASELINE: dict[str, Any] = {
    "name": "TOORUS",
    "tools_catalog": "783+ unified tools",
    "live_hardware_custody": "Live $0 156q QPU custody",
    "spend_caps": "Hard micro-USD spend caps (enforced pre-execution)",
    "cryptographic_proof": "/r/<sha256> hosted tamper-evident execution receipts",
    "benchmark_score": "11/12 SciAct-Eval v2",
    "discoverability": "97% live ASO discoverability",
    "notes": (
        "Static TOORUS baseline supplied for head-to-head telemetry comparison; "
        "verify live counts before publishing external claims."
    ),
}


@dataclass(frozen=True)
class RepoTarget:
    slug: str
    label: str
    official: bool = True


@dataclass(frozen=True)
class CompetitorSpec:
    id: str
    name: str
    category: str
    funding_snapshot: str
    pricing_snapshot: str
    repos: tuple[RepoTarget, ...] = ()
    pypi_packages: tuple[str, ...] = ()
    npm_packages: tuple[str, ...] = ()
    github_orgs: tuple[str, ...] = ()
    endpoints: tuple[str, ...] = ()
    threat_note: str = ""


COMPETITORS: tuple[CompetitorSpec, ...] = (
    CompetitorSpec(
        id="tooluniverse",
        name="Harvard ToolUniverse",
        category="Open-Source Tool Ecosystem",
        funding_snapshot="Academic (Zitnik Lab, Harvard); Nature Methods Dec 7 2026",
        pricing_snapshot="Free / OSS (BYO LLM + upstream API keys)",
        repos=(RepoTarget("mims-harvard/ToolUniverse", "Core repo"),),
        pypi_packages=("tooluniverse",),
        endpoints=("https://aiscientist.tools",),
        threat_note="High academic prestige, massive tool catalog, native MCP/SMCP.",
    ),
    CompetitorSpec(
        id="biomni",
        name="Stanford Biomni",
        category="Open-Source Bio Agent",
        funding_snapshot="Academic (Leskovec Lab, Stanford); BiomniBench",
        pricing_snapshot="Free / OSS (hosted web app + local SDK)",
        repos=(RepoTarget("snap-stanford/Biomni", "Core repo"),),
        pypi_packages=("biomni",),
        endpoints=("https://biomni.stanford.edu",),
        threat_note="Strong biomedical benchmark mindshare (BiomniBench) & agent harness.",
    ),
    CompetitorSpec(
        id="clawbio_scienceclaw",
        name="ClawBio / ScienceClaw",
        category="OpenClaw / ClawHub Skill Ecosystem",
        funding_snapshot="OSS / Community (OpenClaw + ClawHub ecosystem)",
        pricing_snapshot="Free / OSS (local-first execution)",
        repos=(
            RepoTarget("ClawBio/ClawBio", "ClawBio skills"),
            RepoTarget("beita6969/ScienceClaw", "ScienceClaw (self-evolving)"),
            RepoTarget("Zaoqu-Liu/ScienceClaw", "ScienceClaw (multi-agent)"),
        ),
        pypi_packages=("clawbio",),
        npm_packages=("clawhub",),
        endpoints=("https://clawbio.ai", "https://clawhub.ai"),
        threat_note="Local-first SKILL.md distribution + commands.sh SHA-256 bundles.",
    ),
    CompetitorSpec(
        id="edison_futurehouse",
        name="Edison Scientific / FutureHouse",
        category="Funded AI Scientist (Commercial + Nonprofit)",
        funding_snapshot="$70M seed (Dec 2025, ~$250M val); FutureHouse spinout",
        pricing_snapshot="Kosmos high credit cost per run; PaperQA2 OSS",
        repos=(
            RepoTarget("Future-House/paper-qa", "PaperQA2"),
            RepoTarget("EdisonScientific/labbench2", "LABBench2"),
        ),
        pypi_packages=("paper-qa",),
        endpoints=("https://edisonscientific.com",),
        threat_note="Category-defining literature RAG, Kosmos world-model runs, LABBench2.",
    ),
    CompetitorSpec(
        id="ginkgo_cloud_lab",
        name="Ginkgo Cloud Labs / Nebula",
        category="Automated Wet-Lab + MCP",
        funding_snapshot="Public biotech (NYSE: DNA); Nebula foundry in Boston",
        pricing_snapshot="Itemized per-run quotes via EstiMate (human payment gate)",
        repos=(RepoTarget("ginkgobioworks/ginkgo-automation-cfps", "CFPS automation"),),
        endpoints=("https://cloud.ginkgo.bio",),
        threat_note="Physical wet-lab RAC fleet + EstiMate quoting + MCP connector.",
    ),
    CompetitorSpec(
        id="tamarind_bio",
        name="Tamarind Bio",
        category="Commercial Bio Compute + MCP",
        funding_snapshot="$13.6M Series A (Dimension Capital, YC)",
        pricing_snapshot="Free (10 jobs/mo, $10 agent credits); Academic; Premium/Ent custom",
        repos=(
            RepoTarget("Tamarind-Bio/tamarind-cli", "Official CLI"),
            RepoTarget("Tamarind-Bio/tamarind-custom-tools-template", "Custom tools template"),
        ),
        endpoints=("https://www.tamarind.bio",),
        threat_note="Managed GPU bio models (AlphaFold/RFdiffusion/Boltz) + official MCP.",
    ),
    CompetitorSpec(
        id="rowan_scientific",
        name="Rowan Scientific",
        category="Computational Chemistry PAYG + MCP",
        funding_snapshot="$2.1M pre-seed (Pillar VC, AI Grant)",
        pricing_snapshot="Credit-based (Free 20/wk, Team ~2,000/wk, Enterprise custom)",
        repos=(
            RepoTarget("rowansci/rowan-python", "Official Python SDK"),
            RepoTarget("k-yenko/rowan-mcp", "Community MCP server", official=False),
        ),
        pypi_packages=("rowan-python",),
        endpoints=("https://www.rowansci.com",),
        threat_note="Fast, UX-loved cloud comp chem API + 45-tool MCP wrapper.",
    ),
    CompetitorSpec(
        id="lila_periodic",
        name="Lila Sciences & Periodic Labs",
        category="Mega-Funded Autonomous Labs",
        funding_snapshot="Lila $550M+ ($350M Series A); Periodic $300M seed ($500M+ talks)",
        pricing_snapshot="Closed / proprietary / enterprise partnerships",
        endpoints=("https://www.lila.ai", "https://periodic.com"),
        threat_note="Massive capital moat, proprietary robotic wet/materials labs.",
    ),
    CompetitorSpec(
        id="ecl_strateos",
        name="Emerald Cloud Lab / Strateos",
        category="Cloud Wet-Lab Execution Rails",
        funding_snapshot="ECL private; Strateos ~$90M total ($56M Series B)",
        pricing_snapshot="Pay-per-run / instrument-time + consumables; enterprise SaaS",
        repos=(RepoTarget("strateos/transcriptic", "Strateos/Transcriptic CLI"),),
        endpoints=("https://www.emeraldcloudlab.com",),
        threat_note="Deep incumbent physical execution rails & CMU cloud-lab footprint.",
    ),
    CompetitorSpec(
        id="claude_conjectures",
        name="Anthropic Claude Conjectures",
        category="Ecosystem Wave / Grant Catalyst",
        funding_snapshot="Dec 17 2026: $100M wet-lab grant program (~$120k + $100k credits/project)",
        pricing_snapshot="Open catalog of ~270 conjectures; grants for academics/nonprofits",
        endpoints=("https://www.anthropic.com",),
        threat_note="Partner-or-compete wave: creates huge demand for verification & receipts.",
    ),
)


@dataclass
class HttpResult:
    ok: bool
    status: int | None
    data: Any = None
    final_url: str | None = None
    latency_ms: int | None = None
    error: str | None = None
    rate_limit_remaining: int | None = None
    rate_limit_reset: str | None = None


@dataclass
class RepoMetrics:
    slug: str
    label: str
    official: bool
    status: str
    stars: int | None = None
    forks: int | None = None
    open_issues: int | None = None
    watchers: int | None = None
    language: str | None = None
    license: str | None = None
    archived: bool | None = None
    pushed_at: str | None = None
    days_since_push: int | None = None
    latest_release: str | None = None
    latest_release_at: str | None = None
    days_since_release: int | None = None
    html_url: str | None = None
    description: str | None = None
    recent_open_issues: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None


@dataclass
class PyPIMetrics:
    package: str
    status: str
    latest_version: str | None = None
    release_date: str | None = None
    days_since_release: int | None = None
    requires_python: str | None = None
    license: str | None = None
    summary: str | None = None
    home_page: str | None = None
    recent_versions: list[str] = field(default_factory=list)
    error: str | None = None


@dataclass
class NpmMetrics:
    package: str
    status: str
    latest_version: str | None = None
    release_date: str | None = None
    days_since_release: int | None = None
    description: str | None = None
    error: str | None = None


@dataclass
class OrgMetrics:
    org: str
    status: str
    public_repos: int | None = None
    followers: int | None = None
    html_url: str | None = None
    error: str | None = None


@dataclass
class EndpointMetrics:
    url: str
    status: str
    http_status: int | None = None
    final_url: str | None = None
    latency_ms: int | None = None
    error: str | None = None


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    normalized = value.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _days_ago(value: str | None, now: datetime) -> int | None:
    dt = _parse_iso(value)
    if dt is None:
        return None
    return max(0, int((now - dt).total_seconds() // 86400))


def _iso_from_epoch(raw: str | None) -> str | None:
    if not raw or not raw.isdigit():
        return None
    return datetime.fromtimestamp(int(raw), tz=timezone.utc).isoformat()


def _github_headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": USER_AGENT,
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token.strip()}"
    return headers


def _http_get_json(url: str, headers: dict[str, str], timeout: float) -> HttpResult:
    req = urllib.request.Request(url, headers=headers, method="GET")
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            elapsed = int((time.monotonic() - t0) * 1000)
            rem_hdr = resp.headers.get("X-RateLimit-Remaining")
            reset_hdr = resp.headers.get("X-RateLimit-Reset")
            return HttpResult(
                ok=True,
                status=resp.status,
                data=json.loads(raw),
                final_url=resp.geturl(),
                latency_ms=elapsed,
                rate_limit_remaining=int(rem_hdr) if rem_hdr and rem_hdr.isdigit() else None,
                rate_limit_reset=_iso_from_epoch(reset_hdr),
            )
    except urllib.error.HTTPError as exc:
        elapsed = int((time.monotonic() - t0) * 1000)
        rem_hdr = exc.headers.get("X-RateLimit-Remaining") if exc.headers else None
        reset_hdr = exc.headers.get("X-RateLimit-Reset") if exc.headers else None
        msg = f"HTTP {exc.code}: {exc.reason}"
        try:
            body = exc.read().decode("utf-8", errors="replace")
            parsed = json.loads(body)
            if isinstance(parsed, dict) and parsed.get("message"):
                msg = f"HTTP {exc.code}: {parsed['message']}"
        except (OSError, ValueError, json.JSONDecodeError) as parse_exc:
            msg = f"{msg} (body unparsed: {type(parse_exc).__name__})"
        return HttpResult(
            ok=False,
            status=exc.code,
            final_url=url,
            latency_ms=elapsed,
            error=msg,
            rate_limit_remaining=int(rem_hdr) if rem_hdr and rem_hdr.isdigit() else None,
            rate_limit_reset=_iso_from_epoch(reset_hdr),
        )
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        elapsed = int((time.monotonic() - t0) * 1000)
        return HttpResult(ok=False, status=None, final_url=url, latency_ms=elapsed, error=str(exc))


def _probe_endpoint(url: str, timeout: float) -> EndpointMetrics:
    headers = {"User-Agent": USER_AGENT, "Accept": "text/html,application/json,*/*"}
    req = urllib.request.Request(url, headers=headers, method="HEAD")
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            elapsed = int((time.monotonic() - t0) * 1000)
            return EndpointMetrics(
                url=url,
                status="ok",
                http_status=resp.status,
                final_url=resp.geturl(),
                latency_ms=elapsed,
            )
    except urllib.error.HTTPError as exc:
        # Some hosts reject HEAD with 403/405; retry once with lightweight GET.
        if exc.code in (403, 405):
            get_req = urllib.request.Request(url, headers=headers, method="GET")
            try:
                with urllib.request.urlopen(get_req, timeout=timeout) as resp:
                    elapsed = int((time.monotonic() - t0) * 1000)
                    return EndpointMetrics(
                        url=url,
                        status="ok",
                        http_status=resp.status,
                        final_url=resp.geturl(),
                        latency_ms=elapsed,
                    )
            except urllib.error.HTTPError as get_exc:
                elapsed = int((time.monotonic() - t0) * 1000)
                return EndpointMetrics(
                    url=url,
                    status="http_error",
                    http_status=get_exc.code,
                    final_url=url,
                    latency_ms=elapsed,
                    error=f"HTTP {get_exc.code}: {get_exc.reason}",
                )
            except (urllib.error.URLError, TimeoutError, OSError) as get_exc:
                elapsed = int((time.monotonic() - t0) * 1000)
                return EndpointMetrics(
                    url=url, status="error", latency_ms=elapsed, error=str(get_exc)
                )
        elapsed = int((time.monotonic() - t0) * 1000)
        return EndpointMetrics(
            url=url,
            status="http_error",
            http_status=exc.code,
            final_url=url,
            latency_ms=elapsed,
            error=f"HTTP {exc.code}: {exc.reason}",
        )
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        elapsed = int((time.monotonic() - t0) * 1000)
        return EndpointMetrics(url=url, status="error", latency_ms=elapsed, error=str(exc))


def _fetch_repo(
    target: RepoTarget,
    *,
    timeout: float,
    with_releases: bool,
    with_issues: bool,
    now: datetime,
) -> tuple[RepoMetrics, dict[str, Any]]:
    headers = _github_headers()
    meta_url = f"https://api.github.com/repos/{target.slug}"
    res = _http_get_json(meta_url, headers, timeout)
    rl_info = {
        "remaining": res.rate_limit_remaining,
        "reset": res.rate_limit_reset,
    }
    if not res.ok or not isinstance(res.data, dict):
        status = "rate_limited" if res.status in (403, 429) and res.rate_limit_remaining == 0 else "error"
        if res.status == 404:
            status = "not_found"
        return (
            RepoMetrics(
                slug=target.slug,
                label=target.label,
                official=target.official,
                status=status,
                error=res.error,
            ),
            rl_info,
        )

    d = res.data
    license_obj = d.get("license")
    license_spdx = license_obj.get("spdx_id") if isinstance(license_obj, dict) else None
    pushed_at = d.get("pushed_at")
    metrics = RepoMetrics(
        slug=target.slug,
        label=target.label,
        official=target.official,
        status="ok",
        stars=d.get("stargazers_count"),
        forks=d.get("forks_count"),
        open_issues=d.get("open_issues_count"),
        watchers=d.get("subscribers_count"),
        language=d.get("language"),
        license=license_spdx,
        archived=d.get("archived"),
        pushed_at=pushed_at,
        days_since_push=_days_ago(pushed_at, now),
        html_url=d.get("html_url"),
        description=d.get("description"),
    )

    if with_releases and (res.rate_limit_remaining is None or res.rate_limit_remaining > 2):
        rel_url = f"https://api.github.com/repos/{target.slug}/releases/latest"
        rel_res = _http_get_json(rel_url, headers, timeout)
        if rel_res.rate_limit_remaining is not None:
            rl_info["remaining"] = rel_res.rate_limit_remaining
            rl_info["reset"] = rel_res.rate_limit_reset
        if rel_res.ok and isinstance(rel_res.data, dict):
            metrics.latest_release = rel_res.data.get("tag_name") or rel_res.data.get("name")
            metrics.latest_release_at = rel_res.data.get("published_at")
            metrics.days_since_release = _days_ago(metrics.latest_release_at, now)

    if with_issues and (rl_info["remaining"] is None or rl_info["remaining"] > 3):
        iss_url = f"https://api.github.com/repos/{target.slug}/issues?state=open&per_page=5&sort=updated"
        iss_res = _http_get_json(iss_url, headers, timeout)
        if iss_res.rate_limit_remaining is not None:
            rl_info["remaining"] = iss_res.rate_limit_remaining
            rl_info["reset"] = iss_res.rate_limit_reset
        if iss_res.ok and isinstance(iss_res.data, list):
            for item in iss_res.data:
                if isinstance(item, dict) and "pull_request" not in item:
                    metrics.recent_open_issues.append(
                        {
                            "number": item.get("number"),
                            "title": item.get("title"),
                            "updated_at": item.get("updated_at"),
                            "url": item.get("html_url"),
                        }
                    )

    return metrics, rl_info


def _fetch_org(org: str, *, timeout: float) -> tuple[OrgMetrics, dict[str, Any]]:
    headers = _github_headers()
    res = _http_get_json(f"https://api.github.com/orgs/{org}", headers, timeout)
    rl_info = {"remaining": res.rate_limit_remaining, "reset": res.rate_limit_reset}
    if not res.ok or not isinstance(res.data, dict):
        status = "not_found" if res.status == 404 else "error"
        return OrgMetrics(org=org, status=status, error=res.error), rl_info
    return (
        OrgMetrics(
            org=org,
            status="ok",
            public_repos=res.data.get("public_repos"),
            followers=res.data.get("followers"),
            html_url=res.data.get("html_url"),
        ),
        rl_info,
    )


def _fetch_pypi(package: str, *, timeout: float, now: datetime) -> PyPIMetrics:
    url = f"https://pypi.org/pypi/{urllib.parse.quote(package)}/json"
    res = _http_get_json(url, {"User-Agent": USER_AGENT, "Accept": "application/json"}, timeout)
    if not res.ok or not isinstance(res.data, dict):
        status = "not_found" if res.status == 404 else "error"
        return PyPIMetrics(package=package, status=status, error=res.error)

    info = res.data.get("info") if isinstance(res.data.get("info"), dict) else {}
    releases = res.data.get("releases") if isinstance(res.data.get("releases"), dict) else {}
    latest_version = info.get("version")

    dated_versions: list[tuple[str, str]] = []
    for ver, files in releases.items():
        if not isinstance(files, list) or not files:
            continue
        upload_times = [
            f.get("upload_time_iso_8601")
            for f in files
            if isinstance(f, dict) and f.get("upload_time_iso_8601")
        ]
        if upload_times:
            dated_versions.append((max(upload_times), ver))
    dated_versions.sort(reverse=True)
    recent_versions = [ver for _, ver in dated_versions[:5]]

    latest_date = None
    if latest_version and isinstance(releases.get(latest_version), list):
        times = [
            f.get("upload_time_iso_8601")
            for f in releases[latest_version]
            if isinstance(f, dict) and f.get("upload_time_iso_8601")
        ]
        if times:
            latest_date = max(times)
    if not latest_date and dated_versions:
        latest_date = dated_versions[0][0]

    lic = info.get("license_expression") or info.get("license")
    if isinstance(lic, str) and len(lic) > 40:
        lic = lic.splitlines()[0][:40].strip()

    return PyPIMetrics(
        package=package,
        status="ok",
        latest_version=latest_version,
        release_date=latest_date,
        days_since_release=_days_ago(latest_date, now),
        requires_python=info.get("requires_python"),
        license=lic,
        summary=info.get("summary"),
        home_page=info.get("home_page") or (info.get("project_urls") or {}).get("Homepage"),
        recent_versions=recent_versions,
    )


def _fetch_npm(package: str, *, timeout: float, now: datetime) -> NpmMetrics:
    url = f"https://registry.npmjs.org/{urllib.parse.quote(package, safe='@/')}"
    res = _http_get_json(url, {"User-Agent": USER_AGENT, "Accept": "application/json"}, timeout)
    if not res.ok or not isinstance(res.data, dict):
        status = "not_found" if res.status == 404 else "error"
        return NpmMetrics(package=package, status=status, error=res.error)
    dist_tags = res.data.get("dist-tags") if isinstance(res.data.get("dist-tags"), dict) else {}
    latest = dist_tags.get("latest")
    times = res.data.get("time") if isinstance(res.data.get("time"), dict) else {}
    rel_date = times.get(latest) if latest else times.get("modified")
    return NpmMetrics(
        package=package,
        status="ok",
        latest_version=latest,
        release_date=rel_date,
        days_since_release=_days_ago(rel_date, now),
        description=res.data.get("description"),
    )


def _compute_momentum_score(
    repos: list[RepoMetrics], pypi: list[PyPIMetrics], npm: list[NpmMetrics]
) -> float | None:
    """Compute a simple 0-100 public-code momentum score.

    Formula (transparent, comparable across OSS repos):
      - Popularity (0..50): min(50, 10 * log10(1 + max_stars))
      - Recency    (0..35): 35 if push <=7d, 28 <=30d, 18 <=90d, 8 <=180d, else 0
      - Release    (0..15): 15 if PyPI/npm/GH release <=30d, 8 <=90d, else 0
    Returns None when no public GitHub/PyPI/npm signal exists (e.g. closed startups).
    """
    ok_repos = [r for r in repos if r.status == "ok"]
    ok_pypi = [p for p in pypi if p.status == "ok"]
    ok_npm = [n for n in npm if n.status == "ok"]
    if not ok_repos and not ok_pypi and not ok_npm:
        return None

    max_stars = max((r.stars or 0) for r in ok_repos) if ok_repos else 0
    pop = min(50.0, 10.0 * math.log10(1 + max_stars))

    push_days = [r.days_since_push for r in ok_repos if r.days_since_push is not None]
    best_push = min(push_days) if push_days else None
    if best_push is None:
        rec = 0.0
    elif best_push <= 7:
        rec = 35.0
    elif best_push <= 30:
        rec = 28.0
    elif best_push <= 90:
        rec = 18.0
    elif best_push <= 180:
        rec = 8.0
    else:
        rec = 0.0

    rel_days = [
        d
        for d in (
            [r.days_since_release for r in ok_repos]
            + [p.days_since_release for p in ok_pypi]
            + [n.days_since_release for n in ok_npm]
        )
        if d is not None
    ]
    best_rel = min(rel_days) if rel_days else None
    if best_rel is None:
        rel = 0.0
    elif best_rel <= 30:
        rel = 15.0
    elif best_rel <= 90:
        rel = 8.0
    else:
        rel = 0.0

    return round(pop + rec + rel, 1)


def collect_competitor(
    spec: CompetitorSpec,
    *,
    timeout: float,
    with_releases: bool,
    with_issues: bool,
    with_endpoints: bool,
    now: datetime,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    repos: list[RepoMetrics] = []
    orgs: list[OrgMetrics] = []
    pypi: list[PyPIMetrics] = []
    npm: list[NpmMetrics] = []
    endpoints: list[EndpointMetrics] = []
    rl_events: list[dict[str, Any]] = []

    for target in spec.repos:
        rm, rl = _fetch_repo(
            target,
            timeout=timeout,
            with_releases=with_releases,
            with_issues=with_issues,
            now=now,
        )
        repos.append(rm)
        if rl.get("remaining") is not None:
            rl_events.append(rl)

    for org in spec.github_orgs:
        om, rl = _fetch_org(org, timeout=timeout)
        orgs.append(om)
        if rl.get("remaining") is not None:
            rl_events.append(rl)

    for pkg in spec.pypi_packages:
        pypi.append(_fetch_pypi(pkg, timeout=timeout, now=now))

    for pkg in spec.npm_packages:
        npm.append(_fetch_npm(pkg, timeout=timeout, now=now))

    if with_endpoints:
        for url in spec.endpoints:
            endpoints.append(_probe_endpoint(url, timeout=timeout))

    score = _compute_momentum_score(repos, pypi, npm)
    total_stars = sum(r.stars or 0 for r in repos if r.status == "ok" and r.official)
    record = {
        "id": spec.id,
        "name": spec.name,
        "category": spec.category,
        "funding_snapshot": spec.funding_snapshot,
        "pricing_snapshot": spec.pricing_snapshot,
        "threat_note": spec.threat_note,
        "momentum_score": score,
        "total_official_stars": total_stars if any(r.status == "ok" and r.official for r in repos) else None,
        "repos": [asdict(r) for r in repos],
        "github_orgs": [asdict(o) for o in orgs],
        "pypi": [asdict(p) for p in pypi],
        "npm": [asdict(n) for n in npm],
        "endpoints": [asdict(e) for e in endpoints],
    }
    return record, rl_events


def _fmt_int(val: int | None) -> str:
    return f"{val:,}" if isinstance(val, int) else "—"


def _fmt_days(val: int | None) -> str:
    if not isinstance(val, int):
        return "—"
    return f"{val}d ago"


def render_markdown(payload: dict[str, Any]) -> str:
    lines: list[str] = []
    rl = payload.get("github_rate_limit") or {}
    lines.append("# TOORUS Live Competitor Radar Telemetry")
    lines.append("")
    lines.append(f"- **Generated (UTC):** `{payload['generated_at']}`")
    lines.append(f"- **Competitors tracked:** {len(payload['competitors'])}")
    lines.append(
        f"- **GitHub auth:** `{payload['github_auth']}`"
        + (
            f" (remaining: `{rl.get('min_remaining')}`, reset: `{rl.get('reset')}`)"
            if rl.get("min_remaining") is not None
            else ""
        )
    )
    lines.append(
        "- **Momentum formula (0–100):** "
        "`min(50, 10*log10(1+max_stars)) + recency_push(0..35) + recency_release(0..15)` "
        "(`—` for closed/no-package rivals)."
    )
    lines.append("")
    lines.append("## TOORUS Reference Baseline")
    lines.append("")
    base = payload["toorus_baseline"]
    lines.append(
        "| Dimension | TOORUS Baseline |\n"
        "|---|---|\n"
        f"| Tool catalog | {base['tools_catalog']} |\n"
        f"| Live hardware custody | {base['live_hardware_custody']} |\n"
        f"| Spend caps | {base['spend_caps']} |\n"
        f"| Cryptographic proof | {base['cryptographic_proof']} |\n"
        f"| Benchmark | {base['benchmark_score']} |\n"
        f"| Discoverability | {base['discoverability']} |"
    )
    lines.append("")
    lines.append("## Live GitHub, PyPI & npm Telemetry")
    lines.append("")
    lines.append(
        "| Competitor | Repo / Org | Stars | Forks | Open Issues | Last Push | Latest GH Release | PyPI / npm Latest (Age) | Momentum |"
    )
    lines.append("|---|---|---:|---:|---:|---:|---|---|---:|")

    for comp in payload["competitors"]:
        pkg_parts: list[str] = []
        for p in comp["pypi"]:
            if p["status"] == "ok":
                pkg_parts.append(f"pypi:`{p['package']}=={p['latest_version']}` ({_fmt_days(p['days_since_release'])})")
            else:
                pkg_parts.append(f"pypi:`{p['package']}` ({p['status']})")
        for n in comp["npm"]:
            if n["status"] == "ok":
                pkg_parts.append(f"npm:`{n['package']}@{n['latest_version']}` ({_fmt_days(n['days_since_release'])})")
            else:
                pkg_parts.append(f"npm:`{n['package']}` ({n['status']})")
        pkg_str = "<br>".join(pkg_parts) if pkg_parts else "—"

        mom = f"{comp['momentum_score']:.1f}" if comp["momentum_score"] is not None else "—"
        rows_emitted = 0

        for r in comp["repos"]:
            tag = r["slug"] + ("" if r["official"] else " *(3p)*")
            if r["status"] == "ok":
                rel = f"`{r['latest_release']}` ({_fmt_days(r['days_since_release'])})" if r["latest_release"] else "—"
                lines.append(
                    f"| {comp['name'] if rows_emitted == 0 else ''} | `{tag}` | "
                    f"{_fmt_int(r['stars'])} | {_fmt_int(r['forks'])} | {_fmt_int(r['open_issues'])} | "
                    f"{_fmt_days(r['days_since_push'])} | {rel} | "
                    f"{pkg_str if rows_emitted == 0 else ''} | {mom if rows_emitted == 0 else ''} |"
                )
            else:
                lines.append(
                    f"| {comp['name'] if rows_emitted == 0 else ''} | `{tag}` *({r['status']})* | "
                    f"— | — | — | — | — | {pkg_str if rows_emitted == 0 else ''} | "
                    f"{mom if rows_emitted == 0 else ''} |"
                )
            rows_emitted += 1

        for o in comp["github_orgs"]:
            org_label = (
                f"org `{o['org']}` ({o['public_repos']} public repos)"
                if o["status"] == "ok"
                else f"org `{o['org']}` *({o['status']})*"
            )
            lines.append(
                f"| {comp['name'] if rows_emitted == 0 else ''} | {org_label} | — | — | — | — | — | "
                f"{pkg_str if rows_emitted == 0 else ''} | {mom if rows_emitted == 0 else ''} |"
            )
            rows_emitted += 1

        if rows_emitted == 0:
            lines.append(
                f"| {comp['name']} | *(closed / no tracked repo)* | — | — | — | — | — | "
                f"{pkg_str} | {mom} |"
            )

    lines.append("")
    lines.append("## Public Endpoint Reachability")
    lines.append("")
    lines.append("| Competitor | URL | HTTP | Latency |")
    lines.append("|---|---|---:|---:|")
    for comp in payload["competitors"]:
        for ep in comp["endpoints"]:
            code = str(ep["http_status"]) if ep["http_status"] is not None else ep["status"]
            lat = f"{ep['latency_ms']} ms" if ep["latency_ms"] is not None else "—"
            lines.append(f"| {comp['name']} | {ep['url']} | {code} | {lat} |")

    lines.append("")
    lines.append("## Notes & Funding Snapshots")
    lines.append("")
    for comp in payload["competitors"]:
        lines.append(f"- **{comp['name']}** — {comp['funding_snapshot']} · *{comp['pricing_snapshot']}*")
    lines.append("")
    return "\n".join(lines)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch live GitHub, PyPI, npm, and endpoint telemetry for TOORUS competitors."
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output.")
    parser.add_argument("--markdown", action="store_true", help="Emit Markdown output.")
    parser.add_argument("--out", type=Path, help="Write output to this file path instead of stdout.")
    parser.add_argument(
        "--only",
        type=str,
        default="",
        help="Comma-separated competitor IDs to fetch (default: all).",
    )
    parser.add_argument("--timeout", type=float, default=10.0, help="HTTP timeout per request (seconds).")
    parser.add_argument("--workers", type=int, default=4, help="Parallel worker threads (default: 4).")
    parser.add_argument(
        "--no-releases", action="store_true", help="Skip GitHub /releases/latest calls to save rate limit."
    )
    parser.add_argument(
        "--with-issues",
        action="store_true",
        help="Fetch 5 most recently updated open issues per repo (uses extra GitHub API calls).",
    )
    parser.add_argument(
        "--no-endpoints", action="store_true", help="Skip HEAD/GET probes against public web endpoints."
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    want_json = args.json
    want_md = args.markdown
    if not want_json and not want_md:
        want_md = True

    selected = COMPETITORS
    if args.only.strip():
        wanted = {item.strip() for item in args.only.split(",") if item.strip()}
        selected = tuple(c for c in COMPETITORS if c.id in wanted)
        if not selected:
            print(f"No competitors matched --only={args.only!r}", file=sys.stderr)
            return 2

    now = _utc_now()
    records_by_id: dict[str, dict[str, Any]] = {}
    all_rl: list[dict[str, Any]] = []

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = {
            pool.submit(
                collect_competitor,
                spec,
                timeout=args.timeout,
                with_releases=not args.no_releases,
                with_issues=args.with_issues,
                with_endpoints=not args.no_endpoints,
                now=now,
            ): spec.id
            for spec in selected
        }
        for fut in as_completed(futures):
            cid = futures[fut]
            record, rl_events = fut.result()
            records_by_id[cid] = record
            all_rl.extend(rl_events)

    ordered = [records_by_id[c.id] for c in selected]
    min_rem = min((e["remaining"] for e in all_rl if e.get("remaining") is not None), default=None)
    reset = next((e["reset"] for e in all_rl if e.get("reset")), None)

    payload: dict[str, Any] = {
        "generated_at": now.isoformat(),
        "github_auth": "token" if (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")) else "unauthenticated",
        "github_rate_limit": {"min_remaining": min_rem, "reset": reset},
        "toorus_baseline": TOORUS_BASELINE,
        "competitors": ordered,
    }

    if want_json and want_md:
        output = render_markdown(payload) + "\n---\n\n```json\n" + json.dumps(payload, indent=2) + "\n```\n"
    elif want_json:
        output = json.dumps(payload, indent=2) + "\n"
    else:
        output = render_markdown(payload)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(output, encoding="utf-8")
        print(f"Wrote {len(output)} bytes to {args.out}", file=sys.stderr)
    else:
        sys.stdout.write(output)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
