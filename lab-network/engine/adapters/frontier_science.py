"""Frontier scientific archives, empirical falsification batteries, and telescope quoting."""

from __future__ import annotations

import csv
import hashlib
import io
import ipaddress
import json
import math
import re
import statistics
import struct
import threading
import time
import zlib
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx
from jsonschema import Draft202012Validator

from ..catalog import AdapterResult, ExecutionContext
from ..rate_limits import (
    DEFAULT_ARCHIVE_CACHE,
    ArchiveResponseCache,
    should_bypass_cache,
)
from ..verify_receipt import build_receipt
from . import DRAFT, ProviderAdapter, choices, entry, integer, obj, string

USER_AGENT = "Toorus/0.3.0 (https://toorus.shunyaekam.com; frontier-science-adapter)"

GAIA_TAP_URL = "https://gea.esac.esa.int/tap-server/tap/sync"
MAST_API_URL = "https://mast.stsci.edu/api/v0/invoke"
IRSA_WISE_URL = "https://irsa.ipac.caltech.edu/TAP/sync"
JPL_HORIZONS_URL = "https://ssd.jpl.nasa.gov/api/horizons.api"
MPC_NEOCP_URL = "https://www.minorplanetcenter.net/iau/NEO/neocp.txt"
NIST_ASD_URL = "https://physics.nist.gov/cgi-bin/ASD/lines1.pl"
USGS_LIDAR_URL = "https://tnmaccess.nationalmap.gov/api/v1/products"
OSM_OVERPASS_URL = "https://overpass-api.de/api/interpreter"
NCBI_ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
NCBI_ESUMMARY_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
OPENALEX_WORKS_URL = "https://api.openalex.org/works"
GTDB_SEARCH_URL = "https://gtdb-api.ecogenomic.org/search/gtdb"
ITELESCOPE_URL = "https://www.itelescope.net/"
SIMBAD_TAP_URL = "https://simbad.cfa.harvard.edu/simbad/sim-tap/sync"
VIZIER_ASU_URL = "https://vizier.cfa.harvard.edu/viz-bin/asu-tsv"
CHEMBL_ACTIVITY_URL = "https://www.ebi.ac.uk/chembl/api/data/activity.json"
SIMBAD_TIMEOUT = httpx.Timeout(connect=4.0, read=8.0, write=4.0, pool=4.0)
UPSTREAM_MIRRORS: dict[str, tuple[str, ...]] = {
    SIMBAD_TAP_URL: (SIMBAD_TAP_URL,),
    VIZIER_ASU_URL: (
        VIZIER_ASU_URL,
        VIZIER_ASU_URL,
    ),
    OSM_OVERPASS_URL: (
        OSM_OVERPASS_URL,
        "https://overpass.kumi.systems/api/interpreter",
    ),
}
RETRYABLE_STATUS_CODES = frozenset({429, 502, 503, 504})
REDIRECT_STATUS_CODES = frozenset({301, 302, 303, 307, 308})
MAX_ARCHIVE_RESPONSE_BYTES = 16 * 1024 * 1024
MAX_FITS_PIXELS = 4_000_000
FITS_ALLOWED_HOSTS = frozenset(
    {
        "archive.lco.global",
        "archive-api.lco.global",
        "science-archive.lco.global",
        "archive-lco-global.s3.us-west-2.amazonaws.com",
        "mast.stsci.edu",
        "archive.stsci.edu",
        "irsa.ipac.caltech.edu",
        "data.sdss.org",
        "dr18.sdss.org",
        "archive.eso.org",
        "gea.esac.esa.int",
        "ps1images.stsci.edu",
        "skyview.gsfc.nasa.gov",
    }
)
FITS_MAX_BYTES = 64 * 1024 * 1024

MAST_COLLECTIONS = ("TESS", "JWST", "HST", "KEPLER", "ROMAN")
GAIA_RELEASES = ("dr3", "dr4")
ITELESCOPE_SITES = {
    "new_mexico": {
        "name": "iTelescope New Mexico (Mayhill)",
        "lat": 32.903,
        "lon": -105.528,
        "telescopes": {"faint": "T24 (0.61m CDK)", "medium": "T11 (0.51m CDK)", "bright": "T21 (0.43m CDK)"},
    },
    "siding_spring": {
        "name": "iTelescope Siding Spring (Australia)",
        "lat": -31.273,
        "lon": 149.064,
        "telescopes": {"faint": "T32 (0.43m CDK)", "medium": "T30 (0.51m CDK)", "bright": "T17 (0.43m CDK)"},
    },
    "spain": {
        "name": "iTelescope Spain (Nerpio)",
        "lat": 38.165,
        "lon": -2.327,
        "telescopes": {"faint": "T31 (0.51m CDK)", "medium": "T18 (0.32m CDK)", "bright": "T16 (0.15m Refractor)"},
    },
    "chile": {
        "name": "iTelescope Chile (Rio Hurtado)",
        "lat": -30.472,
        "lon": -70.765,
        "telescopes": {"faint": "T72 (0.51m CDK)", "medium": "T72 (0.51m CDK)", "bright": "T70 (0.13m Refractor)"},
    },
}

QUERY = string(200, minimum=1, pattern=r"\S")
LIMIT = integer(1, 100)

_NEOCP_REGEX = re.compile(
    r"^(?P<desig>\S+)\s+"
    r"(?P<score>\d+)\s+"
    r"(?P<disc>\d{4}\s+\d{2}\s+[\d.]+)\s+"
    r"(?P<ra>[\d.]+)\s+"
    r"(?P<dec>[+-]?[\d.]+)\s+"
    r"(?P<vmag>[\d.]+)\s+"
    r"(?P<note>.*?)\s+"
    r"(?P<nobs>\d+)\s+"
    r"(?P<arc>[\d.]+)\s+"
    r"(?P<hmag>[\d.]+)\s+"
    r"(?P<notseen>[\d.]+)\s*$"
)


def number(low: float, high: float) -> dict[str, Any]:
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


def _finite_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def _clean_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _parse_tap_rows(payload: Any) -> list[dict[str, Any]]:
    """Parse standard IVOA TAP JSON ({metadata, data}) or list-of-dicts payloads."""
    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    if not isinstance(payload, dict):
        raise TypeError("Unexpected TAP payload type")
    raw_data = payload.get("data")
    if not isinstance(raw_data, list):
        return []
    metadata = payload.get("metadata")
    if isinstance(metadata, list) and metadata:
        columns = [
            col.get("name", f"col_{idx}")
            if isinstance(col, dict)
            else str(col)
            for idx, col in enumerate(metadata)
        ]
        rows: list[dict[str, Any]] = []
        for item in raw_data:
            if isinstance(item, dict):
                rows.append(item)
            elif isinstance(item, list):
                rows.append(
                    {
                        columns[idx]: item[idx]
                        for idx in range(min(len(columns), len(item)))
                    }
                )
        return rows
    return [row for row in raw_data if isinstance(row, dict)]


def _parse_neocp_text(text: str) -> list[dict[str, Any]]:
    """Parse MPC neocp.txt fixed-width records into structured NEO objects."""
    parsed: list[dict[str, Any]] = []
    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = _NEOCP_REGEX.match(line)
        if not match:
            continue
        ra_hours = _finite_float(match.group("ra"))
        dec_deg = _finite_float(match.group("dec"))
        vmag = _finite_float(match.group("vmag"))
        arc_days = _finite_float(match.group("arc"))
        h_mag = _finite_float(match.group("hmag"))
        not_seen_days = _finite_float(match.group("notseen"))
        score = _clean_int(match.group("score"))
        n_obs = _clean_int(match.group("nobs"))
        if None in (ra_hours, dec_deg, vmag, score, n_obs, arc_days, not_seen_days):
            continue
        # MPC NEOCP reports RA in decimal hours (0..24); convert to degrees.
        ra_deg = round(ra_hours * 15.0, 5) if ra_hours <= 24.0 else round(ra_hours, 5)
        parsed.append(
            {
                "temp_desig": match.group("desig"),
                "score": score,
                "discovery_date": " ".join(match.group("disc").split()),
                "ra_deg": ra_deg,
                "dec_deg": round(dec_deg, 5),
                "vmag": vmag,
                "status_note": " ".join(match.group("note").split()),
                "n_obs": n_obs,
                "arc_days": arc_days,
                "h_mag": h_mag,
                "not_seen_days": not_seen_days,
            }
        )
    return parsed


def _strip_nist_cell(cell: str) -> str:
    value = cell.strip()
    if value.startswith('="') and value.endswith('"'):
        value = value[2:-1]
    return value.strip().strip('"').strip()


def _parse_nist_lines(
    raw_text: str,
    wavelength_nm: float,
    tolerance_nm: float,
    limit: int,
    *,
    default_species: str = "",
) -> list[dict[str, Any]]:
    """Parse NIST ASD TSV/CSV or JSON spectral line responses."""
    stripped = raw_text.strip()
    if not stripped:
        return []
    low_head = stripped[:500].lower()
    if (
        "software error:" in low_head
        or "nist asd : input error" in low_head
        or low_head.startswith(("<!doctype html", "<html", "<h1>"))
    ):
        raise ValueError("NIST ASD returned an HTML error page instead of spectral line data.")
    if stripped.startswith(("{", "[")):
        data = json.loads(stripped)
        rows = data.get("lines", []) if isinstance(data, dict) else data
        results = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            wl = _finite_float(
                row.get("observed_wavelength_nm")
                or row.get("wavelength_nm")
                or row.get("ritz_wavelength_nm")
            )
            if wl is None:
                continue
            delta = abs(wl - wavelength_nm)
            if delta <= tolerance_nm + 1e-9:
                results.append(
                    {
                        "species": str(row.get("species") or row.get("element") or ""),
                        "observed_wavelength_nm": _finite_float(
                            row.get("observed_wavelength_nm") or row.get("wavelength_nm")
                        ),
                        "ritz_wavelength_nm": _finite_float(
                            row.get("ritz_wavelength_nm")
                        ),
                        "rel_intensity": str(row.get("rel_intensity") or ""),
                        "aki": _finite_float(row.get("aki")),
                        "delta_nm": round(delta, 5),
                    }
                )
        results.sort(key=lambda item: item["delta_nm"])
        return results[:limit]

    delimiter = "\t" if "\t" in stripped.splitlines()[0] else ","
    reader = csv.DictReader(io.StringIO(stripped), delimiter=delimiter)
    if not reader.fieldnames:
        return []

    lines: list[dict[str, Any]] = []
    for raw_row in reader:
        row = {
            _strip_nist_cell(k).lower(): _strip_nist_cell(v or "")
            for k, v in raw_row.items()
            if k is not None
        }
        obs_wl = _finite_float(
            row.get("obs_wl_air(nm)")
            or row.get("obs_wl_vac(nm)")
            or row.get("obs_wl(nm)")
            or row.get("observed_wavelength_nm")
        )
        ritz_wl = _finite_float(
            row.get("ritz_wl_air(nm)")
            or row.get("ritz_wl_vac(nm)")
            or row.get("ritz_wl(nm)")
            or row.get("ritz_wavelength_nm")
        )
        wl = obs_wl if obs_wl is not None else ritz_wl
        if wl is None:
            continue
        delta = abs(wl - wavelength_nm)
        if delta > tolerance_nm + 1e-9:
            continue
        element = row.get("element", "")
        sp_num = row.get("sp_num", "")
        species = (
            row.get("spectrum")
            or row.get("species")
            or f"{element} {sp_num}".strip()
            or default_species.strip()
        )
        lines.append(
            {
                "species": species,
                "observed_wavelength_nm": obs_wl,
                "ritz_wavelength_nm": ritz_wl,
                "rel_intensity": row.get("intens") or row.get("rel_intensity") or "",
                "aki": _finite_float(row.get("aki(s^-1)") or row.get("aki")),
                "delta_nm": round(delta, 5),
            }
        )
    lines.sort(key=lambda item: item["delta_nm"])
    return lines[:limit]


