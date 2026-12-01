# Physics worker audit, December 1

At baseline research commit `0e2ddd53`, Unsolved Science credited 160 points, rank 31, four contributions and zero full solutions. Tenth place had 2,500. The upstream point constants in this snapshot include 500 for a full solution, 150 for a milestone, 40 for a reduction. Acceptance depends on upstream review. [Board source](https://unsolvedscience.org/data/leaderboard.json)

## Where the hourly slots went

Filter campaign/method-runs to hosted_invoked=true and PHYS-/ARXP- identifiers at the baseline revision. The 37 calls comprised 11 paper intakes, 17 independent challenges and 9 initial benchmark notebooks. Eleven challenges returned shortlist, one returned insufficient evidence, and five had no completed verdict. Of the 11 intakes, five returned shortlist. The worker scorecard contains complete token records for 31 of 37 invocations, with 10,994,214 input tokens (including 9,117,952 cached) and 117,430 output tokens. These figures cover the scheduled worker only. GitHub review latency and the independent interactive work are outside this measurement.

The selection code had a next step for a shortlist with no review. It had no next step for the same work after review. The December 1 PHYS-20047 challenge replayed two circles, noted an existing theorem covers the example, and returned shortlist. The next benchmark candidate was a new paper, PHYS-20131. In another case a known two-vertex boundary was labeled prior_resolution even though the ARXP-30034 notebook explicitly left the assigned nontrivial case open. This is a scope and feedback failure. More intakes alone cannot fix it.

Twelve dedicated board challenge receipts on this snapshot have a matching original receipt and UTC completion timestamps. The median time from the original completion to challenge completion was 68.9 minutes, with a range of 60.5 to 408.3 minutes. This measures queueing and execution together, conditional on both records existing. An unnecessary review can therefore cost an entire hourly opportunity.

## Change and measurement

An ontology here means that a paper, a numbered question, a control, a proposed theorem, and a credited solution have distinct meanings. The category-theory design principle is composition: one stage can consume another's output when its required evidence and scope match. We did not build a formal category or add a new database. The cybernetics principle is that a measurement can change the next action. The worker now carries a reviewed obligation into an executable next test, with a later independent review for a new claim. Tests cover an unchanged loop stopping and changed evidence reopening it. [Gruber](https://tomgruber.org/writing/ontolingua-kaj-1993/) · [Spivak](https://mitpress.mit.edu/9780262028134/category-theory-for-the-sciences/) · [Ashby](https://ashby.info/Ashby-Introduction-to-Cybernetics.pdf)

The previous selection on the frozen queue was PHYS-20131, a broad paper intake. With the reviewed quantum-walk family results, the updated registered test and the routing changes, the next benchmark assignment is ARXP-30034. Updating its research section deliberately reopens the case. This before/after selection checks deployment behavior, not a causal estimate of solve rate.

For a separate test of compute time, the observability check and rational fallback agreed with the old exact decision across 5,476 arrays. Both methods include setup in the six alternating timing runs on 319 previously certified arrays. [Benchmark and raw timings](../campaign/quantum-walks/distance-rank/observability.md)

For the next comparison, start the clock at assignment of a frozen question and stop at independent successful replay. Report time to submission and time waiting for board acceptance separately. Count open attempts with their elapsed time. Compare the same questions, resource limits and starting evidence, with and without the reviewed handoff. Track board points, independently checked partial claims and full solutions separately. End-to-end speedup and tokens per accepted full solve are unmeasured.

The PHYS-20227 sprint exposed a second blind spot. Its live pull request #2110 already contained a given-input classification, although that work was absent from the merged catalogue. Our inverse construction asks a different question. Before an eligible hosted benchmark call, the dispatcher now attaches a bounded, read-only search of open pull-request titles for the problem ID. Failures are marked unavailable. A search miss supplies no novelty claim. The atomic hourly limit still applies at model invocation.

The first sprint produced a [new theta-zero reduction submission](https://github.com/Okidoki9903/unsolved-science/pull/3703) and [extended the existing quantum-walk submission](https://github.com/Okidoki9903/unsolved-science/pull/2857). Their GitHub records track review separately from the lab’s internal proofs.
