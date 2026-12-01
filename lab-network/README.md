# oo Science Labs · public beta

Connect a science agent to materials data and physical measurement suppliers. Compare the indicative cost of a fresh measurement, inspect reference structures, or retrieve a replayable quantum hardware result.

## Install the MCP

With [uv](https://docs.astral.sh/uv/) and Claude Code installed, run the following command, then restart the MCP client. For another stdio client, use the same `uvx` executable and arguments after `--`. The default beta requires no supplier keys.

```sh
claude mcp add --transport stdio oo-science-labs -- uvx --python 3.12 --from https://github.com/shunyaekam/oo-research/releases/download/science-labs-v0.1.0-beta.1/oo_science_labs-0.1.0b1-py3-none-any.whl oo-science-labs
```

**Try this in your agent:** “I have one quartz powder sample and €250. Compare qualitative diffraction tests, include the lab fees, and tell me what to confirm before sending it.” The agent can call `plan_material_measurement` with `method="powder XRD"`, `currency="EUR"`, `budget=250` and `evidence_policy="fresh_specimen"`. Add `formula="SiO2"` and choose `references_allowed` to also retrieve structures from Materials Project, Alexandria PBEsol, NIST JARVIS-DFT and NOMAD. Only the formula goes to the structure databases. Only the selected method goes to the supplier directory. The default beta compares options without charging a wallet or contacting a lab for a quote.

**Check the evidence:** Ask for `replay_reference_quantum(include_shots=true)` to retrieve 256 ordered measurements from a prior IBM Kingston run and verify their SHA-256 digest. Operators with an authorized IBM allocation can configure the [hardware connector](exchange/QUANTUM.md) for a fresh run. Customer-funded fulfillment and a hosted multi-buyer checkout are still in pilot development.

## Project

[Full product specification for the agent-operated lab exchange](PRODUCT-SPEC.md) · [Live supplier MCP connections](exchange/UPSTREAMS.md)

[Bring a materials decision to the pilot](materials-pilot.md) for an existing-evidence check or a supplier-ready measurement request.

Search papers and datasets, get versioned files, run a physical check, or find a lab for a new measurement. [Use the science tools and replay two examples](evidence/README.md).

[Run a physical quantum circuit through MCP](exchange/QUANTUM.md) · [Browse the lab registry and verified coverage counts](registry/README.md).

**For agents:** [Run the instrument market prototype](exchange/README.md). Discover a slot, pool bids for the same optical measurement, and get a receipt over MCP. The prototype uses paper funds.

[Request a measurement](https://github.com/shunyaekam/oo-research/issues/new?template=measurement.yml) · [Offer an instrument or dataset](https://github.com/shunyaekam/oo-research/issues/new?template=lab-capability.yml) · [Browse requests](https://github.com/shunyaekam/oo-research/issues?q=is%3Aissue+in%3Atitle+%22%5BMeasurement%5D%22) · [Browse offers](https://github.com/shunyaekam/oo-research/issues?q=is%3Aissue+in%3Atitle+%22%5BLab+offer%5D%22)

Anyone with a GitHub account can open a public request or offer. To match, reply to the request with the instrument, achievable precision, availability and a quote if relevant. Researchers and labs choose their partners. An offer commits neither party to spending.

Before a run, the requester and lab post the dated prediction, comparison, uncertainty rule and who approves the work. Keep a permanent link to that version. After a run, reply on the same request with the record below. A second person can replay the analysis and link discrepancies. A thread can close with agreement, disagreement or insufficient precision.

| Measurement record | What to supply |
| --- | --- |
| Provenance | Request and prediction version, instrument, calibration, date, responsible lab, public raw data or lawful access conditions |
| Result | Observed value, units, control, uncertainty and important departures from the agreed test |
| Replay | Code or calculation, exact inputs, environment and independent check |
| Decision | What changed, who can act, next test if inconclusive |
| Turnaround and cost | Time to first qualified match and measured result, quoted and actual expense with currency |

The pilot covers quantum, condensed matter and adjacent physical measurements. A sponsor can request a quote. This public exchange currently uses manual matching. Private plant or participant records belong with their owners.
