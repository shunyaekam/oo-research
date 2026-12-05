# Run a quantum measurement through MCP

The connector searches the materials catalogue, checks the quantum processors reachable by the operator, submits a circuit to a verified IBM Open Plan instance, and returns the individual shots. A second route quotes Rigetti hardware through Amazon Braket and implements prepaid booking. The paid transaction has been exercised with local provider fixtures. The verified hardware run used IBM. The operator supplies the provider accounts. A remote client uses one connector credential.

## Verified hardware run

On November 30, 2026 in Toronto, an MCP client requested a Hadamard on qubit 0 followed by a controlled X from 0 to 1. IBM Kingston measured both qubits in the computational basis 256 times. IBM reported 2 seconds of QPU charge time under the free allocation. The provider recorded creation at 00:03:16.533 UTC on December 1 and completion at 00:03:33.502 UTC, about 17 seconds later. A separate authenticated read of the IBM job reproduced all 256 shots in order. The simultaneous Rigetti check estimated USD 0.4088 in QPU charges for that circuit. The hardware produced 128 instances of 00, 121 of 11, five of 01 and two of 10. The observed agreement was 249/256. This single-basis check demonstrates correlated outcomes. Establishing entanglement requires additional measurement settings.

[Raw shots and provider job ID](../evidence/quantum/kingston-bell-256.json) · [Offers at request time](../evidence/quantum/kingston-bell-offers.json) · [Prepared Rigetti request](../evidence/quantum/rigetti-bell-order.json)

## Try the connector

From this directory, start the stdio server with the operator's Python environment through uv. Assign a private persistent database to each buyer. The order limit counts distinct orders, including orders awaiting supplier reconciliation. A restart preserves orders and the allowance.

```sh
umask 077
export OO_QUANTUM_DB="$PWD/quantum.sqlite"
export OO_QUANTUM_ORDER_LIMIT=1
uv run --python 3.12 --script quantum_agent.py
```

The IBM runtime requires an already configured account pinned to a verified Open Plan instance. Reading the Rigetti device requires a signed-in AWS CLI with Braket device read access. Either provider can be unavailable independently. Compare live offers first, then supply the IBM device name actually returned. The client can send the following JSON arguments to `quantum_offers` or `prepare_rigetti_order`.

```json
{"qubits": 2, "gates": ["h 0", "cx 0 1"], "shots": 256}
```

For `submit_open_quantum`, add a fresh caller-selected `order_id` and the selected `device`. Save that same ID across network retries. Call `quantum_result` with the order ID until the provider returns a terminal state. A completed receipt includes shot order, counts, provider job ID, device and a SHA-256 over the newline-terminated raw bitstrings. A partially acknowledged submission is looked up by its unique IBM job tag. An unresolved intent needs operator reconciliation before an allowance is restored.

## Connect an independent client

The HTTP process can serve multiple buyers with separate databases. Use a private operator directory and a random access token per buyer. Give the buyer the token through a private channel. Store its SHA-256 digest in the operator's accounts file. This example grants one free hardware order.

```json
[{"buyer":"solver-a","token_sha256":"<64 lowercase hex characters>","order_limit":1}]
```

Set `OO_QUANTUM_ACCOUNTS` to the absolute path of that file, then start `uv run --python 3.12 --script quantum_http.py`. The endpoint listens at `http://127.0.0.1:8765/mcp`. Set `OO_QUANTUM_PORT` for another loopback port. To serve remote buyers, set `OO_QUANTUM_PUBLIC_ORIGIN` to the exact operator HTTPS origin that serves the wallet and MCP. Terminate TLS at the reverse proxy. Preserve the browser Origin and forward the public Host header or use the loopback upstream Host. The public origin setting adds only this host and HTTPS origin to FastMCP’s loopback allowlists. Reload the process after editing buyer allocations. A client such as Claude Code can be configured with `claude mcp add --transport http toorus "$OO_MCP_URL" --header "Authorization: Bearer $OO_BUYER_TOKEN"`.

## Fund and book a Rigetti measurement

An agent with a buyer credential can call these tools over stdio or HTTP. Amounts are integer US cents. The person funding the account enters card details on Stripe's hosted checkout page.

| Tool | What the buyer does |
| --- | --- |
| `fund_research` | Supply a stable funding ID and an amount within the limits returned by research_balance. A Braket-only deployment defaults to 50–1000 cents per deposit. Open the returned Checkout URL. |
| `confirm_research_funding` | Supply that funding ID after checkout. The server checks payment with Stripe and credits the verified amount once. |
| `research_balance` | Read the available, held and spent amounts for this buyer and billing mode. |
| `quote_rigetti` | Supply an order ID, qubits, gates and shots. The server checks the device and regional tariff and fixes the price for ten minutes. |
| `book_rigetti` | Supply the quote ID and maximum cents after operator approval. The server reserves funds and submits one Braket task using a stable provider token. |
| `paid_rigetti_result` | Poll with the quote ID. On delivery, retrieve the ordered shots, counts, raw file hash and provider job ID. A failed or cancelled task releases the hold. |

A 41-cent quote against a $10 balance leaves $9.59 available while the task runs. Delivery moves the 41 cents from held to spent. A submission with an unknown outcome stays held for reconciliation. A buyer can retry with the original ID.

