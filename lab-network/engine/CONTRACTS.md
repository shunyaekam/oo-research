# Toorus engine 0.3.0 · platform integration

`create_app(settings=None, adapters=None, stripe_client=None)` returns a Starlette application. Pass an iterable of adapter instances or implement `engine.adapters.build_default_adapters(data_dir=None)`. Passing an empty list starts an empty catalog. The factory accepts a Toorus Stripe client, a synchronous `httpx.Client`, or an `httpx.BaseTransport`. Use the ASGI lifespan context when testing MCP.

The same classes are exported from `engine` with `lab-network/` on the import path and from `toorus.engine` with the enclosing directory mapped to the `toorus` package. The wheel includes the default adapters, browser portals and agent guides.

## Adapter contract

Each adapter has a unique string `id`. Its synchronous methods run on a worker thread. `catalog_entries()` returns dictionaries with required fields `id`, `provider`, `capability`, `kind`, `mode`, and integer `price_micro`. Kinds are `data`, `instrument`, `lab_api`, `lab_inbox`, and `routed`. Modes are `free`, `metered`, `quote`, and `byok`. Free entries have price zero. Quote entries enter the RFQ workflow.

Optional fields include `input_schema` and `output_schema` (JSON Schema 2020-12), `price_unit`, `description`, `enabled`, `verified_at`, `async_descriptor`, and `metadata`. Local schema references such as `#/$defs/sample` are supported. Use `metadata.routes` for a routed entry’s list of eligible endpoint IDs, all with the same capability. Use `metadata.cache_ttl_seconds` to enable caching and `metadata.version` to distinguish evidence revisions. Declare the evidence origin in `metadata.evidence_kind`. Fresh-independent requests exclude declared archives, reused evidence, models, and simulations. A `metadata.legacy_action` alias routes compact-client calls through the same scope, safety, and ledger checks. A supplier may raise its screening requirement with `metadata.safety.decision` set to `require_approval` or `block`.

```python
def execute(self, endpoint_id, params, context):
    # A read-only instrument adapter with an already authenticated client.
    raw = self.instrument.read_json(params, credential=context.secret)
    return AdapterResult(raw_json=raw, cost_micro=context.max_cost_micro)
```

`ExecutionContext` supplies the authenticated tenant, stable call ID, concrete endpoint ID, optional decrypted credential, maximum authorized charge, and billing mode. Use `context.call_id` as the upstream submission reference. A test-mode adapter must use a provider sandbox or a fixture for physical or paid work. Set `TOORUS_TEST_RIGETTI_TARIFF=1` to exercise the task and shot tariff against test balances. Otherwise simulated Rigetti runs settle at zero. The adapter records the test charge at submission. Secret, OAuth, env, and secret-file values reach the adapter as strings.

Return `AdapterResult(payload=...)` for completion. Omitted cost settles at the reservation. An explicit cost must be an integer from zero through the reservation. Supplying `raw_json` preserves the exact UTF-8 response bytes, including number formatting, key order, and whitespace. If both are supplied, they must decode to the same JSON value. For a long job return `AdapterResult(state="pending", provider_ref=...)`. `poll` uses that reference. Return `AdapterResult(state="failed")` for a confirmed rejection or terminal failure. An exception during submission retains the hold and sends the call to operator reconciliation. Poll transport errors preserve the pending job. The protocol also defines `cancel(provider_ref, context)` for provider integration.

## Identity and wire conventions

Send `X-Toorus-Token` or `Authorization: Bearer <token>`. The public catalog includes private BYOK bindings when queried with an org token. Agent scopes are exact endpoint or operation names. A scoped routed endpoint grants access to its registered candidates through that route. A wildcard grants all agent operations. Human-only wallet and credential administration checks the token kind independently. Supplier and operator routes have separate credentials.

The REST inventory below marks operations requiring `Idempotency-Key`. Use a random key for each new intent. Anonymous passwordless registration requires 32–200 URL-safe characters because retrying it recovers the issued credential. An org may instead supply `name`, `email`, and a password of at least 12 characters. A successful mutation replays its result. A changed request under the same key returns HTTP 409. Reuse an identical gated request after operator approval.

