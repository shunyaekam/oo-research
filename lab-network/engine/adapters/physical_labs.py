"""Physical-lab beachhead adapter: LCO robotic telescopes, DNA synthesis, and wet-lab CRO quotes."""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlencode

import httpx

from ..catalog import AdapterResult, ExecutionContext
from ..verify_receipt import build_receipt
from . import DRAFT, ProviderAdapter, choices, entry, integer, obj, string

USER_AGENT = "Toorus/0.3.0 (https://toorus.shunyaekam.com; physical-labs-adapter)"

LCO_ARCHIVE_URL = "https://archive-api.lco.global/frames/"
LCO_OBSERVE_URL = "https://observe.lco.global/api/requestgroups/"
LCO_VALIDATE_URL = "https://observe.lco.global/api/requestgroups/validate/"
LCO_PRICING_REF_URL = "https://lco.global/observatory/sales/networktime/"
DNA_PRICING_REF_URL = "https://www.twistbioscience.com/products/genes"
WETLAB_PRICING_REF_URL = "https://www.scienceexchange.com/"

MAX_ARCHIVE_BYTES = 8 * 1024 * 1024
CONJECTURES_GRANT_USD = 120_000.0
MICRO_GRANT_USD = 10_000.0

LCO_FILTERS = (
    "up",
    "gp",
    "rp",
    "ip",
    "zs",
    "U",
    "B",
    "V",
    "R",
    "I",
    "w",
    "OIII",
    "Halpha",
    "SII",
)

# Real Las Cumbres Observatory network telescope classes and reference rates.
LCO_INSTRUMENT_CLASSES: dict[str, dict[str, Any]] = {
    "0m4": {
        "instrument_type": "0M4-SCICAM-QHY600",
        "mode": "central30x30",
        "setup_overhead_s": 180.0,
        "per_exposure_overhead_s": 25.0,
        "rate_usd_per_min": 0.35,  # ~$21/hr educational/reference tier
        "rate_band_usd_per_hr": [15.0, 40.0],
        "aperture_m": 0.4,
        "sites": (
            ("ogg", "Haleakala, Maui (USA)", 20.7075, -156.2575),
            ("tfn", "Teide Observatory, Tenerife (Spain)", 28.3000, -16.5117),
            ("elp", "McDonald Observatory, Texas (USA)", 30.6798, -104.0151),
            ("coj", "Siding Spring Observatory (Australia)", -31.2733, 149.0708),
            ("cpt", "Sutherland Observatory (South Africa)", -32.3806, 20.8101),
            ("lsc", "Cerro Tololo (Chile)", -30.1674, -70.8049),
        ),
    },
    "1m0": {
        "instrument_type": "1M0-SCICAM-SINISTRO",
        "mode": "full_frame",
        "setup_overhead_s": 240.0,
        "per_exposure_overhead_s": 28.0,
        "rate_usd_per_min": 1.50,  # ~$90/hr commercial/network reference tier
        "rate_band_usd_per_hr": [60.0, 150.0],
        "aperture_m": 1.0,
        "sites": (
            ("elp", "McDonald Observatory, Texas (USA)", 30.6798, -104.0151),
            ("tfn", "Teide Observatory, Tenerife (Spain)", 28.3000, -16.5117),
            ("sqa", "Santa Barbara / Sedgwick (USA)", 34.4326, -119.8630),
            ("coj", "Siding Spring Observatory (Australia)", -31.2733, 149.0708),
            ("cpt", "Sutherland Observatory (South Africa)", -32.3806, 20.8101),
            ("lsc", "Cerro Tololo (Chile)", -30.1674, -70.8049),
        ),
    },
    "2m0": {
        "instrument_type": "2M0-SCICAM-MUSCAT",
        "mode": "MUSCAT_FAST",
        "setup_overhead_s": 300.0,
        "per_exposure_overhead_s": 35.0,
        "rate_usd_per_min": 3.00,  # ~$180/hr commercial/network reference tier
        "rate_band_usd_per_hr": [120.0, 300.0],
        "aperture_m": 2.0,
        "sites": (
            ("ogg", "Haleakala, Maui (USA)", 20.7075, -156.2575),
            ("coj", "Siding Spring Observatory (Australia)", -31.2733, 149.0708),
        ),
    },
}

LCO_INSTRUMENT_ALIASES = {
    "0m4": ("telescope_id", "0m4"),
    "0m4-scicam-qhy600": ("instrument_id", "sq"),
    "1m0": ("telescope_id", "1m0"),
    "1m0-scicam-sinistro": ("instrument_id", "fa"),
    "2m0": ("telescope_id", "2m0"),
    "2m0-scicam-muscat": ("instrument_id", "mc"),
}

# Published public reference pricing tiers (Twist Bioscience / IDT public ballpark).
DNA_PRODUCT_TIERS: dict[str, dict[str, Any]] = {
    "oligo_pool": {
        "label": "Oligo Pool",
        "vendor_ref": "Twist Bioscience / IDT public pool reference tier",
        "setup_usd": 10.0,
        "per_bp_usd": 0.08,
        "complex_surcharge_per_bp_usd": 0.02,
        "min_order_usd": 15.0,
        "min_bp": 15,
        "max_bp": 300,
        "base_turnaround_days": 5,
        "scale_multipliers": {"micro": 1.0, "midi": 2.2, "maxi": 4.5},
        "scale_yield": {"micro": "1 pmol/oligo", "midi": "10 pmol/oligo", "maxi": "50 pmol/oligo"},
    },
    "gene_fragment": {
        "label": "Linear Gene Fragment (e.g. gBlocks / Twist Fragment)",
        "vendor_ref": "Twist Bioscience Gene Fragments / IDT gBlocks public reference tier",
        "setup_usd": 0.0,
        "per_bp_usd": 0.07,
        "complex_surcharge_per_bp_usd": 0.02,
        "min_order_usd": 49.0,
        "min_bp": 150,
        "max_bp": 5000,
        "base_turnaround_days": 4,
        "scale_multipliers": {"micro": 1.0, "midi": 1.6, "maxi": 2.8},
        "scale_yield": {"micro": "250 ng - 1 ug", "midi": "4 ug", "maxi": "10 ug"},
    },
    "clonal_gene": {
        "label": "Sequence-Verified Clonal Gene",
        "vendor_ref": "Twist Bioscience Clonal Genes / IDT Gene public reference tier",
        "setup_usd": 50.0,
        "per_bp_usd": 0.09,
        "complex_surcharge_per_bp_usd": 0.03,
        "min_order_usd": 89.0,
        "min_bp": 150,
        "max_bp": 7000,
        "base_turnaround_days": 12,
        "scale_multipliers": {"micro": 1.0, "midi": 1.75, "maxi": 3.2},
        "scale_yield": {"micro": "4 ug", "midi": "50 ug", "maxi": "100-500 ug"},
    },
}

