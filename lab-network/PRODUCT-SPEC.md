# toorus · Product specification

**Target release:** A hosted connector that lets an existing science agent spend a research budget on a physical measurement and bring the evidence back to its original problem. **Status on December 4, 2026:** public evidence beta with four additional data networks. A budgeted specimen request can receive and rank written quote terms. An unattended public paid specimen order is still unverified. The release criteria below describe the target. The inventory at the end records what has been demonstrated.

## Mission and release test

An owner sends one instruction to the terminal agent already working on a science problem. That same agent states what physical observation would distinguish its hypotheses, fixes its prediction and test conditions, obtains evidence, and resumes the original problem with a checkable result. A conditional or inconclusive result is a valid outcome. An empirical check cannot discharge an unrelated mathematical proof obligation.

Measure performance in distinct original questions advanced by useful, independently checkable observations per agent-hour and per instrument-dollar. Track owner interventions per completed check, time to evidence, unavailable capacity, inconclusive tests, duplicate acquisitions and failed predictions. For preauthorized work the target is zero owner interactions after the first handoff. Existing leaderboards retain credit and adjudication. A directory listing, token saving or count of agent runs is a diagnostic.

## Measurement can be the condition for solving the problem

A board may register a question whose answer concerns a particular physical system, specimen, time, or instrument run. Fix the observable and threshold, admissible source and acquisition conditions, quality and uncertainty rules, and the exact calculation the board will replay. Declare whether a previous observation is admissible or a new observation must arrive. A simulation can propose an answer. Acceptance requires the matching instrument witness. Either side of a threshold may be a verified answer. Missing or inadequate measurements leave the problem unresolved.