POST bodies are JSON objects. Path IDs go in the URL. The body of `POST /call/{endpoint_id}` is the adapter parameter object itself. GET accepts string query parameters or a single `params` query parameter containing a JSON object. Search accepts `query`, `limit`, and a JSON-encoded `filters` object containing `kind`, `mode`, `provider`, or `capability`. Its response contains `verdict` and `options`. Pass a zero-based `offset` for pagination to also receive `total_matches` and `next_offset` (null on the last page). Reliability uses the last 1,000 completed provider attempts. A null metric means there are no observations.

All amounts and cost headers are integer micro-USD. One cent is 10,000 micro-USD. Timestamps are Unix seconds. The database pins its billing mode on first initialization. Daily agent limits use UTC days and count open commitments across midnight.

| Call request header | Meaning |
| --- | --- |
| `Idempotency-Key` | Required. The request hash binds endpoint, parameters, budget, freshness, sharing, BYOK fallback, and campaign. |
| `X-Toorus-Route-Max-Cost` | Integer maximum charge in micro-USD. |
| `Cache-Control: no-cache` | Force a fresh acquisition. |
| `X-Toorus-Max-Age` | Maximum cached evidence age in seconds. |
| `X-Toorus-Share-Evidence` | Set to `true` for shared evidence. Both producer and consumer must opt in. |
| `X-Toorus-Own-Key-Fallback` | Set to `true` to authorize platform funding after a definitive BYOK rejection. BYOK execution costs zero in the Toorus wallet. |
| `X-Toorus-Campaign` | Charge the call against this tenant’s campaign authority. |

A completed call returns the adapter JSON as the body, with `X-Toorus-Call-Id`, `X-Toorus-Cost-Micro`, `X-Toorus-Served-By`, and `X-Toorus-Cache` (`hit` or `miss`). A replay costs zero and reports `X-Toorus-Original-Cost-Micro`. A cache hit on a new intent costs one tenth of the endpoint price, rounded up to the next micro-USD. BYOK responses stay outside the evidence cache.

HTTP 202 for a pending provider job includes `call_id`, `provider_ref`, and an `X-Toorus-Async` JSON descriptor with `poll_url`. POST to that URL with the buyer credential. A concurrent poll gets the pending state. An interrupted poll lease expires after 60 seconds. HTTP 202 with `error=safety_require_approval` instead carries a `review_id`. The original request can resume after approval. HTTP 403 carries a block or scope decision. HTTP 409 includes key conflicts, submissions in progress, and unknown provider outcomes. A confirmed async failure releases the full hold and returns HTTP 502 with `error=provider_failed`.