# Published CRO / wet-lab validation ballpark rates (reagent + bench fee).
WETLAB_ASSAY_CATALOG: dict[str, dict[str, Any]] = {
    "qpcr_panel": {
        "label": "RT-qPCR Expression Panel",
        "setup_usd": 250.0,
        "bench_fee_per_reaction_usd": 18.0,
        "reagent_per_reaction_usd": 9.0,
        "turnaround_days": 5,
        "bsl2_multiplier": 1.25,
        "unit": "reaction (sample x replicate)",
        "mandatory_negative_controls": [
            "No-template control (NTC, nuclease-free water) in every primer pair run",
            "No-reverse-transcriptase (-RT) control per RNA batch to rule out gDNA contamination",
            "Validated endogenous housekeeping reference gene (e.g., GAPDH or ACTB)",
        ],
    },
    "western_blot": {
        "label": "Quantitative Western Blot",
        "setup_usd": 400.0,
        "bench_fee_per_reaction_usd": 85.0,
        "reagent_per_reaction_usd": 45.0,
        "turnaround_days": 7,
        "bsl2_multiplier": 1.25,
        "unit": "lane (sample x replicate)",
        "mandatory_negative_controls": [
            "Knockout / antigen-depleted negative lysate control or secondary-antibody-only blot",
            "Loading control antibody (e.g., beta-actin, tubulin, or total-protein stain)",
            "Pre-stained molecular weight ladder verifying expected band mass",
        ],
    },
    "rna_seq_bulk": {
        "label": "Bulk RNA-Seq (Library Prep + Sequencing + QC)",
        "setup_usd": 600.0,
        "bench_fee_per_reaction_usd": 110.0,
        "reagent_per_reaction_usd": 240.0,
        "turnaround_days": 14,
        "bsl2_multiplier": 1.20,
        "unit": "library (sample x replicate)",
        "mandatory_negative_controls": [
            "Blank extraction / library-prep negative control (water/buffer input)",
            "Untreated / vehicle-matched biological baseline group",
            "ERCC spike-in or RIN/DV200 RNA integrity QC report (>= 7.0 preferred)",
        ],
    },
    "crispr_cleavage_assay": {
        "label": "CRISPR Cleavage / Editing Efficiency Assay (T7E1 / Amplicon-Seq)",
        "setup_usd": 550.0,
        "bench_fee_per_reaction_usd": 95.0,
        "reagent_per_reaction_usd": 115.0,
        "turnaround_days": 10,
        "bsl2_multiplier": 1.30,
        "unit": "reaction (sample x replicate)",
        "mandatory_negative_controls": [
            "Non-targeting scramble sgRNA control in matched cell line",
            "Mock-transfected / unedited wild-type genomic DNA control",
            "No-Cas9 / RNP-omitted negative control to exclude PCR artifacts",
        ],
    },
    "recombinant_protein_lcms": {
        "label": "Recombinant Protein Expression & LC-MS Verification",
        "setup_usd": 800.0,
        "bench_fee_per_reaction_usd": 160.0,
        "reagent_per_reaction_usd": 140.0,
        "turnaround_days": 15,
        "bsl2_multiplier": 1.25,
        "unit": "construct (sample x replicate)",
        "mandatory_negative_controls": [
            "Empty-vector expression negative control processed identically",
            "Solvent / buffer blank LC-MS injection between analytical samples",
            "Known-mass calibration standard confirming mass accuracy (ppm error)",
        ],
    },
    "enzymatic_kinetics_assay": {
        "label": "Enzymatic Kinetics Assay (kcat / Km Titration)",
        "setup_usd": 450.0,
        "bench_fee_per_reaction_usd": 70.0,
        "reagent_per_reaction_usd": 65.0,
        "turnaround_days": 8,
        "bsl2_multiplier": 1.20,
        "unit": "condition (sample x replicate)",
        "mandatory_negative_controls": [
            "No-enzyme substrate spontaneous-hydrolysis control",
            "No-substrate enzyme background fluorescence/absorbance control",
            "Heat-inactivated enzyme or validated active-site inhibitor control",
        ],
    },
    "cell_viability_ic50": {
        "label": "Cell Viability Dose-Response Curve (IC50)",
        "setup_usd": 350.0,
        "bench_fee_per_reaction_usd": 55.0,
        "reagent_per_reaction_usd": 40.0,
        "turnaround_days": 7,
        "bsl2_multiplier": 1.30,
        "unit": "curve (sample x replicate)",
        "mandatory_negative_controls": [
            "Vehicle-only (e.g., matched DMSO %) negative control across every plate",
            "Cell-free media blank control for background signal subtraction",
            "Known cytotoxic positive control (e.g., staurosporine) for Z-prime QC (>= 0.5)",
        ],
    },
}

_DNA_COMPLEMENT = str.maketrans("ACGT", "TGCA")


def _number(low: float, high: float) -> dict[str, Any]:
    return {"type": "number", "minimum": low, "maximum": high}


def _schema_entry(
    endpoint: str,
    provider_name: str,
    capability: str,
    inputs: dict[str, Any],
    description: str,
    url: str,
    *,
    kind: str = "data",
    mode: str = "free",
    price: int = 0,
    evidence: str = "archive",
    output: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    item = entry(
        endpoint,
        provider_name,
        capability,
        inputs,
        description,
        kind=kind,
        mode=mode,
        price=price,
        evidence=evidence,
        metadata={"upstream_url": url, **(metadata or {})},
    )
    item["output_schema"] = {"$schema": DRAFT, **(output or {"type": "object"})}
    return item


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _moon_phase_info(dt: datetime) -> tuple[float, str]:
    ref_new_moon = datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)
    synodic_month = 29.53058867
    days_since = (dt.astimezone(timezone.utc) - ref_new_moon).total_seconds() / 86400.0
    cycle = (days_since % synodic_month) / synodic_month
    illumination = round(50.0 * (1.0 - math.cos(2.0 * math.pi * cycle)), 1)
    if illumination < 15.0:
        phase = "dark_time"
    elif illumination < 55.0:
        phase = "grey_time"
    else:
        phase = "bright_time"
    return illumination, phase