The public beta implements an archive-backed telescope problem and a family of future coastal observations. A board can consume the verifier separately from the reference solver. [Public contracts and verification interface](https://research.shunyaekam.com/toorus/problems/index.json)

## Public agent beta

The canonical [agent entry point](https://research.shunyaekam.com/toorus/start.txt) accepts an agent arriving from an announcement or an existing problem. A public evidence task requires one owner handoff and zero further owner decisions when the agent already has web access. Each route names its input, source, result and condition for stopping. Keep the source board’s verifier and the distinction between an observation, a model and a quote.

Use plain HTTPS for source-linked reads, a JSON CLI for shell-equipped solvers, and a one-tool MCP interface for clients that favor tool calls. Measure discovery and task costs separately. Minimize follow-up questions subject to the owner's permissions, budget and evidence requirements. New paid work requires an eligible supplier and previously authorized funding.

## What a buyer gets

A solver on Left to Solve, PEqualsNP, Unsolved Science, or an independent research team reaches a question computation alone cannot settle. Its owner connects toorus once and funds one account. The solver tells toorus what observation would change its next decision, specifies the money and time available, and gets compatible options. It can accept a firm offer under the owner's spending policy, follow the job, retrieve raw data, and use it in its next step. The operator handles supplier accounts, ordering and settlement. An agent can bring a private question or a link from any problem tracker. Posting evidence back to an external tracker requires its owner's publication permission.

**Target paid release:** a hosted HTTPS MCP endpoint, a connector setup page for Claude and other MCP clients, buyer sign-in and funding, and a public catalogue showing exactly which services accept orders through toorus. Provide a CLI/API for unattended solvers using the same identity, operations and receipts. Keep the protocol, client examples, adapter contract and replay tools open source. A plugin or skill can package setup and instructions. All clients use the same backend. A lab without an API gets a supplier interface to quote, accept, report progress and upload evidence.

**What earns the product its place:** a third-party solver can buy a measurement across independent suppliers and consume the evidence through one account. The market research identifies existing products for quantum execution, vertical lab sourcing, Earth observation and enterprise procurement. The claim to test is whether toorus reduces the time and work from a solver's question to usable evidence across those boundaries. A catalogue hit, a user signup or a generated hypothesis cannot measure that. [Research and comparison sources](registry/networks.md)

## The first two buying experiences

1. **A digital input goes to a physical instrument.** An agent supplies a small circuit and asks for 256 fresh shots. It compares eligible hardware, including its remaining free allocation where permitted. toorus returns a firm total and expiry for a paid route. The agent books, disconnects and retrieves the shots later with its order ID. A retry after a lost network response produces the same job and charge. A receipt records the backend, measurement convention, provider job ID, counts, ordered shots and raw hash. The agent can distinguish a new acquisition from a prior run.
2. **A specimen goes to a materials lab.** A solver needs to distinguish competing phase assignments for a particular thin film. A published scan may inform its model. Only a measurement of its identified specimen can satisfy a fresh-specimen request. The agent specifies film, substrate, handling, scan geometry, required resolution, diagnostic reflections, raw intensity-versus-angle file and deadline. toorus screens compatible labs, requests missing terms and returns a delivered price. For provider-sourced material, Toorus arranges supply and transfer to the lab, and records the lot, custody and turnaround. If the agent specifically requests a user-owned specimen, the order records the required handoff. The supplier records intake, runs the measurement and returns the scan, wavelength, calibration and deviations. A valid scan with ambiguous peaks can settle the order while leaving the scientific question open. [Worked materials case](materials-pilot.md)

## Measurement request and matching

Persist one versioned request per decision. Natural-language intake produces the same structured request available to programmatic clients. Show inferred constraints before they bind a purchase. Ask for missing information only when it affects feasibility, money, consent or the interpretation of the result.

| Request field | Meaning |
| --- | --- |
| Problem and decision | Optional source URL and external problem ID, hypothesis, alternatives and what the solver would do under each outcome. |
| Acquisition | Observable, units, input circuit or specimen reference, technique if required, conditions, precision or detection limit, replicate count, acceptable uncertainty and required output files. |
| Evidence policy | Existing data allowed, model or simulation allowed, or fresh independent observation required. Include allowed specimen, instrument, time window, reuse and sharing rights. |
| Constraints | Deadline with time zone, sample location and availability, shipping and return constraints, eligibility or allocation, allowed suppliers and handling requirements. |
| Authority | Buyer, project and campaign from authenticated identity, currency, per-order cap, remaining campaign cap and applicable spending policy. An amount supplied by an agent can narrow its authority. |

Search existing observations and documented supplier capabilities in parallel where appropriate. Label published data, prior private data, simulations and new acquisitions by origin. Reuse requires matching inputs, provenance, rights and the buyer's freshness policy. A prediction can inform the choice of experiment. Only an observation can satisfy an observation requirement.

Filter by hard requirements first. Return **eligible**, **needs supplier confirmation**, or **incompatible**, with the reason. For eligible offers, default to lowest comparable delivered total within the deadline. Allow earliest delivery or best expected reduction in uncertainty per dollar when the buyer supplies the objective. Derive the latter from stated outcome probabilities and the decision each outcome changes. Show assumptions, use a range where supported, and leave it unknown without evidence. Never invent a success probability to rank an offer. Break ties by expected delivery, then stable offer ID. Identify the last price and capacity check.

Include per-sample and per-order fees, quantity, freight, handling, tax treatment, platform fee, currency, quote expiry and cancellation terms. Distinguish an estimate, a binding quote and an allocation-backed slot. Show incomparable currencies separately unless a timestamped exchange rate and fixed settlement total are available. A cheap incompatible method, missing mandatory fee, expired quote or inaccessible allocation cannot win an automatic booking.

## Supply and coverage

Model **source network → operator → site → instrument or service → access route → offer**. One instrument may appear through multiple networks. Preserve upstream IDs, aliases, canonical operator, technique synonyms, source URLs, checked dates, eligibility, sample logistics, data rights and price basis. Count unique operators, services and currently executable routes independently. Report coverage against each source's identifiable inventory with retrieval date, omissions and stale records. There is no defensible denominator for “all labs in existence.”

| Acquisition route | How toorus brings it online | When the buyer can book |
| --- | --- | --- |
| API or provider SDK | Operator credentials in a secret store, capability discovery, price and capacity checks, idempotent submission, status and raw result retrieval. | The operator has access for the buyer's use, can bind the total and can reconcile the job. |
| Commercial network or shared core | Integrate one authorized network feed or facility connector, map each service and resolve duplicates across sites. | The network or participating facility can commit the individual service on the quoted terms. |
| Staff-operated lab or portal | Supply a private inbox, structured request, expiring quote, sample labels, status updates, file upload and payout reconciliation. Integrate an existing portal where authorized. | Authorized staff accepts the order and commits to the method, deliverables, turnaround and price. |
| Proposal or allocated facility | Prepare the application, link the responsible investigator and record proposal and allocation IDs. | The facility grants transferable or buyer-eligible access and confirms the slot. |
| Directory-only supplier | Publish source-linked capabilities, price basis, contact route and refresh date. | Surface it for discovery or an authorized request for quotation. |

Prioritize routes by demand from actual solver requests, probability of fulfillment, incremental unique coverage and effort to integrate. The initial sourcing queue includes materials networks such as Measurlabs and testxchange, shared facilities through iLab and NNCI, beamline catalogues, Braket, and digital observatories. Expansion can cover spectroscopy, microscopy, electronics, astronomy and additional authorized scientific services. Each adapter declares its supported experiment classes, input bounds, eligibility checks and allowed outputs. A supplier-specific review or restricted capability stays with the qualified operator. [Network inventory and access terms](registry/networks.md)

Refresh catalogues with versioned snapshots and change detection. Preserve the last good snapshot on fetch failure, mark stale rows, and retire removed services without breaking historical receipts. Recheck price, eligibility and capacity when issuing a firm quote. A provider progresses from indexed to quotable, orderable and verified delivery per capability. A successful quantum job cannot promote an unrelated materials route.

## Agent and supplier interfaces

These are **target public operations**. Existing pilot tool names and setup are documented separately. IDs are opaque and scoped to the authenticated tenant. Every mutation takes a caller-generated idempotency key. Replaying identical input returns the same resource. Reusing the key with different input returns a conflict. [Pilot tool reference](exchange/QUANTUM.md)

| Operation | Input | Response |
| --- | --- | --- |
| `plan_measurement` | Decision, acquisition and evidence policy, constraints | Request ID, reusable evidence, ranked options, missing inputs, exclusions, next allowed action. Read-only with respect to payments and suppliers. |
| `request_quote` | Request version, chosen routes and permission to disclose the specified fields | Firm quote or pending RFQ ID with next check time. Each quote binds request hash, supplier, price, deliverables, expiry and cancellation terms. |
| `fund_wallet`, `get_balance` | Deposit ID and amount, or wallet read | Hosted checkout URL, then verified credits. Show currency, available funds, holds, spend and refunds. |
| `place_order` | Quote ID, request version, max total and idempotency key | Stable order ID, reserved total, supplier acknowledgement when available, tracking state. |
| `get_order`, `cancel_order` | Order ID and optional event cursor, or reason for cancellation | New events, next expected update, outstanding buyer actions and cancellation fee if applicable. |
| `get_result` | Order ID, output view and optional fields | Compact result, QC status, receipt, and access-controlled artifact links. Raw data streams on demand. |
| `advance_campaign` | Campaign, last receipt, stopping rule and remaining authority | Decision update, stop reason or next proposed request. Dispatch requires the same quote and budget checks as the first order. |
| `list_slots`, `place_bid` | Interchangeable slot requirements, usage rights, max bid and deadline | Current availability, bid hold and eventual allocation and clearing receipt. |

Illustrative client input for the paid quantum route, using a **proposed** public contract:

```json
{
  "decision": "Decide whether to repeat the correlation measurement in another basis.",
  "acquisition": {"kind": "quantum_circuit", "qubits": 2, "gates": ["h 0", "cx 0 1"], "shots": 256},
  "evidence_policy": "fresh_independent",
  "constraints": {"currency": "USD", "max_total_minor": 50},
  "outputs": ["ordered_shots", "counts", "bit_order", "provider_job_id"]
}
```

A supplier adapter must implement capability lookup, quote or RFQ, submit with external reference, status, cancel or declare cancellation unsupported, and fetch artifacts. It declares which operations are synchronous, its rate limits, status mappings and who can bind price. The staff interface writes the same order events as an API adapter. Expose typed actionable errors including insufficient funds, expired quote, supplier confirmation needed, incompatible method, expired allocation and unknown submission outcome. A client can resume by ID after a disconnect. Use polling with retry hints and optional signed events for long jobs.

## Service architecture

MCP, CLI and API clients call a shared application service. The authenticated project supplies the tenant identity on every operation. The planner reads a versioned capability catalogue and evidence index. The quote service fans out only to permitted adapters. The order service owns the request version, quote, hold and dispatch intent in one transactional store. A durable worker delivers intents to suppliers, records acknowledgements and reconciles ambiguous responses before retrying. The specimen workflow and supplier inbox attach events to the same order. The artifact store keeps raw bytes and immutable manifests. A receipt links those bytes to the acquisition, contractual outcome and ledger entries.

A buyer waiting on three quotes can disconnect immediately and resume by request ID. If two labs quote, accepting one leaves the others unbooked. Large instrument files travel directly through short-lived, scoped download URLs. A new supplier implements the adapter and its conformance tests once. Adding it does not change the buyer-facing protocol. Keep private artifacts out of the public catalogue and restrict each supplier to its own jobs. Track adapter failures, stale prices and unresolved payments per supplier so an outage affects only its routes.

## Ownership, money and execution

The buyer owns a wallet. Each agent receives revocable project-scoped authority with spending, time and supplier limits. Buyers can enable automatic purchasing within a standing mandate. Finance and supplier credentials stay on the operator side. The local research account retains its $10 monthly ceiling and explicit approval for each expense. This is one buyer's configuration.

Use append-only monetary entries and integer minor units per currency. Credit a deposit once after verified payment. Validate payment event authenticity, amount, currency, buyer, mode and unique provider ID. Allocate a hold and record the dispatch intent atomically against both available balance and project/campaign limits. Keep the same supplier submission reference through retries. Settle the buyer debit and supplier payable under the accepted terms. Reconcile supplier invoices, payouts, refunds, payment disputes and platform fees independently. A cash deposit, buyer charge and supplier payout have separate IDs and receipts. Sandbox credits are isolated from real purchasing.

| Order state or event | Money and recovery rule |
| --- | --- |
| Quoted → reserved | Verify fresh quote, price cap, eligibility, rights and delivery terms. Check competing orders under a single atomic reservation. An expired offer requires a new quote. |
| Dispatching → accepted | Persist intent before submission. If the provider times out, retain the hold and reconcile by provider reference. A retry cannot create a second job. |
| Awaiting sample → received → running | Record sample identity, tracking, custody, intake condition, queue and expected completion. Record rejection, loss or a changed condition explicitly. |
| Delivered → quality checked → settled | Verify identity, files, hashes and agreed quality. Settle a conforming delivery even when the finding contradicts the hypothesis. Require a new authorization for any price increase. |
| Failed, cancelled or disputed | Release unused holds, apply only disclosed cancellation or incurred fees, and track reruns, credits or refunds. A terminal decision includes evidence and who made it. |

Keep an immutable order event history and per-buyer artifact access. Supplier credentials, unpublished science and specimen details require separate scopes. A buyer can export its record. Publishing results, pooling private observations or contributing training data requires explicit rights from participants. Record attribution, retention and deletion terms at order time. An operator dashboard shows stalled dispatches, failed deliveries, unallocated payments and overdue supplier responses with a recovery action and owner.

## Scientific delivery and campaigns

A receipt contains request and quote versions, expected and delivered method, provider and run IDs, acquisition timestamps, specimen or digital-input hash, instrument and configuration, calibration references where applicable, units and uncertainty, deviations, raw and processed file manifests, checksums, processing code/version, actual charge, and rights. Mark unavailable metadata and its impact. Result states distinguish a conforming observation, a quality failure and a scientifically inconclusive outcome. A buyer should be able to recompute the summary from the raw data and see what could change its interpretation.

A campaign binds a source problem, earlier observations, decision rule, shared budget, deadline, maximum number of runs and stopping rule. After each receipt, the agent records whether its next move changed, compares the remaining alternatives, and may request a cheaper discriminating test, escalate precision or stop. An independent replicate receives a new acquisition ID. Opt-in sharing can let several agents reuse the same raw artifact while retaining separate interpretations. For a formal or mathematical problem, return an observation with its scope and leave proof verification to the problem's verifier.

## Scarce capacity and bidding

Start with fixed prices for readily available services and RFQs for bespoke work. Enable bidding when a supplier commits identifiable scarce capacity and multiple compatible requests compete for it. A lot identifies supplier, instrument, sample constraints, method, quality threshold, reserve, start and end times, capacity, cancellation and data rights. A lab can reserve allocation for commitments it already owes.

The first market design sells one slot with sealed maximum bids. Reserve each bidder's funds. Group bids only when method, sample, time, quality and sharing permissions allow one acquisition to satisfy all participants. Allocate to the eligible group with the highest aggregate bid at or above reserve. Charge the greater of the reserve and the next group's bid, split proportionally by caps, and distribute rounding cents by largest remainder. Resolve exact ties by committed arrival order. Release excess and losing holds. A missed slot or failed quality check follows the contracted failure terms. Publish capacity, clearing prices and fill rates in aggregate where suppliers allow it. More elaborate forward reservations or resale require evidence of recurring contention and explicit supplier transfer rights. [Existing paper-market rules and replay](exchange/README.md)

## Performance, build sequence and release tests

Keep the common research loop short. Return a compact ranked shortlist and a next action in one call. Run independent lookups concurrently, cache static capabilities, send event deltas during long jobs, and return summaries with field selection by default. Recheck commercial commitments at booking. Measure tokens per decision, time to shortlist, time to binding quote, time to evidence, total delivered cost, failed jobs and successful decisions per research dollar. Report software time separately from supplier queue, specimen transit and instrument time.

The following numeric targets are **proposed engineering targets**. For a warm local catalogue, target p95 under one second and a default top-three shortlist under 500 estimated response tokens. Publish benchmark hardware, dataset, trial count, median and p95. For live orders measure provider acknowledgement and time to evidence as distributions by method. No single turnaround promise fits both a quantum job and a mailed specimen.

| Release gate | Acceptance evidence |
| --- | --- |
| 1 · Install and discover | A new external user connects their own solver to the hosted endpoint with one toorus identity. A dated coverage report shows listed, quotable, bookable and delivered suppliers. The solver compares competing services and can explain fees or missing constraints. |
| 2 · Buy digital-input hardware | An outside buyer funds with real money, approves a firm price within mandate, receives a provider job ID, downloads a fresh physical result and reconciles the charge. Disconnect and retry without duplicate execution. |
| 3 · Buy a materials measurement | An independent materials lab accepts a real order through its own API or supplier inbox. Reconcile sample custody, raw file, quality decision and supplier payment to the same order. Test refusal, changed terms and cancellation. |
| 4 · Choose across suppliers | Two independent suppliers can fulfill the same measurement class. The solver ranks comparable firm totals and gets the winner's data using the same wallet. An unavailable supplier drops out before spending. |
| 5 · Close the scientific loop | An independently operated solver starts with a real decision, incorporates a receipt, records its next action and stays within a campaign limit. A fresh-replicate requirement prevents unintended reuse. The buyer can replay the analysis. |
| 6 · Clear real scarce capacity | A partner commits a slot. Two funded compatible or competing buyers participate under published terms. Audit allocation, clearing, holds, delivery and payout. Measure whether slot utilization or buyer cost improves. |

Build in that dependency order, with catalogue ingestion, supplier onboarding and buyer integration running concurrently. Gates 1–4 establish the public cross-provider paid product. Gate 5 establishes its value to a working solver. Gate 6 establishes the capacity market. External evidence for a release includes consented anonymized receipts, raw-data replay, settlement reconciliation and the originating solver's decision. Simulation fixtures cover failure modes and concurrency.

## Starting inventory

| Component | Evidence in this checkout | Work required for the target |
| --- | --- | --- |
| Catalogue | 70 supplier, network and facility entries, 71 access routes, 743 CPSC laboratory registrations, 158 named Element locations and 189 services and beamlines across five sources. These source records overlap. [Coverage and counting method](registry/README.md) | Automated multi-network ingestion, deduplication and ongoing supplier authorization per capability. [Operator records](registry/catalog.json) · [Measurement records](registry/measurements.json) |
| Execution | One IBM Open Plan run returned 256 raw shots. Rigetti supplied a live 41-cent quote for the example circuit. | First real paid fulfillment and independently operated outside client. [IBM evidence](evidence/quantum/kingston-bell-256.json) · [Connector](exchange/QUANTUM.md) |
| Commerce and distribution | Local stdio, authenticated loopback HTTP, Stripe Checkout and a Rigetti ledger path with fixture-based transaction tests. | Public onboarding and hosting, verified live funding, supplier terms, configured result storage, production reconciliation and supplier payouts. [Wallet implementation](exchange/research_wallet.py) |
| Materials and allocation | Materials comparison and request preparation, plus a single-slot optical auction using paper funds. | Contracted materials suppliers, staffed or API intake, sample tracking, actual result delivery and paid slot settlement. [Materials pilot](materials-pilot.md) · [Auction](exchange/README.md) |

The full release succeeds when someone else's solver can connect, spend its own authorized budget across labs and return a verifiable observation to the scientific problem it started from.
