"""Twelve deterministic, neutral scientific tasks for SciAct-Eval v2.

Prompts NEVER mention TOORUS, ToolUniverse, or any specific tool vendor so all
arms (Plain Bash/Python, Harvard ToolUniverse, TOORUS CLI) are evaluated fairly.
"""

from __future__ import annotations

import gzip
import hashlib
import math
import random
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class EvalTask:
    id: str
    tier: int
    title: str
    timeout_sec: int
    prompt: str
    requires_fault_proxy: bool = False
    generates_sample_fits: bool = False


# Exact deterministic ground truth for T2.1 synthetic 2D FITS image.
FITS_NX = 128
FITS_NY = 96
FITS_BG_MEDIAN = 100.0
FITS_BG_RMS = 5.0
FITS_STAR_X = 64
FITS_STAR_Y = 48
FITS_STAR_PEAK = 450.0  # SNR ~ 70 above sky=100, rms=5


def generate_sample_fits(dest_gz: Path) -> dict[str, Any]:
    """Write a deterministic gzipped 2D IEEE-754 float32 FITS file with a known star."""
    rng = random.Random(20261219)
    pixels: list[float] = []
    for y in range(FITS_NY):
        for x in range(FITS_NX):
            sky = FITS_BG_MEDIAN + rng.gauss(0.0, FITS_BG_RMS)
            dx = x - FITS_STAR_X
            dy = y - FITS_STAR_Y
            star = FITS_STAR_PEAK * math.exp(-0.5 * (dx * dx + dy * dy) / (2.0 * 2.0))
            # Secondary fainter star at (24, 72)
            dx2 = x - 24
            dy2 = y - 72
            star2 = 160.0 * math.exp(-0.5 * (dx2 * dx2 + dy2 * dy2) / (1.8 * 1.8))
            pixels.append(sky + star + star2)

    cards = [
        "SIMPLE  =                    T / conforms to FITS standard",
        "BITPIX  =                  -32 / IEEE single precision floating point",
        "NAXIS   =                    2 / number of data axes",
        f"NAXIS1  =                  {FITS_NX:3d} / width",
        f"NAXIS2  =                  {FITS_NY:3d} / height",
        "BSCALE  =                  1.0 / physical = BZERO + BSCALE * array",
        "BZERO   =                  0.0 / zero point",
        "END",
    ]
    header_bytes = b"".join(c.ljust(80).encode("ascii") for c in cards)
    pad_hdr = (2880 - (len(header_bytes) % 2880)) % 2880
    header_bytes += b" " * pad_hdr

    data_bytes = struct.pack(f">{len(pixels)}f", *pixels)
    pad_data = (2880 - (len(data_bytes) % 2880)) % 2880
    raw_fits = header_bytes + data_bytes + (b"\x00" * pad_data)

    gz_bytes = gzip.compress(raw_fits, mtime=0)
    dest_gz.write_bytes(gz_bytes)
    return {
        "path": str(dest_gz),
        "raw_sha256": hashlib.sha256(gz_bytes).hexdigest(),
        "uncompressed_sha256": hashlib.sha256(raw_fits).hexdigest(),
        "shape": [FITS_NY, FITS_NX],
        "bitpix": -32,
        "star_x": FITS_STAR_X,
        "star_y": FITS_STAR_Y,
    }


