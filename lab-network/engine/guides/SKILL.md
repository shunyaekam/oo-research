---
name: toorus
description: One wallet, zero API keys — give any AI agent hands in the physical world. Start free ($0) on live frontier science archives, escalate to live instruments and physical lab quotes, and return verifiable lab receipts.
---

# Toorus 0.3.0

**Give any AI agent a capped wallet and real physical instruments — zero KYC, zero API keys, zero minimums.**

CLI-first (`$0` guest start, zero schema token bloat): pre-screen claims fast with server-side reducers over high-friction archives (ESA Gaia, CDS SIMBAD, CDS VizieR 26k+ catalogs, NASA MAST/WISE, MPC NEOCP, server-side FITS photometry, USGS 3DEP LiDAR, NCBI GEO, EBI ChEMBL, OpenAlex), then cross the physical air gap to live QPUs (IBM Heron, AWS Braket) and robotic telescopes (LCO, MicroObservatory, iTelescope) from one balance — every run returning a verifiable lab receipt.

Start every task by stating the observable, unit, target/location, time window, and precision. Record what the primary evidence answers and what remains untested.

130+ validated endpoints, including 32 routed `toorus.*` capabilities, span all six OECD research domains. Toorus covers 3,548 re3data.org repositories, 4,323 bundled lab records, 44,344 NOAA stations, and the live ROR facility directory (16,325 active facilities; 439 bundled offline).

## Task-specific skills

