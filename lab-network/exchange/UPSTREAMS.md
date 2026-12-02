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