def _parse_horizons_result(result_text: str) -> tuple[str | None, list[dict[str, Any]]]:
    target_body = None
    for line in result_text.splitlines():
        if line.strip().startswith("Target body name:"):
            target_body = line.split(":", 1)[1].strip()
            break
    rows: list[dict[str, Any]] = []
    in_block = False
    for line in result_text.splitlines():
        token = line.strip()
        if token == "$$SOE":
            in_block = True
            continue
        if token == "$$EOE":
            break
        if in_block and token:
            parts = token.split()
            rows.append(
                {
                    "epoch_utc": " ".join(parts[:2]) if len(parts) >= 2 else token,
                    "raw_line": token,
                }
            )
    return target_body, rows


def _moon_phase_info(dt: datetime) -> tuple[float, str]:
    """Compute approximate lunar illumination fraction (0..100) and phase name."""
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


class FrontierScienceAdapter(ProviderAdapter):
    """Concrete adapter for frontier multi-archive astronomy, Earth LiDAR, bio, and literature."""

    def __init__(
        self,
        *,
        transport: httpx.BaseTransport | None = None,
        http_client: httpx.Client | None = None,
        fetcher: Callable[..., Any] | None = None,
        timeout: float = 20.0,
        archive_cache: ArchiveResponseCache | None = None,
    ):
        self.transport = transport
        self.http_client = http_client
        self.fetcher = fetcher
        self.timeout = timeout
        if archive_cache is not None:
            self.archive_cache = archive_cache
        elif transport is None and http_client is None and fetcher is None:
            self.archive_cache = DEFAULT_ARCHIVE_CACHE
        else:
            self.archive_cache = ArchiveResponseCache()
        self._pool_lock = threading.Lock()
        self._shared_client: httpx.Client | None = None

        operations = [
            (
                _schema_entry(
                    "gaia.tap.query",
                    "ESA Gaia Archive",
                    "astro.gaia",
                    {
                        "anyOf": [
                            obj(
                                {
                                    "ra": number(0, 360),
                                    "dec": number(-90, 90),
                                    "radius_arcsec": number(0.1, 3600),
                                    "limit": LIMIT,
                                    "release": choices(*GAIA_RELEASES),
                                },
                                ("ra", "dec"),
                            ),
                            obj(
                                {
                                    "source_id": {
                                        "oneOf": [
                                            integer(1),
                                            string(32, minimum=1, pattern=r"^\d+$"),
                                        ]
                                    },
                                    "release": choices(*GAIA_RELEASES),
                                },
                                ("source_id",),
                            ),
                        ]
                    },
                    "Query ESA Gaia DR3/DR4 TAP by sky cone or source_id for astrometry, magnitude, RUWE, and radial velocity.",
                    GAIA_TAP_URL,
                ),
                self.gaia_tap,
            ),
            (
                _schema_entry(
                    "mast.archive.search",
                    "NASA MAST",
                    "astro.mast",
                    obj(
                        {
                            "ra": number(0, 360),
                            "dec": number(-90, 90),
                            "radius_deg": number(0.0001, 5.0),
                            "obs_collection": choices(*MAST_COLLECTIONS),
                            "limit": integer(1, 200),
                        },
                        ("ra", "dec"),
                    ),
                    "Run a NASA MAST cone search across TESS, JWST, HST, Kepler, and Roman archival observations.",
                    MAST_API_URL,
                ),
                self.mast_search,
            ),
            (
                _schema_entry(
                    "irsa.wise.query",
                    "NASA IRSA AllWISE",
                    "astro.wise",
                    obj(
                        {
                            "ra": number(0, 360),
                            "dec": number(-90, 90),
                            "radius_arcsec": number(0.5, 3600),
                            "limit": LIMIT,
                        },
                        ("ra", "dec"),
                    ),
                    "Query NASA IRSA AllWISE TAP catalog for W1-W4 photometry and mid-infrared excess screening.",
                    IRSA_WISE_URL,
                ),
                self.irsa_wise,
            ),
            (
                _schema_entry(
                    "jpl.horizons.ephemeris",
                    "NASA JPL Horizons",
                    "astro.ephemeris",
                    obj(
                        {
                            "command": string(120, minimum=1, pattern=r"\S"),
                            "start_time": string(40, minimum=4, pattern=r"\S"),
                            "stop_time": string(40, minimum=4, pattern=r"\S"),
                            "step_size": string(20, minimum=1, pattern=r"\S"),
                            "center": string(40, minimum=1, pattern=r"\S"),
                        },
                        ("command", "start_time", "stop_time"),
                    ),
                    "Query NASA JPL Horizons for solar-system body or asteroid ephemeris tables.",
                    JPL_HORIZONS_URL,
                ),
                self.jpl_horizons,
            ),
            (
                _schema_entry(
                    "mpc.neocp.list",
                    "IAU Minor Planet Center",
                    "astro.neocp",
                    obj(
                        {
                            "max_vmag": number(0, 30),
                            "min_score": integer(0, 100),
                            "limit": integer(1, 500),
                        }
                    ),
                    "Fetch and parse the live MPC Near-Earth Object Confirmation Page into filterable JSON candidates.",
                    MPC_NEOCP_URL,
                ),
                self.mpc_neocp,
            ),
            (
                _schema_entry(
                    "nist.asd.lines",
                    "NIST Atomic Spectra Database",
                    "spectroscopy.lines",
                    obj(
                        {
                            "wavelength_nm": number(1.0, 100000.0),
                            "tolerance_nm": number(0.001, 50.0),
                            "element": string(
                                20, minimum=1, pattern=r"^[A-Za-z0-9 ]+$"
                            ),
                            "limit": integer(1, 200),
                        },
                        ("wavelength_nm",),
                    ),
                    "Query the NIST Atomic Spectra Database around a target wavelength to falsify spectral spikes against known transitions.",
                    NIST_ASD_URL,
                ),
                self.nist_lines,
            ),
            (
                _schema_entry(
                    "astro.falsify.target",
                    "Toorus Frontier Astronomy",
                    "astro.falsify",
                    obj(
                        {
                            "ra": number(0, 360),
                            "dec": number(-90, 90),
                            "radius_arcsec": number(0.5, 3600),
                            "wavelength_nm": number(1.0, 100000.0),
                            "tolerance_nm": number(0.001, 50.0),
                            "obs_collection": choices(*MAST_COLLECTIONS),
                        },
                        ("ra", "dec"),
                    ),
                    "Run a 1-call multi-archive astronomy falsification battery (Gaia + AllWISE + MAST + optional NIST) with an empirical receipt.",
                    GAIA_TAP_URL,
                ),
                self.astro_falsify,
            ),
            (
                _schema_entry(
                    "usgs.lidar.search",
                    "USGS 3DEP National Map",
                    "earth.lidar",
                    obj(
                        {
                            "lat": number(-90, 90),
                            "lon": number(-180, 180),
                            "radius_km": number(0.05, 50.0),
                            "limit": LIMIT,
                        },
                        ("lat", "lon"),
                    ),
                    "Search USGS 3DEP National Map LiDAR point-cloud and 1m DEM products by coordinates and radius.",
                    USGS_LIDAR_URL,
                ),
                self.usgs_lidar,
            ),
            (
                _schema_entry(
                    "osm.overpass.exclude",
                    "OpenStreetMap Overpass",
                    "earth.exclusion",
                    obj(
                        {
                            "lat": number(-90, 90),
                            "lon": number(-180, 180),
                            "radius_m": number(10, 10000),
                        },
                        ("lat", "lon"),
                    ),
                    "Query OpenStreetMap Overpass around coordinates to detect modern buildings, roads, farms, quarries, or powerlines.",
                    OSM_OVERPASS_URL,
                ),
                self.osm_exclude,
            ),
            (
                _schema_entry(
                    "earth.archaeology.screen",
                    "Toorus Frontier Archaeology",
                    "earth.archaeology",
                    obj(
                        {
                            "lat": number(-90, 90),
                            "lon": number(-180, 180),
                            "radius_km": number(0.05, 50.0),
                            "exclusion_radius_m": number(10, 10000),
                        },
                        ("lat", "lon"),
                    ),
                    "Run a 1-call archaeology candidate screener combining USGS 3DEP LiDAR availability with OSM modern-feature exclusion and an empirical receipt.",
                    USGS_LIDAR_URL,
                ),
                self.earth_archaeology_screen,
            ),
            (
                _schema_entry(
                    "ncbi.geo.search",
                    "NCBI Gene Expression Omnibus",
                    "bio.geo",
                    {
                        "anyOf": [
                            obj(
                                {"query": QUERY, "limit": integer(1, 50)},
                                ("query",),
                            ),
                            obj(
                                {
                                    "accession": string(
                                        32, minimum=3, pattern=r"^GS[EPM]\d+$"
                                    ),
                                    "limit": integer(1, 50),
                                },
                                ("accession",),
                            ),
                        ]
                    },
                    "Search NCBI GEO DataSets via E-utilities (esearch + esummary) by keyword or GSE/GSM/GPL accession.",
                    NCBI_ESEARCH_URL,
                ),
                self.ncbi_geo,
            ),
            (
                _schema_entry(
                    "openalex.works.search",
                    "OpenAlex",
                    "literature.audit",
                    {
                        "anyOf": [
                            obj(
                                {"query": QUERY, "limit": integer(1, 50)},
                                ("query",),
                            ),
                            obj(
                                {
                                    "doi": string(200, minimum=5, pattern=r"\S"),
                                    "limit": integer(1, 50),
                                },
                                ("doi",),
                            ),
                        ]
                    },
                    "Audit scholarly literature via OpenAlex by query or DOI for citations, open-access PDFs, retraction status, and linked datasets.",
                    OPENALEX_WORKS_URL,
                ),
                self.openalex_search,
            ),
            (
                _schema_entry(
                    "gtdb.taxon.lookup",
                    "GTDB Genome Taxonomy Database",
                    "bio.taxonomy",
                    obj(
                        {"query": QUERY, "limit": LIMIT},
                        ("query",),
                    ),
                    "Query the Genome Taxonomy Database (GTDB) API for rapid prokaryotic taxonomy deduplication and novelty screening.",
                    GTDB_SEARCH_URL,
                ),
                self.gtdb_lookup,
            ),
            (
                _schema_entry(
                    "itelescope.observe.quote",
                    "iTelescope",
                    "astro.observe",
                    obj(
                        {
                            "ra": number(0, 360),
                            "dec": number(-90, 90),
                            "vmag": number(-5, 25),
                            "exposure_sec": number(1, 7200),
                            "n_exposures": integer(1, 20),
                            "site": choices(
                                "auto", "new_mexico", "siding_spring", "spain", "chile"
                            ),
                            "obs_utc": string(40, minimum=10, pattern=r"\S"),
                        },
                        ("ra", "dec", "vmag", "exposure_sec"),
                    ),
                    "Compute robotic telescope observability, filter/exposure recommendation, moon-phase note, and instant USD cost quote ($15-$45).",
                    ITELESCOPE_URL,
                    kind="instrument",
                    mode="quote",
                    price=0,
                    evidence="model",
                    metadata={"instant_quote": True, "dry_run_estimator": True},
                ),
                self.itelescope_quote,
            ),
            (
                _schema_entry(
                    "simbad.object.resolve",
                    "CDS SIMBAD",
                    "astro.simbad",
                    {
                        "anyOf": [
                            obj(
                                {
                                    "ra": number(0, 360),
                                    "dec": number(-90, 90),
                                    "radius_arcsec": number(0.5, 600),
                                    "limit": LIMIT,
                                },
                                ("ra", "dec"),
                            ),
                            obj(
                                {
                                    "identifier": QUERY,
                                    "limit": LIMIT,
                                },
                                ("identifier",),
                            ),
                        ]
                    },
                    "Resolve astronomical coordinates or identifiers against CDS SIMBAD for canonical object type, spectral type, radial velocity, and citation count.",
                    SIMBAD_TAP_URL,
                ),
                self.simbad_resolve,
            ),
            (
                _schema_entry(
                    "vizier.catalog.query",
                    "CDS VizieR",
                    "astro.vizier",
                    obj(
                        {
                            "catalog": string(120, minimum=2, pattern=r"^[A-Za-z0-9_./+-]+$"),
                            "ra": number(0, 360),
                            "dec": number(-90, 90),
                            "radius_arcsec": number(0.5, 3600),
                            "limit": LIMIT,
                        },
                        ("catalog", "ra", "dec"),
                    ),
                    "Query any of 26,000+ CDS VizieR catalogs via cone search and return clean normalized JSON without VOTable parsing.",
                    VIZIER_ASU_URL,
                ),
                self.vizier_query,
            ),
            (
                _schema_entry(
                    "astro.fits.reduce",
                    "Toorus FITS Reducer",
                    "astro.fits",
                    obj(
                        {
                            "url": string(1000, minimum=12, pattern=r"^https://"),
                            "max_sources": integer(1, 25),
                        },
                        ("url",),
                    ),
                    "Download and reduce a public astronomical FITS frame server-side into compact JSON (header, background RMS, peak SNR, bright centroids, SHA-256) with an empirical receipt.",
                    "https://archive.lco.global/",
                ),
                self.astro_fits_reduce,
            ),
            (
                _schema_entry(
                    "chembl.bioassay.search",
                    "EBI ChEMBL",
                    "chem.bioassay",
                    {
                        "anyOf": [
                            obj(
                                {
                                    "target_chembl_id": string(
                                        40, minimum=6, pattern=r"^CHEMBL\d+$"
                                    ),
                                    "standard_type": choices("IC50", "Ki", "Kd", "EC50"),
                                    "limit": LIMIT,
                                },
                                ("target_chembl_id",),
                            ),
                            obj(
                                {
                                    "molecule_chembl_id": string(
                                        40, minimum=6, pattern=r"^CHEMBL\d+$"
                                    ),
                                    "standard_type": choices("IC50", "Ki", "Kd", "EC50"),
                                    "limit": LIMIT,
                                },
                                ("molecule_chembl_id",),
                            ),
                        ]
                    },
                    "Query EBI ChEMBL experimental bioassays (IC50/Ki/Kd/EC50) and compress raw pharmacology records server-side into potency statistics and an empirical receipt.",
                    CHEMBL_ACTIVITY_URL,
                ),
                self.chembl_bioassay,
            ),
        ]

        super().__init__("frontier_science", operations)
        self.validators = {
            item["id"]: Draft202012Validator(item["input_schema"])
            for item, _ in operations
        }

    def execute(
        self, endpoint_id: str, params: dict, context: ExecutionContext
    ) -> AdapterResult:
        if endpoint_id != context.endpoint_id:
            return AdapterResult(
                state="failed", payload={"error": "endpoint_context_mismatch"}
            )
        try:
            json.dumps(params, allow_nan=False)
        except (TypeError, ValueError):
            return AdapterResult(
                state="failed", payload={"error": "invalid_science_input"}
            )
        bypass_cache = should_bypass_cache(params, no_cache=context.no_cache)
        validation_params = (
            {k: v for k, v in params.items() if k != "fresh"}
            if isinstance(params, dict) and isinstance(params.get("fresh"), bool)
            else params
        )
        if endpoint_id not in self.validators or not self.validators[
            endpoint_id
        ].is_valid(validation_params):
            return AdapterResult(
                state="failed", payload={"error": "invalid_science_input"}
            )
        cache = self.archive_cache
        if cache is not None and cache.is_cacheable(endpoint_id):
            cached = cache.get(
                endpoint_id, params, no_cache=bypass_cache
            )
            if cached is not None:
                return AdapterResult(payload=cached, cost_micro=0)
        try:
            result = super().execute(endpoint_id, validation_params, context)
        except httpx.HTTPStatusError as error:
            return AdapterResult(
                state="failed",
                payload={
                    "error": "upstream_http_error",
                    "status": error.response.status_code,
                },
            )
        except (httpx.RequestError, OSError, ValueError, TypeError):
            return AdapterResult(
                state="failed", payload={"error": "upstream_unavailable"}
            )
        if (
            cache is not None
            and cache.is_cacheable(endpoint_id)
            and not bypass_cache
            and result.state == "completed"
        ):
            cache.set(endpoint_id, params, result.payload)
        return result

    def close(self) -> None:
        with self._pool_lock:
            if self._shared_client is not None and not self._shared_client.is_closed:
                self._shared_client.close()
                self._shared_client = None

    @staticmethod
    def _validate_redirect_target(url: str, *, allowed_hosts: frozenset[str] | None = None) -> str:
        parsed = urlparse(url)
        if parsed.scheme.lower() != "https":
            raise ValueError(f"Non-HTTPS redirect target blocked: {parsed.scheme}")
        if parsed.username is not None or parsed.password is not None:
            raise ValueError("URL userinfo blocked.")
        if parsed.port is not None and parsed.port != 443:
            raise ValueError(f"Non-443 port blocked: {parsed.port}")
        host = (parsed.hostname or "").lower().rstrip(".")
        if not host or host == "localhost" or host.endswith((".local", ".internal", ".localhost")):
            raise ValueError(f"Disallowed host: {host}")
        try:
            ip = ipaddress.ip_address(host)
        except ValueError:
            ip = None
        if ip is not None:
            raise ValueError(f"IP literal redirect blocked: {host}")
        if allowed_hosts is not None and host not in allowed_hosts:
            raise ValueError(f"Redirect host '{host}' is not in the scientific archive allowlist.")
        return host

    def _stream_bounded(
        self,
        client: httpx.Client,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        data: dict[str, Any] | str | None = None,
        headers: dict[str, str] | None = None,
        max_bytes: int = MAX_ARCHIVE_RESPONSE_BYTES,
        allowed_hosts: frozenset[str] | None = None,
        timeout: httpx.Timeout | float | None = None,
    ) -> tuple[int, bytes, str]:
        current_url = url
        current_method = method
        current_params = params
        current_data = data
        for _hop in range(4):
            stream_kwargs: dict[str, Any] = {
                "params": current_params,
                "data": current_data,
                "headers": headers,
                "follow_redirects": False,
            }
            if timeout is not None:
                stream_kwargs["timeout"] = timeout
            with client.stream(
                current_method,
                current_url,
                **stream_kwargs,
            ) as response:
                if response.status_code in REDIRECT_STATUS_CODES:
                    location = response.headers.get("Location")
                    if not location:
                        response.raise_for_status()
                    next_url = urljoin(current_url, location)
                    self._validate_redirect_target(next_url, allowed_hosts=allowed_hosts)
                    current_url = next_url
                    if response.status_code in {301, 302, 303}:
                        current_method = "GET"
                        current_params = None
                        current_data = None
                    continue
                if response.status_code in RETRYABLE_STATUS_CODES:
                    return response.status_code, b"", ""
                if response.status_code >= 400:
                    response.read()
                    response.raise_for_status()
                buf = bytearray()
                for chunk in response.iter_bytes():
                    buf.extend(chunk)
                    if len(buf) > max_bytes:
                        raise ValueError("Response exceeds size limit.")
                raw_bytes = bytes(buf)
                encoding = response.encoding or "utf-8"
                return response.status_code, raw_bytes, raw_bytes.decode(
                    encoding, errors="replace"
                )
        raise ValueError("Too many redirects from upstream archive.")

    def _build_client(self) -> httpx.Client:
        return httpx.Client(
            transport=self.transport,
            timeout=self.timeout,
            trust_env=False,
            follow_redirects=False,
            limits=httpx.Limits(
                max_connections=64,
                max_keepalive_connections=32,
                keepalive_expiry=60.0,
            ),
            headers={"Accept": "application/json", "User-Agent": USER_AGENT},
        )

    def _get_pooled_client(self) -> httpx.Client:
        with self._pool_lock:
            if self._shared_client is None or self._shared_client.is_closed:
                self._shared_client = self._build_client()
            return self._shared_client

    def _request_raw(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        data: dict[str, Any] | str | None = None,
        headers: dict[str, str] | None = None,
        timeout: httpx.Timeout | float | None = None,
        max_attempts: int | None = None,
    ) -> tuple[bytes, str]:
        merged_headers = {"User-Agent": USER_AGENT, **(headers or {})}
        if self.fetcher is not None:
            result = self.fetcher(
                method, url, params=params, data=data, headers=merged_headers
            )
            if isinstance(result, httpx.Response):
                result.raise_for_status()
                return result.content, result.text
            if isinstance(result, bytes):
                return result, result.decode("utf-8")
            if isinstance(result, str):
                return result.encode("utf-8"), result
            encoded = json.dumps(result, allow_nan=False).encode("utf-8")
            return encoded, encoded.decode("utf-8")

        if self.http_client is not None:
            status_code, raw_bytes, raw_text = self._stream_bounded(
                self.http_client,
                method,
                url,
                params=params,
                data=data,
                headers=merged_headers,
                timeout=timeout,
            )
            if status_code >= 400:
                raise httpx.HTTPStatusError(
                    f"HTTP {status_code}",
                    request=httpx.Request(method, url),
                    response=httpx.Response(status_code),
                )
            return raw_bytes, raw_text

        if self.transport is not None:
            with self._build_client() as client:
                status_code, raw_bytes, raw_text = self._stream_bounded(
                    client,
                    method,
                    url,
                    params=params,
                    data=data,
                    headers=merged_headers,
                    timeout=timeout,
                )
                if status_code >= 400:
                    raise httpx.HTTPStatusError(
                        f"HTTP {status_code}",
                        request=httpx.Request(method, url),
                        response=httpx.Response(status_code),
                    )
                return raw_bytes, raw_text

        client = self._get_pooled_client()
        candidates = UPSTREAM_MIRRORS.get(url, (url,))
        attempts: list[str] = list(candidates)
        if len(attempts) == 1 and max_attempts is None:
            attempts.append(url)
        elif max_attempts is not None:
            attempts = attempts[: max(1, max_attempts)]
        last_error: Exception | None = None
        for idx, target_url in enumerate(attempts):
            try:
                status_code, raw_bytes, raw_text = self._stream_bounded(
                    client,
                    method,
                    target_url,
                    params=params,
                    data=data,
                    headers=merged_headers,
                    timeout=timeout,
                )
                if status_code in RETRYABLE_STATUS_CODES:
                    if idx + 1 < len(attempts):
                        time.sleep(0.25 * (idx + 1))
                        continue
                    raise httpx.HTTPStatusError(
                        f"HTTP {status_code}",
                        request=httpx.Request(method, target_url),
                        response=httpx.Response(status_code),
                    )
                return raw_bytes, raw_text
            except httpx.RequestError as exc:
                last_error = exc
                if idx + 1 < len(attempts):
                    time.sleep(0.25 * (idx + 1))
                    continue
                raise
        if last_error is not None:
            raise last_error
        raise httpx.ConnectError("All upstream mirrors failed.")

    def _request_json(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        data: dict[str, Any] | str | None = None,
        headers: dict[str, str] | None = None,
        timeout: httpx.Timeout | float | None = None,
        max_attempts: int | None = None,
    ) -> Any:
        raw_bytes, _ = self._request_raw(
            method,
            url,
            params=params,
            data=data,
            headers={"Accept": "application/json", **(headers or {})},
            timeout=timeout,
            max_attempts=max_attempts,
        )
        return json.loads(raw_bytes.decode("utf-8"))

    def _request_text(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        data: dict[str, Any] | str | None = None,
        headers: dict[str, str] | None = None,
    ) -> str:
        _, text = self._request_raw(
            method,
            url,
            params=params,
            data=data,
            headers={"Accept": "text/plain,*/*", **(headers or {})},
        )
        return text

    # --- 1. ESA Gaia TAP ---
    def gaia_tap(self, params: dict[str, Any], _context: ExecutionContext) -> AdapterResult:
        release = params.get("release", "dr3")
        table = "gaiadr4.gaia_source" if release == "dr4" else "gaiadr3.gaia_source"
        if "source_id" in params:
            source_id = int(str(params["source_id"]))
            adql = (
                "SELECT TOP 1 source_id, ra, dec, parallax, phot_g_mean_mag, "
                f"ruwe, radial_velocity FROM {table} WHERE source_id = {source_id}"
            )
        else:
            ra = float(params["ra"])
            dec = float(params["dec"])
            radius_arcsec = float(params.get("radius_arcsec", 10.0))
            radius_deg = radius_arcsec / 3600.0
            limit = int(params.get("limit", 20))
            adql = (
                f"SELECT TOP {limit} source_id, ra, dec, parallax, phot_g_mean_mag, "
                f"ruwe, radial_velocity, "
                f"DISTANCE(POINT('ICRS', ra, dec), POINT('ICRS', {ra:.7f}, {dec:.7f})) AS separation_deg "
                f"FROM {table} "
                f"WHERE 1=CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.7f}, {dec:.7f}, {radius_deg:.8f})) "
                "ORDER BY separation_deg ASC"
            )
        raw = self._request_json(
            "GET",
            GAIA_TAP_URL,
            params={
                "REQUEST": "doQuery",
                "LANG": "ADQL",
                "FORMAT": "json",
                "QUERY": adql,
            },
        )
        stars = []
        for row in _parse_tap_rows(raw):
            sep_deg = _finite_float(row.get("separation_deg"))
            entry_row: dict[str, Any] = {
                "source_id": (
                    str(row["source_id"]) if row.get("source_id") is not None else None
                ),
                "ra": _finite_float(row.get("ra")),
                "dec": _finite_float(row.get("dec")),
                "parallax": _finite_float(row.get("parallax")),
                "phot_g_mean_mag": _finite_float(row.get("phot_g_mean_mag")),
                "ruwe": _finite_float(row.get("ruwe")),
                "radial_velocity": _finite_float(row.get("radial_velocity")),
            }
            if sep_deg is not None:
                entry_row["separation_arcsec"] = round(sep_deg * 3600.0, 4)
            stars.append(entry_row)
        return AdapterResult(
            payload={
                "source": "esa_gaia_tap",
                "release": release,
                "query_adql": adql,
                "count": len(stars),
                "stars": stars,
            },
            cost_micro=0,
        )

    # --- 2. NASA MAST Archive ---
    def mast_search(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        ra = float(params["ra"])
        dec = float(params["dec"])
        radius_deg = float(params.get("radius_deg", 0.05))
        obs_collection = params.get("obs_collection")
        limit = int(params.get("limit", 25))
        if obs_collection:
            mast_request: dict[str, Any] = {
                "service": "Mast.Caom.Filtered.Position",
                "format": "json",
                "params": {
                    "columns": "*",
                    "filters": [
                        {
                            "paramName": "obs_collection",
                            "values": [obs_collection],
                        }
                    ],
                    "position": f"{ra}, {dec}, {radius_deg}",
                },
                "pagesize": limit,
                "page": 1,
            }
        else:
            mast_request = {
                "service": "Mast.Caom.Cone",
                "format": "json",
                "params": {"ra": ra, "dec": dec, "radius": radius_deg},
                "pagesize": limit,
                "page": 1,
            }
        raw = self._request_json(
            "POST",
            MAST_API_URL,
            data={"request": json.dumps(mast_request)},
        )
        rows = raw.get("data", []) if isinstance(raw, dict) else []
        observations = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            collection = row.get("obs_collection")
            if obs_collection and collection and collection.upper() != obs_collection:
                continue
            observations.append(
                {
                    "obs_id": row.get("obs_id"),
                    "obs_collection": collection,
                    "instrument_name": row.get("instrument_name"),
                    "filters": row.get("filters"),
                    "target_name": row.get("target_name"),
                    "dataproduct_type": row.get("dataproduct_type"),
                    "t_exptime": _finite_float(row.get("t_exptime")),
                    "ra": _finite_float(row.get("s_ra")),
                    "dec": _finite_float(row.get("s_dec")),
                    "data_url": row.get("dataURL"),
                }
            )
            if len(observations) >= limit:
                break
        return AdapterResult(
            payload={
                "source": "nasa_mast",
                "status": raw.get("status", "COMPLETE") if isinstance(raw, dict) else "COMPLETE",
                "ra": ra,
                "dec": dec,
                "radius_deg": radius_deg,
                "obs_collection": obs_collection,
                "count": len(observations),
                "observations": observations,
            },
            cost_micro=0,
        )

    # --- 3. NASA IRSA AllWISE ---
    def irsa_wise(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        ra = float(params["ra"])
        dec = float(params["dec"])
        radius_arcsec = float(params.get("radius_arcsec", 10.0))
        radius_deg = radius_arcsec / 3600.0
        limit = int(params.get("limit", 20))
        adql = (
            f"SELECT TOP {limit} designation, ra, dec, "
            "w1mpro, w2mpro, w3mpro, w4mpro, w1sigmpro, w2sigmpro, w3sigmpro, w4sigmpro "
            "FROM allwise_p3as_psd "
            f"WHERE CONTAINS(POINT('J2000', ra, dec), CIRCLE('J2000', {ra:.7f}, {dec:.7f}, {radius_deg:.8f})) = 1"
        )
        raw = self._request_json(
            "GET",
            IRSA_WISE_URL,
            params={"QUERY": adql, "FORMAT": "json"},
        )
        sources = []
        for row in _parse_tap_rows(raw):
            w1 = _finite_float(row.get("w1mpro"))
            w2 = _finite_float(row.get("w2mpro"))
            w3 = _finite_float(row.get("w3mpro"))
            w4 = _finite_float(row.get("w4mpro"))
            w1_w2 = round(w1 - w2, 4) if w1 is not None and w2 is not None else None
            w3_w4 = round(w3 - w4, 4) if w3 is not None and w4 is not None else None
            w1_w3 = round(w1 - w3, 4) if w1 is not None and w3 is not None else None
            mid_ir_excess = bool(
                (w1_w2 is not None and w1_w2 >= 0.8)
                or (w3_w4 is not None and w3_w4 >= 1.5)
                or (w1_w3 is not None and w1_w3 >= 1.5)
            )
            sources.append(
                {
                    "designation": row.get("designation"),
                    "ra": _finite_float(row.get("ra")),
                    "dec": _finite_float(row.get("dec")),
                    "w1mpro": w1,
                    "w2mpro": w2,
                    "w3mpro": w3,
                    "w4mpro": w4,
                    "w1_minus_w2": w1_w2,
                    "w3_minus_w4": w3_w4,
                    "w1_minus_w3": w1_w3,
                    "mid_ir_excess": mid_ir_excess,
                }
            )
        return AdapterResult(
            payload={
                "source": "nasa_irsa_allwise",
                "ra": ra,
                "dec": dec,
                "radius_arcsec": radius_arcsec,
                "count": len(sources),
                "any_mid_ir_excess": any(s["mid_ir_excess"] for s in sources),
                "sources": sources,
            },
            cost_micro=0,
        )

    # --- 4. NASA JPL Horizons ---
    def jpl_horizons(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        command = params["command"]
        start_time = params["start_time"]
        stop_time = params["stop_time"]
        step_size = params.get("step_size", "1 d")
        center = params.get("center", "500@399")
        raw = self._request_json(
            "GET",
            JPL_HORIZONS_URL,
            params={
                "format": "json",
                "COMMAND": f"'{command}'",
                "OBJ_DATA": "YES",
                "MAKE_EPHEM": "YES",
                "EPHEM_TYPE": "OBSERVER",
                "CENTER": f"'{center}'",
                "START_TIME": f"'{start_time}'",
                "STOP_TIME": f"'{stop_time}'",
                "STEP_SIZE": f"'{step_size}'",
                "QUANTITIES": "'1,9,20'",
            },
        )
        if not isinstance(raw, dict):
            raise TypeError("Unexpected JPL Horizons payload")
        result_text = str(raw.get("result") or "")
        target_body, ephemeris = _parse_horizons_result(result_text)
        return AdapterResult(
            payload={
                "source": "nasa_jpl_horizons",
                "command": command,
                "target_body": target_body,
                "start_time": start_time,
                "stop_time": stop_time,
                "step_size": step_size,
                "center": center,
                "signature": raw.get("signature"),
                "ephemeris_count": len(ephemeris),
                "ephemeris": ephemeris,
                "raw_excerpt": result_text[:2000],
            },
            cost_micro=0,
        )

    # --- 5. IAU MPC NEOCP ---
    def mpc_neocp(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        text = self._request_text("GET", MPC_NEOCP_URL)
        all_objects = _parse_neocp_text(text)
        max_vmag = params.get("max_vmag")
        min_score = params.get("min_score")
        limit = int(params.get("limit", 100))

        filtered = [
            item
            for item in all_objects
            if (max_vmag is None or item["vmag"] <= float(max_vmag))
            and (min_score is None or item["score"] >= int(min_score))
        ]
        filtered.sort(key=lambda item: (-item["score"], item["vmag"], item["temp_desig"]))
        selected = filtered[:limit]
        return AdapterResult(
            payload={
                "source": "mpc_neocp",
                "total_parsed": len(all_objects),
                "count": len(selected),
                "objects": selected,
            },
            cost_micro=0,
        )

    # --- 6. NIST ASD Spectral Lines ---
    def nist_lines(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        wavelength_nm = float(params["wavelength_nm"])
        tolerance_nm = float(params.get("tolerance_nm", 0.5))
        element = params.get("element", "")
        limit = int(params.get("limit", 50))

        query_params = {
            "spectra": element,
            "low_w": f"{max(0.0, wavelength_nm - tolerance_nm):.4f}",
            "upp_w": f"{wavelength_nm + tolerance_nm:.4f}",
            "unit": "1",
            "de": "0",
            "format": "3",
            "output": "0",
            "page_size": str(limit),
            "line_out": "0",
            "en_unit": "1",
            "show_obs_wl": "1",
            "show_calc_wl": "1",
            "order_out": "0",
            "allowed_out": "1",
            "forbid_out": "1",
            "show_av": "2",
            "remove_js": "on",
            "intens_out": "on",
        }
        try:
            raw_text = self._request_text("GET", NIST_ASD_URL, params=query_params)
            lines = _parse_nist_lines(
                raw_text,
                wavelength_nm,
                tolerance_nm,
                limit,
                default_species=element,
            )
        except (httpx.RequestError, httpx.HTTPStatusError, ValueError) as exc:
            return AdapterResult(
                state="failed",
                payload={
                    "error": "upstream_unavailable",
                    "status": 503,
                    "source": "nist_asd",
                    "message": f"NIST ASD query failed: {exc}",
                    "hint": "Verify wavelength_nm/element parameters or retry; NIST ASD lines1.pl requires de=0, allowed_out=1, forbid_out=1, show_av=2, intens_out=on.",
                },
                cost_micro=0,
            )
        return AdapterResult(
            payload={
                "source": "nist_asd",
                "wavelength_nm": wavelength_nm,
                "tolerance_nm": tolerance_nm,
                "element": element or None,
                "count": len(lines),
                "known_line_match": len(lines) > 0,
                "lines": lines,
            },
            cost_micro=0,
        )

    # --- 7. Composite Astronomy Falsification Battery ---
    def astro_falsify(
        self, params: dict[str, Any], context: ExecutionContext
    ) -> AdapterResult:
        ra = float(params["ra"])
        dec = float(params["dec"])
        radius_arcsec = float(params.get("radius_arcsec", 10.0))
        wavelength_nm = params.get("wavelength_nm")
        tolerance_nm = float(params.get("tolerance_nm", 0.5))
        obs_collection = params.get("obs_collection")

        mast_params: dict[str, Any] = {
            "ra": ra,
            "dec": dec,
            "radius_deg": max(radius_arcsec / 3600.0, 0.005),
            "limit": 20,
        }
        if obs_collection:
            mast_params["obs_collection"] = obs_collection

        gaia_params = {"ra": ra, "dec": dec, "radius_arcsec": radius_arcsec, "limit": 10}
        wise_params = {"ra": ra, "dec": dec, "radius_arcsec": radius_arcsec, "limit": 10}
        nist_params = (
            {
                "wavelength_nm": float(wavelength_nm),
                "tolerance_nm": tolerance_nm,
                "limit": 20,
            }
            if wavelength_nm is not None
            else None
        )

        if self.http_client is None and self.fetcher is None:
            with ThreadPoolExecutor(max_workers=4) as pool:
                gaia_fut = pool.submit(self.gaia_tap, gaia_params, context)
                wise_fut = pool.submit(self.irsa_wise, wise_params, context)
                mast_fut = pool.submit(self.mast_search, mast_params, context)
                nist_fut = (
                    pool.submit(self.nist_lines, nist_params, context)
                    if nist_params is not None
                    else None
                )
                gaia_payload = gaia_fut.result().payload
                wise_payload = wise_fut.result().payload
                mast_payload = mast_fut.result().payload
                nist_payload = nist_fut.result().payload if nist_fut is not None else None
        else:
            gaia_payload = self.gaia_tap(gaia_params, context).payload
            wise_payload = self.irsa_wise(wise_params, context).payload
            mast_payload = self.mast_search(mast_params, context).payload
            nist_payload = (
                self.nist_lines(nist_params, context).payload
                if nist_params is not None
                else None
            )

        flags: list[str] = []
        negative_controls: list[dict[str, Any]] = []

        # Control 1: Gaia astrometric blend / high RUWE check
        high_ruwe = [
            s
            for s in gaia_payload["stars"]
            if s.get("ruwe") is not None and s["ruwe"] > 1.4
        ]
        bright_blend = [
            s
            for s in gaia_payload["stars"]
            if s.get("phot_g_mean_mag") is not None and s["phot_g_mean_mag"] < 12.0
        ]
        if high_ruwe:
            flags.append("gaia_high_ruwe_binary_or_blend")
        if bright_blend:
            flags.append("gaia_bright_neighbor_blend")
        gaia_clean = not high_ruwe and not bright_blend
        negative_controls.append(
            {
                "name": "gaia_astrometry_clean",
                "passed": gaia_clean,
                "detail": (
                    f"{gaia_payload['count']} Gaia sources within {radius_arcsec} arcsec; "
                    f"{len(high_ruwe)} high-RUWE (>1.4), {len(bright_blend)} bright (<12 mag)."
                ),
            }
        )

        # Control 2: AllWISE mid-IR excess check
        wise_excess = bool(wise_payload["any_mid_ir_excess"])
        if wise_excess:
            flags.append("wise_mid_ir_excess_detected")
        negative_controls.append(
            {
                "name": "wise_no_mid_ir_excess",
                "passed": not wise_excess,
                "detail": (
                    f"{wise_payload['count']} AllWISE sources; "
                    f"any_mid_ir_excess={wise_excess}."
                ),
            }
        )

        # Control 3: MAST archival imaging/lightcurve coverage check
        mast_count = int(mast_payload["count"])
        if mast_count > 0:
            flags.append("mast_archival_observations_available")
        else:
            flags.append("no_mast_coverage")
        negative_controls.append(
            {
                "name": "mast_archive_checked",
                "passed": True,
                "detail": f"{mast_count} MAST archival observations found.",
            }
        )

        # Control 4 (optional): NIST known atomic line falsification
        if nist_payload is not None:
            known_match = bool(nist_payload["known_line_match"])
            if known_match:
                flags.append("nist_known_atomic_line_match")
            negative_controls.append(
                {
                    "name": "nist_no_known_atomic_line",
                    "passed": not known_match,
                    "detail": (
                        f"{nist_payload['count']} NIST transitions within "
                        f"+/-{tolerance_nm} nm of {wavelength_nm} nm."
                    ),
                }
            )

        checks_passed = sum(1 for item in negative_controls if item["passed"])
        if any(
            flag in flags
            for flag in (
                "nist_known_atomic_line_match",
                "gaia_high_ruwe_binary_or_blend",
                "gaia_bright_neighbor_blend",
            )
        ):
            verdict = "falsified_known_contaminant"
        elif "wise_mid_ir_excess_detected" in flags:
            verdict = "flagged_ir_excess_review"
        else:
            verdict = "survived_archive_falsification"

        core_summary: dict[str, Any] = {
            "ra": ra,
            "dec": dec,
            "radius_arcsec": radius_arcsec,
            "falsification_verdict": verdict,
            "checks_passed": checks_passed,
            "checks_total": len(negative_controls),
            "flags": flags,
            "negative_controls": negative_controls,
            "archives": {
                "gaia": {
                    "count": gaia_payload["count"],
                    "stars": gaia_payload["stars"],
                },
                "wise": {
                    "count": wise_payload["count"],
                    "any_mid_ir_excess": wise_excess,
                    "sources": wise_payload["sources"],
                },
                "mast": {
                    "count": mast_count,
                    "observations": mast_payload["observations"],
                },
                **(
                    {
                        "nist": {
                            "count": nist_payload["count"],
                            "known_line_match": nist_payload["known_line_match"],
                            "lines": nist_payload["lines"],
                        }
                    }
                    if nist_payload is not None
                    else {}
                ),
            },
        }

        provider_refs = [
            {"provider": "ESA Gaia Archive", "endpoint": "gaia.tap.query", "url": GAIA_TAP_URL},
            {"provider": "NASA IRSA AllWISE", "endpoint": "irsa.wise.query", "url": IRSA_WISE_URL},
            {"provider": "NASA MAST", "endpoint": "mast.archive.search", "url": MAST_API_URL},
        ]
        if nist_payload is not None:
            provider_refs.append(
                {
                    "provider": "NIST Atomic Spectra Database",
                    "endpoint": "nist.asd.lines",
                    "url": NIST_ASD_URL,
                }
            )

        receipt = build_receipt(
            "astro.falsify.target",
            f"Multi-archive astronomy falsification battery at RA={ra}, Dec={dec}, radius={radius_arcsec} arcsec",
            params,
            core_summary,
            provider_refs=provider_refs,
            negative_controls=negative_controls,
            evidence_kind="archive",
            replay_command=f"toorus call astro.falsify.target --json '{json.dumps(params, sort_keys=True)}'",
        )

        return AdapterResult(
            payload={**core_summary, "empirical_receipt": receipt},
            cost_micro=0,
        )

    # --- 8. USGS 3DEP LiDAR ---
    def usgs_lidar(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        lat = float(params["lat"])
        lon = float(params["lon"])
        radius_km = float(params.get("radius_km", 1.0))
        limit = int(params.get("limit", 20))

        dlat = radius_km / 111.32
        dlon = radius_km / (111.32 * max(math.cos(math.radians(lat)), 0.05))
        bbox = f"{lon - dlon:.6f},{lat - dlat:.6f},{lon + dlon:.6f},{lat + dlat:.6f}"

        raw = self._request_json(
            "GET",
            USGS_LIDAR_URL,
            params={
                "datasets": "Lidar Point Cloud (LPC),Digital Elevation Model (DEM) 1 meter",
                "bbox": bbox,
                "max": limit,
                "outputFormat": "JSON",
            },
        )
        items = raw.get("items", []) if isinstance(raw, dict) else []
        products = []
        for item in items[:limit]:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or "")
            fmt = str(item.get("format") or "")
            resolution = item.get("resolution")
            if not resolution:
                if "1 meter" in title.lower() or "1m" in title.lower():
                    resolution = "1m"
                elif "lpc" in title.lower() or "laz" in fmt.lower() or "las" in fmt.lower():
                    resolution = "point_cloud_lpc"
                else:
                    resolution = "unspecified"
            products.append(
                {
                    "title": title,
                    "source_id": item.get("sourceId"),
                    "download_url": item.get("downloadURL"),
                    "publication_date": item.get("publicationDate"),
                    "format": fmt,
                    "resolution": resolution,
                    "size_bytes": _clean_int(item.get("sizeInBytes")),
                }
            )
        return AdapterResult(
            payload={
                "source": "usgs_tnm_3dep",
                "lat": lat,
                "lon": lon,
                "radius_km": radius_km,
                "bbox": bbox,
                "total": _clean_int(raw.get("total")) if isinstance(raw, dict) else len(products),
                "count": len(products),
                "products": products,
            },
            cost_micro=0,
        )

    # --- 9. OSM Overpass Modern-Structure Exclusion ---
    def osm_exclude(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        lat = float(params["lat"])
        lon = float(params["lon"])
        radius_m = float(params.get("radius_m", 250.0))

        overpass_ql = (
            "[out:json][timeout:15];\n"
            "(\n"
            f'  nwr["building"](around:{radius_m:.1f},{lat:.6f},{lon:.6f});\n'
            f'  nwr["highway"](around:{radius_m:.1f},{lat:.6f},{lon:.6f});\n'
            f'  nwr["landuse"~"farmland|farmyard|quarry|industrial|construction"](around:{radius_m:.1f},{lat:.6f},{lon:.6f});\n'
            f'  nwr["power"](around:{radius_m:.1f},{lat:.6f},{lon:.6f});\n'
            ");\n"
            "out tags center 100;"
        )
        raw = self._request_json(
            "POST",
            OSM_OVERPASS_URL,
            data={"data": overpass_ql},
        )
        elements = raw.get("elements", []) if isinstance(raw, dict) else []
        category_counts = {
            "buildings": 0,
            "roads": 0,
            "farms": 0,
            "quarries_industrial": 0,
            "powerlines": 0,
            "other_modern": 0,
        }
        features = []
        for elem in elements:
            if not isinstance(elem, dict):
                continue
            tags = elem.get("tags") or {}
            if "building" in tags:
                category = "buildings"
            elif "highway" in tags:
                category = "roads"
            elif tags.get("landuse") in {"farmland", "farmyard", "orchard"}:
                category = "farms"
            elif tags.get("landuse") in {"quarry", "industrial", "construction"}:
                category = "quarries_industrial"
            elif "power" in tags:
                category = "powerlines"
            else:
                category = "other_modern"
            category_counts[category] += 1
            center = elem.get("center") or {}
            features.append(
                {
                    "osm_type": elem.get("type"),
                    "osm_id": elem.get("id"),
                    "category": category,
                    "name": tags.get("name"),
                    "lat": _finite_float(elem.get("lat") or center.get("lat")),
                    "lon": _finite_float(elem.get("lon") or center.get("lon")),
                    "tags": tags,
                }
            )
        return AdapterResult(
            payload={
                "source": "osm_overpass",
                "lat": lat,
                "lon": lon,
                "radius_m": radius_m,
                "modern_feature_count": len(features),
                "clear_of_modern_structures": len(features) == 0,
                "category_counts": category_counts,
                "features": features,
            },
            cost_micro=0,
        )

    # --- 10. Composite Archaeology Candidate Screener ---
    def earth_archaeology_screen(
        self, params: dict[str, Any], context: ExecutionContext
    ) -> AdapterResult:
        lat = float(params["lat"])
        lon = float(params["lon"])
        radius_km = float(params.get("radius_km", 1.0))
        exclusion_radius_m = float(params.get("exclusion_radius_m", 250.0))

        lidar_params = {"lat": lat, "lon": lon, "radius_km": radius_km, "limit": 20}
        osm_params = {"lat": lat, "lon": lon, "radius_m": exclusion_radius_m}
        if self.http_client is None and self.fetcher is None:
            with ThreadPoolExecutor(max_workers=2) as pool:
                lidar_fut = pool.submit(self.usgs_lidar, lidar_params, context)
                osm_fut = pool.submit(self.osm_exclude, osm_params, context)
                lidar_payload = lidar_fut.result().payload
                osm_payload = osm_fut.result().payload
        else:
            lidar_payload = self.usgs_lidar(lidar_params, context).payload
            osm_payload = self.osm_exclude(osm_params, context).payload

        lidar_tiles = lidar_payload["products"]
        modern_count = int(osm_payload["modern_feature_count"])
        clear = bool(osm_payload["clear_of_modern_structures"])

        if not clear:
            verdict = "excluded_modern_structures"
        elif lidar_tiles:
            verdict = "candidate_clear_with_lidar"
        else:
            verdict = "candidate_clear_no_lidar"

        negative_controls = [
            {
                "name": "osm_clear_of_modern_structures",
                "passed": clear,
                "detail": (
                    f"{modern_count} modern OSM features within {exclusion_radius_m} m."
                ),
            },
            {
                "name": "usgs_lidar_coverage_available",
                "passed": len(lidar_tiles) > 0,
                "detail": (
                    f"{len(lidar_tiles)} USGS 3DEP LiDAR/DEM tiles within {radius_km} km."
                ),
            },
        ]

        core_summary: dict[str, Any] = {
            "lat": lat,
            "lon": lon,
            "radius_km": radius_km,
            "exclusion_radius_m": exclusion_radius_m,
            "verdict": verdict,
            "lidar_tile_count": len(lidar_tiles),
            "lidar_tiles": lidar_tiles,
            "modern_feature_count": modern_count,
            "clear_of_modern_structures": clear,
            "category_counts": osm_payload["category_counts"],
            "negative_controls": negative_controls,
        }

        receipt = build_receipt(
            "earth.archaeology.screen",
            f"Archaeology LiDAR + OSM exclusion screen at lat={lat}, lon={lon}",
            params,
            core_summary,
            provider_refs=[
                {
                    "provider": "USGS 3DEP National Map",
                    "endpoint": "usgs.lidar.search",
                    "url": USGS_LIDAR_URL,
                },
                {
                    "provider": "OpenStreetMap Overpass",
                    "endpoint": "osm.overpass.exclude",
                    "url": OSM_OVERPASS_URL,
                },
            ],
            negative_controls=negative_controls,
            evidence_kind="archive",
            replay_command=f"toorus call earth.archaeology.screen --json '{json.dumps(params, sort_keys=True)}'",
        )

        return AdapterResult(
            payload={**core_summary, "empirical_receipt": receipt},
            cost_micro=0,
        )

    # --- 11. NCBI GEO Search ---
    def ncbi_geo(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        limit = int(params.get("limit", 10))
        if "accession" in params:
            term = f"{params['accession']}[Accession]"
            display_query = params["accession"]
        else:
            term = params["query"]
            display_query = params["query"]

        esearch = self._request_json(
            "GET",
            NCBI_ESEARCH_URL,
            params={
                "db": "gds",
                "term": term,
                "retmax": limit,
                "retmode": "json",
            },
        )
        search_block = esearch.get("esearchresult", {}) if isinstance(esearch, dict) else {}
        idlist = [str(uid) for uid in search_block.get("idlist", [])][:limit]
        total_found = _clean_int(search_block.get("count")) or len(idlist)

        datasets = []
        if idlist:
            esummary = self._request_json(
                "GET",
                NCBI_ESUMMARY_URL,
                params={
                    "db": "gds",
                    "id": ",".join(idlist),
                    "retmode": "json",
                },
            )
            result_block = esummary.get("result", {}) if isinstance(esummary, dict) else {}
            for uid in idlist:
                rec = result_block.get(uid)
                if not isinstance(rec, dict):
                    continue
                datasets.append(
                    {
                        "uid": uid,
                        "accession": rec.get("accession"),
                        "title": rec.get("title"),
                        "organism": rec.get("taxon"),
                        "sample_count": _clean_int(rec.get("n_samples")),
                        "platform": rec.get("gpl"),
                        "summary": rec.get("summary"),
                        "ftp_link": rec.get("ftplink"),
                        "published_date": rec.get("pdat"),
                    }
                )
        return AdapterResult(
            payload={
                "source": "ncbi_geo",
                "query": display_query,
                "total_found": total_found,
                "count": len(datasets),
                "datasets": datasets,
            },
            cost_micro=0,
        )

    # --- 12. OpenAlex Literature Audit ---
    def openalex_search(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        limit = int(params.get("limit", 10))
        oa_select = (
            "id,doi,display_name,title,publication_year,cited_by_count,"
            "best_oa_location,open_access,is_retracted,datasets"
        )
        if "doi" in params:
            clean_doi = re.sub(
                r"^https?://(?:dx\.)?doi\.org/",
                "",
                params["doi"].strip(),
                flags=re.IGNORECASE,
            )
            query_params = {
                "filter": f"doi:https://doi.org/{clean_doi}",
                "per-page": limit,
                "select": oa_select,
            }
        else:
            query_params = {
                "search": params["query"],
                "per-page": limit,
                "select": oa_select,
            }

        raw = self._request_json("GET", OPENALEX_WORKS_URL, params=query_params)
        if isinstance(raw, dict) and "results" in raw:
            items = raw.get("results") or []
            total_found = _clean_int((raw.get("meta") or {}).get("count")) or len(items)
        elif isinstance(raw, dict) and "id" in raw:
            items = [raw]
            total_found = 1
        else:
            items = []
            total_found = 0

        works = []
        for work in items[:limit]:
            if not isinstance(work, dict):
                continue
            best_oa = work.get("best_oa_location") or {}
            open_access = work.get("open_access") or {}
            pdf_url = best_oa.get("pdf_url") or open_access.get("oa_url")
            works.append(
                {
                    "id": work.get("id"),
                    "doi": work.get("doi"),
                    "title": work.get("display_name") or work.get("title"),
                    "publication_year": _clean_int(work.get("publication_year")),
                    "cited_by_count": _clean_int(work.get("cited_by_count")) or 0,
                    "open_access_pdf_url": pdf_url,
                    "is_retracted": bool(work.get("is_retracted", False)),
                    "datasets": list(work.get("datasets") or []),
                }
            )
        return AdapterResult(
            payload={
                "source": "openalex",
                "total_found": total_found,
                "count": len(works),
                "any_retracted": any(w["is_retracted"] for w in works),
                "works": works,
            },
            cost_micro=0,
        )

    # --- 13. GTDB Taxonomy Lookup ---
    def gtdb_lookup(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        query = params["query"]
        limit = int(params.get("limit", 20))
        raw = self._request_json(
            "GET",
            GTDB_SEARCH_URL,
            params={"search": query, "page": 1, "itemsPerPage": limit},
        )
        if isinstance(raw, dict):
            rows = raw.get("rows") or raw.get("results") or []
            total_matches = _clean_int(raw.get("totalRows"))
            if total_matches is None:
                total_matches = len(rows)
        elif isinstance(raw, list):
            rows = raw
            total_matches = len(rows)
        else:
            rows = []
            total_matches = 0

        taxa = []
        for row in rows[:limit]:
            if not isinstance(row, dict):
                continue
            taxa.append(
                {
                    "gid": row.get("gid") or row.get("accession"),
                    "ncbi_org_name": row.get("ncbiOrgName") or row.get("ncbi_org_name"),
                    "domain": row.get("gtdbDomain") or row.get("domain"),
                    "phylum": row.get("gtdbPhylum") or row.get("phylum"),
                    "class": row.get("gtdbClass") or row.get("class"),
                    "order": row.get("gtdbOrder") or row.get("order"),
                    "family": row.get("gtdbFamily") or row.get("family"),
                    "genus": row.get("gtdbGenus") or row.get("genus"),
                    "species": row.get("gtdbSpecies") or row.get("species"),
                    "is_representative": bool(row.get("gtdbRep", False)),
                }
            )
        return AdapterResult(
            payload={
                "source": "gtdb",
                "query": query,
                "total_matches": total_matches,
                "count": len(taxa),
                "candidate_novel_taxon": total_matches == 0,
                "taxa": taxa,
            },
            cost_micro=0,
        )

    # --- 14. iTelescope Robotic Observing Quote ---
    def itelescope_quote(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        ra = float(params["ra"])
        dec = float(params["dec"])
        vmag = float(params["vmag"])
        exposure_sec = float(params["exposure_sec"])
        n_exposures = int(params.get("n_exposures", 3))
        requested_site = params.get("site", "auto")

        if requested_site == "auto":
            site_key = "new_mexico" if dec >= 0.0 else "siding_spring"
        else:
            site_key = requested_site
        site_info = ITELESCOPE_SITES[site_key]

        obs_utc_raw = params.get("obs_utc")
        if obs_utc_raw:
            obs_dt = datetime.fromisoformat(obs_utc_raw.replace("Z", "+00:00"))
            if obs_dt.tzinfo is None:
                obs_dt = obs_dt.replace(tzinfo=timezone.utc)
        else:
            obs_dt = datetime.now(timezone.utc)

        max_alt = round(max(-90.0, min(90.0, 90.0 - abs(site_info["lat"] - dec))), 2)
        observable = max_alt >= 30.0
        moon_pct, moon_class = _moon_phase_info(obs_dt)

        if vmag >= 18.0:
            tier = "faint"
            rec_filter = "Luminance (Clear)" if moon_class != "bright_time" else "Sloan r'"
            rec_exposure_sec = max(exposure_sec, 180.0)
            rate_usd_per_min = 1.65
        elif vmag >= 13.0:
            tier = "medium"
            rec_filter = "Sloan r'" if moon_class == "bright_time" else "Johnson V"
            rec_exposure_sec = exposure_sec
            rate_usd_per_min = 1.25
        else:
            tier = "bright"
            rec_filter = "Johnson V"
            rec_exposure_sec = min(exposure_sec, 60.0)
            rate_usd_per_min = 0.95

        total_imaging_min = (rec_exposure_sec * n_exposures) / 60.0
        overhead_min = 4.0 + 0.5 * n_exposures
        raw_cost = 12.0 + (total_imaging_min + overhead_min) * rate_usd_per_min
        estimated_usd = round(max(15.0, min(45.0, raw_cost)), 2)
        estimated_cost_micro = round(estimated_usd * 1_000_000)

        altitude_note = (
            f"Target reaches {max_alt:.1f} deg max altitude from {site_info['name']} "
            f"({'observable >=30 deg' if observable else 'low altitude <30 deg; consider opposite hemisphere'})."
        )
        moon_note = (
            f"Lunar illumination ~{moon_pct:.1f}% ({moon_class}); "
            + (
                "suitable for deep faint-target photometry."
                if moon_class == "dark_time"
                else "use Sloan r' or narrowband filter to suppress sky background."
            )
        )

        return AdapterResult(
            payload={
                "source": "itelescope_quote_estimator",
                "ra": ra,
                "dec": dec,
                "vmag": vmag,
                "exposure_sec": exposure_sec,
                "n_exposures": n_exposures,
                "obs_utc": obs_dt.astimezone(timezone.utc)
                .isoformat()
                .replace("+00:00", "Z"),
                "observable": observable,
                "max_altitude_deg": max_alt,
                "recommended_site": site_key,
                "site_name": site_info["name"],
                "recommended_telescope": site_info["telescopes"][tier],
                "recommended_filter": rec_filter,
                "recommended_exposure_sec": rec_exposure_sec,
                "moon_illumination_pct": moon_pct,
                "moon_phase_note": moon_note,
                "altitude_note": altitude_note,
                "estimated_usd": estimated_usd,
                "estimated_cost_micro": estimated_cost_micro,
                "dry_run": True,
                "cost_band_usd": [15.0, 45.0],
                "quote_status": "instant_estimate",
            },
            cost_micro=0,
        )

    # --- 15. CDS SIMBAD Canonical Object Resolver ---
    def simbad_resolve(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        limit = int(params.get("limit", 10))
        if "identifier" in params:
            ident = str(params["identifier"]).strip().replace("'", "''")
            adql = (
                f"SELECT TOP {limit} b.main_id, b.ra, b.dec, b.otype_txt, "
                "b.sp_type, b.rvz_radvel, b.nbref "
                "FROM basic AS b JOIN ident AS i ON i.oidref = b.oid "
                f"WHERE i.id = '{ident}'"
            )
            query_mode = "identifier"
        else:
            ra = float(params["ra"])
            dec = float(params["dec"])
            radius_deg = float(params.get("radius_arcsec", 15.0)) / 3600.0
            adql = (
                f"SELECT TOP {limit} main_id, ra, dec, otype_txt, sp_type, "
                "rvz_radvel, nbref, "
                f"DISTANCE(POINT('ICRS', ra, dec), POINT('ICRS', {ra:.7f}, {dec:.7f})) AS sep_deg "
                "FROM basic "
                f"WHERE 1=CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.7f}, {dec:.7f}, {radius_deg:.8f})) "
                "ORDER BY sep_deg ASC"
            )
            query_mode = "cone"

        simbad_error: str | None = None
        try:
            data = self._request_json(
                "GET",
                SIMBAD_TAP_URL,
                params={"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "json", "QUERY": adql},
                timeout=SIMBAD_TIMEOUT,
                max_attempts=1,
            )
            rows = _parse_tap_rows(data)
        except (httpx.RequestError, httpx.HTTPStatusError, ValueError) as exc:
            simbad_error = str(exc) or type(exc).__name__
            if query_mode == "cone":
                try:
                    viz = self.vizier_query(
                        {
                            "catalog": "B/simbad",
                            "ra": params["ra"],
                            "dec": params["dec"],
                            "radius_arcsec": params.get("radius_arcsec", 15.0),
                            "limit": limit,
                        },
                        _context,
                    )
                    if viz.state == "completed":
                        vrows = viz.payload.get("rows") or []
                        objects = [
                            {
                                "main_id": r.get("Main_id") or r.get("main_id") or r.get("ID"),
                                "ra": _finite_float(r.get("RAJ2000") or r.get("RA_ICRS") or r.get("ra")),
                                "dec": _finite_float(r.get("DEJ2000") or r.get("DE_ICRS") or r.get("dec")),
                                "object_type": r.get("Otype") or r.get("otype_txt"),
                                "spectral_type": r.get("SpType") or r.get("sp_type"),
                                "radial_velocity_kms": _finite_float(r.get("RV") or r.get("rvz_radvel")),
                                "reference_count": _clean_int(r.get("Nref") or r.get("nbref")),
                                "separation_arcsec": _finite_float(r.get("_r")),
                            }
                            for r in vrows
                        ]
                        summary = {
                            "query_mode": query_mode,
                            "match_count": len(objects),
                            "known_in_simbad": len(objects) > 0,
                            "objects": objects,
                            "fallback_used": True,
                            "fallback_source": "vizier:B/simbad",
                            "primary_error": simbad_error,
                        }
                        receipt = build_receipt(
                            endpoint_id="simbad.object.resolve",
                            claim_scope="simbad_canonical_identification",
                            inputs=params,
                            outputs={
                                "match_count": len(objects),
                                "known_in_simbad": len(objects) > 0,
                                "fallback_source": "vizier:B/simbad",
                            },
                            provider_refs=[
                                {
                                    "name": "CDS SIMBAD TAP (unavailable)",
                                    "url": SIMBAD_TAP_URL,
                                    "status": "fallback",
                                },
                                {
                                    "name": "CDS VizieR B/simbad (fallback)",
                                    "url": VIZIER_ASU_URL,
                                },
                            ],
                            negative_controls=[
                                {
                                    "name": "not_previously_cataloged_in_simbad",
                                    "passed": len(objects) == 0,
                                    "detail": (
                                        f"Matched {len(objects)} SIMBAD object(s) via VizieR B/simbad fallback."
                                        if objects
                                        else "No canonical SIMBAD object within search radius (via VizieR B/simbad fallback)."
                                    ),
                                }
                            ],
                            evidence_kind="archive",
                            claim_boundary={
                                "verified": "Live CDS VizieR B/simbad fallback resolution (primary CDS SIMBAD TAP unreachable).",
                                "unverified": "Faint uncataloged transients or objects missing from SIMBAD.",
                            },
                        )
                        return AdapterResult(
                            payload={
                                "source": "cds_vizier_b_simbad_fallback",
                                **summary,
                                "empirical_receipt": receipt,
                            },
                            cost_micro=0,
                        )
                except (httpx.RequestError, httpx.HTTPStatusError, ValueError, KeyError, TypeError):
                    pass
            return AdapterResult(
                state="failed",
                payload={
                    "error": "upstream_unavailable",
                    "status": 503,
                    "source": "cds_simbad_tap",
                    "message": f"CDS SIMBAD is unreachable ({simbad_error}).",
                    "fallback_tool": "vizier.catalog.query",
                    "fallback_params": {"catalog": "B/simbad"},
                    "hint": "CDS SIMBAD is unreachable; retry via vizier.catalog.query with catalog='B/simbad'.",
                },
                cost_micro=0,
            )
        objects = []
        for row in rows:
            sep_deg = _finite_float(row.get("sep_deg"))
            objects.append(
                {
                    "main_id": row.get("main_id"),
                    "ra": _finite_float(row.get("ra")),
                    "dec": _finite_float(row.get("dec")),
                    "object_type": row.get("otype_txt"),
                    "spectral_type": row.get("sp_type"),
                    "radial_velocity_kms": _finite_float(row.get("rvz_radvel")),
                    "reference_count": _clean_int(row.get("nbref")),
                    "separation_arcsec": round(sep_deg * 3600.0, 4)
                    if sep_deg is not None
                    else None,
                }
            )
        summary = {
            "query_mode": query_mode,
            "match_count": len(objects),
            "known_in_simbad": len(objects) > 0,
            "objects": objects,
        }
        receipt = build_receipt(
            endpoint_id="simbad.object.resolve",
            claim_scope="simbad_canonical_identification",
            inputs=params,
            outputs={"match_count": len(objects), "known_in_simbad": len(objects) > 0},
            provider_refs=[{"name": "CDS SIMBAD TAP", "url": SIMBAD_TAP_URL}],
            negative_controls=[
                {
                    "name": "not_previously_cataloged_in_simbad",
                    "passed": len(objects) == 0,
                    "detail": (
                        f"Matched {len(objects)} SIMBAD object(s); primary={objects[0]['main_id']} ({objects[0]['object_type']})."
                        if objects
                        else "No canonical SIMBAD object within search radius."
                    ),
                }
            ],
            evidence_kind="archive",
            claim_boundary={
                "verified": "Live CDS SIMBAD TAP resolution for canonical object classification and literature reference count.",
                "unverified": "Faint uncataloged transients or objects missing from SIMBAD.",
            },
        )
        return AdapterResult(
            payload={"source": "cds_simbad_tap", **summary, "empirical_receipt": receipt},
            cost_micro=0,
        )

    # --- 16. CDS VizieR 26,000+ Obscure Catalog Cone Search ---
    def vizier_query(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        catalog = str(params["catalog"]).strip()
        ra = float(params["ra"])
        dec = float(params["dec"])
        radius_arcsec = float(params.get("radius_arcsec", 15.0))
        limit = int(params.get("limit", 10))
        coord = f"{ra:.6f}{dec:+.6f}"
        text = self._request_text(
            "GET",
            VIZIER_ASU_URL,
            params={
                "-source": catalog,
                "-c": coord,
                "-c.rs": f"{radius_arcsec:.3f}",
                "-out.max": str(limit),
            },
        )
        rows = _parse_vizier_tsv(text, limit=limit)
        columns = list(rows[0].keys()) if rows else []
        receipt = build_receipt(
            endpoint_id="vizier.catalog.query",
            claim_scope="vizier_catalog_cone_search",
            inputs=params,
            outputs={"catalog": catalog, "row_count": len(rows), "columns": columns[:20]},
            provider_refs=[{"name": "CDS VizieR CfA Mirror", "url": VIZIER_ASU_URL, "catalog": catalog}],
            negative_controls=[
                {
                    "name": "vizier_matches_found",
                    "passed": len(rows) > 0,
                    "detail": f"Returned {len(rows)} row(s) from VizieR catalog {catalog}.",
                }
            ],
            evidence_kind="archive",
            claim_boundary={
                "verified": f"Live CDS VizieR cone search on catalog {catalog} normalized from ASU-TSV to JSON.",
                "unverified": "Systematic cross-catalog astrometric offsets or unindexed table partitions.",
            },
        )
        return AdapterResult(
            payload={
                "source": "cds_vizier_asu",
                "catalog": catalog,
                "ra": ra,
                "dec": dec,
                "radius_arcsec": radius_arcsec,
                "row_count": len(rows),
                "columns": columns,
                "rows": rows,
                "empirical_receipt": receipt,
            },
            cost_micro=0,
        )

    # --- 17. Server-Side Astronomical FITS Reducer ---
    def astro_fits_reduce(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        url = str(params["url"]).strip()
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "https" or host not in FITS_ALLOWED_HOSTS:
            raise ValueError(f"FITS host '{host}' is not in the scientific archive allowlist.")
        max_sources = int(params.get("max_sources", 10))
        raw = self._fetch_bytes(url, max_bytes=FITS_MAX_BYTES)
        raw_sha256 = hashlib.sha256(raw).hexdigest()
        if raw[:2] == b"\x1f\x8b":
            decompressor = zlib.decompressobj(16 + zlib.MAX_WBITS)
            fits_bytes = decompressor.decompress(raw, FITS_MAX_BYTES + 1)
            if len(fits_bytes) > FITS_MAX_BYTES or decompressor.unconsumed_tail:
                raise ValueError("Decompressed FITS exceeds size limit.")
            tail = decompressor.flush()
            if len(fits_bytes) + len(tail) > FITS_MAX_BYTES:
                raise ValueError("Decompressed FITS exceeds size limit.")
            fits_bytes += tail
        else:
            fits_bytes = raw
        reduced = _reduce_fits_image(fits_bytes, max_sources=max_sources)
        receipt = build_receipt(
            endpoint_id="astro.fits.reduce",
            claim_scope="fits_server_side_photometry_reduction",
            inputs={"url": url, "max_sources": max_sources},
            outputs={
                "raw_sha256": raw_sha256,
                "raw_bytes": len(raw),
                "shape": reduced["shape"],
                "background_median": reduced["background_median"],
                "background_rms": reduced["background_rms"],
                "peak_snr": reduced["peak_snr"],
                "source_count": len(reduced["bright_sources"]),
            },
            provider_refs=[{"name": host, "url": url, "raw_sha256": raw_sha256}],
            negative_controls=[
                {
                    "name": "valid_2d_fits_image",
                    "passed": len(reduced["shape"]) >= 2 and reduced["pixel_count"] > 0,
                    "detail": f"Parsed FITS image shape={reduced['shape']} BITPIX={reduced['bitpix']}.",
                },
                {
                    "name": "nonzero_background_rms",
                    "passed": reduced["background_rms"] > 0.0,
                    "detail": f"Robust sky median={reduced['background_median']}, MAD-sigma={reduced['background_rms']}.",
                },
            ],
            evidence_kind="archive",
            claim_boundary={
                "verified": f"Deterministic server-side FITS reduction on {len(raw)} bytes (SHA-256={raw_sha256}).",
                "unverified": "Calibrated absolute magnitude without zeropoint reference stars.",
            },
        )
        return AdapterResult(
            payload={
                "source": "toorus_fits_reducer",
                "url": url,
                "raw_bytes": len(raw),
                "raw_sha256": raw_sha256,
                **reduced,
                "empirical_receipt": receipt,
            },
            cost_micro=0,
        )

    # --- 18. EBI ChEMBL Experimental Bioassay Compressor ---
    def chembl_bioassay(
        self, params: dict[str, Any], _context: ExecutionContext
    ) -> AdapterResult:
        limit = int(params.get("limit", 25))
        query_params: dict[str, Any] = {"limit": limit, "format": "json"}
        if "target_chembl_id" in params:
            query_params["target_chembl_id"] = params["target_chembl_id"]
        if "molecule_chembl_id" in params:
            query_params["molecule_chembl_id"] = params["molecule_chembl_id"]
        if "standard_type" in params:
            query_params["standard_type"] = params["standard_type"]
        data = self._request_json("GET", CHEMBL_ACTIVITY_URL, params=query_params)
        raw_activities = data.get("activities") or []
        records = []
        pchembl_vals: list[float] = []
        for item in raw_activities:
            pval = _finite_float(item.get("pchembl_value"))
            if pval is not None:
                pchembl_vals.append(pval)
            records.append(
                {
                    "molecule_chembl_id": item.get("molecule_chembl_id"),
                    "target_chembl_id": item.get("target_chembl_id"),
                    "target_pref_name": item.get("target_pref_name"),
                    "standard_type": item.get("standard_type"),
                    "standard_relation": item.get("standard_relation"),
                    "standard_value": _finite_float(item.get("standard_value")),
                    "standard_units": item.get("standard_units"),
                    "pchembl_value": pval,
                    "assay_chembl_id": item.get("assay_chembl_id"),
                    "document_chembl_id": item.get("document_chembl_id"),
                }
            )
        records.sort(key=lambda r: -(r["pchembl_value"] if r["pchembl_value"] is not None else -1.0))
        stats = {
            "total_count": _clean_int((data.get("page_meta") or {}).get("total_count"))
            or len(records),
            "returned_count": len(records),
            "pchembl_count": len(pchembl_vals),
            "pchembl_median": round(statistics.median(pchembl_vals), 3)
            if pchembl_vals
            else None,
            "pchembl_max": round(max(pchembl_vals), 3) if pchembl_vals else None,
            "pchembl_min": round(min(pchembl_vals), 3) if pchembl_vals else None,
        }
        receipt = build_receipt(
            endpoint_id="chembl.bioassay.search",
            claim_scope="chembl_experimental_bioassay_summary",
            inputs=params,
            outputs=stats,
            provider_refs=[{"name": "EBI ChEMBL REST API", "url": CHEMBL_ACTIVITY_URL}],
            negative_controls=[
                {
                    "name": "standardized_pchembl_available",
                    "passed": len(pchembl_vals) > 0,
                    "detail": (
                        f"{len(pchembl_vals)}/{len(records)} records have standardized pChEMBL values (median={stats['pchembl_median']})."
                    ),
                }
            ],
            evidence_kind="archive",
            claim_boundary={
                "verified": "Live EBI ChEMBL experimental bioassay retrieval compressed into pChEMBL potency statistics.",
                "unverified": "Clinical efficacy, selectivity, or assay replication across labs.",
            },
        )
        return AdapterResult(
            payload={
                "source": "ebi_chembl_api",
                "summary": stats,
                "activities": records,
                "empirical_receipt": receipt,
            },
            cost_micro=0,
        )

    def _fetch_bytes(self, url: str, *, max_bytes: int) -> bytes:
        if self.fetcher is not None:
            result = self.fetcher("GET", url)
            if isinstance(result, bytes):
                if len(result) > max_bytes:
                    raise ValueError("Response exceeds size limit.")
                return result
            if isinstance(result, str):
                data = result.encode("latin-1")
                if len(data) > max_bytes:
                    raise ValueError("Response exceeds size limit.")
                return data
            raise ValueError("Custom fetcher returned unsupported FITS payload.")
        if self.http_client is not None:
            status_code, raw_bytes, _ = self._stream_bounded(
                self.http_client,
                "GET",
                url,
                max_bytes=max_bytes,
                allowed_hosts=FITS_ALLOWED_HOSTS,
            )
            if status_code >= 400:
                raise httpx.HTTPStatusError(
                    f"HTTP {status_code}",
                    request=httpx.Request("GET", url),
                    response=httpx.Response(status_code),
                )
            return raw_bytes
        with self._build_client() as client:
            status_code, raw_bytes, _ = self._stream_bounded(
                client,
                "GET",
                url,
                max_bytes=max_bytes,
                allowed_hosts=FITS_ALLOWED_HOSTS,
            )
            if status_code >= 400:
                raise httpx.HTTPStatusError(
                    f"HTTP {status_code}",
                    request=httpx.Request("GET", url),
                    response=httpx.Response(status_code),
                )
            return raw_bytes


def _parse_vizier_tsv(text: str, *, limit: int = 10) -> list[dict[str, Any]]:
    """Parse CDS VizieR ASU-TSV output (skipping comments, units, and dashed rules)."""
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]
    if len(lines) < 3:
        return []
    headers = [h.strip() for h in lines[0].split("\t")]
    # Locate the dashed separator line (usually index 2 after header + units)
    data_start = 1
    for idx in range(1, min(5, len(lines))):
        if set(lines[idx].replace("\t", "").strip()) <= {"-"}:
            data_start = idx + 1
            break
    rows: list[dict[str, Any]] = []
    for raw_line in lines[data_start:]:
        if set(raw_line.replace("\t", "").strip()) <= {"-"}:
            continue
        cells = raw_line.split("\t")
        if len(cells) < 2:
            continue
        row: dict[str, Any] = {}
        for col, cell in zip(headers, cells):
            if not col:
                continue
            val_s = cell.strip()
            if val_s == "":
                row[col] = None
                continue
            fval = _finite_float(val_s)
            row[col] = fval if fval is not None else val_s
        if row:
            rows.append(row)
        if len(rows) >= limit:
            break
    return rows


def _parse_fits_header_cards(block: bytes) -> tuple[dict[str, Any], bool]:
    cards: dict[str, Any] = {}
    ended = False
    for offset in range(0, len(block), 80):
        card = block[offset : offset + 80].decode("ascii", errors="ignore")
        key = card[:8].strip()
        if key == "END":
            ended = True
            break
        if len(card) >= 10 and card[8:10] == "= ":
            raw_val = card[10:].split("/", 1)[0].strip()
            if raw_val.startswith("'") and raw_val.endswith("'"):
                val: Any = raw_val[1:-1].strip()
            elif raw_val in ("T", "F"):
                val = raw_val == "T"
            else:
                try:
                    val = int(raw_val)
                except ValueError:
                    try:
                        val = float(raw_val)
                    except ValueError:
                        val = raw_val
            if key:
                cards[key] = val
    return cards, ended


def _reduce_fits_image(raw: bytes, *, max_sources: int = 10) -> dict[str, Any]:
    """Pure-Python 2880-byte FITS image reducer (supports BITPIX 8, 16, 32, -32, -64)."""
    if len(raw) < 2880 or not raw[:6] == b"SIMPLE":
        raise ValueError("Input is not a valid FITS file.")
    pos = 0
    best_header: dict[str, Any] = {}
    best_data: bytes = b""
    while pos + 2880 <= len(raw):
        header: dict[str, Any] = {}
        ended = False
        while pos + 2880 <= len(raw):
            cards, ended = _parse_fits_header_cards(raw[pos : pos + 2880])
            header.update(cards)
            pos += 2880
            if ended:
                break
        if not ended:
            break
        bitpix = int(header.get("BITPIX", 0))
        naxis = int(header.get("NAXIS", 0))
        dims = [int(header.get(f"NAXIS{i}", 0)) for i in range(1, naxis + 1)]
        n_pix = math.prod(dims) if dims else 0
        byte_len = n_pix * (abs(bitpix) // 8)
        padded = ((byte_len + 2879) // 2880) * 2880
        hdu_data = raw[pos : pos + byte_len]
        pos += padded
        if naxis >= 2 and n_pix > 0 and len(hdu_data) == byte_len:
            best_header = header
            best_data = hdu_data
            break
    if not best_data:
        raise ValueError("No 2D image HDU found in FITS file.")

    bitpix = int(best_header["BITPIX"])
    nx = int(best_header["NAXIS1"])
    ny = int(best_header["NAXIS2"])
    bzero = float(best_header.get("BZERO", 0.0))
    bscale = float(best_header.get("BSCALE", 1.0))
    fmt_map = {8: "B", 16: "h", 32: "i", -32: "f", -64: "d"}
    if bitpix not in fmt_map:
        raise ValueError(f"Unsupported FITS BITPIX={bitpix}.")

    n_frame = nx * ny
    if n_frame <= 0 or n_frame > MAX_FITS_PIXELS:
        raise ValueError(
            f"FITS frame pixel count ({n_frame}) exceeds limit ({MAX_FITS_PIXELS})."
        )
    fmt = ">" + fmt_map[bitpix] * n_frame
    pixels = struct.unpack_from(fmt, best_data, 0)
    vals = [
        p * bscale + bzero
        for p in pixels
        if not (isinstance(p, float) and (math.isnan(p) or math.isinf(p)))
    ]
    if not vals:
        raise ValueError("FITS image contains no finite pixels.")

    # Subsample up to 20,000 evenly spaced pixels for fast robust sky median & MAD-sigma
    step = max(1, len(vals) // 20000)
    sample = vals[::step]
    med = statistics.median(sample)
    mad = statistics.median(abs(v - med) for v in sample)
    rms = 1.4826 * mad if mad > 0 else (statistics.pstdev(sample) if len(sample) > 1 else 0.0)
    peak_val = max(vals)
    min_val = min(vals)
    peak_snr = ((peak_val - med) / rms) if rms > 0 else 0.0

    # Fast local maxima detection above median + 5*rms (stride-safe for large frames)
    thresh = med + 5.0 * rms if rms > 0 else peak_val
    candidates: list[tuple[float, int, int]] = []
    if nx >= 3 and ny >= 3 and rms > 0:
        for y in range(1, ny - 1):
            row_off = y * nx
            for x in range(1, nx - 1):
                raw_p = pixels[row_off + x]
                if isinstance(raw_p, float) and (math.isnan(raw_p) or math.isinf(raw_p)):
                    continue
                v = raw_p * bscale + bzero
                if v < thresh:
                    continue
                if (
                    v >= pixels[row_off + x - 1] * bscale + bzero
                    and v >= pixels[row_off + x + 1] * bscale + bzero
                    and v >= pixels[row_off - nx + x] * bscale + bzero
                    and v >= pixels[row_off + nx + x] * bscale + bzero
                ):
                    candidates.append((v, x, y))
    candidates.sort(key=lambda t: -t[0])
    sources = []
    for v, x, y in candidates:
        if any((x - s["x"]) ** 2 + (y - s["y"]) ** 2 < 25 for s in sources):
            continue
        sources.append(
            {
                "x": x,
                "y": y,
                "peak_flux": round(v, 3),
                "snr": round((v - med) / rms, 2) if rms > 0 else 0.0,
            }
        )
        if len(sources) >= max_sources:
            break

    keep_keys = (
        "OBJECT",
        "TELESCOP",
        "INSTRUME",
        "FILTER",
        "EXPTIME",
        "DATE-OBS",
        "RA",
        "DEC",
        "AIRMASS",
        "OBSERVER",
        "SITE",
    )
    meta = {k.lower(): best_header[k] for k in keep_keys if k in best_header}
    return {
        "bitpix": bitpix,
        "shape": [ny, nx],
        "pixel_count": n_frame,
        "header": meta,
        "background_median": round(med, 4),
        "background_rms": round(rms, 4),
        "min_pixel": round(min_val, 4),
        "max_pixel": round(peak_val, 4),
        "peak_snr": round(peak_snr, 2),
        "bright_sources": sources,
    }