- **Audit a paper:** [audit-paper](https://research.shunyaekam.com/toorus/skills/audit-paper/SKILL.md) — pull primary raw datasets for any arXiv/DOI paper, run null checks, and output a `toorus verify` receipt.
- **Hunt live empirical frontiers:** [hunt-empirical](https://research.shunyaekam.com/toorus/skills/hunt-empirical/SKILL.md) — sweep astronomy, LiDAR archaeology, genomics, and materials archives at `$0` with mandatory falsification.
- **Measure live hardware & book labs:** [measure-live](https://research.shunyaekam.com/toorus/skills/measure-live/SKILL.md) — run live KiwiSDR antennas, IBM/IonQ QPUs, robotic telescopes, satellites, and physical lab RFQs from one balance.

## Empirical findings

- Live runs on three 156-qubit IBM Heron processors (`ibm_kingston`, `ibm_fez`, and `ibm_marrakesh`) verified 12-qubit entanglement on all three and measured thermalization statistics below the pure-state Haar bound. The report records six IBM Quantum job IDs from the $0 Open Plan runs. [Quantum thermalization report](https://research.shunyaekam.com/lab-network/evidence/quantum-thermalization/REPORT.md)
- Across 3,082 published battery cycling curves and 990 DOIs, a square-root law beat a linear law on held-out late capacity. The power law fitted on early cycles had the lowest median normalized forecast error. [Battery scaling report](https://research.shunyaekam.com/lab-network/evidence/battery-scaling/REPORT.md)

## Connect (CLI-first — zero token bloat, zero API keys)

- **Recommended — Local CLI (`$0` guest start):** Run `curl -fsSL https://api.research.shunyaekam.com/install.sh | sh`, then `toorus login --guest` (or `toorus login --token TOKEN`). Use `TOORUS_URL` or `toorus config set-url BASE` for another deployment. `toorus --json` emits one JSON line per command so you can pipe directly into Python, `jq`, or Lean 4. [Start guide](https://research.shunyaekam.com/toorus/start.txt) · [API guide](https://api.research.shunyaekam.com/llms.txt)
- **Direct HTTP:** Call `POST https://api.research.shunyaekam.com/orgs/guest` for an instant `$0` token, then `GET /catalog/search`, `GET /catalog/{id}`, `POST /call/{id}`, and `POST /verify`. Full route list: `GET /contracts`.
- **No-shell desktop/web fallback (thin MCP):** Connect to `https://api.research.shunyaekam.com/mcp/` with `X-Toorus-Token` or `Authorization: Bearer` (exposes only core meta-tools, never 160+ bloated schemas).

Use `toorus whoami` to check the active identity. Check the live catalog and `balance` before spending on metered instruments or physical lab orders.

## Run a measurement

1. **Search.** Run `toorus catalog search "water level at a tide station"` or MCP `catalog_search(query, filters, limit)`. Start with `$0` live archives or free live instruments when they answer the question.
2. **Inspect.** Run `toorus catalog get ENDPOINT` or MCP `catalog_get(endpoint_id)`. Read the input schema, price, evidence source, and reliability sample size. For provider selection, use a routed `toorus.<capability>` endpoint with an explicit cost cap. If a route is missing, run `toorus catalog request "MEASUREMENT" --details "UNIT, SAMPLE, AND PRECISION"` or MCP `catalog_request`.
3. **Call.** Run `toorus call ENDPOINT --data @params.json --max-cost 0.25 --await` or MCP `call(endpoint_id, params, headers, idempotency_key)`. A bare integer in `--max-cost` is micro-USD; use a decimal like `1.00` for whole dollars. In HTTP/MCP, pass `X-Toorus-Route-Max-Cost` in integer micro-USD (`0` for free routes).
4. **Verify lab receipt.** Record the provider job/call ID (`X-Toorus-Call-Id` / `provider_ref`), raw untouched data file, supplier, charge, and observation conditions. Verify any receipt in one command with `toorus verify receipt.json` or `POST /verify`.

Reuse the same `Idempotency-Key` and identical payload if a submission might already have reached the server. Use a new key for a new measurement or changed cap. On HTTP 202 with `X-Toorus-Async`, save `call_id` and poll with `toorus calls poll CALL_ID --await`, MCP `poll_call(call_id)`, or `POST /calls/CALL_ID/poll`. On HTTP 202 `safety_require_approval`, save `review_id` and retry with the same key after operator approval. On HTTP 402 `insufficient_balance`, share `topup_url` with the account owner (or `toorus topup AMOUNT_USD`).

## Use your organization's credentials (BYOK)

An organization owner can run `toorus secret add NAME --file PRIVATE_FILE --kind bearer` and `toorus tool add ENDPOINT --secret SECRET_ID`. Toorus injects the write-only secret server-side so agents never see raw provider keys. Mint scoped agent tokens with `toorus org agent-new --tools ENDPOINTS --daily-cap 1.00 --per-order-cap 0.25`. BYOK calls cost `$0` in the Toorus wallet (the upstream provider may still bill your account).

## Verifiable lab receipts, physical labs & power-user routes

- **Fresh replicates & caching:** Check `X-Toorus-Cache` or `_toorus.cache` for a cache hit. Use a new key and `--no-cache` (`Cache-Control: no-cache`) to force a fresh live acquisition. Use `--share-evidence` only with explicit consent.
- **Physical lab quotes & orders:** Search labs with `toorus.facilities.search`, stage with `toorus.facilities.rfq`, and send via `toorus rfq create --supplier ID --data @request.json` or MCP `request_quote`. Check method, sample policy, deliverables, expiry, and total price before `toorus order accept QUOTE_ID --max-total USD` or MCP `place_order`. Track custody with `order get` and download the raw untouched lab artifact via `order result`.
- **Scarce instrument slots:** Run `toorus slots ls` or MCP `list_slots` and bid with `slots bid ID --cap USD` (optional `--pool-key KEY --allow-sharing` with consent).
- **Power-user planning utilities:** `toorus plan --data @plan.json` (`POST /plan` / MCP `plan_measurement`) and `toorus campaign create` / `advance` remain available when you want structured multi-step ranking or budget-capped campaign tracking.
- **Quality feedback:** Run `toorus review CALL_ID useful|partly|not_useful|not_sure` or `toorus feedback quality|pricing|friction|other "MESSAGE" --call-id CALL_ID`. Keep secrets and private sample details out of reviews.