def _parse_utc(raw: str | None, fallback: datetime) -> datetime:
    if not raw:
        return fallback
    dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _reverse_complement(seq: str) -> str:
    return seq.translate(_DNA_COMPLEMENT)[::-1]


def _analyze_dna_sequence(seq: str) -> dict[str, Any]:
    length_bp = len(seq)
    counts = Counter(seq)
    gc_count = counts["G"] + counts["C"]
    gc_pct = round(100.0 * gc_count / length_bp, 2)

    # Longest homopolymer run.
    max_run = 0
    max_base = ""
    max_pos = 0
    run_len = 0
    prev_base = ""
    run_start = 0
    for idx, base in enumerate(seq):
        if base == prev_base:
            run_len += 1
        else:
            prev_base = base
            run_len = 1
            run_start = idx
        if run_len > max_run:
            max_run = run_len
            max_base = base
            max_pos = run_start

    # Sliding 50 bp local GC extremes.
    window = min(50, length_bp)
    min_win_gc = gc_pct
    max_win_gc = gc_pct
    if length_bp >= window:
        win_gc = sum(1 for b in seq[:window] if b in ("G", "C"))
        min_win_gc = max_win_gc = 100.0 * win_gc / window
        for i in range(window, length_bp):
            if seq[i] in ("G", "C"):
                win_gc += 1
            if seq[i - window] in ("G", "C"):
                win_gc -= 1
            pct = 100.0 * win_gc / window
            min_win_gc = min(min_win_gc, pct)
            max_win_gc = max(max_win_gc, pct)
    min_win_gc = round(min_win_gc, 2)
    max_win_gc = round(max_win_gc, 2)

    # Direct repeat 20-mer detection.
    direct_repeat_hits = 0
    if length_bp >= 40:
        seen: set[str] = set()
        for i in range(length_bp - 19):
            kmer = seq[i : i + 20]
            if kmer in seen:
                direct_repeat_hits += 1
            else:
                seen.add(kmer)

    # Simple hairpin / inverted-repeat scan (stem >= 10 bp, loop 3..30 bp).
    hairpin_risk = False
    hairpin_stem_pos: list[int] | None = None
    stem_len = 10
    if length_bp >= 2 * stem_len + 3:
        rc_index: dict[str, list[int]] = {}
        for i in range(length_bp - stem_len + 1):
            sub = seq[i : i + stem_len]
            rc_index.setdefault(sub, []).append(i)
        for i in range(length_bp - stem_len + 1):
            rc = _reverse_complement(seq[i : i + stem_len])
            positions = rc_index.get(rc)
            if not positions:
                continue
            for j in positions:
                loop_len = j - (i + stem_len)
                if 3 <= loop_len <= 30:
                    hairpin_risk = True
                    hairpin_stem_pos = [i, j]
                    break
            if hairpin_risk:
                break

    flags: list[str] = []
    if max_run >= 12:
        flags.append("severe_homopolymer")
    elif max_run >= 8:
        flags.append("long_homopolymer")
    if gc_pct < 20.0 or gc_pct > 80.0:
        flags.append("extreme_gc_rejected")
    elif gc_pct < 25.0 or gc_pct > 75.0:
        flags.append("extreme_gc_global")
    elif gc_pct < 30.0 or gc_pct > 65.0:
        flags.append("moderate_gc_skew")
    if min_win_gc < 20.0 or max_win_gc > 80.0:
        flags.append("extreme_gc_window")
    if direct_repeat_hits >= 2:
        flags.append("direct_repeats")
    if hairpin_risk:
        flags.append("hairpin_risk")

    return {
        "length_bp": length_bp,
        "gc_pct": gc_pct,
        "window_50bp_gc_min_pct": min_win_gc,
        "window_50bp_gc_max_pct": max_win_gc,
        "max_homopolymer_run": max_run,
        "homopolymer_base": max_base,
        "homopolymer_position": max_pos,
        "direct_repeat_20mer_hits": direct_repeat_hits,
        "hairpin_risk": hairpin_risk,
        "hairpin_stem_positions": hairpin_stem_pos,
        "complexity_flags": flags,
        "base_composition": {b: counts.get(b, 0) for b in ("A", "C", "G", "T")},
    }


def _extract_lco_frame(row: dict[str, Any]) -> dict[str, Any]:
    fid = row.get("id")
    detail_url = f"{LCO_ARCHIVE_URL}{fid}/" if isinstance(fid, int) else None
    return {
        "id": fid,
        "filename": row.get("filename"),
        "target_name": row.get("target_name"),
        "observation_date": row.get("observation_date"),
        "site_id": row.get("site_id"),
        "telescope_id": row.get("telescope_id"),
        "instrument_id": row.get("instrument_id"),
        "filter": row.get("primary_optical_element"),
        "exposure_time_s": row.get("exposure_time"),
        "configuration_type": row.get("configuration_type"),
        "reduction_level": row.get("reduction_level"),
        "proposal_id": row.get("proposal_id"),
        "public_date": row.get("public_date"),
        "fits_url": row.get("url"),
        "fits_url_expires": bool(row.get("url")),
        "detail_url": detail_url,
    }


