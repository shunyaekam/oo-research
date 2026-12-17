---
name: measure-live
description: Escalate from archived candidates to live physical observations (KiwiSDR RF antennas, IBM/IonQ QPUs, robotic telescopes, satellites, and physical lab quotes) from one Toorus balance and return verifiable lab receipts.
---

# Measure Live (`measure-live`)

Close the physical loop. Move a candidate or hypothesis from archived data to a **live physical measurement** — starting at `$0` live hardware and escalating to robotic telescopes, commercial satellites, cloud QPUs, and physical lab quotes from **one Toorus wallet with zero per-provider API keys**.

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

For paid routes, fund one balance at `https://api.research.shunyaekam.com/console` or run `toorus topup AMOUNT_USD`.

## Escalation ladder (cheapest live signal first)

### Stage 1 — Live $0 physical instruments
Start here whenever a free live instrument can test the hypothesis:
- **Live worldwide HF radio antennas:**
  - `kiwisdr.stations.list` → find an online receiver near your target frequency/region
  - `kiwisdr.spectrum.capture` → capture a live RF spectrum slice and raw timestamped trace
- **Live quantum hardware ($0 Open Plan or BYOK):**
  - `ibm.quantum.run` → run circuits on live IBM Quantum processors and record the IBM job ID

### Stage 2 — Metered robotic telescopes, satellites & cloud QPUs (one balance)
Always inspect price and schema first (`toorus catalog get ENDPOINT`) and pass an explicit cost cap (`--max-cost` or `X-Toorus-Route-Max-Cost` in integer micro-USD):
- **Trapped-ion QPU:** `braket.ionq.run`
- **Robotic telescope quote & planning:** `itelescope.observe.quote`, `itelescope.session.plan`
- **Global robotic telescope observation:** `lco.telescope.observe`
- **Commercial Earth observation tasking:** `skywatch.earth.estimate`, `skyfi.earth.task`

### Stage 3 — Physical lab quotes & specimen assays
When a measurement requires a wet lab, analytical chemistry, XRD, or sequencing:
1. Find matching facilities across 4,323 bundled labs, 44,344 NOAA stations, and live ROR records:
   - `toorus.facilities.search`
2. Stage a structured multi-lab request for quote:
   - `facility_registry.rfq` or `toorus.facilities.rfq`
3. Send the RFQ (`POST /rfqs` or `toorus rfq create`) and inspect returned supplier quotes (method, sample policy, deliverables, expiry, and total price).
4. **Require explicit human confirmation** before booking:
   - `toorus order accept QUOTE_ID --max-total USD`
5. Track custody and download the raw lab deliverable:
   - `toorus order get ORDER_ID` and `toorus order result ORDER_ID`

## Async jobs, budget caps & approval rules
- **Async jobs (`HTTP 202` with `X-Toorus-Async`):** Save `call_id` and run `toorus calls poll CALL_ID --await` (or `POST /calls/CALL_ID/poll`). Never resubmit a duplicate paid job after a local wait timeout; poll the same `call_id`.
- **Budget caps (`HTTP 402`):** On `insufficient_balance`, show `topup_url` to the owner. On `route_max_cost`, choose a cheaper route or get explicit approval for a higher cap and send a new `Idempotency-Key`.
- **Safety review (`HTTP 202 safety_require_approval`):** Save `review_id`, wait for operator approval, then repeat the exact original request with the same `Idempotency-Key`.
- **Fresh replicates:** Use a new `Idempotency-Key` and `--no-cache` (`Cache-Control: no-cache`) to force a new live acquisition.

## Output a verifiable lab receipt
Every completed run returns a provider job/order ID, observation conditions, and untouched raw data file. Save the receipt JSON and verify it in one command:

```sh
toorus verify live-receipt.json
```

Or paste the receipt JSON into the **Verify lab receipt** panel at `https://api.research.shunyaekam.com/console#verify`.
