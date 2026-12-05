# Operate a research wallet

Install the base release wheel. This service uses the public evidence tools, the buyer ledger and the configured research order adapters. The separate [quantum pilot](QUANTUM.md) needs the quantum extra.

```sh
uv tool install "$TOORUS_WHEEL_URL"
umask 077
mkdir -p "$WALLET_DIR"
export OO_RESEARCH_ACCOUNTS="$WALLET_DIR/buyers.json"
export OO_BILLING_DB="$WALLET_DIR/ledger.sqlite"
export OO_RESEARCH_PUBLIC_ORIGIN="https://$WALLET_HOST"
export OO_CHECKOUT_RETURN_URL="$OO_RESEARCH_PUBLIC_ORIGIN/pay"
export OO_BILLING_MODE=test
toorus-research-wallet
```

Set `TOORUS_WHEEL_URL` to the published wheel, `WALLET_DIR` to an absolute private directory, and `WALLET_HOST` to the operator’s DNS name. Provide an active Stripe credential for the selected billing mode through `OO_STRIPE_KEY`. The process binds to 127.0.0.1 on `OO_RESEARCH_PORT`, default 8765. Terminate TLS on the proxy and forward the public Host and Origin on the wallet routes. Forward `/pay`, `/wallet.css`, `/wallet.js`, `/accounts`, `/mcp` and any configured `/supplier/` routes to the same upstream. Give buyers the exact HTTPS `/pay` address, and give agents the matching `/mcp` address. Supplier routes use separate supplier credentials. The person backing the service must configure supplier access and settlement before accepting live orders.

The buyer file is a JSON list. Start with `[]` for self-service. For a provisioned buyer, add `{"buyer":"team-one","token_sha256":"<64 lowercase hex digits>","order_limit":0}` and restart. Supply that buyer’s high-entropy bearer key privately. The stable buyer name and directory identify the buyer in the ledger.

Set `OO_RESEARCH_SELF_SERVE_LIMIT` to the maximum number of self-created accounts the operator will host. A positive value enables account creation. Its default of zero leaves new registration closed. `OO_RESEARCH_SIGNUPS_PER_HOUR` limits new accounts per hour across the operator (default 30). The buyer can open `/pay`, create a key and save it before leaving. For headless registration, generate a random 256-bit bearer key locally and POST only its SHA-256 digest as JSON `{"token_sha256":"…"}` to `/accounts`. Send the same digest when retrying a request. The database `.research-accounts.sqlite` stores only digests, buyer IDs and creation times. Back up this file, the buyer file and the ledger together. Reducing the signup cap to zero preserves existing accounts. Operator accounts and self-created accounts share one ledger with separate buyer balances.

Read `research_balance` to see the billing mode, deposited money, holds, spending, the allowed deposit range and whether funding is available. The account owner pays through Stripe Checkout. Confirmation reads Stripe’s payment record and applies the verified amount once. A deposit alone does not place an order. Call `list_research_services` for this operator’s offering and eligibility. The public pricing page links to a general wallet only after an operator has a verified public endpoint. A public directory entry is still a quote lead until the supplier is connected.

### Credit an account after the buyer leaves

Forward `POST /stripe/webhook` to the service. In the Stripe account for the selected mode, subscribe that URL to `checkout.session.completed`, `checkout.session.async_payment_succeeded`, `charge.refunded`, `charge.dispute.created` and `charge.dispute.closed`. Configure its signing secret in `OO_STRIPE_WEBHOOK_SECRET`. The service verifies the signature and time, retrieves the original Checkout and charge from Stripe, and updates the original buyer's balance. A buyer or agent can also call `confirm_research_funding` with its original funding ID.

### Purchase a test from a contracted lab

Set `TOORUS_LAB_CONTRACTS` to the absolute path of an operator-owned JSON file, and `OO_BILLING_DB` to an absolute path on persistent storage. Each service names a stocked sample, test method, buyer price, supplier payout, delivery time and public contract description. Prices are USD cents. Set the operator's Stripe Connect credential with transfer access. An entry represents a signed commercial arrangement with a specific supplier. Public directory entries don't create a contract.

For a test installation the file can have this shape. Replace the illustrative values and provide the SHA-256 hex digest of a securely generated supplier credential. Live and test contracts have separate modes and credentials.

```json
[{"id":"example","mode":"test","token_sha256":"REPLACE_WITH_64_HEX_DIGITS","stripe_account":"acct_Example",
  "services":[{"id":"water-standard","sample_id":"stock-A","sample_name":"Lab-held water standard",
    "method":"water_conductivity","method_description":"Conductivity of stock A at 25 °C",
    "price_cents":2500,"payout_cents":2200,"delivery_hours":48,"source":"https://example.org/service"}]}]
```

Supported measurements include water conductivity, hardness and pH, optical transmission, mass, thickness and surface roughness. Each lab specifies its method and stock. Publish multiple offers for different instruments, materials or methods. A lab agent authenticates with its own bearer credential and polls `GET /supplier/orders`. Follow `next_after` via `?after=` for more pending orders. The agent can decline with `POST /supplier/orders/{order}/decline` and an empty JSON object. This releases the reservation. An expired lab order also releases its reservation.

Deliver with `POST /supplier/orders/{order}/deliver` and JSON containing `raw_csv`. The required columns in order are `sample,observed_utc,instrument,value,unit`. Use a timezone-qualified timestamp and the sample and unit from the order. The service checks the delivery against the order and returns the original CSV and its SHA-256 to the buyer. Attribution comes from the authenticated supplier. It is the lab's responsibility to run and calibrate the instrument.

Successful delivery debits the buyer once and initiates a separate Stripe Connect transfer for the contracted supplier payout. `POST /supplier/orders/{order}/settle` retries an outstanding transfer. Keep retrying until a transfer ID is returned. Stripe account eligibility and available platform funds control settlement. A transfer to the connected Stripe balance and a bank payout are separate events. Ambiguous transfers beyond Stripe’s idempotency window are looked up by transfer group and must be reconciled if no unique transfer is found.