HTTP 402 includes `error`, `topup_url`, `required_micro`, and `payment_challenge`. For `insufficient_balance`, use `available_micro` to calculate the shortfall. A human token can POST `amount_micro` to `/topup` and open `checkout_url`. For `route_max_cost`, increasing wallet balance alone cannot authorize a higher charge. A new price mandate uses a new key. `TOORUS_X402_TOPUP_URL` and `TOORUS_MPP_TOPUP_URL` optionally identify external payment challenge issuers. Metadata reports each issuer’s availability, URL and protocol headers. Built-in funding uses signed Stripe Checkout events. External settlement requires the configured issuer’s wallet integration. [x402 payment flow](https://docs.cdp.coinbase.com/x402/how-it-works) · [MPP challenge format](https://mpp.dev/sdk/typescript/core/Challenge.deserialize)

## Scientific inputs and receipts

For `plan_measurement`, supply `hypotheses` as an ID-to-prior object or an array of `{id, prior}`. Each measurement has `id`, `cost_micro`, `likelihood_model`, and optional `evidence_kind` and `turnaround_hours`. Priors and discrete conditional distributions must sum to one. Utilities map decision names to a utility for every hypothesis. The response contains `ranked`, `missing_inputs`, and `next_measurement`. A null per-dollar metric denotes a zero denominator.

```json
{
  "hypotheses": {"A": 0.5, "B": 0.5},
  "measurements": [{
    "id": "spectrum",
    "cost_micro": 200000,
    "evidence_kind": "instrument",
    "likelihood_model": {
      "type": "gaussian",
      "distributions": {"A": {"mean": -1, "std": 1}, "B": {"mean": 1, "std": 1}}
    }
  }]
}
```

A discrete model uses `{"type":"discrete","distributions":{"A":{"bright":0.8,"dim":0.2},"B":{"bright":0.1,"dim":0.9}}}`. Gaussian EIG and EVSI use deterministic adaptive Simpson quadrature in each component’s standard coordinates. Posterior updates use log likelihoods. The pairwise Bayes-factor matrix indexes numerator then denominator. An unrepresentable positive factor is encoded as `"Infinity"`, and a ratio of two zero likelihoods is null.

Campaign creation adds a source problem, budget, maximum runs, optional prior observations, `require_fresh_replicate`, and `stopping_rule={"posterior_threshold":0.95}`. The advance body is `{"receipt_or_observation":{"acquisition_id":"...","measurement_id":"spectrum","observation":1.4,"cost_micro":200000,"fresh":true}}`. Conditional independence of repeated observations is part of the caller’s model. A Toorus acquisition ID cross-checks the tenant, terminal state, cost, and cache provenance. External observations carry caller-attested provenance and cost. A campaign permits one outstanding acquisition. It returns the updated posteriors, decision log, remaining authority, and next measurement. Recommendations carry no dispatch authority on their own.

RFQs take a structured request and one supplier ID, a list of supplier IDs, or a single `lab_email`. Email-only requests match the registered address or invite that mailbox directly. A direct invitation has no account-wide token or Stripe payout destination. When both ID and address are given, the address must match the registered supplier. A list yields `{request_id, rfqs}` with private supplier inbox records. One winning quote can be booked across the group. A binding quote specifies `request_hash`, buyer price, supplier payout, expiry, sample policy, and deliverables. Sample policies are `digital`, `stocked`, `supplier_sourced`, and `buyer_supplied`. Extra terms may include `cancel_fee_micro`, method, rights, or turnaround. Ordinary booking records quoted, reserved, and dispatching events atomically.

The RFQ email links to `/supplier?rfq=…&token=…`. The portal sends the token in a request header. The seven-day signature authorizes the addressed RFQ and its order, including custody and raw evidence delivery. For an RFQ with an email invitation, the owning human account can retrieve `outbox` from `GET /rfqs/{rfq_id}`. This includes `delivery_status`, `magic_link`, and `created_at`. Treat the link as a supplier credential. Use a supplier account token for the full inbox and capacity slots. For CLI dispatch use `toorus rfq create --lab-email lab@example.org --data @request.json`.

A supplier accepts the job, then follows its sample policy. Digital inputs may go directly to running. Buyer-supplied specimens go through awaiting sample, in transit, and received. Stocked or supplier-sourced specimens go through sourcing sample, then received or in transit and received. Transit requires `details.tracking_number`. Receipt requires `details.lot_id`. Uploads use `filename`, `data_base64`, and optional `metadata`. CSV terms may specify `columns`, `numeric_columns`, and `min_rows`. JSON terms may specify `schema`. A failed QC check leaves the order available for correction. Successful delivery returns `order`, `acquisition`, `quote`, `artifact`, and `payout`. Buyer result retrieval issues a fresh signed artifact URL valid for 300 seconds.

Slot bids bind the lot terms. Pooling requires a matching nonempty pool key, explicit sharing consent, and identical acquisition requirements. Buyer-supplied pooled specimens also need a matching `requirements.specimen_id`. Clearing becomes available at the deadline. The supplier receives the clearing receipt and linked orders. Winners are debited at clearing. Delivery of one pooled acquisition attaches the same raw artifact to every active participant’s order and accrues the corresponding supplier payables. Stripe Connect batches whole cents across a supplier’s payables. Residual micro-USD stays on the payable record.

## Facility search and staged RFQs

Call `toorus.facilities.search` with an optional `query`. The `sources` array defaults to `["labs", "stations", "ror"]`. Each selected source applies the same `offset` and `limit` independently and reports its own `next_offset`. Use a single source when paging it. The bundled directories contain 4,323 lab records and 44,344 NOAA stations. Source counts may overlap. Live instances query the public ROR API, with a fallback to the 439-record bundle. Set `ror_mode="snapshot"` to use the bundle. Narrow broad ROR queries to page within the provider’s 10,000-result window. The saved snapshot reports 16,325 ROR facilities.

Call `toorus.facilities.rfq` with `facility_ids` from search results and a `request` containing `capability` and `description`. Optional request text fields are `sample`, `deliverables`, and `timeline`. The response records `execution_mode="staged_rfq"` and `submitted=false` with each recipient’s source. NOAA stations provide archive observations. To send requests to supplier inboxes, verify the registered Toorus supplier IDs and POST `{supplier_id, staged_call_id}` to `/rfqs` using the stage’s `call_id`. The endpoint uses the tenant’s saved request and the normal supplier eligibility and safety checks.

## Aquila validation and submission

Call `braket.quera.run` or route the same input through `toorus.quantum.run`. Send `shots` and a `drive` with 2D `sites` in meters, binary `filling`, and `amplitude`, `phase`, and `detuning` arrays of time–value pairs. Times are in seconds, amplitude and detuning in radians per second, and phase in radians. The Toorus profile accepts global drive, sites at least 4 µm apart in a 75 × 76 µm area, programs up to 4 µs, and Rabi frequency up to 15.8 rad/µs. Device resolutions and waveform checks apply to both validation and submission.

Omit `execute_live` or set it to `false` for free validation and a price estimate. A physical submission requires `execute_live=true` on a live instance, AWS credentials, and a regional Braket output bucket. Install the `braket` extra for a wheel deployment. Aquila’s quoted tariff is $0.30 per task plus $0.01 per shot. AWS supplies the task reference after accepting the submission.

`braket.ionq.run` accepts up to 36 qubits on Forte Enterprise 1. Its default validation quotes $0.30 per task plus $0.08 per shot. The offline fixture compiles circuits wider than five qubits and returns the program. `ibm.quantum.run` also validates by default. Both connectors require boolean `execute_live=true` and live billing to submit hardware work. IBM house submissions select a verified Open Plan instance.

## Application state and discovery

`app.state` exposes `settings`, `db`, `auth`, `ledger`, `registry`, `engine`, `orders`, `market`, `campaigns`, `safety`, `stripe`, and `mcp` for trusted integrations. `GET /contracts` exposes the registered route inventory. FastMCP’s `tools/list` publishes the MCP input schemas.

Streamable HTTP uses `/mcp/` with the buyer credential and `Accept: application/json, text/event-stream`. Invoke tools with JSON-RPC `tools/call`. MCP operations use the same argument names as REST, including path IDs as ordinary arguments. Mutations accept `idempotency_key` in arguments or the HTTP header. MCP `call` additionally accepts a `headers` object for call options. Its response and the poll response contain `status`, `headers`, and `result`. Domain errors carry `status` and `error`. The compact `run(action="start", args=None, select="", reference=None)` supports discovery, the listed engine operations, and legacy public evidence readers.

Static routes are `GET /console` (also `/app`), `/pay`, `/supplier`, `/admin`, `/start.txt`, `/llms.txt`, `/install.sh`, and `/SKILL.md`. Portal files live under `engine/web/` and are mounted at `/web/` and at the root after API routes. The onboarding routes serve the packaged copies of the public agent guides.

`GET /wallet` returns the balance plus the 50 most recent tenant ledger entries. The human account can supply `return_to="/console"` in `POST /topup` to return there after Stripe Checkout. Checkout otherwise returns to `/pay`.

## REST operations

The key column marks operations that require an idempotency key. Parameters shown in the path are omitted from the input column. Optional parameters carry their defaults. The call body convention above takes precedence over the Python parameter names.

| Method and path | Role | Key | Remaining inputs |
| --- | --- | --- | --- |
| `GET /health` | public | — | — |
| `GET /metrics` | admin | — | — |
| `GET /catalog/search` | public | — | query='', filters=None, limit=3, offset=None |
| `GET /catalog/{endpoint_id:path}` | public | — | — |
| `POST /catalog/requests` | buyer | yes | query, details='' |
| `POST /call/{endpoint_id:path}` | buyer | yes | adapter parameter object |
| `GET /call/{endpoint_id:path}` | buyer | yes | adapter parameter object |
| `GET /calls` | buyer | — | — |
| `GET /calls/{call_id}` | buyer | — | — |
| `GET /calls/{call_id}/result` | buyer | — | — |
| `POST /calls/{call_id}/poll` | buyer | — | — |
| `POST /calls/{call_id}/review` | buyer | yes | usefulness, reason='' |
| `POST /orgs` | public | yes | name, email=None, password=None |
| `POST /login` | public | yes | email, password |
| `GET /orgs/me` | buyer | — | — |
| `POST /orgs/agents` | human | yes | allowed_tools, daily_cap_micro=None, per_order_cap_micro=None |
| `GET /orgs/agents` | human | — | — |
| `DELETE /orgs/agents/{token_id}` | human | yes | — |
| `POST /orgs/agents/{token_id}/rotate` | human | yes | — |
| `POST /secrets` | human | yes | name, value, kind='bearer' |
| `GET /secrets` | human | — | — |
| `DELETE /secrets/{secret_id}` | human | yes | — |
| `POST /tools` | human | yes | endpoint_id, secret_id, target_endpoint_id=None |
| `GET /tools` | human | — | — |
| `DELETE /tools/{tool_id}` | human | yes | — |
| `GET /balance` | buyer | — | — |
| `GET /wallet` | human | — | — |
| `POST /topup` | human | yes | amount_micro, return_to=None |
| `POST /plan` | buyer | — | hypotheses, measurements, decision_utilities=None, min_eig_bits=1e-09 |
| `POST /campaigns` | buyer | yes | source_problem, hypotheses, measurements, budget_cap_micro, max_runs, stopping_rule=None, require_fresh_replicate=False, decision_utilities=None, prior_observations=None |
| `GET /campaigns` | buyer | — | — |
| `GET /campaigns/{campaign_id}` | buyer | — | — |
| `POST /campaigns/{campaign_id}/advance` | buyer | yes | receipt_or_observation |
| `POST /rfqs` | buyer | yes | supplier_id=None, request=None, staged_call_id=None, lab_email=None |
| `GET /rfqs` | buyer | — | — |
| `GET /rfqs/{rfq_id}` | buyer | — | — |
| `POST /quotes/{quote_id}/accept` | buyer | yes | max_total_micro, campaign_id=None |
| `GET /orders` | buyer | — | — |
| `GET /orders/{order_id}` | buyer | — | — |
| `POST /orders/{order_id}/cancel` | buyer | yes | reason |
| `POST /orders/{order_id}/dispute` | buyer | yes | reason |
| `GET /orders/{order_id}/result` | buyer | — | — |
| `GET /slots` | buyer | — | — |
| `POST /slots/{slot_id}/bids` | buyer | yes | cap_micro, pool_key=None, allow_sharing=False, requirements=None |
| `POST /feedback` | buyer | yes | category, message, call_ids=None |
| `GET /supplier/rfq/{rfq_id}` | supplier | — | — |
| `POST /supplier/rfq/{rfq_id}/quote` | supplier | yes | request_hash, price_micro, payout_micro, expires_at, deliverables, sample_policy, terms=None |
| `GET /supplier/api/orders/{order_id}` | supplier | — | — |
| `GET /supplier/api/rfqs` | supplier | — | — |
| `POST /supplier/api/rfqs/{rfq_id}/quote` | supplier | yes | request_hash, price_micro, payout_micro, expires_at, deliverables, sample_policy, terms=None |
| `GET /supplier/api/orders` | supplier | — | — |
| `POST /supplier/api/orders/{order_id}/state` | supplier | yes | state, details=None |
| `POST /supplier/api/orders/{order_id}/deliver` | supplier | yes | filename, data_base64, metadata=None |
| `POST /supplier/api/orders/{order_id}/decline` | supplier | yes | reason |
| `POST /supplier/api/slots` | supplier | yes | reserve_micro, closes_at, method, allow_pooling=False, sample_constraints=None, rights=None, start_at=None, end_at=None, sample_policy='digital', deliverables=None |
| `POST /supplier/api/slots/{slot_id}/clear` | supplier | yes | — |
| `GET /admin/api/safety` | admin | — | — |
| `POST /admin/api/safety/{review_id}/approve` | admin | yes | reason |
| `POST /admin/api/safety/{review_id}/deny` | admin | yes | reason |
| `GET /admin/api/orders` | admin | — | — |
| `POST /admin/api/orders/{order_id}/refund` | admin | yes | amount_micro, reason |
| `POST /admin/api/orders/{order_id}/recover` | admin | yes | state, reason, details=None |
| `GET /admin/api/rfqs` | admin | — | — |
| `POST /admin/api/suppliers` | admin | yes | name, capabilities, stripe_account=None, email=None |
| `POST /admin/api/outbound-emails/{rfq_id}/retry` | admin | yes | — |
| `GET /admin/api/suppliers` | admin | — | — |
| `GET /admin/api/catalog-requests` | admin | — | — |
| `GET /admin/api/ledger` | admin | — | — |
| `GET /admin/api/payouts` | admin | — | — |
| `GET /admin/api/calls` | admin | — | — |
| `POST /admin/api/calls/{call_id}/reconcile` | admin | yes | result, reason |
| `GET /admin/api/payout-batches` | admin | — | — |
| `POST /admin/api/payouts/{ref}/retry` | admin | yes | — |
| `GET /contracts` | public | — | — |
| `POST /stripe/webhook` | Stripe-Signature | — | raw signed Stripe event JSON |
| `GET /artifacts/{sha}` | signed URL | — | org, order, expires, signature |

## MCP operations

The server advertises these tools through `tools/list`. Optional inputs and their defaults are shown below. The legacy entry point accepts the same `action`, `args`, `select`, and `reference` fields as the compact client.

```text
catalog_search(query='', filters=None, limit=3, offset=None)
catalog_get(endpoint_id)
catalog_request(query, details='', idempotency_key=None)
call(endpoint_id, params, headers=None, idempotency_key=None)
poll_call(call_id)
review(call_id, usefulness, reason='', idempotency_key=None)
balance()
plan_measurement(hypotheses, measurements, decision_utilities=None, min_eig_bits=1e-09)
advance_campaign(campaign_id, receipt_or_observation, idempotency_key=None)
request_quote(supplier_id=None, request=None, staged_call_id=None, lab_email=None, idempotency_key=None)
place_order(quote_id, max_total_micro, campaign_id=None, idempotency_key=None)
get_order(order_id)
cancel_order(order_id, reason, idempotency_key=None)
get_result(order_id)
list_slots()
place_bid(slot_id, cap_micro, pool_key=None, allow_sharing=False, requirements=None, idempotency_key=None)
feedback(category, message, call_ids=None, idempotency_key=None)
run(action='start', args=None, select='', reference=None)
```

## Public Python signatures

Import these names from the package root. Service methods take trusted tenant and supplier IDs. Client-facing code should use the authenticated REST or MCP boundary. Nested service calls on the same database object share a transaction. A read transaction yields a SQLite connection with named rows.

### `Adapter`

```python
Adapter(*args, **kwargs)
Adapter.cancel(provider_ref: str, context: engine.catalog.ExecutionContext) -> engine.catalog.AdapterResult
Adapter.catalog_entries() -> list[dict]
Adapter.execute(endpoint_id: str, params: dict, context: engine.catalog.ExecutionContext) -> engine.catalog.AdapterResult
Adapter.poll(provider_ref: str, context: engine.catalog.ExecutionContext) -> engine.catalog.AdapterResult
```

### `AdapterResult`

```python
AdapterResult(payload: Any = None, state: str = 'completed', provider_ref: str | None = None, cost_micro: int | None = None, raw_json: bytes | None = None) -> None
```

### `Auth`

```python
Auth(db)
Auth.add_supplier(name, capabilities, stripe_account=None, email=None)
Auth.admin(token)
Auth.authenticate(token)
Auth.login(email, password)
Auth.mint_agent(org_id, allowed_tools, daily_cap_micro=None, per_order_cap_micro=None)
Auth.register(name, email=None, password=None)
Auth.revoke(org_id, token_id)
Auth.rotate(org_id, token_id)
Auth.supplier(token)
```

### `CallResponse`

```python
CallResponse(payload: Any, status: int, headers: dict, raw_body: bytes | None = None) -> None
```

### `Campaigns`

```python
Campaigns(db)
Campaigns.advance_campaign(org_id, campaign_id, receipt_or_observation)
Campaigns.create_campaign(org_id, source_problem, hypotheses, measurements, budget_cap_micro, max_runs, stopping_rule=None, require_fresh_replicate=False, decision_utilities=None, prior_observations=None)
Campaigns.get(org_id, campaign_id)
Campaigns.reserve(org_id, campaign_id, ref, amount_micro)
```

### `CatalogRegistry`

```python
CatalogRegistry(db, adapters=())
CatalogRegistry.get(endpoint_id, org_id=None)
CatalogRegistry.search(query='', filters=None, limit=3, org_id=None, offset=None)
```

### `Database`

```python
Database(settings)
Database.read()
Database.transaction()
```

### `EngineError`

```python
EngineError(status, code, message=None, **details)
```

### `ExecutionContext`

```python
ExecutionContext(org_id: str, call_id: str, endpoint_id: str, secret: str | None = None, max_cost_micro: int = 0, billing_mode: str = 'test') -> None
```

### `ExecutionEngine`

```python
ExecutionEngine(db, registry)
ExecutionEngine.call(org_id, token, endpoint_id, params, headers)
ExecutionEngine.poll_call(org_id, call_id)
ExecutionEngine.reconcile(call_id, result, reason)
ExecutionEngine.request_catalog(org_id, query, details='')
ExecutionEngine.submit_feedback(org_id, category, message, call_ids=None)
ExecutionEngine.submit_review(org_id, call_id, usefulness, reason='')
```

### `Ledger`

```python
Ledger(db)
Ledger.balance(org_id)
Ledger.wallet(org_id)
Ledger.credit_deposit(org_id, amount_micro, ref)
Ledger.payment_error(code, **details)
Ledger.record_supplier_payout(org_id, supplier_id, ref, amount_micro, charged_micro, charge_ref=None)
Ledger.refund(org_id, ref, amount_micro)
Ledger.release_hold(org_id, ref)
Ledger.reserve_hold(org_id, amount_micro, ref, token_id=None, tool=None)
Ledger.settle_hold(org_id, ref, actual_micro)
```

### `Market`

```python
Market(db)
Market.clear_slot(supplier_id, slot_id)
Market.create_slot(supplier_id, reserve_micro, closes_at, method, allow_pooling=False, sample_constraints=None, rights=None, start_at=None, end_at=None, sample_policy='digital', deliverables=None)
Market.list_slots()
Market.place_bid(org_id, slot_id, cap_micro, pool_key=None, allow_sharing=False, requirements=None, token_id=None)
```

### `Orders`

```python
Orders(db, stripe_client=None)
Orders.advance_order_state(supplier_id, order_id, state, details=None)
Orders.cancel_order(org_id, order_id, reason)
Orders.create_rfq(org_id, supplier_id, request, lab_email=None)
Orders.decline(supplier_id, order_id, reason)
Orders.deliver_order(supplier_id, order_id, raw, filename, metadata=None)
Orders.dispute_order(org_id, order_id, reason)
Orders.download(sha, org, order, expires, signature)
Orders.get_order(org_id, order_id)
Orders.get_result(org_id, order_id)
Orders.place_order(org_id, quote_id, max_total_micro, token_id=None, campaign_id=None)
Orders.refund_order(order_id, amount_micro, reason)
Orders.submit_quote(supplier_id, rfq_id, request_hash, price_micro, payout_micro, expires_at, deliverables, sample_policy, **terms)
```

### `Principal`

```python
Principal(org_id: str, token_id: str, kind: str) -> None
```

### `SafetyGate`

```python
SafetyGate(db)
SafetyGate.decide(review_id, decision, reason)
SafetyGate.require(org_id, request)
SafetyGate.screen(org_id, request)
```

### `SecretVault`

```python
SecretVault(db)
SecretVault.bind(org_id, endpoint_id, secret_id, target_endpoint_id=None)
SecretVault.put(org_id, name, value, kind='bearer')
```

### `Settings`

```python
Settings(data_dir: pathlib.Path = PosixPath('.toorus'), public_origin: str = 'http://127.0.0.1:8080', billing_mode: str = 'test', stripe_key: str = '', stripe_webhook_secret: str = '', master_key: str = '', admin_token: str = '', host: str = '127.0.0.1', port: int = 8080, self_serve_limit: int = 10000, signup_credit_micro: int = 0, x402_topup_url: str = '', mpp_topup_url: str = '', resend_api_key: str = '', smtp_host: str = '', smtp_port: int = 587, smtp_user: str = '', smtp_pass: str = '', mail_from: str = 'rfq@toorus.shunyaekam.com') -> None
Settings.from_env()
Settings.key(purpose)
```

### `StripeClient`

```python
StripeClient(db, transport=None, client=None)
StripeClient.checkout(org_id, amount_micro, key, return_to='/pay')
StripeClient.transfer(ref)
StripeClient.webhook(payload, signature)
```

### `create_app`

```python
create_app(settings=None, adapters=None, stripe_client=None)
```

### `plan_measurement`

```python
plan_measurement(hypotheses, measurements, decision_utilities=None, min_eig_bits=1e-09)
```

### `serve`

```python
serve()
```

### `split_price`

```python
split_price(price, caps)
```

### `update_posteriors`

```python
update_posteriors(hypotheses, observation, likelihood_model, posterior_threshold=0.95)
```