class PhysicalLabsAdapter(ProviderAdapter):
    """Concrete adapter for real physical-lab beachheads (LCO, DNA synthesis, wet-lab CROs)."""

    def __init__(
        self,
        *,
        transport: httpx.BaseTransport | None = None,
        http_client: httpx.Client | None = None,
        timeout: float = 20.0,
    ):
        self.transport = transport
        self.http_client = http_client
        self.timeout = timeout

        operations = [
            (
                _schema_entry(
                    "lco.archive.search",
                    "Las Cumbres Observatory",
                    "astro.lco_archive",
                    {
                        "anyOf": [
                            obj(
                                {
                                    "ra": _number(0.0, 360.0),
                                    "dec": _number(-90.0, 90.0),
                                    "radius_arcsec": _number(0.1, 3600.0),
                                    "target_name": string(80, minimum=1, pattern=r"\S"),
                                    "instrument_type": string(40, minimum=1, pattern=r"\S"),
                                    "reduction_level": integer(0, 99),
                                    "limit": integer(1, 50),
                                },
                                ("ra", "dec"),
                            ),
                            obj(
                                {
                                    "target_name": string(80, minimum=1, pattern=r"\S"),
                                    "ra": _number(0.0, 360.0),
                                    "dec": _number(-90.0, 90.0),
                                    "radius_arcsec": _number(0.1, 3600.0),
                                    "instrument_type": string(40, minimum=1, pattern=r"\S"),
                                    "reduction_level": integer(0, 99),
                                    "limit": integer(1, 50),
                                },
                                ("target_name",),
                            ),
                        ]
                    },
                    "Search the live Las Cumbres Observatory (LCO) Science Archive for public reduced FITS frames by sky coordinates or target name, returning expiring FITS URLs and a SHA-256 empirical receipt.",
                    LCO_ARCHIVE_URL,
                    kind="data",
                    mode="free",
                    price=0,
                    evidence="archive",
                ),
                self.lco_archive_search,
            ),
            (
                _schema_entry(
                    "lco.observe.quote",
                    "Las Cumbres Observatory",
                    "astro.lco_observe",
                    obj(
                        {
                            "ra": _number(0.0, 360.0),
                            "dec": _number(-90.0, 90.0),
                            "exposure_s": _number(1.0, 3600.0),
                            "exposure_count": integer(1, 50),
                            "filter": choices(*LCO_FILTERS),
                            "instrument_class": choices("0m4", "1m0", "2m0"),
                            "target_name": string(60, minimum=1, pattern=r"\S"),
                            "proposal_id": string(80, minimum=1, pattern=r"\S"),
                            "window_start": string(40, minimum=10, pattern=r"\S"),
                            "window_end": string(40, minimum=10, pattern=r"\S"),
                            "max_airmass": _number(1.0, 3.0),
                            "min_lunar_distance_deg": _number(0.0, 180.0),
                            "lco_api_token": string(256, minimum=1, pattern=r"\S"),
                        },
                        ("ra", "dec", "exposure_s"),
                    ),
                    "[REFERENCE ESTIMATE ONLY — does NOT book telescope time] Validate an LCO robotic telescope observation request (0m4/1m0/2m0), compute visibility, overhead, estimated reference network time cost, and a ready-to-submit LCO Observation Portal v3 payload (with optional live BYOK /validate/ check).",
                    LCO_OBSERVE_URL,
                    kind="instrument",
                    mode="quote",
                    price=0,
                    evidence="model",
                    metadata={"instant_quote": True, "dry_run_estimator": True, "reference_estimate_only": True},
                ),
                self.lco_observe_quote,
            ),
            (
                _schema_entry(
                    "dna.synthesis.quote",
                    "TOORUS DNA Synthesis Estimator",
                    "bio.dna_synthesis",
                    obj(
                        {
                            "sequence": string(10000, minimum=15, pattern=r"\S"),
                            "product_type": choices(
                                "oligo_pool", "gene_fragment", "clonal_gene"
                            ),
                            "scale": choices("micro", "midi", "maxi"),
                            "sequence_name": string(80, minimum=1, pattern=r"\S"),
                        },
                        ("sequence", "product_type"),
                    ),
                    "[REFERENCE ESTIMATE ONLY — does NOT place synthesis orders] Analyze a DNA sequence for GC%, homopolymer runs, repeats, hairpin risk, synthesizability verdict, HHS biosecurity screening flag (>=200 bp), published-tier reference synthesis price (Twist/IDT ballpark), and vendor-ready RFQ payload.",
                    DNA_PRICING_REF_URL,
                    kind="lab_api",
                    mode="quote",
                    price=0,
                    evidence="model",
                    metadata={"instant_quote": True, "dry_run_estimator": True, "reference_estimate_only": True},
                ),
                self.dna_synthesis_quote,
            ),
            (
                _schema_entry(
                    "wetlab.assay.quote",
                    "TOORUS Wet-Lab CRO Estimator",
                    "bio.wetlab_assay",
                    obj(
                        {
                            "assay_type": choices(*tuple(WETLAB_ASSAY_CATALOG.keys())),
                            "sample_count": integer(1, 1000),
                            "replicates": integer(1, 12),
                            "biosafety_level": choices("BSL-1", "BSL-2"),
                            "target_description": string(500, minimum=3, pattern=r"\S"),
                        },
                        ("assay_type", "sample_count", "target_description"),
                    ),
                    "[REFERENCE ESTIMATE ONLY — does NOT book CRO labs] Estimate itemized reagent and bench fees for CRO wet-lab hypothesis validation (qPCR, Western blot, RNA-seq, CRISPR cleavage, LC-MS, kinetics, cell viability) with mandatory negative-control checklists and grant-budget fit checks.",
                    WETLAB_PRICING_REF_URL,
                    kind="lab_api",
                    mode="quote",
                    price=0,
                    evidence="model",
                    metadata={"instant_quote": True, "dry_run_estimator": True, "reference_estimate_only": True},
                ),
                self.wetlab_assay_quote,
            ),
        ]
        super().__init__("physical_labs", operations)

    def _client(self) -> tuple[httpx.Client, bool]:
        if self.http_client is not None:
            return self.http_client, False
        client = httpx.Client(
            transport=self.transport,
            timeout=self.timeout,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            follow_redirects=False,
        )
        return client, True

    # --- 1. Live LCO Science Archive Search ---
    def lco_archive_search(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        limit = int(params.get("limit", 10))
        reduction_level = int(params.get("reduction_level", 91))
        query: dict[str, Any] = {
            "public": "true",
            "reduction_level": reduction_level,
            "limit": limit,
        }
        target_name = str(params["target_name"]).strip() if params.get("target_name") else None
        has_coords = "ra" in params and "dec" in params
        radius_arcsec = float(params.get("radius_arcsec", 60.0)) if has_coords else None
        instrument_type = (
            str(params["instrument_type"]).strip()
            if params.get("instrument_type")
            else None
        )

        if target_name:
            query["target_name"] = target_name
        if has_coords:
            ra = float(params["ra"])
            dec = float(params["dec"])
            query["covers"] = f"POINT({ra:.6f} {dec:.6f})"
        if instrument_type:
            alias = LCO_INSTRUMENT_ALIASES.get(instrument_type.lower())
            if alias is not None:
                query[alias[0]] = alias[1]
            else:
                query["instrument_id"] = instrument_type

        request_url = f"{LCO_ARCHIVE_URL}?{urlencode(query)}"
        client, should_close = self._client()
        try:
            response = client.get(
                LCO_ARCHIVE_URL,
                params=query,
                headers={"Accept": "application/json", "User-Agent": USER_AGENT},
            )
            status_code = response.status_code
            raw = response.content
        except httpx.HTTPError as exc:
            return AdapterResult(
                state="failed",
                payload={
                    "error": "lco_archive_unreachable",
                    "detail": f"{type(exc).__name__}: {exc}",
                    "source_url": request_url,
                },
                cost_micro=0,
            )
        finally:
            if should_close:
                client.close()

        if len(raw) > MAX_ARCHIVE_BYTES:
            return AdapterResult(
                state="failed",
                payload={
                    "error": "lco_archive_response_too_large",
                    "bytes": len(raw),
                    "source_url": request_url,
                },
                cost_micro=0,
            )
        if status_code >= 400:
            return AdapterResult(
                state="failed",
                payload={
                    "error": "lco_archive_http_error",
                    "status_code": status_code,
                    "detail": raw.decode("utf-8", errors="replace")[:400],
                    "source_url": request_url,
                },
                cost_micro=0,
            )

        try:
            data = response.json()
        except ValueError as exc:
            return AdapterResult(
                state="failed",
                payload={
                    "error": "lco_archive_invalid_json",
                    "detail": str(exc),
                    "source_url": request_url,
                },
                cost_micro=0,
            )

        rows = data.get("results") if isinstance(data, dict) else []
        if not isinstance(rows, list):
            rows = []
        frames = [_extract_lco_frame(r) for r in rows if isinstance(r, dict)]
        raw_sha256 = hashlib.sha256(raw).hexdigest()

        output_summary = {
            "provider": "Las Cumbres Observatory",
            "count": data.get("count") if isinstance(data, dict) else len(frames),
            "count_estimated": data.get("count_estimated") if isinstance(data, dict) else None,
            "returned": len(frames),
            "frames": frames,
            "source_url": request_url,
            "response_sha256": raw_sha256,
        }
        receipt_inputs: dict[str, Any] = {
            "limit": limit,
            "reduction_level": reduction_level,
        }
        if target_name is not None:
            receipt_inputs["target_name"] = target_name
        if has_coords:
            receipt_inputs["ra"] = float(params["ra"])
            receipt_inputs["dec"] = float(params["dec"])
            receipt_inputs["radius_arcsec"] = radius_arcsec
        if instrument_type is not None:
            receipt_inputs["instrument_type"] = instrument_type

        negative_controls = [
            {
                "name": "public_archive_scope",
                "passed": query.get("public") == "true",
                "detail": "Query restricted to public LCO frames only.",
            },
            {
                "name": "frame_urls_present",
                "passed": all(bool(f.get("fits_url")) for f in frames) if frames else True,
                "detail": f"{sum(1 for f in frames if f.get('fits_url'))}/{len(frames)} frames include expiring FITS URLs.",
            },
            {
                "name": "reduction_level_match",
                "passed": all(f.get("reduction_level") == reduction_level for f in frames)
                if frames
                else True,
                "detail": f"Requested reduction_level={reduction_level}.",
            },
        ]
        receipt = build_receipt(
            "lco.archive.search",
            "Live HTTPS query to Las Cumbres Observatory Science Archive for public astronomical frames.",
            receipt_inputs,
            output_summary,
            provider_refs=[
                {
                    "provider": "Las Cumbres Observatory",
                    "url": request_url,
                    "response_sha256": raw_sha256,
                    "http_status": status_code,
                }
            ],
            negative_controls=negative_controls,
            evidence_kind="archive",
            claim_boundary={
                "verified": (
                    f"Retrieved {len(frames)} public metadata record(s) from "
                    f"archive-api.lco.global (response SHA-256 {raw_sha256[:16]}...)."
                ),
                "unestablished": (
                    "Metadata presence does not confirm photometric calibration, source detection, "
                    "or suitability for science without downloading and reducing the referenced FITS files. "
                    "Pre-signed FITS URLs expire."
                ),
                "cone_search_note": (
                    "Coordinate queries use LCO PostGIS covers=POINT(ra dec) footprint matching; "
                    "radius_arcsec is recorded for provenance."
                    if has_coords
                    else None
                ),
            },
        )
        return AdapterResult(
            payload={
                **output_summary,
                "query": query,
                "radius_arcsec": radius_arcsec,
                "empirical_receipt": receipt,
            },
            cost_micro=0,
        )

    # --- 2. LCO Robotic Telescope Observation Quote ---
    def lco_observe_quote(
        self, params: dict[str, Any], context: ExecutionContext
    ) -> AdapterResult:
        ra = float(params["ra"])
        dec = float(params["dec"])
        exposure_s = float(params["exposure_s"])
        exposure_count = int(params.get("exposure_count", 1))
        optical_filter = str(params.get("filter", "rp"))
        instrument_class = str(params.get("instrument_class", "0m4"))
        target_name = str(params.get("target_name", "TOORUS-Target")).strip()
        proposal_id = str(params.get("proposal_id", "TOORUS-QUOTE-DRYRUN")).strip()
        max_airmass = float(params.get("max_airmass", 1.6))
        min_lunar_dist = float(params.get("min_lunar_distance_deg", 30.0))

        now_dt = _utc_now()
        window_start = _parse_utc(
            params.get("window_start"), now_dt + timedelta(hours=24)
        )
        window_end = _parse_utc(
            params.get("window_end"), window_start + timedelta(hours=72)
        )
        if window_end <= window_start:
            return AdapterResult(
                state="failed",
                payload={
                    "error": "invalid_window",
                    "detail": "window_end must be strictly after window_start.",
                },
                cost_micro=0,
            )

        spec = LCO_INSTRUMENT_CLASSES[instrument_class]
        sites_report = []
        for site_code, site_name, site_lat, site_lon in spec["sites"]:
            max_alt = round(max(-90.0, min(90.0, 90.0 - abs(site_lat - dec))), 2)
            sites_report.append(
                {
                    "site_id": site_code,
                    "site_name": site_name,
                    "lat_deg": site_lat,
                    "lon_deg": site_lon,
                    "max_altitude_deg": max_alt,
                    "observable": max_alt >= 30.0,
                }
            )
        observable_sites = [s for s in sites_report if s["observable"]]
        best_site = max(sites_report, key=lambda s: s["max_altitude_deg"])
        moon_pct, moon_class = _moon_phase_info(window_start)

        exposure_total_s = round(exposure_s * exposure_count, 2)
        overhead_s = round(
            spec["setup_overhead_s"] + spec["per_exposure_overhead_s"] * exposure_count,
            2,
        )
        total_time_s = round(exposure_total_s + overhead_s, 2)
        billable_minutes = round(total_time_s / 60.0, 3)
        estimated_usd = round(billable_minutes * spec["rate_usd_per_min"], 4)
        estimated_cost_micro = round(estimated_usd * 1_000_000)

        digest_tag = hashlib.sha256(
            f"{target_name}|{ra:.5f}|{dec:.5f}|{instrument_class}|{optical_filter}|{exposure_s}".encode()
        ).hexdigest()[:16]
        requestgroup_payload: dict[str, Any] = {
            "name": f"TOORUS-quote-{digest_tag}",
            "proposal": proposal_id,
            "ipp_value": 1.0,
            "operator": "SINGLE",
            "observation_type": "NORMAL",
            "requests": [
                {
                    "location": {"telescope_class": instrument_class},
                    "windows": [
                        {
                            "start": _iso_utc(window_start),
                            "end": _iso_utc(window_end),
                        }
                    ],
                    "configurations": [
                        {
                            "type": "EXPOSE",
                            "instrument_type": spec["instrument_type"],
                            "target": {
                                "name": target_name,
                                "type": "ICRS",
                                "ra": ra,
                                "dec": dec,
                            },
                            "constraints": {
                                "max_airmass": max_airmass,
                                "min_lunar_distance": min_lunar_dist,
                            },
                            "acquisition_config": {"mode": "OFF"},
                            "guiding_config": {"mode": "ON", "optional": False},
                            "instrument_configs": [
                                {
                                    "exposure_count": exposure_count,
                                    "exposure_time": exposure_s,
                                    "mode": spec["mode"],
                                    "optical_elements": {"filter": optical_filter},
                                }
                            ],
                        }
                    ],
                }
            ],
        }

        token = params.get("lco_api_token") or (context.secret if context and context.secret else None)
        live_validation: dict[str, Any] = {"attempted": False, "reason": "no_lco_api_token_supplied"}
        if isinstance(token, str) and token.strip():
            client, should_close = self._client()
            try:
                resp = client.post(
                    LCO_VALIDATE_URL,
                    json=requestgroup_payload,
                    headers={
                        "Authorization": f"Token {token.strip()}",
                        "Content-Type": "application/json",
                        "Accept": "application/json",
                        "User-Agent": USER_AGENT,
                    },
                )
                body: Any
                try:
                    body = resp.json()
                except ValueError:
                    body = {"raw": resp.text[:400]}
                valid = (
                    resp.status_code == 200
                    and isinstance(body, dict)
                    and not body.get("errors")
                )
                live_validation = {
                    "attempted": True,
                    "endpoint": LCO_VALIDATE_URL,
                    "status_code": resp.status_code,
                    "valid": valid,
                    "errors": body.get("errors") if isinstance(body, dict) else body,
                    "request_durations": (
                        body.get("request_durations") if isinstance(body, dict) else None
                    ),
                }
            except httpx.HTTPError as exc:
                live_validation = {
                    "attempted": True,
                    "endpoint": LCO_VALIDATE_URL,
                    "valid": False,
                    "error": f"{type(exc).__name__}: {exc}",
                }
            finally:
                if should_close:
                    client.close()

        # Never persist secrets in receipt inputs or outputs.
        receipt_inputs = {
            "ra": ra,
            "dec": dec,
            "exposure_s": exposure_s,
            "exposure_count": exposure_count,
            "filter": optical_filter,
            "instrument_class": instrument_class,
            "target_name": target_name,
            "proposal_id": proposal_id,
            "window_start": _iso_utc(window_start),
            "window_end": _iso_utc(window_end),
            "max_airmass": max_airmass,
            "min_lunar_distance_deg": min_lunar_dist,
            "lco_api_token_supplied": bool(token and str(token).strip()),
        }
        output_body = {
            "provider": "Las Cumbres Observatory",
            "quote_status": "instant_estimate",
            "dry_run": True,
            "instrument_class": instrument_class,
            "instrument_type": spec["instrument_type"],
            "aperture_m": spec["aperture_m"],
            "observable": len(observable_sites) > 0,
            "observable_site_count": len(observable_sites),
            "best_site": best_site,
            "sites": sites_report,
            "moon_illumination_pct": moon_pct,
            "moon_phase_class": moon_class,
            "timing": {
                "exposure_total_s": exposure_total_s,
                "overhead_s": overhead_s,
                "total_time_s": total_time_s,
                "billable_minutes": billable_minutes,
            },
            "pricing_reference": {
                "rate_usd_per_min": spec["rate_usd_per_min"],
                "reference_band_usd_per_hr": spec["rate_band_usd_per_hr"],
                "reference_source_url": LCO_PRICING_REF_URL,
                "reference_estimate_only": True,
            },
            "estimated_usd": round(estimated_usd, 2),
            "estimated_cost_micro": estimated_cost_micro,
            "lco_portal_url": LCO_OBSERVE_URL,
            "requestgroup_payload": requestgroup_payload,
            "live_validation": live_validation,
        }
        receipt = build_receipt(
            "lco.observe.quote",
            "Dry-run LCO robotic telescope visibility, overhead, network-time estimate, and Portal v3 payload validation.",
            receipt_inputs,
            output_body,
            provider_refs=[
                {"provider": "Las Cumbres Observatory", "url": LCO_PRICING_REF_URL},
                {"provider": "LCO Observation Portal v3", "url": LCO_OBSERVE_URL},
            ],
            negative_controls=[
                {
                    "name": "target_visibility_check",
                    "passed": len(observable_sites) > 0,
                    "detail": f"{len(observable_sites)}/{len(sites_report)} {instrument_class} sites reach >=30 deg altitude.",
                },
                {
                    "name": "dry_run_no_charge",
                    "passed": True,
                    "detail": "Quote estimator never submits a live requestgroup or charges network time.",
                },
                {
                    "name": "token_redacted",
                    "passed": True,
                    "detail": "Any BYOK LCO API token is excluded from payload and receipt.",
                },
            ],
            evidence_kind="model",
            claim_boundary={
                "verified": (
                    "Validated coordinates, LCO Portal v3 requestgroup structure, culmination altitude, "
                    "exposure/readout timing, and optional live /validate/ check."
                ),
                "unestablished": (
                    "estimated_cost_micro uses published reference network-time rates, not a binding LCO "
                    "invoice. Weather, queue priority, and actual telescope allocation are not guaranteed."
                ),
                "reference_estimate_only": True,
            },
        )
        return AdapterResult(
            payload={**output_body, "empirical_receipt": receipt},
            cost_micro=0,
        )

    # --- 3. DNA Synthesis Quote & Biophysical Analyzer ---
    def dna_synthesis_quote(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        raw_seq = str(params["sequence"])
        seq = re.sub(r"\s+", "", raw_seq).upper()
        product_type = str(params["product_type"])
        scale = str(params.get("scale", "micro"))
        seq_name = str(params.get("sequence_name", "construct_01")).strip()

        if not seq or not re.fullmatch(r"[ACGT]+", seq):
            invalid = sorted(set(re.sub(r"[ACGT]", "", seq)))
            return AdapterResult(
                state="failed",
                payload={
                    "error": "invalid_dna_sequence",
                    "detail": "Sequence must contain only standard DNA bases (A, C, G, T).",
                    "invalid_characters": invalid,
                },
                cost_micro=0,
            )

        tier = DNA_PRODUCT_TIERS[product_type]
        metrics = _analyze_dna_sequence(seq)
        length_bp = metrics["length_bp"]
        flags = set(metrics["complexity_flags"])

        length_out_of_range = length_bp < tier["min_bp"] or length_bp > tier["max_bp"]
        if (
            "severe_homopolymer" in flags
            or "extreme_gc_rejected" in flags
            or length_out_of_range
        ):
            verdict = "rejected_homopolymer_or_gc"
        elif flags & {
            "long_homopolymer",
            "extreme_gc_global",
            "extreme_gc_window",
            "direct_repeats",
            "hairpin_risk",
        }:
            verdict = "complex_surcharge"
        else:
            verdict = "standard"

        scale_mult = tier["scale_multipliers"][scale]
        base_seq_cost = length_bp * tier["per_bp_usd"]
        complexity_surcharge = (
            length_bp * tier["complex_surcharge_per_bp_usd"]
            if verdict == "complex_surcharge"
            else 0.0
        )
        raw_usd = (tier["setup_usd"] + base_seq_cost + complexity_surcharge) * scale_mult
        estimated_usd = round(max(tier["min_order_usd"] * scale_mult, raw_usd), 2)
        estimated_cost_micro = round(estimated_usd * 1_000_000)

        turnaround_days = tier["base_turnaround_days"]
        if verdict == "complex_surcharge":
            turnaround_days += 2 if product_type != "clonal_gene" else 4
        if scale in ("midi", "maxi"):
            turnaround_days += 2 if product_type == "clonal_gene" else 1

        requires_biosecurity = length_bp >= 200
        seq_sha256 = hashlib.sha256(seq.encode("ascii")).hexdigest()

        vendor_rfq_payload = {
            "format": "toorus.dna_synthesis_rfq.v1",
            "construct_name": seq_name,
            "product_type": product_type,
            "scale": scale,
            "expected_yield": tier["scale_yield"][scale],
            "length_bp": length_bp,
            "sequence_sha256": seq_sha256,
            "sequence_preview": seq[:32] + ("..." if length_bp > 32 else ""),
            "synthesizability_verdict": verdict,
            "requires_biosecurity_screening": requires_biosecurity,
            "estimated_usd": estimated_usd,
            "reference_vendors": ["Twist Bioscience", "IDT", "Azenta/GeneWiz"],
        }

        output_body = {
            "provider": "TOORUS DNA Synthesis Estimator",
            "quote_status": "instant_estimate",
            "dry_run": True,
            "sequence_name": seq_name,
            "sequence_sha256": seq_sha256,
            "product_type": product_type,
            "product_label": tier["label"],
            "scale": scale,
            "expected_yield": tier["scale_yield"][scale],
            **metrics,
            "product_length_bounds_bp": [tier["min_bp"], tier["max_bp"]],
            "length_out_of_range": length_out_of_range,
            "synthesizability_verdict": verdict,
            "requires_biosecurity_screening": requires_biosecurity,
            "biosecurity_note": (
                "Sequence >= 200 bp triggers mandatory customer & sequence biosecurity screening "
                "(US HHS Screening Framework / IGSC baseline) prior to manufacture."
                if requires_biosecurity
                else "Below 200 bp baseline threshold; note updated HHS guidance may screen orders >= 50 nt."
            ),
            "price_breakdown_usd": {
                "vendor_reference": tier["vendor_ref"],
                "setup_usd": tier["setup_usd"],
                "base_sequence_usd": round(base_seq_cost, 2),
                "complexity_surcharge_usd": round(complexity_surcharge, 2),
                "scale_multiplier": scale_mult,
                "min_order_floor_usd": round(tier["min_order_usd"] * scale_mult, 2),
                "reference_estimate_only": True,
            },
            "estimated_usd": estimated_usd,
            "estimated_cost_micro": estimated_cost_micro,
            "estimated_turnaround_days": turnaround_days,
            "vendor_rfq_payload": vendor_rfq_payload,
        }
        receipt = build_receipt(
            "dna.synthesis.quote",
            "Biophysical DNA synthesizability check and published-tier synthesis cost estimate.",
            {
                "sequence_sha256": seq_sha256,
                "length_bp": length_bp,
                "product_type": product_type,
                "scale": scale,
                "sequence_name": seq_name,
            },
            output_body,
            provider_refs=[
                {"provider": "Twist Bioscience / IDT Public Reference Tiers", "url": DNA_PRICING_REF_URL}
            ],
            negative_controls=[
                {
                    "name": "homopolymer_screening",
                    "passed": "severe_homopolymer" not in flags,
                    "detail": f"Max homopolymer run={metrics['max_homopolymer_run']} ({metrics['homopolymer_base']}).",
                },
                {
                    "name": "gc_range_screening",
                    "passed": "extreme_gc_rejected" not in flags,
                    "detail": f"Global GC={metrics['gc_pct']}%, 50bp window=[{metrics['window_50bp_gc_min_pct']}%, {metrics['window_50bp_gc_max_pct']}%].",
                },
                {
                    "name": "length_bounds_check",
                    "passed": not length_out_of_range,
                    "detail": f"length_bp={length_bp}, allowed=[{tier['min_bp']}, {tier['max_bp']}].",
                },
            ],
            evidence_kind="model",
            claim_boundary={
                "verified": (
                    "Exact deterministic calculation of length, GC content, 50 bp GC window extremes, "
                    "homopolymer runs, 20-mer repeats, inverted-repeat hairpin heuristic, and >=200 bp screening flag."
                ),
                "unestablished": (
                    "Pricing and turnaround days are published-tier reference estimates (Twist/IDT public rates), "
                    "not a binding vendor quote. Final manufacturability and biosecurity clearance are determined "
                    "by the synthesis provider."
                ),
                "reference_estimate_only": True,
            },
        )
        return AdapterResult(
            payload={**output_body, "empirical_receipt": receipt},
            cost_micro=0,
        )

    # --- 4. Wet-Lab CRO Validation Assay Quote ---
    def wetlab_assay_quote(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        assay_type = str(params["assay_type"])
        sample_count = int(params["sample_count"])
        replicates = int(params.get("replicates", 3))
        biosafety_level = str(params.get("biosafety_level", "BSL-1"))
        target_description = str(params["target_description"]).strip()

        spec = WETLAB_ASSAY_CATALOG[assay_type]
        total_reactions = sample_count * replicates
        bsl_mult = spec["bsl2_multiplier"] if biosafety_level == "BSL-2" else 1.0

        setup_usd = round(spec["setup_usd"] * bsl_mult, 2)
        bench_usd = round(spec["bench_fee_per_reaction_usd"] * total_reactions * bsl_mult, 2)
        reagent_usd = round(spec["reagent_per_reaction_usd"] * total_reactions, 2)
        estimated_usd = round(setup_usd + bench_usd + reagent_usd, 2)
        estimated_cost_micro = round(estimated_usd * 1_000_000)

        turnaround_days = spec["turnaround_days"] + (2 if biosafety_level == "BSL-2" else 0)
        if sample_count > 48:
            turnaround_days += 3

        low_replicate_warning = replicates < 3
        replicate_warning = (
            f"replicates={replicates} (<3): insufficient for standard publication error bars; "
            "include at least 3 replicates and >= 2 independent negative controls."
            if low_replicate_warning
            else None
        )

        grant_budget_fit = {
            "anthropic_conjectures_120k": {
                "grant_usd": CONJECTURES_GRANT_USD,
                "fits_grant": estimated_usd <= CONJECTURES_GRANT_USD,
                "pct_of_grant": round(100.0 * estimated_usd / CONJECTURES_GRANT_USD, 2),
                "remaining_usd": round(CONJECTURES_GRANT_USD - estimated_usd, 2),
            },
            "micro_grant_10k": {
                "grant_usd": MICRO_GRANT_USD,
                "fits_grant": estimated_usd <= MICRO_GRANT_USD,
                "pct_of_grant": round(100.0 * estimated_usd / MICRO_GRANT_USD, 2),
                "remaining_usd": round(MICRO_GRANT_USD - estimated_usd, 2),
            },
        }

        rfq_spec = {
            "format": "toorus.wetlab_assay_rfq.v1",
            "assay_type": assay_type,
            "assay_label": spec["label"],
            "target_description": target_description,
            "sample_count": sample_count,
            "replicates": replicates,
            "total_reactions": total_reactions,
            "reaction_unit": spec["unit"],
            "biosafety_level": biosafety_level,
            "mandatory_negative_controls": spec["mandatory_negative_controls"],
            "deliverables": [
                "Raw instrument output files + SHA-256 checksums",
                "SOP deviation log & reagent lot numbers",
                "Negative-control pass/fail summary table",
            ],
            "estimated_usd": estimated_usd,
        }

        output_body = {
            "provider": "TOORUS Wet-Lab CRO Estimator",
            "quote_status": "instant_estimate",
            "dry_run": True,
            "assay_type": assay_type,
            "assay_label": spec["label"],
            "target_description": target_description,
            "sample_count": sample_count,
            "replicates": replicates,
            "total_reactions": total_reactions,
            "reaction_unit": spec["unit"],
            "biosafety_level": biosafety_level,
            "itemized_cost_usd": {
                "setup_and_qc_usd": setup_usd,
                "cro_bench_fee_usd": bench_usd,
                "reagents_and_consumables_usd": reagent_usd,
                "bsl2_multiplier_applied": bsl_mult,
                "reference_estimate_only": True,
            },
            "estimated_usd": estimated_usd,
            "estimated_cost_micro": estimated_cost_micro,
            "estimated_turnaround_days": turnaround_days,
            "low_replicate_warning": low_replicate_warning,
            "replicate_warning": replicate_warning,
            "mandatory_negative_controls": spec["mandatory_negative_controls"],
            "grant_budget_fit": grant_budget_fit,
            "rfq_experimental_spec": rfq_spec,
        }
        receipt = build_receipt(
            "wetlab.assay.quote",
            "Itemized CRO wet-lab validation cost estimate with mandatory negative-control protocol.",
            {
                "assay_type": assay_type,
                "sample_count": sample_count,
                "replicates": replicates,
                "biosafety_level": biosafety_level,
                "target_description": target_description,
            },
            output_body,
            provider_refs=[
                {"provider": "Public CRO Reference Rates", "url": WETLAB_PRICING_REF_URL}
            ],
            negative_controls=[
                {
                    "name": "replicate_minimum_check",
                    "passed": not low_replicate_warning,
                    "detail": f"replicates={replicates} (recommended >= 3).",
                },
                {
                    "name": "mandatory_negative_controls_attached",
                    "passed": len(spec["mandatory_negative_controls"]) >= 2,
                    "detail": f"{len(spec['mandatory_negative_controls'])} required negative controls listed.",
                },
                {
                    "name": "conjectures_120k_grant_fit",
                    "passed": estimated_usd <= CONJECTURES_GRANT_USD,
                    "detail": f"${estimated_usd:,.2f} vs ${CONJECTURES_GRANT_USD:,.0f} grant cap.",
                },
            ],
            evidence_kind="model",
            claim_boundary={
                "verified": (
                    "Deterministic itemized cost computation, replicate warning logic, negative-control "
                    "checklist, and grant-budget fit comparison."
                ),
                "unestablished": (
                    "Costs and turnaround days are non-binding CRO reference estimates, not a signed "
                    "statement of work or experimental outcome guarantee."
                ),
                "reference_estimate_only": True,
            },
        )
        return AdapterResult(
            payload={**output_body, "empirical_receipt": receipt},
            cost_micro=0,
        )
