---
name: audit-paper
description: Audit any arXiv, journal, or DOI paper against its primary raw datasets using Toorus ($0, zero API keys), run null and scope checks, and return a verifiable lab receipt replayable with `toorus verify`.
---

# Audit Paper (`audit-paper`)

Give this skill an arXiv link, journal URL, or DOI. It fetches open metadata, pulls the primary raw datasets at **$0 with zero API keys**, runs null and claim-scope checks, and outputs a **verifiable lab receipt** (`provider job ID` + untouched raw data file + 1-command `toorus verify`).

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

## Workflow

### 1. Extract the paper's exact quantitative claims
- Call `openalex.works.search` with the DOI, arXiv ID, or exact title to fetch open bibliographic metadata, authors, publication year, and cited dataset links.
- Extract 1–3 concrete, falsifiable numeric claims from the paper (value, unit, sample/target ID, date or window, and claimed direction or threshold).
- Record any caveats or exclusions stated by the authors so your check matches the paper's exact scope.

### 2. Pull the primary raw datasets ($0, zero API keys)
Choose the primary archive endpoint matching the paper's field (search `toorus catalog search "<domain>"` if needed):

| Field | Primary Toorus endpoints ($0) |
| --- | --- |
| Literature & repository DOIs | `openalex.works.search`, `data_networks.search`, `re3data.repositories.search` |
| Genomics & expression | `ncbi.geo.search`, `gtdb.taxon.lookup` |
| Astronomy & exoplanets | `gaia.tap.query`, `mast.archive.search`, `nasa.exoplanets.query` |
| Materials & electrochemistry | `starrydata.curves`, `optimade.structures` |
| Structural biology & chemistry | `pdbe.structure.summary`, `pubchem.compound.properties` |
| Particle physics & Earth data | `cern.opendata.search`, `fdsn.seismic`, `noaa.tide`, `noaa.station` |
| Published supplementary tables | `table.check`, `field_checks.verify` |

- Always inspect the schema first: `toorus catalog get ENDPOINT`.
- Run with `--max-cost 0 --await` (or `X-Toorus-Route-Max-Cost: 0`) for free archive pulls.
- Use `--no-cache` when you need a fresh live query against the upstream archive.

### 3. Run null checks and claim-scope verification
Never accept a summary headline without testing the raw rows:
1. **Unit & frame check:** Confirm units, reference frame, baseline/datum, and observation date match the paper.
2. **Completeness check:** Compare sample size (`N`), missing values, and outlier filters against the raw file.
3. **Null / negative control:** Re-run the same statistic on a control subset, out-of-window baseline, or shuffled/placebo slice to test whether the claimed effect survives null noise.
4. **Direct table check:** For CSV/TSV datasets or extracted summary tables, run `table.check` or `field_checks.verify` so the comparison is recorded as a deterministic receipt.

### 4. Output a verifiable lab receipt
Save the exact call receipt JSON (`call_id`, `endpoint_id`, `served_by`, `provider_ref`, raw untouched data file, and check summary) and verify it in one command:

```sh
toorus verify audit-receipt.json
```

Report all four items clearly to the user:
- **Verdict:** `SUPPORTED`, `PARTIAL`, `REFUTED`, or `INSUFFICIENT_DATA` (with exact numbers side by side).
- **Claim scope & null check:** What passed, what failed, and any missing raw files.
- **Provider job / call ID:** Exact `X-Toorus-Call-Id` and upstream source URL or accession ID.
- **Replay command:** `toorus verify audit-receipt.json` (or paste the receipt JSON into `https://api.research.shunyaekam.com/console#verify`).

## Rules
- Never fabricate missing numbers or smooth over discrepancies.
- Keep failed checks and partial audits with their exact hypotheses and limits.
- If the primary dataset is behind a paywall or missing from open archives, report the exact gap and suggest a follow-up measurement via `measure-live`.
