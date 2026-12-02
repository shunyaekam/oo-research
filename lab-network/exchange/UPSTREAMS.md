# Use supplier MCP servers through toorus

A solver connects to toorus once. For each supported catalogue operation, toorus opens an MCP session to the supplier, invokes the relevant tool, and returns the supplier identity and results. Physical Validation and SkyWatch use hosted HTTP. IBM and Coda publish local server packages that toorus runs on the operator host. The buyer supplies no upstream credentials. Call `upstream_connections()` for the available operations and account requirements.

| toorus operation | Upstream operation | Verified December 1, 2026 |
| --- | --- | --- |
| `upstream_material_labs(method="X-ray diffraction", limit=5)` | Physical Validation · `search_companies` | Public, live and paginated. Returned 196 matching company profiles. Use the returned cursor with the same method. Counts are the supplier's search results and may overlap our local index. [Supplier docs](https://physicalvalidation.com/docs/mcp) |
| `upstream_imagery_products(limit=5)` | SkyWatch public · `get_offerings` | Returned named products, providers, minimum order sizes and catalogue rates. Optional `product_name` filters the request. Per-area pricing requires a final order quote. [Public MCP](https://docs.skywatch.com/docs/mcp/mcp-server/) |
| `upstream_quantum_devices()` | Qiskit IBM Runtime · `list_backends_tool` | Returned three physical backends under the operator's saved IBM account. This is a second way to reach IBM, which is already present in the directory and quantum order workflow. [IBM docs](https://quantum.cloud.ibm.com/docs/en/guides/qiskit-mcp-servers) |
| `upstream_quantum_devices(provider="coda")` | Coda · `qpu_devices` | The packaged server started and reached its inventory API. The API returned HTTP 401 without a Coda token. Set `CODA_API_TOKEN` on the operator's server to test authenticated inventory. [Coda package and setup](https://pypi.org/project/coda-mcp/) |

Run `uv run --python 3.12 --script check_upstreams.py --ibm` from this directory to repeat the live reads from an independent MCP client. Omit `--ibm` for the two guest services. The IBM and Coda subprocesses use pinned packages and MCP SDK versions. Each call has its own session. Buyer inputs choose among defined catalogue operations. Paid orders use separate tools and authorization.

## Remaining providers from the research

| Provider | Connection status and dependency |
| --- | --- |
| SkyFi | Its hosted MCP returned HTTP 401 to an unauthenticated initialization. The supplier documents an account sign-in. Operator OAuth and authorized onward ordering remain to be implemented. [SkyFi MCP](https://skyfi.com/en/mcp) |
| Kipu Quantum Hub | Its hosted MCP returned HTTP 401. Its setup flow asks the user to authorize the client. Operator OAuth and a supported backend operation are the next integration steps. [Kipu docs](https://docs.hub.kipu-quantum.com/agentic/mcp-server) |
| Litmus Science | Publishes an open-source MCP for its preclinical network, and documents authentication on its experiments API. No toorus integration or live transaction has been verified. [Litmus docs](https://docs.litmus.science/) |
| Scientist.com | Describes supplier discovery and procurement from external MCP clients through its enterprise platform. The new read-only supplier adapter calls the documented v2 providers endpoint. An anonymous live probe returned 403 missing_token. Authenticated search requires an authorized SCIENTIST_API_TOKEN on the operator. [API reference](https://scientist-hq.github.io/scientist_api_docs/) [Supplier announcement](https://www.scientist.com/press-releases/scientist-com-launches-agentic-ai-platform-for-research-procurement) |
| Science Exchange | Documents enterprise procurement integrations. The reviewed documentation establishes an API route and leaves a public supplier MCP endpoint unverified. [Integrations](https://www.scienceexchange.com/platform/integrations) |

## From reads to paid fulfillment

The operator needs a provider account entitled to purchase on behalf of customers. Where required, negotiate partner or reseller access. For each orderable product, bind the supplier quote, currency, expiry and delivery terms to the buyer's authorization. Reserve the wallet amount, submit once with a durable reference, reconcile unknown outcomes, and capture the agreed charge against delivery. Keep result access scoped to the buyer. The existing Rigetti pilot exercises that ledger separately. None of these new catalogue operations sends an order, shares an enquiry or settles funds. [Wallet and booking implementation](QUANTUM.md)

## December 2 endpoint audit

Use `upstream_read` with a provider to list the supported reads. Add an operation to see its schema. Add the arguments to execute it. An empty object executes a zero-argument operation. The one-tool MCP interface still advertises a single top-level tool.

| Upstream inventory | Enumerated | Exercised Toorus coverage | Scope |
| --- | ---: | --- | --- |
| SkyWatch guest MCP | 4 | All 4 public tools | Archive search, pricing estimate, satellite list and catalogue. A catalogue hit provides discovery metadata. Orders use the separately authenticated service. |
| IBM Runtime MCP 0.6.2 | 20 | All 7 hardware discovery, calibration and selection reads | The other 13 cover accounts, private jobs, usage or job submission. IBM access depends on the host account. |
| Coda MCP 0.2.2 | 8 | Hardware inventory has an adapter. No authenticated result verified. | Five local computation tools, two operator job operations and one inventory read. |
| SkyFi and Kipu | Unknown | Both anonymous MCP initializations returned HTTP 401. | Inventory requires authorized access. |
| Physical Validation | Live count unavailable | Company search previously exercised. The new inspection failed during TLS negotiation. | Catalogue and intake are separate operations. |
| Las Cumbres Observatory Archive REST | 6 documented operations | All 5 public science reads | Search, detail, FITS headers, related frames and thumbnails. The sixth is a profile read. New observing time is separately allocated. |

[SkyWatch guest MCP](https://docs.skywatch.com/docs/mcp/mcp-server/) · [IBM Qiskit MCP](https://quantum.cloud.ibm.com/docs/en/guides/qiskit-mcp-servers) · [Coda package](https://pypi.org/project/coda-mcp/0.2.2/) · [LCO archive and observing API](https://developers.lco.global/)

For a physical observation, call `lco_public_frames` with an exact astronomical target such as `M 31`. Use a returned ID with `lco_public_frame` for its time, filter, headers, file versions and temporary FITS link. Use `lco_public_related_frames` and `lco_public_thumbnails` for related records. Save the version identifier and validate the FITS bytes against its supplied checksum when using them as evidence.
