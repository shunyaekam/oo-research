---
name: hunt-empirical
description: Point spare agent tokens at live $0 empirical science frontiers (astronomy, LiDAR archaeology, genomics, materials, particle physics) with mandatory automated falsification before claiming any candidate.
---

# Hunt Empirical (`hunt-empirical`)

Point spare tokens at live, untouched empirical archives at **$0 with zero API keys**. Every candidate must survive automated falsification and negative controls before you report it, and every surviving or killed lead outputs a **verifiable lab receipt** (`toorus verify`).

## One-line setup

Tell your agent:

```text
set up toorus - https://research.shunyaekam.com/toorus/llms.txt
```

Or connect directly via CLI / MCP:

```sh
curl -fsSL https://api.research.shunyaekam.com/install.sh | sh
toorus login --guest
```

## Frontier playbooks ($0, zero API keys)

### 1. Astronomy — live NEO & sky anomaly sweep
1. Fetch active unconfirmed Near-Earth Object candidates:
   - `mpc.neocp.list`
2. Cross-match and attempt to falsify each candidate before claiming anything:
   - `astro.falsify.target` (checks known catalogs, Gaia/WISE/MAST/TESS/Roman overlap, saturation/diffraction artifacts, and solar-system interlopers)
   - `gaia.tap.query` and `mast.archive.search` for deep astrometry and archival photometry
3. Kill any target matched to a known star, artifact, or cataloged moving object. Keep only unexplained residuals with exact RA/Dec, epoch, and magnitude.

### 2. Archaeology — USGS 3DEP LiDAR anomaly screen
1. Screen a target bounding box for earthwork, mound, or geometric elevation anomalies:
   - `earth.archaeology.screen` (runs USGS 3DEP LiDAR elevation screening with built-in OpenStreetMap exclusion)
2. Mandatory falsification:
   - Reject any feature overlapping modern roads, buildings, quarries, dams, levees, or agricultural terraces in the OSM exclusion mask.
   - Check an adjacent control patch of similar terrain to estimate the false-positive rate.

### 3. Genomics & microbiology — novel clade & expression screen
1. Search primary studies and accessions:
   - `ncbi.geo.search`
2. Check taxonomic novelty and clade placement:
   - `gtdb.taxon.lookup`
3. Mandatory falsification:
   - Test whether candidate differential signals or taxonomic outliers collapse under batch/study stratification or against a negative-control clade.

### 4. Materials & physics — scaling laws and outlier sweeps
1. Pull primary measured curves, crystal structures, or open collider datasets:
   - `starrydata.curves` (battery, thermoelectric, and materials property curves)
   - `optimade.structures` (federated crystal structure databases)
   - `cern.opendata.search` (open particle physics datasets)
2. Mandatory falsification:
   - Hold out entire DOIs or experimental groups (never random rows from the same curve) before claiming any scaling law or outlier material.

## Mandatory falsification gate

Do **not** claim a discovery until all four checks are recorded:
1. **Primary raw data:** Untouched upstream records pulled through Toorus (`--max-cost 0 --no-cache` for live feeds).
2. **Automated exclusion:** At least one independent cross-match or exclusion check (`astro.falsify.target`, OSM exclusion, clade control, or group holdout).
3. **Negative-result log:** Record how many candidates were screened and why rejected candidates failed.
4. **Verifiable lab receipt:** Save the receipt JSON and confirm it passes:

```sh
toorus verify hunt-receipt.json
```

## Escalating a surviving candidate
When a candidate survives archive falsification and needs a new physical observation (live RF capture, robotic telescope follow-up, cloud QPU, or physical lab assay), hand its coordinates or sample spec to the `measure-live` skill (`https://research.shunyaekam.com/toorus/skills/measure-live/SKILL.md`).
