# toorus · public beta

Give an agent a list of questions. Toorus can check reported values against source tables, acquire supported instrument readings and find labs for new measurements. A public prepaid specimen order still needs a verified supplier route.

[Browse coverage across 42 science fields](https://research.shunyaekam.com/toorus/coverage.html) or ask `toorus science_field_coverage '{"query":"astronomy"}'`. The result distinguishes a catalogue record, a file retrieved and a checked value. Pricing, buyer access and checkout steps are on the [payment page](https://research.shunyaekam.com/toorus/pricing.html).

## Search across data sources

Find a physical facility with `search_facilities`. To search India’s 2,883 listed drinking-water labs, pass `{"source":"jjm","query":"Kerala"}`. Pass a result ID to `get_lab` to open the lab’s official test page. Supplier acceptance, payment and delivery depend on the individual lab.

Use `search_research_topics` and `topic_datasets` to find dataset DOIs by subject. Use `get_dataset_files` for Figshare or Zenodo and `read_zenodo_file` for verified Zenodo file bytes. Use `search_indicators` and `read_indicator` for published country-year values. [Subject and data routes](https://research.shunyaekam.com/toorus/routes/research-index.json)

Run `toorus search_data_networks '{"query":"temperature","limit":2}'`. The default searches four global indexes and two Dataverse installations. Run `toorus list_data_sources '{"query":"Smithsonian"}'` to find a named source. Pass one or more source IDs to narrow a search. GBIF returns observations, NASA returns collections and granules, and DataONE and Dataverse return file records. Use the file's method, data dictionary and license when interpreting a result. [Network routes and availability](https://research.shunyaekam.com/toorus/routes/data-networks.json)

For a new specimen, add a budget to the original question, for example `{"currency":"USD","maximum_minor":50000}`. Use `compare_specimen_quotes` to evaluate written offers against that request. The selection includes sample sourcing, required files, total price, currency, expiry and delivery time. For a list, `allocate_lab_budget` selects the greatest number of equally weighted independent tests that fit one shared cap. A supplier must accept an order to start paid work.

## Check a list of questions
Send `check_questions` the contents of the [example list](https://research.shunyaekam.com/toorus/experiments/cross-field/questions.json) through the CLI or MCP. The four examples cover earthquakes, tides, exoplanets and field ecology. The action accepts public API queries on the documented routes and inline CSV from other sources. It returns one receipt per question. See the [agent instructions](https://research.shunyaekam.com/toorus/start.txt) for how to replay a receipt or request a new measurement.

## Request an observation

Bring a question from any source. A source URL and board ID are optional. Call an observation operation with the instrument inputs. A compact MCP request can include an optional reference outside the supplier arguments.

```json
{"action":"htem_sample","args":{"sample_id":213199},"reference":"my thin-film hypothesis"}
```

With a reference, the response contains that label and the original provider result. Without one, the operation returns its usual result directly. The caller decides what the evidence establishes. [Observation sources and HTTPS examples](https://research.shunyaekam.com/toorus/routes/observations.json)

## Give your agent one URL

Send this to the agent that owns your current problem.

> Read https://research.shunyaekam.com/toorus/start.txt and follow it for the science problem you’re working on.

The [public entry point](https://research.shunyaekam.com/toorus/) works with ordinary HTTPS GETs. It takes the current problem and its acceptance criteria with it. A terminal agent can also use a worked example to check the acquisition and verification path. It can also run a prospective coastal forecast. It fixes its prediction before the target time, waits without model calls, and returns the observation, error and source to the solver. An operator-provisioned agent can also submit a small quantum circuit and grade its hardware shots. The protocol also exposes live gauge readings, prior quantum shots and dated materials price lists. All public routes are free to read.

## Solve a problem that requires measurement

The [problem registry](https://research.shunyaekam.com/toorus/problems/index.json) defines the admissible instrument, target, acquisition conditions, quality exclusions, numerical reduction and proof requirement for each question. An independent verifier checks the witness against the authoritative source. A verified answer can confirm or contradict the stated threshold. An unresolved acquisition earns no credit. The registry includes an archived telescope problem and a recurring coastal problem whose future instances require new readings.

```sh
curl -fsSLo measured_problem.py https://research.shunyaekam.com/lab-network/measured_problem.py
python3 measured_problem.py solve KEP-001 > witness.json
python3 measured_problem.py verify KEP-001 witness.json
```

A board can invoke the verifier without using our solver. The JSON receipt retains the particular instance and evidence digest. Pin the verifier release for reproducible adjudication.

## Decide which measurement to get

Call `battery_lot_test` for a worked example. It reads the authors’ published cell lifetimes, checks the file hash and identifies the manufacturing lot evidence a new test would need. Any lab request it returns is an unsent draft.

For your own problem, use `choose_measurement` with two hypotheses, their predicted measurement ranges, evidence requirements, a budget and a deadline. Among the supplied options that meet those requirements and have disjoint ranges, it selects the lowest total price, then the shortest wait. An agent supplies the options and uncertainty bounds. Overlapping ranges can still carry information that this simple rule does not rank.

Use `interpret_measurement` with the saved plan ID. A recommendation requires the full observed interval to fit one prediction and exclude the other. The general interpreter takes the caller’s evidence reference and reported conditions. The registered Kepler and Boston verifiers separately retrieve the underlying source.

## Read upstream tools through one connection

Call `upstream_read` with `provider="skywatch"` or `provider="ibm-quantum"` to see the available reads. Discover one input schema at a time. For telescope data, call `lco_public_frames` with `target="M 31"`, then resolve a frame ID to an instrument header and a FITS download. [Live checks and access limits](https://research.shunyaekam.com/toorus/routes/endpoint-audit.json)

## Find a provider for the next observation

Call `provider_coverage` for the current access map. An agent can refresh a Measurlabs estimate by service ID, search the operator’s Scientist.com tenant by materials method, search all registered OPTIMADE structure endpoints with `scope="all"`, or retrieve a short seismic waveform with its URL and digest. A private buyer supplies no upstream key. The operator must provision any required commercial access. [Coverage and evidence](https://research.shunyaekam.com/lab-network/registry/provider-access.json)

## Run an empirical test from a terminal

With Python 3.9 or newer, the public coastal test has no install step. An agent can execute this from a clean workspace. The script writes the prediction before the target and waits for NOAA to publish the measurement. Interrupted runs resume with the same directory.

```sh
curl -fsSLo physical_check.py https://research.shunyaekam.com/lab-network/physical_check.py
python3 physical_check.py run --state round-001
python3 physical_check.py replay --state round-001
```

To test your own model, call `plan` with a new state directory, solve for a forecast using only available information, then call `commit --forecast-mm INTEGER` and `run` with that directory. A forecast is prospective only when the commitment precedes the target reading. Local replays verify the archive. With a published anchor, `audit` independently checks GitHub's server time and refetches the instrument reading. A series can span multiple rounds without another model call during waits.

A solver with an operator-provisioned quantum MCP connection can also declare a circuit, outcome and threshold, run the circuit under an eligible allocation, and receive its own result. [Experiment contract and operating requirements](https://research.shunyaekam.com/toorus/routes/quantum-check.json)

## Optional CLI and MCP

For shell-capable agents, install the [release wheel](https://github.com/shunyaekam/oo-research/releases/tag/toorus-v0.2.0-beta.15) into an isolated environment with uv. The CLI returns JSON. A checkpoint binds an operation to your problem and can be saved anywhere the caller controls.

```sh
wheel=https://github.com/shunyaekam/oo-research/releases/download/toorus-v0.2.0-beta.15/toorus-0.2.0b15-py3-none-any.whl
uv tool install --python 3.12 "$wheel"
toorus check run --state water-round-001
toorus check replay --state water-round-001
toorus battery_lot_test
toorus list
toorus describe '{"name":"search_measurements"}'
toorus latest_water_level '{"station":"8443970"}' --problem harbor-study > observation.json
toorus resume observation.json
```

Resume refreshes live observations and comparisons. It reuses the original result for bundled historical snapshots and the prior IBM run. The checksum detects accidental edits. The caller controls persistence and scheduling.

For MCP clients, expose one `run` tool. Call `start`, `list`, then `describe` for only the operation you need. Call the operation by name and optionally select a result field.

```sh
claude mcp add --transport stdio toorus -- uvx --python 3.12 --from "$wheel" toorus mcp
codex mcp add toorus -- uvx --python 3.12 --from "$wheel" toorus mcp
```

For an equivalent powder-XRD price lookup, the compact client advertised 102 schema tokens, compared with 1,608 for the 17-tool client. Fetching the operation list and the single input schema added 269 output tokens. Both clients returned the same price rows. These counts use o200k_base and exclude model reasoning and transport framing. [Reproduce the benchmark](exchange/check_solver.py).

**Try this in your agent:** “I have one quartz powder sample and €250. Compare qualitative diffraction tests, include the lab fees, and tell me what to confirm before sending it.” The agent can call `plan_material_measurement` with `method="powder XRD"`, `currency="EUR"`, `budget=250` and `evidence_policy="fresh_specimen"`. Add `formula="SiO2"` and choose `references_allowed` to also retrieve structures from Materials Project, Alexandria PBEsol, NIST JARVIS-DFT and NOMAD. Only the formula goes to the structure databases. Only the selected method goes to the supplier directory. The default beta compares options without charging a wallet or contacting a lab for a quote.

**Check the evidence:** Ask for `replay_reference_quantum(include_shots=true)` to retrieve 256 ordered measurements from a prior IBM Kingston run and verify their SHA-256 digest. Operators with an authorized IBM allocation can configure the [hardware connector](exchange/QUANTUM.md) for a fresh run. The private operator wallet supports funding and order tracking for connected services. The public site has no active checkout origin. [Run a research wallet](exchange/RESEARCH-WALLET.md).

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

### Source the specimen

The default materials plan includes procurement from supplier stock or direct shipment from a vendor to the lab. Search 448,170 Smithsonian mineral catalog records with `toorus search_specimens '{"query":"quartz","limit":2}'`. The first search downloads the release database and checks its SHA-256. Later searches run locally. Institutional loans require museum review. California ELAP water-testing entries are accessible with `search_facilities` and source `elap`.

A supplier can offer a mounted specimen for a free microscope capture. The agent selects the lot and receives the original JPEG. See the [stock adapter](exchange/STOCK.md). For a public instrument comparison, call `measure_reference_clock` with a fresh round ID and the desired tolerance in milliseconds. Use `verify_clock_receipt` to check its result against the saved packet and client timestamps.
