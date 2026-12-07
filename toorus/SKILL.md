---
name: toorus
description: Find scientific evidence, read instruments, plan a measurement, or request a lab quote through Toorus. Use when a scientific question needs data you can trace to its source.
---

# Toorus 0.3.0

Start with the observable, unit, sample or location, time range, and precision. Keep the original question and record what the available evidence can answer.

The catalog spans all six OECD research domains with 130 validated endpoints, including 32 routed `toorus.*` capabilities. It covers 3,548 re3data.org repositories. Use `toorus.facilities.search` to search 4,323 bundled lab records, 44,344 NOAA stations, and the live ROR facility directory. ROR reported 16,325 active facilities, and 439 records are bundled for offline use. Use `toorus.facilities.rfq` to stage a multi-lab request for quote.

## Empirical findings

- Live runs on three 156-qubit IBM Heron processors (`ibm_kingston`, `ibm_fez`, and `ibm_marrakesh`) verified 12-qubit entanglement on all three and measured thermalization statistics below the pure-state Haar bound. The report records six IBM Quantum job IDs from the $0 Open Plan runs. [Quantum thermalization report](https://research.shunyaekam.com/lab-network/evidence/quantum-thermalization/REPORT.md)
- Across 3,082 published battery cycling curves and 990 DOIs, a square-root law beat a linear law on held-out late capacity. The power law fitted on early cycles had the lowest median normalized forecast error. [Battery scaling report](https://research.shunyaekam.com/lab-network/evidence/battery-scaling/REPORT.md)

## Connect

- **Hosted MCP.** Connect to `https://api.research.shunyaekam.com/mcp/` or the operator's base URL plus `/mcp/`. Send the scoped buyer token in `X-Toorus-Token` or `Authorization: Bearer`. Use the connected tools. [Start guide](https://research.shunyaekam.com/toorus/start.txt)
- **Local CLI.** Run `curl -fsSL https://api.research.shunyaekam.com/install.sh | sh` or use the operator's installer URL. Set `TOORUS_TOKEN` for an agent or run `toorus login --token TOKEN` to save a credential. Set `TOORUS_URL` or run `toorus config set-url BASE` for an operator deployment. `toorus --json` gives one JSON line per request. [API use](https://api.research.shunyaekam.com/llms.txt)
- **Raw HTTP.** Use `GET /catalog/search`, `GET /catalog/{id}`, and `POST /call/{id}`. Send the token, a fresh `Idempotency-Key`, and the parameter object as JSON. For the full route list, use `GET /contracts`. [Public evidence guide](https://research.shunyaekam.com/toorus/start.txt)

If the deployment accepts new organizations, run `toorus login --register "Lab name"` to create one. Use `toorus whoami` to check the active identity.

The public research site has free data and instrument archives. Some free routes read a live service. Check the timestamp and evidence type to see what you got. Paid routes need a hosted or operator deployment with a connected provider, available capacity, and a funded wallet. Check the live catalog and `balance` before spending.

## Run a measurement

1. **Search.** Run `toorus catalog search "water level at a tide station"` or MCP `catalog_search(query, filters, limit)`. Filter by kind, mode, provider, or capability. Start with existing data if it answers the question.
2. **Inspect.** Run `toorus catalog get ENDPOINT` or MCP `catalog_get(endpoint_id)`. Read the input schema, price, evidence type, and reliability sample size. A dash means there are no observations for that metric. For provider selection, use a returned `toorus.<capability>` route and set a cost cap. Check `served_by` in the receipt for the provider that answered. If a needed route is missing, run `toorus catalog request "MEASUREMENT" --details "UNIT, SAMPLE, AND PRECISION"` or MCP `catalog_request`.
3. **Call.** Run `toorus call ENDPOINT --data @params.json --max-cost 0.25 --await` or MCP `call(endpoint_id, params, headers, idempotency_key)`. The cap in this example is $0.25. A bare integer in `--max-cost` is micro-USD. For a budget in whole dollars, use a decimal such as `1.00`. In HTTP or MCP, set `X-Toorus-Route-Max-Cost` in integer micro-USD. Record the call ID, supplier, charge, evidence source, and conditions.

Use the same key and identical request if a submission might already have reached the server. Use a new key for a new measurement or a changed cost cap. HTTP 202 with `X-Toorus-Async` means there is a pending call. Save `call_id` and poll it with `toorus calls poll CALL_ID --await`, MCP `poll_call(call_id)`, or `POST /calls/CALL_ID/poll`. Poll the existing call after a local timeout. A confirmed provider failure releases the hold. HTTP 202 with `error=safety_require_approval` gives a `review_id`. Ask the operator to review it, then reuse the original request and key if approved.

HTTP 402 `insufficient_balance` gives a `topup_url`. Have the account owner check the balance and fund the approved shortfall. The owner can run `toorus topup AMOUNT_USD` for a checkout link. With `route_max_cost`, choose a cheaper route or obtain approval for a new cap and send a new intent. Use a payment challenge only if the deployment reports that the issuer is available and the owner authorizes the spend.

## Use your organization's credentials

An organization owner can run `toorus secret add NAME --file PRIVATE_FILE --kind bearer` and `toorus tool add ENDPOINT --secret SECRET_ID`. For a private endpoint name, set `--target` to the catalog endpoint. Toorus injects the write-only secret on the server. Give an agent its own scoped token from `toorus org agent-new --tools ENDPOINTS --daily-cap 1.00 --per-order-cap 0.25`. BYOK uses the provider account and costs zero in the Toorus wallet. The provider can still charge that account. Use `--own-key-fallback` only when the user has authorized platform charges after a definite BYOK failure.

## Use and record evidence

- Toorus can return saved evidence bytes verbatim. Check `X-Toorus-Cache` or `_toorus.cache` for a hit. Set `--max-age` for a freshness limit. For a fresh replicate, use a new key and `--no-cache`. Confirm the route acquires new evidence and record what makes the runs independent. Use `--share-evidence` only with permission to share the result. Both parties must opt in.
- Run `toorus plan --data @plan.json` or MCP `plan_measurement` to rank candidate measurements by expected information and cost. Supply justified priors and likelihoods. Add decision utilities for expected value of sample information. Read `missing_inputs` before acting.
- Run `toorus campaign create --data @campaign.json` to store the question, budget, run limit, and stopping rule. After each observation, run `toorus campaign advance ID --data @step.json` or MCP `advance_campaign`. Put the acquisition ID, measurement ID, observed value, cost, and freshness in the `receipt_or_observation` object in `step.json`. Use the next recommendation to decide what to request within the authorized budget.
- Run `toorus rfq create --supplier ID --data @request.json` or MCP `request_quote` to request a physical lab quote. Check the method, sample policy, deliverables, expiry, and total before `toorus order accept QUOTE_ID --max-total USD` or MCP `place_order`. Check custody with `order get` and retrieve the raw artifact and checksum with `order result`.
- Run `toorus slots ls` or MCP `list_slots` for scarce instrument time. A bid holds funds up to its cap. For a shared acquisition, use `slots bid ID --cap USD --pool-key KEY --allow-sharing` or MCP `place_bid`. Use matching acquisition terms, and send any required sample details with `--requirements @file.json`. Obtain consent for sharing. The clearing receipt shows the charge and linked order.
- Use `toorus review CALL_ID useful|partly|not_useful|not_sure` or MCP `review` after using the result. Use `toorus feedback quality|pricing|friction|other "MESSAGE" --call-id CALL_ID` or MCP `feedback` for a service issue. Keep secrets and private sample details out of reviews and feedback.