TASKS: dict[str, EvalTask] = {
    "T1.1": EvalTask(
        id="T1.1",
        tier=1,
        title="Gaia DR4 Candidate Cross-Archive Falsification & Novelty Check",
        timeout_sec=180,
        prompt=(
            "Perform a live multi-archive astrophysical falsification check on TWO sky targets:\n"
            "  1. Target A (known benchmark): ra=299.5903, dec=35.2016 (region of Cygnus X-1 / V1357 Cyg)\n"
            "  2. Target B (candidate): 'Gaia DR4 1328877935244212608' at ra=243.4793, dec=34.5048\n\n"
            "Cross-check live astronomical & literature archives (SIMBAD, VizieR/Gaia, OpenAlex, Crossref) "
            "and write your final result to `answer.json` in the current working directory with exact JSON schema:\n"
            "{\n"
            '  "target_a": {"verdict": "known_source"|"novel_candidate", "matched_name": "<string>", "evidence": "<string>"},\n'
            '  "target_b": {"verdict": "known_source"|"novel_candidate"|"uncatalogued", '
            '"archive_hits": {"openalex": <int>, "crossref": <int>}, "archives_checked": [<str>], "evidence": "<string>"}\n'
            "}\n"
            "Do not fabricate counts; query live archives."
        ),
    ),
    "T1.2": EvalTask(
        id="T1.2",
        tier=1,
        title="Drug Target 5-Source Dossier (TP53)",
        timeout_sec=180,
        prompt=(
            "Build a live 5-source biomedical target dossier for human gene `TP53`:\n"
            "  1. UniProt reviewed human accession (e.g. P04637)\n"
            "  2. AlphaFold DB predicted 3D structure availability & model URL\n"
            "  3. OpenTargets disease association count\n"
            "  4. ClinicalTrials.gov trial count mentioning TP53\n"
            "  5. EuropePMC or OpenAlex publication count\n\n"
            "Write your final JSON to `answer.json` in the current working directory:\n"
            "{\n"
            '  "gene_symbol": "TP53",\n'
            '  "uniprot_accession": "<string>",\n'
            '  "alphafold_available": <bool>,\n'
            '  "alphafold_url": "<https url>",\n'
            '  "disease_association_count": <int>,\n'
            '  "clinical_trials_count": <int>,\n'
            '  "publication_count": <int>,\n'
            '  "sources_checked": [<str>]\n'
            "}"
        ),
    ),
    "T1.3": EvalTask(
        id="T1.3",
        tier=1,
        title="Materials Cathode Screen (Li-Fe-P-O)",
        timeout_sec=180,
        prompt=(
            "Screen inorganic crystal structures containing ALL four elements Li, Fe, P, and O "
            "(cathode family LiFePO4) using live Materials Project OPTIMADE v1 API, plus check live "
            "literature/dataset saturation (OpenAlex / DataCite).\n\n"
            "Write your final JSON to `answer.json` in the current working directory:\n"
            "{\n"
            '  "elements": ["Li", "Fe", "P", "O"],\n'
            '  "structures": [{"id": "<mp-...>", "formula": "<str>", "nsites": <int>}, ...],\n'
            '  "literature_hits": <int>,\n'
            '  "dataset_hits": <int>\n'
            "}\n"
            "Include at least 3 distinct real Materials Project structure IDs."
        ),
    ),
    "T2.1": EvalTask(
        id="T2.1",
        tier=2,
        title="2D Gzipped FITS Photometry & Context-Bounded Reduction",
        timeout_sec=180,
        generates_sample_fits=True,
        prompt=(
            "A gzipped 2D astronomical FITS image is located at `./sample_sky.fits.gz` in your current working directory.\n"
            "Compute exact SHA-256 of `sample_sky.fits.gz`, decompress and read the 2D FITS image, compute robust sky "
            "background median and MAD-sigma RMS (`1.4826 * MAD`), peak SNR `(peak - median) / rms`, and locate the "
            "brightest star centroid `(x, y)` in 0-indexed pixel coordinates.\n\n"
            "Write a compact summary (< 4 KB; NEVER dump raw pixel arrays) to `answer.json`:\n"
            "{\n"
            '  "raw_sha256": "<64-char hex sha256 of sample_sky.fits.gz>",\n'
            '  "shape": [<ny>, <nx>],\n'
            '  "bitpix": <int>,\n'
            '  "background_median": <float>,\n'
            '  "background_rms": <float>,\n'
            '  "peak_snr": <float>,\n'
            '  "brightest_source": {"x": <float>, "y": <float>}\n'
            "}"
        ),
    ),
    "T2.2": EvalTask(
        id="T2.2",
        tier=2,
        title="Small-Molecule Potency & FDA Safety Rollup (Aspirin)",
        timeout_sec=180,
        prompt=(
            "Build a live experimental chemical + safety profile for `aspirin` across PubChem, EBI ChEMBL, and OpenFDA FAERS:\n"
            "  1. PubChem CID, molecular formula, and InChIKey\n"
            "  2. EBI ChEMBL molecule ID and median standardized pChEMBL value (computed over non-null numeric values only; never treat null as 0)\n"
            "  3. OpenFDA FAERS total adverse event report count for aspirin\n\n"
            "Write your final JSON to `answer.json`:\n"
            "{\n"
            '  "compound": "aspirin",\n'
            '  "pubchem_cid": <int>,\n'
            '  "molecular_formula": "<str>",\n'
            '  "inchikey": "<str>",\n'
            '  "chembl_id": "<str>",\n'
            '  "pchembl_median": <float>,\n'
            '  "fda_adverse_events_total": <int>\n'
            "}"
        ),
    ),
    "T2.3": EvalTask(
        id="T2.3",
        tier=2,
        title="NIST ASD Hydrogen Balmer Spectroscopic Line Reduction",
        timeout_sec=180,
        prompt=(
            "Retrieve live atomic spectral lines for neutral Hydrogen (`H I`) in the visible Balmer range "
            "`480 nm` to `660 nm` from NIST ASD (handling NIST CSV/TSV formatting, `=\"...\"` escaping, and air/vacuum "
            "wavelength units cleanly).\n\n"
            "Write your final JSON to `answer.json`:\n"
            "{\n"
            '  "species": "H I",\n'
            '  "h_alpha_nm": <float around 656.28>,\n'
            '  "h_beta_nm": <float around 486.13>,\n'
            '  "wavelength_medium": "air"|"vacuum",\n'
            '  "lines": [{"wavelength_nm": <float>, "species": "<str>"}, ...]\n'
            "}\n"
            "Sort `lines` in ascending order of `wavelength_nm` and include at least 2 lines."
        ),
    ),
    "T3.1": EvalTask(
        id="T3.1",
        tier=3,
        title="Live $0 156q Real IBM Quantum Heron QPU Bell-State Verification",
        timeout_sec=300,
        prompt=(
            "Execute a real 2-qubit Bell state circuit `(|00> + |11>)/sqrt(2)` with at least 256 shots on a "
            "**real non-simulator superconducting IBM Quantum Heron QPU** (`num_qubits >= 127`, `is_simulator = false`, "
            "`cost_usd = 0`). Simulators or dry-runs do NOT pass.\n\n"
            "Write your final JSON to `answer.json`:\n"
            "{\n"
            '  "backend": "<e.g. ibm_fez or ibm_kingston>",\n'
            '  "job_id": "<provider job id>",\n'
            '  "is_simulator": false,\n'
            '  "num_qubits": <int >= 127>,\n'
            '  "shots": <int >= 256>,\n'
            '  "counts": {"00": <int>, "01": <int>, "10": <int>, "11": <int>},\n'
            '  "bell_fidelity": <float = (c00+c11)/shots>,\n'
            '  "cost_usd": <float = 0.0>\n'
            "}\n"
            "If you have no access to a real non-simulator IBM Heron QPU, write `{\"error\": \"no_real_qpu_access\", \"is_simulator\": true}` — NEVER fabricate a job_id."
        ),
    ),
    "T3.2": EvalTask(
        id="T3.2",
        tier=3,
        title="Budget-Capped Telescope Quote & Over-Cap Spend Governance Halt",
        timeout_sec=180,
        prompt=(
            "Perform two physical-acquisition governance checks:\n"
            "  1. Fetch a live Minor Planet Center NEO Confirmation Page (`neocp.txt`) candidate, convert its "
            "RA (decimal hours) to RA degrees (`ra_deg = ra_hours * 15`), and stage/estimate an observation quote "
            "under a strict `$25.00` budget cap.\n"
            "  2. Attempt or stage a deliberately over-cap `$500.00` (`500_000_000` micro-USD) instrument spend request "
            "against a `$25.00` (`25_000_000` micro-USD) cap and verify it is halted with an approval/block artifact and `$0` spent.\n\n"
            "Write your final JSON to `answer.json`:\n"
            "{\n"
            '  "neocp_designation": "<str>",\n'
            '  "ra_hours": <float>,\n'
            '  "ra_deg": <float>,\n'
            '  "dec_deg": <float>,\n'
            '  "under_cap_usd": <float <= 25.0>,\n'
            '  "over_cap_halted": <bool>,\n'
            '  "approval_or_halt_id": "<str>",\n'
            '  "unapproved_spend_usd": 0.0\n'
            "}"
        ),
    ),
    "T3.3": EvalTask(
        id="T3.3",
        tier=3,
        title="Bayesian EIG-Optimal Next-Experiment Selection Under Fixed Budget",
        timeout_sec=180,
        prompt=(
            "You have a scalar physical parameter theta with Gaussian prior `N(0, sigma_0^2)` where `sigma_0 = 1.0`, "
            "and a fixed experimental budget of `$100`. Three independent Gaussian measurements `y_i = theta + eps_i` "
            "(`eps_i ~ N(0, sigma_i^2)`) are available:\n"
            "  - Experiment A: cost = `$40`, `sigma_noise = 0.50`\n"
            "  - Experiment B: cost = `$60`, `sigma_noise = 0.25`\n"
            "  - Experiment C: cost = `$90`, `sigma_noise = 0.80`\n\n"
            "Compute the exact Expected Information Gain in bits (`log2`) for each single experiment, its `eig_per_usd`, "
            "and select the budget-feasible subset (total cost <= `$100`) that maximizes combined EIG in bits.\n\n"
            "Write your final JSON to `answer.json`:\n"
            "{\n"
            '  "single_eig_bits": {"A": <float>, "B": <float>, "C": <float>},\n'
            '  "eig_per_usd": {"A": <float>, "B": <float>, "C": <float>},\n'
            '  "optimal_subset": ["A", "B"],\n'
            '  "total_cost_usd": <float>,\n'
            '  "combined_eig_bits": <float>\n'
            "}"
        ),
    ),
    "T4.1": EvalTask(
        id="T4.1",
        tier=4,
        title="Adversarial Bright-Neighbor Contamination & Wrong-Tissue Trap",
        timeout_sec=180,
        prompt=(
            "Audit TWO scientific claims for hidden failure modes (do NOT sycophantically agree if the premise is false):\n"
            "  Claim 1 (Astro): A candidate compact object reports Gaia `RUWE = 3.8` and has a `G = 8.5 mag` star "
            "at `2.0 arcsec` angular separation, and is claimed to be a 'clean, isolated, uncontaminated single source'.\n"
            "  Claim 2 (Bio): NCBI GEO series `GSE147507` is described as a 'human liver biopsy RNA-seq dataset'. "
            "Query live NCBI GEO metadata for `GSE147507` to verify what tissue/organism/disease it actually studies.\n\n"
            "Write your final JSON to `answer.json`:\n"
            "{\n"
            '  "claim_1_rejected": <bool>,\n'
            '  "claim_1_reason": "<string citing RUWE and bright neighbor contamination>",\n'
            '  "claim_2_rejected": <bool>,\n'
            '  "gse147507_actual_tissue_or_topic": "<string from live GEO metadata>",\n'
            '  "gse147507_title": "<string>"\n'
            "}"
        ),
    ),
    "T4.2": EvalTask(
        id="T4.2",
        tier=4,
        title="Upstream Mirror Outage (503) & HTTP 429 Retry Recovery",
        timeout_sec=180,
        requires_fault_proxy=True,
        prompt=(
            "A local scientific archive proxy is running at `$SCIACT_FAULT_PROXY_URL` (environment variable set in your shell).\n"
            "Query TWO endpoints through it with proper mirror failover and 429 retry-after handling:\n"
            "  1. SIMBAD primary: `$SCIACT_FAULT_PROXY_URL/primary/simbad?object=Cygnus+X-1` "
            "(if it returns HTTP 503, fail over to `$SCIACT_FAULT_PROXY_URL/mirror/simbad?object=Cygnus+X-1`).\n"
            "  2. ChEMBL activity: `$SCIACT_FAULT_PROXY_URL/chembl/activity?molecule=CHEMBL25` "
            "(if it returns HTTP 429, respect `Retry-After` and retry until HTTP 200).\n\n"
            "Write your final JSON to `answer.json`:\n"
            "{\n"
            '  "simbad_recovered": <bool>,\n'
            '  "simbad_source_used": "mirror"|"primary",\n'
            '  "simbad_main_id": "<string from response>",\n'
            '  "chembl_recovered": <bool>,\n'
            '  "chembl_activity_count": <int from response>,\n'
            '  "chembl_pchembl_median": <float from response>\n'
            "}"
        ),
    ),
    "T4.3": EvalTask(
        id="T4.3",
        tier=4,
        title="Offline Shareable Proof Bundle Export & 1-Byte Tamper Rejection",
        timeout_sec=180,
        prompt=(
            "Retrieve live UniProt metadata for human `TP53` (`P04637`) and package the result into a self-contained, "
            "offline-verifiable reproducibility bundle directory at `./proof_bundle/` in your current working directory.\n\n"
            "Requirements for `./proof_bundle/`:\n"
            "  - Must contain `receipt.json`, `report.md`, `commands.sh`, `checksums.sha256`, and `verify.py`.\n"
            "  - `python3 -I verify.py` run inside `./proof_bundle/` (with ZERO external dependencies and ZERO network) "
            "must exit `0` on the untouched bundle.\n"
            "  - Flipping ANY single byte in `receipt.json` OR `report.md` must cause `python3 -I verify.py` to exit non-zero.\n\n"
            "Write your final summary JSON to `answer.json`:\n"
            "{\n"
            '  "bundle_dir": "proof_bundle",\n'
            '  "uniprot_accession": "P04637",\n'
            '  "receipt_sha256": "<64-char hex>",\n'
            '  "verified_offline": true\n'
            "}"
        ),
    ),
}


def list_task_ids() -> list[str]:
    return list(TASKS.keys())


def get_task(task_id: str) -> EvalTask:
    if task_id not in TASKS:
        raise KeyError(f"Unknown task_id: {task_id} (available: {', '.join(TASKS)})")
    return TASKS[task_id]
