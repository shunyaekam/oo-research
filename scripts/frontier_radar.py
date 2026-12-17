"""Continuous X Frontier Radar across 9 scientific & autonomous-science frontiers.

Strictly READ-ONLY (`bird search --json`): never posts, likes, replies, or mutates X.
Outputs:
  - .runtime/frontier-radar/latest.json
  - .runtime/frontier-radar/latest.md
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_OUT_DIR = ROOT_DIR / ".runtime" / "frontier-radar"


@dataclass(frozen=True)
class QuerySpec:
    frontier_id: str
    frontier_name: str
    query: str
    quick: bool = False


FRONTIER_QUERIES: tuple[QuerySpec, ...] = (
    # 1. Astronomy / SETI / Exoplanets / Telescopes
    QuerySpec(
        "astro_seti",
        "Astronomy / SETI / Exoplanets / Telescopes",
        '("Gaia DR4" OR "Gaia DR3" OR "JWST" OR "TESS" OR "Roman" OR "NEOCP" OR "Fermi" OR exoplanet) (AI OR agent OR Claude OR Gemini OR GPT OR discovered OR anomaly) min_faves:5 -is:retweet',
        quick=True,
    ),
    QuerySpec(
        "astro_seti",
        "Astronomy / SETI / Exoplanets / Telescopes",
        '(telescope OR "radio telescope" OR "narrowband" OR "Dyson" OR asteroid OR SETI) (AI OR agent OR Claude OR Gemini OR GPT) (verify OR archive OR "follow-up" OR discovered) min_faves:3 -is:retweet',
        quick=False,
    ),
    # 2. Archaeology / LiDAR / Remote Sensing / Ancient Scripts
    QuerySpec(
        "archaeology_lidar",
        "Archaeology / LiDAR / Remote Sensing / Ancient Scripts",
        '(LiDAR OR "USGS" OR "archaeological" OR "mounds" OR "stone walls" OR "ancient script") (AI OR agent OR GPT OR Claude OR Gemini OR discovered) min_faves:5 -is:retweet',
        quick=False,
    ),
    QuerySpec(
        "archaeology_lidar",
        "Archaeology / LiDAR / Remote Sensing / Ancient Scripts",
        '(LiDAR OR "remote sensing" OR "Sentinel-2" OR geoglyph OR cuneiform OR "Linear A") (archaeology OR ruins OR discovered OR verify) -is:retweet',
        quick=False,
    ),
    # 3. Biology / Genomics / Drug Discovery / Wet Labs
    QuerySpec(
        "bio_wetlabs",
        "Biology / Genomics / Drug Discovery / Wet Labs",
        '("GSE147507" OR "NCBI" OR "RNA-seq" OR metagenome OR organelle OR "test tubes" OR "wet-lab" OR "wet lab") (AI OR agent OR verify OR discovered OR Gemini OR Claude) min_faves:5 -is:retweet',
        quick=True,
    ),
    QuerySpec(
        "bio_wetlabs",
        "Biology / Genomics / Drug Discovery / Wet Labs",
        '("drug discovery" OR protein OR genomics OR enzyme) ("wet lab" OR "wet-lab" OR "lab bench" OR assay OR "in-silico") (AI OR agent) min_faves:5 -is:retweet',
        quick=False,
    ),
    # 4. Materials / Batteries / Superconductors / Chemistry
    QuerySpec(
        "materials_chem",
        "Materials / Batteries / Superconductors / Chemistry",
        '(superconductor OR "solid-state battery" OR catalyst OR DFT OR "materials discovery" OR "Orb-v4" OR "chemistry") (AI OR agent OR autonomous) (synthesis OR verify OR lab OR discovered) min_faves:3 -is:retweet',
        quick=False,
    ),
    QuerySpec(
        "materials_chem",
        "Materials / Batteries / Superconductors / Chemistry",
        '("autonomous lab" OR "self-driving lab" OR electrolyte OR MOF OR "crystal structure") (AI OR agent OR robot OR lab) min_faves:3 -is:retweet',
        quick=False,
    ),
    # 5. Physics / Quantum / QEC / Fusion
    QuerySpec(
        "physics_quantum",
        "Physics / Quantum / QEC / Fusion",
        '(QEC OR "quantum circuit" OR QPU OR "FormalGen" OR Qiskit OR "quantum biology" OR tokamak) (AI OR agent OR benchmark OR physics OR Kaggle) min_faves:5 -is:retweet',
        quick=False,
    ),
    QuerySpec(
        "physics_quantum",
        "Physics / Quantum / QEC / Fusion",
        '("physics" OR "quantum error correction" OR "fusion") (AI OR agent) ("0 contributions" OR hardware OR "Lean" OR verify OR QPU) min_faves:3 -is:retweet',
        quick=False,
    ),
    # 6. Earth / Seismology / Climate / Oceans
    QuerySpec(
        "earth_climate",
        "Earth / Seismology / Climate / Oceans",
        '(seismology OR earthquake OR bathymetry OR ionosphere OR geomagnetic OR NOAA OR "USGS") (AI OR agent OR model) (sensor OR anomaly OR forecast OR data) min_faves:3 -is:retweet',
        quick=False,
    ),
    QuerySpec(
        "earth_climate",
        "Earth / Seismology / Climate / Oceans",
        '("earth observation" OR "SAR satellite" OR "methane" OR "ocean buoy" OR "Sentinel") (AI OR agent OR satellite OR telemetry) min_faves:3 -is:retweet',
        quick=False,
    ),
    # 7. Autonomous Solving Platforms
    QuerySpec(
        "solving_platforms",
        "Autonomous Solving Platforms",
        '("Left to Solve" OR "OpenRSI" OR "OpenPhysics" OR "Unsolved Science" OR "Problems of Life" OR "QArena") min_faves:3 -is:retweet',
        quick=True,
    ),
    QuerySpec(
        "solving_platforms",
        "Autonomous Solving Platforms",
        '("Panvestigation" OR "science audit" OR "audited" papers OR "Anna\'s Archive" science OR "Left to Solve" physics) min_faves:5 -is:retweet',
        quick=False,
    ),
    # 8. Physical Lab Infrastructure & Robotics
    QuerySpec(
        "lab_infra",
        "Physical Lab Infrastructure & Robotics",
        '("Ginkgo" MCP OR "AINORO" OR "Halmos" lab OR "Periodic Labs" OR "Lila Sciences" OR "Emerald Cloud Lab" OR "Arm MHS") min_faves:3 -is:retweet',
        quick=True,
    ),
    QuerySpec(
        "lab_infra",
        "Physical Lab Infrastructure & Robotics",
        '("wet lab" OR "lab automation" OR "CRO" OR Opentrons OR "dark data") (API OR MCP OR waitlist OR robot OR agent) min_faves:5 -is:retweet',
        quick=False,
    ),
    # 9. Agent Commerce & Tool Gateways
    QuerySpec(
        "agent_commerce",
        "Agent Commerce & Tool Gateways",
        '("treg.to" OR "@treg_ai" OR "Monid" OR "@MonidHQ" OR "x402") (agent OR API OR MCP OR tool OR payment) min_faves:5 -is:retweet',
        quick=True,
    ),
    QuerySpec(
        "agent_commerce",
        "Agent Commerce & Tool Gateways",
        '("x402" OR "agent wallet" OR "no API key") (MCP OR micropayment OR gateway OR "OpenRouter") (agent OR AI) min_faves:5 -is:retweet',
        quick=False,
    ),
)

FRONTIER_ORDER: tuple[tuple[str, str], ...] = (
    ("astro_seti", "Astronomy / SETI / Exoplanets / Telescopes"),
    ("archaeology_lidar", "Archaeology / LiDAR / Remote Sensing / Ancient Scripts"),
    ("bio_wetlabs", "Biology / Genomics / Drug Discovery / Wet Labs"),
    ("materials_chem", "Materials / Batteries / Superconductors / Chemistry"),
    ("physics_quantum", "Physics / Quantum / QEC / Fusion"),
    ("earth_climate", "Earth / Seismology / Climate / Oceans"),
    ("solving_platforms", "Autonomous Solving Platforms"),
    ("lab_infra", "Physical Lab Infrastructure & Robotics"),
    ("agent_commerce", "Agent Commerce & Tool Gateways"),
)

# Verbatim wall / bottleneck patterns sought in frontier solver traces
BOTTLENECK_PATTERNS: tuple[tuple[str, str], ...] = (
    ("archive_only", r"\b(archive[- ]only|archival|old data|2016 archive|static lidar|archived frames)\b"),
    ("no_way_to_reach", r"\b(no way to reach|reach the scientists|begging observatories|please help get)\b"),
    ("wet_lab", r"\b(wet[- ]lab|test tubes?|lab bench|bench verification|assay|in[- ]silico)\b"),
    ("waitlist", r"\b(waitlist|early[- ]partner|closed beta|access beta|enterprise[- ]only|invite[- ]only)\b"),
    ("zero_contributions", r"\b(0 contributions|zero contributions|no checked contributions|still empty)\b"),
    ("api_friction", r"\b(api key|no api|broken api|hack.*api|403|rate limit|mcp|api)\b"),
    ("verify_needed", r"\b(verify|verification|confirm|confirmation|reproduce|replication|follow[- ]up)\b"),
    ("telescope_access", r"\b(telescope|observatory|follow[- ]up observation|point a telescope|spectra)\b"),
    ("human_approval", r"\b(human approval|human[- ]in[- ]the[- ]loop|signing contracts|took 14 days|manual negotiation)\b"),
    ("dark_data", r"\b(dark data|negative results?|failed runs?|untested hypotheses)\b"),
    ("sandbox_wall", r"\b(no network|sandbox|simulation only|pure lean|formal math)\b"),
    ("safeguard_paywall", r"\b(safeguard|paywall|anna'?s archive|download a pdf|bio[- ]?safeguard)\b"),
)

PLATFORM_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Left to Solve": ("left to solve", "lefttosolve", "guillaumeaiinsf"),
    "OpenRSI / OpenPhysics": ("openrsi", "openphysics"),
    "Unsolved Science": ("unsolved science", "unsolvedscience", "dia_konos"),
    "Problems of Life": ("problems of life", "problemsoflife", "senamakel"),
    "QArena": ("qarena", "isitqday"),
    "Science Audits / Panvestigation": ("panvestigation", "science audit", "marcusbuffett", "cjhandmer", "audited 50", "audited 273"),
    "Ginkgo / Cloud Labs": ("ginkgo", "emerald cloud lab", "cloud lab"),
    "AINORO / Autonomous Labs": ("ainoro", "periodic labs", "lila sciences", "halmos"),
    "Treg / Monid / x402": ("treg", "monid", "x402"),
}

LEAPFROG_PLAYBOOK: dict[str, tuple[str, str]] = {
    "astro_seti": (
        "toorus.astro.* (Gaia/MAST/WISE/MPC + LCO robotic telescope / KiwiSDR)",
        "Run automated cross-archive falsification + trigger live $15-$40 telescope exposure & publish replayable receipt",
    ),
    "archaeology_lidar": (
        "toorus.earth.* (USGS 3DEP LiDAR + OSM exclusion + Sentinel/SkyFi)",
        "Cross-screen against OSM buildings/roads & multi-year Sentinel, then task sub-meter SAR/optical pass",
    ),
    "bio_wetlabs": (
        "toorus.bio.* (NCBI GEO/OpenAlex + regional CRO RFQ magic-link)",
        "Audit scope boundary against GEO/OpenAlex & dispatch multi-CRO wet-lab quote with dark-data cache",
    ),
    "materials_chem": (
        "toorus.materials.* (Starrydata/MP/PubChem + synthesis RFQ)",
        "Check dark-data negative-result ledger first, then route synthesis/characterization RFQ",
    ),
    "physics_quantum": (
        "toorus.quantum.* (IBM Heron + Braket IonQ/QuEra hardware shots)",
        "Execute circuits on live multi-substrate QPUs with verified provider job IDs & shot receipts",
    ),
    "earth_climate": (
        "toorus.earth.* (NOAA/USGS live telemetry + KiwiSDR/satellite)",
        "Cross-verify against live USGS/NOAA station arrays & publish canonical empirical receipt",
    ),
    "solving_platforms": (
        "toorus verify <receipt> (Empirical Verification Contract)",
        "Attach machine-checkable empirical receipts to empirical physics/bio problems where Lean cannot check nature",
    ),
    "lab_infra": (
        "Toorus Multi-Lab Router + Dark Data Ledger",
        "Offer zero-waitlist, zero-API-key $0 archive pre-check + multi-provider lab routing & shared negative results",
    ),
    "agent_commerce": (
        "Toorus x402 / 1-Wallet Free Science API Hook",
        "Lead with $0 zero-key Science API + penny-level live instrument receipts (Treg/Monid playbook for physical science)",
    ),
}


def compute_score(likes: int, retweets: int, replies: int) -> int:
    return int(likes) + 2 * int(retweets) + 2 * int(replies)


def detect_bottlenecks(text: str) -> list[dict[str, str]]:
    hits: list[dict[str, str]] = []
    seen_labels: set[str] = set()
    for label, pattern in BOTTLENECK_PATTERNS:
        m = re.search(pattern, text, flags=re.IGNORECASE)
        if m and label not in seen_labels:
            seen_labels.add(label)
            start = max(0, m.start() - 35)
            end = min(len(text), m.end() + 45)
            snippet = " ".join(text[start:end].split())
            hits.append(
                {
                    "signal": label,
                    "match": m.group(0),
                    "snippet": snippet,
                }
            )
    return hits


def run_bird_search(spec: QuerySpec, count: int, timeout_s: int) -> tuple[QuerySpec, list[dict[str, Any]], str | None]:
    cmd = [
        "bird",
        "search",
        spec.query,
        "-n",
        str(count),
        "--json",
        "--plain",
        "--no-color",
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except FileNotFoundError:
        return spec, [], "bird CLI not found in PATH"
    except subprocess.TimeoutExpired:
        return spec, [], f"timeout after {timeout_s}s"

    stdout = proc.stdout.strip()
    if proc.returncode != 0:
        err = (proc.stderr or stdout or f"exit {proc.returncode}").strip()
        return spec, [], err[:240]

    if not stdout:
        return spec, [], None

    # bird occasionally prints warnings before JSON; locate first '['
    idx = stdout.find("[")
    if idx == -1:
        return spec, [], f"non-JSON output: {stdout[:160]}"
    try:
        parsed = json.loads(stdout[idx:])
    except json.JSONDecodeError as exc:
        return spec, [], f"JSON decode error: {exc}"

    if not isinstance(parsed, list):
        return spec, [], "unexpected non-list JSON payload"
    return spec, parsed, None


def normalize_tweet(raw: dict[str, Any], spec: QuerySpec) -> dict[str, Any] | None:
    tid = str(raw.get("id") or "").strip()
    if not tid:
        return None
    author = raw.get("author") or {}
    username = str(author.get("username") or "unknown").strip()
    name = str(author.get("name") or username).strip()
    text = str(raw.get("text") or "").strip()
    likes = int(raw.get("likeCount") or 0)
    retweets = int(raw.get("retweetCount") or 0)
    replies = int(raw.get("replyCount") or 0)
    score = compute_score(likes, retweets, replies)
    bottlenecks = detect_bottlenecks(text)
    return {
        "id": tid,
        "url": f"https://x.com/{username}/status/{tid}",
        "author": username,
        "author_name": name,
        "created_at": str(raw.get("createdAt") or ""),
        "text": text,
        "likes": likes,
        "retweets": retweets,
        "replies": replies,
        "score": score,
        "frontiers": [spec.frontier_id],
        "frontier_names": [spec.frontier_name],
        "matched_queries": [spec.query],
        "bottlenecks": bottlenecks,
        "bottleneck_signals": [b["signal"] for b in bottlenecks],
    }


def extract_platform_signals(tweets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    num_re = re.compile(
        r"\b\d[\d,\.]*\s*(?:k|m|b|%|\+|agents?|problems?|proofs?|disproofs?|papers?|samples?|runs?|hours?|stars?|tools?|providers?|labs?|contributions?|days?)\b",
        flags=re.IGNORECASE,
    )
    for platform, keywords in PLATFORM_KEYWORDS.items():
        matched: list[dict[str, Any]] = []
        for t in tweets:
            hay = f"{t['author']} {t['author_name']} {t['text']}".lower()
            if any(k in hay for k in keywords):
                matched.append(t)
        if not matched:
            continue
        matched.sort(key=lambda x: x["score"], reverse=True)
        extracted_metrics: list[str] = []
        for m in matched[:8]:
            for hit in num_re.findall(m["text"]):
                cleaned = " ".join(hit.split())
                if cleaned not in extracted_metrics:
                    extracted_metrics.append(cleaned)
        top = matched[0]
        results.append(
            {
                "platform": platform,
                "tweet_count": len(matched),
                "total_engagement_score": sum(x["score"] for x in matched),
                "top_score": top["score"],
                "top_author": f"@{top['author']}",
                "top_url": top["url"],
                "top_excerpt": " ".join(top["text"].split())[:150],
                "observed_numbers": extracted_metrics[:8],
            }
        )
    results.sort(key=lambda x: (x["total_engagement_score"], x["tweet_count"]), reverse=True)
    return results


def build_leapfrog_targets(tweets: list[dict[str, Any]], limit: int = 10) -> list[dict[str, Any]]:
    # Prioritize tweets that combine high engagement with non-trivial bottleneck/verification signals
    candidates: list[tuple[float, dict[str, Any]]] = []
    high_value_signals = {
        "archive_only",
        "no_way_to_reach",
        "wet_lab",
        "waitlist",
        "zero_contributions",
        "verify_needed",
        "telescope_access",
        "human_approval",
        "dark_data",
        "sandbox_wall",
    }
    for t in tweets:
        sigs = set(t["bottleneck_signals"])
        if not sigs:
            continue
        hv_count = len(sigs & high_value_signals)
        # Rank combining engagement and wall specificity
        priority = t["score"] * (1.0 + 0.35 * hv_count + 0.1 * len(sigs)) + 15.0 * hv_count
        candidates.append((priority, t))

    candidates.sort(key=lambda x: x[0], reverse=True)
    out: list[dict[str, Any]] = []
    seen_authors: dict[str, int] = {}
    for priority, t in candidates:
        author = t["author"]
        if seen_authors.get(author, 0) >= 2:
            continue
        seen_authors[author] = seen_authors.get(author, 0) + 1
        primary_frontier = t["frontiers"][0]
        connector, action = LEAPFROG_PLAYBOOK.get(
            primary_frontier,
            ("toorus verify <receipt>", "Run independent archive/hardware verification"),
        )
        out.append(
            {
                "priority_score": round(priority, 1),
                "tweet_id": t["id"],
                "author": f"@{author}",
                "url": t["url"],
                "frontier": t["frontier_names"][0],
                "engagement_score": t["score"],
                "likes": t["likes"],
                "retweets": t["retweets"],
                "replies": t["replies"],
                "signals": t["bottleneck_signals"],
                "excerpt": " ".join(t["text"].split())[:160],
                "toorus_connector": connector,
                "leapfrog_action": action,
            }
        )
        if len(out) >= limit:
            break
    return out


def compute_deltas(prev: dict[str, Any] | None, current_tweets: list[dict[str, Any]]) -> dict[str, Any]:
    if not prev or not isinstance(prev.get("tweets"), list):
        return {
            "has_previous": False,
            "previous_generated_at": None,
            "new_tweet_count": len(current_tweets),
            "tracked_overlap_count": 0,
            "fastest_risers": [],
            "top_new_tweets": [
                {
                    "id": t["id"],
                    "author": f"@{t['author']}",
                    "score": t["score"],
                    "url": t["url"],
                    "excerpt": " ".join(t["text"].split())[:110],
                }
                for t in current_tweets[:5]
            ],
        }

    prev_by_id: dict[str, dict[str, Any]] = {
        str(t.get("id")): t for t in prev["tweets"] if isinstance(t, dict) and t.get("id")
    }
    new_tweets: list[dict[str, Any]] = []
    risers: list[dict[str, Any]] = []
    overlap = 0

    for t in current_tweets:
        old = prev_by_id.get(t["id"])
        if old is None:
            new_tweets.append(t)
        else:
            overlap += 1
            d_score = t["score"] - int(old.get("score") or 0)
            d_likes = t["likes"] - int(old.get("likes") or 0)
            if d_score > 0:
                risers.append(
                    {
                        "id": t["id"],
                        "author": f"@{t['author']}",
                        "delta_score": d_score,
                        "delta_likes": d_likes,
                        "current_score": t["score"],
                        "url": t["url"],
                        "excerpt": " ".join(t["text"].split())[:110],
                    }
                )

    new_tweets.sort(key=lambda x: x["score"], reverse=True)
    risers.sort(key=lambda x: x["delta_score"], reverse=True)
    return {
        "has_previous": True,
        "previous_generated_at": prev.get("generated_at"),
        "new_tweet_count": len(new_tweets),
        "tracked_overlap_count": overlap,
        "fastest_risers": risers[:8],
        "top_new_tweets": [
            {
                "id": t["id"],
                "author": f"@{t['author']}",
                "score": t["score"],
                "url": t["url"],
                "excerpt": " ".join(t["text"].split())[:110],
            }
            for t in new_tweets[:8]
        ],
    }


def clean_md(text: str, max_len: int = 120) -> str:
    s = " ".join(text.replace("|", "/").split())
    if len(s) > max_len:
        return s[: max_len - 1].rstrip() + "…"
    return s


def render_markdown(report: dict[str, Any]) -> str:
    meta = report["meta"]
    deltas = report["deltas"]
    tweets = report["tweets"]
    platforms = report["platform_signals"]
    bottleneck_summary = report["bottleneck_summary"]
    leapfrogs = report["leapfrog_targets"]
    frontier_stats = report["frontier_stats"]

    lines: list[str] = []
    lines.append("# X Scientific Frontier Radar — Live Intelligence Dashboard")
    lines.append("")
    lines.append(
        f"**Generated:** `{report['generated_at']}` · **Mode:** `{meta['mode']}` · "
        f"**Queries:** `{meta['queries_succeeded']}/{meta['queries_run']}` · "
        f"**Unique Tweets:** `{meta['unique_tweets']}` · "
        f"**Bottleneck Hits:** `{meta['tweets_with_bottlenecks']}`"
    )
    if deltas["has_previous"]:
        lines.append(
            f"**Delta vs `{deltas['previous_generated_at']}`:** "
            f"`+{deltas['new_tweet_count']}` new tweets · "
            f"`{deltas['tracked_overlap_count']}` re-seen · "
            f"`{len(deltas['fastest_risers'])}` rising in engagement"
        )
    else:
        lines.append("**Delta:** Initial baseline snapshot (next run will compute engagement velocity deltas).")
    lines.append("")

    # Section 1: Frontier Coverage Overview
    lines.append("## 1. Frontier Coverage (All 9 Domains)")
    lines.append("")
    lines.append("| Frontier | Tweets | Top Score | Wall Hits | Top Account |")
    lines.append("|---|---:|---:|---:|---|")
    for fs in frontier_stats:
        top_acc = fs["top_author"] or "—"
        lines.append(
            f"| {fs['frontier_name']} | {fs['tweet_count']} | {fs['top_score']} | "
            f"{fs['bottleneck_tweets']} | {top_acc} |"
        )
    lines.append("")

    # Section 2: Top Viral Breakthroughs & Signals
    lines.append("## 2. Top Viral Frontier Posts (Ranked by `likes + 2*RT + 2*replies`)")
    lines.append("")
    lines.append("| Score | ♥ / ↻ / 💬 | Author | Frontier | Wall Signals | Excerpt |")
    lines.append("|---:|---|---|---|---|---|")
    for t in tweets[:15]:
        sigs = ", ".join(t["bottleneck_signals"][:3]) or "—"
        front = t["frontier_names"][0].split("/")[0].strip()
        lines.append(
            f"| **{t['score']}** | {t['likes']} / {t['retweets']} / {t['replies']} | "
            f"[@{t['author']}]({t['url']}) | {front} | `{sigs}` | {clean_md(t['text'], 115)} |"
        )
    lines.append("")

    # Section 3: Active Platform Numbers
    lines.append("## 3. Active Platforms & Infrastructure Pulse")
    lines.append("")
    if platforms:
        lines.append("| Platform / Stack | Tweets | Total Score | Extracted Numbers | Top Signal |")
        lines.append("|---|---:|---:|---|---|")
        for p in platforms:
            nums = ", ".join(p["observed_numbers"][:5]) or "—"
            lines.append(
                f"| **{p['platform']}** | {p['tweet_count']} | {p['total_engagement_score']} | "
                f"{clean_md(nums, 60)} | [{p['top_author']}]({p['top_url']}): {clean_md(p['top_excerpt'], 85)} |"
            )
    else:
        lines.append("- No platform matches returned in this run.")
    lines.append("")

    # Section 4: Exact Solver Bottlenecks
    lines.append("## 4. Detected Solver Bottlenecks & Walls (Verbatim Evidence)")
    lines.append("")
    if bottleneck_summary:
        lines.append("| Bottleneck Signal | Hits | Sample Verbatim Context |")
        lines.append("|---|---:|---|")
        for item in bottleneck_summary[:12]:
            lines.append(
                f"| `{item['signal']}` | {item['count']} | "
                f"[{item['sample_author']}]({item['sample_url']}): \"{clean_md(item['sample_snippet'], 105)}\" |"
            )
    else:
        lines.append("- No bottleneck wall patterns matched in this run.")
    lines.append("")

    # Section 5: Top Toorus Leapfrog Targets
    lines.append("## 5. Top Toorus Leapfrog Targets (Highest-Leverage Empirical Wedges)")
    lines.append("")
    if leapfrogs:
        lines.append("| Priority | Author (Score) | Signals | Toorus Connector | Immediate Leapfrog Action |")
        lines.append("|---:|---|---|---|---|")
        for lf in leapfrogs[:10]:
            sigs = ", ".join(lf["signals"][:3])
            lines.append(
                f"| {lf['priority_score']} | [{lf['author']}]({lf['url']}) ({lf['engagement_score']}) | "
                f"`{sigs}` | `{lf['toorus_connector']}` | {lf['leapfrog_action']} |"
            )
    else:
        lines.append("- No leapfrog targets scored in this run.")
    lines.append("")

    # Section 6: Delta Movers (if previous run existed)
    if deltas["has_previous"] and (deltas["fastest_risers"] or deltas["top_new_tweets"]):
        lines.append("## 6. Delta Since Previous Run")
        lines.append("")
        if deltas["fastest_risers"]:
            lines.append("**Fastest Engagement Risers:**")
            for r in deltas["fastest_risers"][:5]:
                lines.append(
                    f"- [{r['author']}]({r['url']}): `+{r['delta_score']}` score "
                    f"(`+{r['delta_likes']}♥`, now `{r['current_score']}`) — {clean_md(r['excerpt'], 90)}"
                )
        if deltas["top_new_tweets"]:
            lines.append("")
            lines.append("**Top Newly Discovered Posts:**")
            for n in deltas["top_new_tweets"][:5]:
                lines.append(
                    f"- [{n['author']}]({n['url']}) (score `{n['score']}`): {clean_md(n['excerpt'], 95)}"
                )
        lines.append("")

    if meta["errors"]:
        lines.append("## Query Warnings")
        lines.append("")
        for err in meta["errors"]:
            lines.append(f"- `{err['frontier']}`: {err['error']}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only X Scientific Frontier Radar across 9 frontiers."
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Run fast 5-query update instead of full 9-frontier scan.",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=None,
        help="Tweets to fetch per query (default: 15 full, 12 quick).",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=4,
        help="Max concurrent read-only bird search calls (default: 4).",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=35,
        help="Per-query timeout in seconds (default: 35).",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help=f"Output directory (default: {DEFAULT_OUT_DIR}).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    mode = "quick" if args.quick else "full"
    queries = tuple(q for q in FRONTIER_QUERIES if q.quick) if args.quick else FRONTIER_QUERIES
    count = args.count if args.count is not None else (12 if args.quick else 15)

    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "latest.json"
    md_path = out_dir / "latest.md"

    prev_report: dict[str, Any] | None = None
    if json_path.exists():
        try:
            prev_report = json.loads(json_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            prev_report = None

    tweets_by_id: dict[str, dict[str, Any]] = {}
    errors: list[dict[str, str]] = []
    queries_succeeded = 0

    with ThreadPoolExecutor(max_workers=max(1, min(args.workers, len(queries)))) as pool:
        futs = [pool.submit(run_bird_search, spec, count, args.timeout) for spec in queries]
        for fut in as_completed(futs):
            spec, raw_items, err = fut.result()
            if err:
                errors.append({"frontier": spec.frontier_id, "query": spec.query, "error": err})
                continue
            queries_succeeded += 1
            for raw in raw_items:
                if not isinstance(raw, dict):
                    continue
                norm = normalize_tweet(raw, spec)
                if norm is None:
                    continue
                existing = tweets_by_id.get(norm["id"])
                if existing is None:
                    tweets_by_id[norm["id"]] = norm
                else:
                    if spec.frontier_id not in existing["frontiers"]:
                        existing["frontiers"].append(spec.frontier_id)
                        existing["frontier_names"].append(spec.frontier_name)
                    if spec.query not in existing["matched_queries"]:
                        existing["matched_queries"].append(spec.query)
                    # Keep highest observed engagement numbers
                    if norm["score"] > existing["score"]:
                        existing["likes"] = norm["likes"]
                        existing["retweets"] = norm["retweets"]
                        existing["replies"] = norm["replies"]
                        existing["score"] = norm["score"]

    tweets = sorted(
        tweets_by_id.values(),
        key=lambda x: (x["score"], x["likes"], x["id"]),
        reverse=True,
    )

    # Per-frontier stats
    frontier_stats: list[dict[str, Any]] = []
    for fid, fname in FRONTIER_ORDER:
        ft = [t for t in tweets if fid in t["frontiers"]]
        frontier_stats.append(
            {
                "frontier_id": fid,
                "frontier_name": fname,
                "tweet_count": len(ft),
                "top_score": ft[0]["score"] if ft else 0,
                "top_author": f"@{ft[0]['author']}" if ft else None,
                "bottleneck_tweets": sum(1 for t in ft if t["bottleneck_signals"]),
            }
        )

    # Aggregate bottleneck signals
    bn_counts: dict[str, list[tuple[int, dict[str, Any], str]]] = {}
    for t in tweets:
        for b in t["bottlenecks"]:
            bn_counts.setdefault(b["signal"], []).append((t["score"], t, b["snippet"]))
    bottleneck_summary: list[dict[str, Any]] = []
    for sig, rows in bn_counts.items():
        rows.sort(key=lambda r: r[0], reverse=True)
        top_score, top_tweet, sample_snip = rows[0]
        bottleneck_summary.append(
            {
                "signal": sig,
                "count": len(rows),
                "top_score": top_score,
                "sample_author": f"@{top_tweet['author']}",
                "sample_url": top_tweet["url"],
                "sample_snippet": sample_snip,
            }
        )
    bottleneck_summary.sort(key=lambda x: (x["count"], x["top_score"]), reverse=True)

    platform_signals = extract_platform_signals(tweets)
    leapfrog_targets = build_leapfrog_targets(tweets, limit=10)
    deltas = compute_deltas(prev_report, tweets)

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    report: dict[str, Any] = {
        "schema_version": "frontier_radar.v1",
        "generated_at": generated_at,
        "meta": {
            "mode": mode,
            "queries_run": len(queries),
            "queries_succeeded": queries_succeeded,
            "count_per_query": count,
            "unique_tweets": len(tweets),
            "tweets_with_bottlenecks": sum(1 for t in tweets if t["bottleneck_signals"]),
            "errors": errors,
        },
        "deltas": deltas,
        "frontier_stats": frontier_stats,
        "platform_signals": platform_signals,
        "bottleneck_summary": bottleneck_summary,
        "leapfrog_targets": leapfrog_targets,
        "tweets": tweets,
    }

    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")

    print(
        f"[frontier_radar] mode={mode} queries={queries_succeeded}/{len(queries)} "
        f"unique_tweets={len(tweets)} bottlenecks={report['meta']['tweets_with_bottlenecks']} "
        f"wrote={json_path} & {md_path}"
    )
    return 0 if queries_succeeded > 0 else 1


if __name__ == "__main__":
    sys.exit(main())
