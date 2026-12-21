# Worker solve efficiency

Compared 28,798 method-run receipts. Worker revisions are classified by Git ancestry.
[Daily serial began at `71dfc852`](https://github.com/shunyaekam/oo-research/commit/71dfc852a5dd8a6e3bf800037ba2ef46e7e0291d). [Daily parallel began at `965c4aa1`](https://github.com/shunyaekam/oo-research/commit/965c4aa18053a69ad981cf367a287d0f14488384).
Hourly covers ancestors of the serial change. Daily serial runs descend from the serial change and predate the parallel change in ancestry. Daily parallel runs descend from the parallel change. Each change itself belongs to its new cohort.
— indicates unavailable, unattributed, or insufficient observations. An empty cohort has zero recorded runs.

## Benchmark workload

Benchmark rows have PHYS or ARXP identifiers. Failure, timeout and running receipts remain in the stage denominators. The hosted figures use confirmed model invocations, including unsuccessful calls. Budget denials removed before invocation leave no attempt receipt.

| Policy | Benchmark runs / distinct problems | Benchmark status | Hosted confirmed / intended | Confirmed hosted status |
|---|---:|---|---:|---|
| Hourly | 45 / 18 | completed 35, failed 5, timeout 5 | 44 / 45 | completed 35, failed 5, timeout 4 |
| Daily serial | 5 / 2 | completed 3, failed 2 | 3 / 5 | completed 3 |
| Daily parallel | 464 / 227 | completed 237, failed 226, timeout 1 | 460 / 464 | completed 237, failed 222, timeout 1 |
| Unclassified | 0 / 0 | — | 0 / 0 | — |

Stage wall time uses receipt start and duration. Calendar span includes gaps between observations. Occupied wall time merges overlapping intervals. Agent seconds sum the separate hosted durations and can include overlapping work. The receipts do not record the precise start of each hosted subprocess, so both wall fields use stage intervals for confirmed hosted calls.

| Policy | First hosted stage start (UTC) | Last hosted stage observation (UTC) | Hosted stage calendar span (h) | Hosted stage occupied wall (s) and interval coverage | Peak overlapping hosted stages | Hosted agent seconds and coverage |
|---|---|---|---:|---:|---:|---:|
| Hourly | 2026-11-30T04:38:13.626000+00:00 | 2026-12-02T05:06:22.317295+00:00 | 48.47 | 5,321.1 (44/44) | 1 | 5,283.5 (44/44) |
| Daily serial | 2026-12-02T05:32:28.928000+00:00 | 2026-12-02T06:27:17.617662+00:00 | 0.91 | 716.7 (3/3) | 1 | 713.9 (3/3) |
| Daily parallel | 2026-12-02T06:38:12.804000+00:00 | 2026-12-21T21:42:32.785198+00:00 | 471.07 | 26,653.7 (460/460) | 3 | 26,901.3 (460/460) |
| Unclassified | — | — | — | — (0/0) | — | — (0/0) |

## Benchmark tokens

Observed totals include valid partial usage when recorded. Complete totals use only the calls marked complete. Input includes cache hits. Cached and uncached input break that input total down. Token totals describe this ledger and cash costs are unmeasured.

| Policy | Any usage / complete usage / confirmed calls | Observed input / cached / uncached / output | Complete input / cached / uncached / output |
|---|---:|---:|---:|
| Hourly | 35 / 35 / 44 | 13,404,774 / 11,233,024 / 2,171,750 / 145,477 | 13,404,774 / 11,233,024 / 2,171,750 / 145,477 |
| Daily serial | 3 / 3 / 3 | 3,126,290 / 2,884,480 / 241,810 / 20,786 | 3,126,290 / 2,884,480 / 241,810 / 20,786 |
| Daily parallel | 237 / 237 / 460 | 109,169,267 / 93,433,088 / 15,736,179 / 742,523 | 109,169,267 / 93,433,088 / 15,736,179 / 742,523 |
| Unclassified | 0 / 0 / 0 | — / — / — / — | — / — / — / — |

## Review turnaround

Pairs use the linked original scouting receipt and the independent challenge’s completion time. They are grouped by the review run’s revision. The interval measures queueing and execution after the original completed. Failed, missing and unfinished challenges remain in the workload above. Paired turnaround is conditional on a completed review.

| Review policy | Completed pairs | Median minutes | Range in minutes |
|---|---:|---:|---:|
| Hourly | 14 | 69.2 | 60.5–408.3 |
| Daily serial | 1 | 3.6 | 3.6–3.6 |
| Daily parallel | 10 | 62.7 | 1.8–550.9 |
| Unclassified | 0 | — | — |

## All tracked work by phase

The phase follows the recorded stage, with method-specific labels for intake, exploratory notebooks and independent review. Stage seconds sum durations across recorded jobs. Failed local search stages and hosted preflight failures are included.

| Policy | Phase | Runs | Status | Stage seconds and coverage | Hosted confirmed / intended | Complete usage / confirmed calls |
|---|---|---:|---|---:|---:|---:|
| Hourly | All phases | 5,689 | completed 5,456, failed 216, timeout 17 | 27,586.6 (5689/5689) | 84/89 | 62/84 |
| Hourly | exploratory notebook | 14 | completed 12, timeout 2 | 1,920.8 (14/14) | 13/14 | 12/13 |
| Hourly | independent review | 29 | completed 21, failed 5, timeout 3 | 3,113.4 (29/29) | 29/29 | 21/29 |
| Hourly | intake | 39 | completed 25, failed 3, timeout 11 | 4,141.0 (39/39) | 35/39 | 25/35 |
| Hourly | replay | 2 | completed 2 | 22.7 (2/2) | 0/0 | 0/0 |
| Hourly | search | 5,598 | completed 5,392, failed 206 | 17,691.9 (5598/5598) | 0/0 | 0/0 |
| Hourly | solve | 7 | completed 4, failed 2, timeout 1 | 696.9 (7/7) | 7/7 | 4/7 |
| Daily serial | All phases | 48 | completed 46, failed 2 | 882.8 (48/48) | 3/5 | 3/3 |
| Daily serial | independent review | 1 | completed 1 | 215.4 (1/1) | 1/1 | 1/1 |
| Daily serial | intake | 3 | completed 1, failed 2 | 141.6 (3/3) | 1/3 | 1/1 |
| Daily serial | search | 43 | completed 43 | 135.2 (43/43) | 0/0 | 0/0 |
| Daily serial | solve | 1 | completed 1 | 390.5 (1/1) | 1/1 | 1/1 |
| Daily parallel | All phases | 23,061 | completed 21,090, failed 1,960, timeout 11 | 72,823.5 (23061/23061) | 463/468 | 238/463 |
| Daily parallel | exploratory notebook | 2 | completed 2 | 382.6 (2/2) | 2/2 | 2/2 |
| Daily parallel | independent review | 12 | completed 10, failed 2 | 1,456.9 (12/12) | 12/12 | 10/12 |
| Daily parallel | intake | 449 | completed 224, failed 224, timeout 1 | 25,390.3 (449/449) | 445/449 | 224/445 |
| Daily parallel | method evaluation | 4 | completed 1, failed 3 | 117.4 (4/4) | 3/4 | 1/3 |
| Daily parallel | search | 22,593 | completed 20,852, failed 1,731, timeout 10 | 45,278.2 (22593/22593) | 0/0 | 0/0 |
| Daily parallel | solve | 1 | completed 1 | 198.0 (1/1) | 1/1 | 1/1 |
| Unclassified | All phases | 0 | — | — (0/0) | 0/0 | 0/0 |

## Scientific outputs and acceptance

Exact outputs require a typed deterministic check outside the proposing notebook or a recorded independent replay. This is a conservative tally of identifiable checker receipts, including bounded checks. Scout shortlists, model review verdicts and numerical screens are tracked as run outcomes in the JSON. The same identifiable checked object counts once, at its first recorded check.

| Policy | Distinct exact outputs linked to ledger | Publication certificates linked to a worker solve | Accepted external full solves attributable to policy |
|---|---:|---:|---:|
| Hourly | 4 | 0 | — |
| Daily serial | 0 | 0 | — |
| Daily parallel | 0 | 0 | — |
| Unclassified | — | — | — |

| Policy | Benchmark verdicts and outcomes | Explicit evidence kinds |
|---|---|---|
| Hourly | insufficient evidence 3, prior resolution 5, shortlist 27, unreported 10 | new claim 2 |
| Daily serial | insufficient evidence 1, shortlist 2, unreported 2 | control only 2, new claim 1 |
| Daily parallel | duplicate 20, insufficient evidence 69, prior resolution 82, shortlist 66, unreported 227 | control only 203, new claim 17, no claim 6 |
| Unclassified | — | — |

- Hourly, golay43. 47-CNOT signed witness, above the 43-CNOT target. [Evidence](../campaign/method-trials/v1-2026-W48.json) and [run receipt](../campaign/method-runs/e0579a7492f74eda8d7bd1368d55c945.json).
- Hourly, gagatsos-2026-c1. Restricted single-rail order cover. [Evidence](../campaign/single-rail/sharp-domain.json) and [run receipt](../campaign/method-runs/1f59456aa0194d238b113631d5782612.json).
- Hourly, refined-bmv. Exact bounded checker result. [Evidence](../campaign/proof-flow/refined-bmv-9258a40e5ab95cba.json) and [run receipt](../campaign/method-runs/a0440661f3cc4a7faa84abaf2e78fdf7.json).
- Hourly, refined-bmv. Exact bounded checker result. [Evidence](../campaign/proof-flow/refined-bmv-9258a40e5ab95cba.json) and [run receipt](../campaign/method-runs/46fa0dd8b5214f749d151ba127be9dd8.json).
- ARXP-30016. Independently upheld transient reset result with no linked worker attempt. [Independent review](../campaign/quantum-control/reset/review.md).

- Unsolved Science snapshot checked 2026-12-21T22:55:07.744194+00:00. 0 total credited full solutions and 160 points. [Leaderboard receipt](../campaign/unsolved-science/scorecard.json).
- Publication branch holds 3 replay certificate entries at [`3fa4a875`](https://github.com/shunyaekam/oo-research/blob/3fa4a875503949c5c3039bfaf27c3ee424e3ba00/certificates/index.json). Worker attribution requires the matching witness, contract and receipt in the certificate's research revision.
- transport-polygon has a full editorial resolution with internal review. Internal AI-assisted mathematical review. The public-literature audit found no earlier proof of this exact result. External peer review and confirmation of priority are pending. [Publication decision](https://github.com/shunyaekam/oo-research/blob/3fa4a875503949c5c3039bfaf27c3ee424e3ba00/discovery/resolutions/transport-polygon.json).
- Left to Solve accepted-entry snapshot by outcome. known 1. Board credit remains unattributed by policy. [Accepted-entry register](https://github.com/shunyaekam/oo-research/blob/3fa4a875503949c5c3039bfaf27c3ee424e3ba00/site/left-to-solve/accepted.json).

## Limits

These are descriptive, unequal-length observations of an evolving queue, with changes in assignments, models, evidence and task difficulty. The ledger covers instrumented worker stages. Interactive work, scheduler waiting outside paired reviews, external review delay and activity before instrumentation are unmeasured. A faster completed review measures a shorter review loop. Time and tokens per accepted external full solution remain unavailable without linked acceptances and complete exposure.
