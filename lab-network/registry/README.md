# Remote lab registry

[Browse all operators and access routes](LABS.md) · [Searchable source data](catalog.json) · [Public JSON endpoint](https://research.shunyaekam.com/lab-network/registry/catalog.json) · [Last instrument observations](instruments.json) · [Propose a correction or lab](https://github.com/shunyaekam/oo-research/issues/new?title=Remote+lab+registry+suggestion)

The directory records how a researcher can reach real physical equipment. Each operator has a stable ID. Its access routes describe the method, account or proposal needed, sample logistics, pricing basis and primary sources. A hardware listing supplies neither an available slot nor permission for oo research to sell one. All first-release records have exchange booking marked `unconnected`.

### Try it with an agent

Run `uv run --script /absolute/path/to/lab-network/exchange/agent.py` as a stdio MCP server. With no market environment variables it exposes the three directory tools below and four [science evidence tools](../evidence/README.md). The directory is fetched centrally from the public JSON endpoint, cached in the process for up to five minutes. If that read fails, results explicitly identify the bundled snapshot. Use the market environment settings only to enable the separate paper auction.

| Tool call | Answer |
| --- | --- |
| `find_labs(query="powder", mode="proposal")` | Which facilities accept powder diffraction proposals? |
| `get_lab(lab_id="ionq")` | Which routes lead to this operator, who grants access, and what is the evidence? |
| `discover_instruments(lab_id="lco")` | Instrument types currently listed by the public telescope API, with source and observation time. |
| `discover_instruments(lab_id="quera")` | Physical QPUs in the current AWS device documentation for that operator. This route reads a published table, not a device's live status. |

Access modes are `api`, `provider_sdk`, `proposal`, `staff_quote`, `remote_ui` and `prospective`. Reports distinguish a fresh public listing, a dated fallback after a failed read, and the absence of an adapter. The inputs never control the destination of an outbound discovery call. Each adapter has a fixed provider source. Searches work without customer credentials, instrument calls or spending.

### Add coverage

Submit a pull request editing [catalog.json](catalog.json) or open a suggestion with the operator, physical measurement, official access instructions and a dated source. Reuse the operator ID when adding another gateway. Include restrictions that matter to a buyer, such as prior proposal approval or shipping a specimen. Use `prospective` for announced facilities until an operator documents access. Keep rates linked to the provider; a numeric quote and its expiry belong in a specific order.

From this directory, run `python3 registry.py` and `python3 -m unittest -v test_registry` to check the catalogue. After edits to the records, run `python3 index_catalog.py` to regenerate the human index before testing. Run `python3 audit.py` to compare the two public inventory sources against the checked-in observations. After reviewing any differences, `python3 audit.py --update` writes a complete new snapshot. An unsuccessful fetch leaves the previous snapshot intact.

### First connection to pursue

Emerald's visible absorbance measurement matches the exchange's existing protocol packet. The acceptance test for a physical connection is one supplier-authorized quote, one run ID, and a returned raw measurement with instrument, method and calibration that an independent reader can check. For a condensed-matter sample that needs powder diffraction, Diamond I11 and SSRL already document useful remote routes; their proposal processes remain with the facilities.