For a Stripe sandbox checkout, configure `OO_BILLING_MODE=test` (the default), an active `OO_STRIPE_KEY` for that mode and an HTTPS `OO_CHECKOUT_RETURN_URL`. The server can also read a current Stripe CLI sandbox key. Both modes can quote hardware. Test credits cannot purchase hardware. Keep the buyer database path stable. Use an absolute `OO_BILLING_DB` path in a private directory, shared by the server and operator CLI.

For the live pilot, the operator must also configure a live Stripe credential, Braket task access and an operator-owned `OO_BRAKET_BUCKET` in us-west-1 with an `amazon-braket-` name and result access. After explicit approval of the specific expense, the operator records it from this directory using the same billing database:

```sh
uv run --python 3.12 --with httpx python research_wallet.py "$quote_id" "$price_cents"
```

The pilot debits the quoted QPU cost rounded up to a cent. The operator bears other costs and must account separately for payment processing, storage and taxes. The ledger caps monthly QPU commitments across buyers at $10. Remote distribution depends on supplier terms. The demonstrated IBM allocation is for the operator's research. [Stripe Checkout fulfillment](https://docs.stripe.com/payments/checkout/fulfill-orders) · [Braket tariffs](https://aws.amazon.com/braket/pricing/) · [IBM plans](https://quantum.cloud.ibm.com/docs/en/guides/plans-overview)

Run `uv run --python 3.12 --script replay_paid.py` for the offline wallet and supplier transaction tests. Run `uv run --python 3.12 --script replay_quantum.py` to verify the hardware receipt offline and exercise HTTP credential checks, buyer isolation and idempotent replay.

## Efficient agent reads

For a materials shortlist, use `search_measurements(query="qualitative powder XRD", currency="EUR", unit="sample", cheapest_first=true, view="prices")`. This provides the published low end including disclosed mandatory fees and its tax treatment. The full view includes high estimates, eligibility, turnaround and sources. For a completed circuit, `quantum_result(order_id, include_shots=false)` returns counts and provenance. The original signature still returns each shot.

Use `run` to search this buyer’s previous acquisitions or to project selected JSON into the agent context. For example, this request retrieves the latest qualifying measurement on the named device.

```json
{"source":"prior_quantum","args":{"device":"ibm_kingston","qubits":2,"gates":["h 0","cx 0 1"],"min_shots":256,"since_utc":"2026-11-30T23:00:00Z"}}
```

Reuse is appropriate when the question accepts an earlier observation, the same ordered logical gates and computational-basis readout, and the returned shot count. A cutoff uses the provider's recorded completion time. Historical receipts with an unknown completion time are excluded when a cutoff is supplied. Physical qubit mapping, calibration equivalence and independence of replicates need separate evidence. The tool searches one buyer's records and leaves the decision to reuse with the caller.

For a custom read, e.g. `{"source":"quantum_result","args":{"order_id":"bell-z-256-nov30-01"},"select":"data.counts"}`, the source is one of three read operations. JavaScript receives the resulting JSON in a fresh QuickJS context with no host callbacks. Simple top-level property reads are handled directly. The custom projection worker has a 16 MiB JS heap limit, an 80 ms JS execution budget, and an 8 KiB return limit. Orders remain behind the existing authenticated tools. The read-only benchmark exercises a recorded physical result and the checked-in service catalogue.

```sh
uv run --python 3.12 --script bench_efficiency.py
```

The benchmark validates answer equivalence, then measures the median of 11 warm stdio calls per path. Token estimates use o200k_base on the request tool name/arguments and the returned text block. Model thinking, provider latency, schema delivery and client-specific serialization are excluded from the per-call count. The benchmark separately reports the added run schema.

## Browser wallet

Install the operator wheel with its quantum extras, then run its dedicated entry point. In the source checkout, `uv tool install './lab-network[quantum]'` installs the same CLI. For a release wheel, use `uv tool install "toorus[quantum] @ $TOORUS_WHEEL_URL"` with the release asset URL. The operator supplies the private buyer accounts file, Stripe credential and TLS endpoint.

```sh
export OO_QUANTUM_ACCOUNTS=/private/toorus/accounts.json
export OO_QUANTUM_PUBLIC_ORIGIN="https://$WALLET_HOST"
export OO_CHECKOUT_RETURN_URL="$OO_QUANTUM_PUBLIC_ORIGIN/pay"
toorus-operator-wallet
```

Set `WALLET_HOST` to the operator’s DNS name before running the example. The process binds to 127.0.0.1 on `OO_QUANTUM_PORT` (default 8765). Expose it only through the operator’s TLS proxy. Without a public origin setting, the wallet serves loopback clients. The same HTTP process serves a buyer portal at `/pay`. Give each invited buyer this HTTPS URL and their buyer credential using your private channel. Forward `/pay`, `/wallet.js`, `/wallet.css` and `/mcp` through the same trusted HTTPS origin. Set `OO_CHECKOUT_RETURN_URL` to the HTTPS wallet URL on that origin. The public [pricing page](https://research.shunyaekam.com/toorus/pricing.html) also accepts a buyer's existing operator MCP address and opens the matching wallet. The GitHub Pages site serves public pricing and instructions.

The buyer enters the credential only on the operator’s origin. The portal reads the mode and balance from the authenticated MCP service, creates a checkout for a selected deposit, and opens Stripe in a separate tab. The buyer returns and checks payment. The backend obtains the payment status from Stripe and updates the same ledger the agent uses. The browser retains the unfinished funding ID and amount for that account in session storage. Reloading the page requires the credential again. An agent can also confirm the ID independently. Start with Stripe test mode for a new deployment.
