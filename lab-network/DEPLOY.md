# Deploy Toorus

Set one public HTTPS origin. Run one instance with a persistent `/data` volume. The volume contains the SQLite ledger and raw evidence. Back up the database and artifacts together with the service stopped. Store the master key separately.

## Set the environment

| Variable | Set this value |
| --- | --- |
| `TOORUS_PUBLIC_ORIGIN` | Public HTTPS origin. Use the domain only, for example `https://toorus.example.com`. |
| `TOORUS_MASTER_KEY` | Random secret of at least 32 characters. Keep the same key when you restart or restore the service. |
| `TOORUS_ADMIN_TOKEN` | Separate random secret for `/admin`. |
| `TOORUS_STRIPE_KEY` | Stripe secret API key for the selected mode. |
| `TOORUS_STRIPE_WEBHOOK_SECRET` | Signing secret from the Stripe event destination. |
| `TOORUS_BILLING_MODE` | `test` for commissioning or `live` for real payments. Use a new volume to change modes. |

Save secrets in the provider's secret store. For Docker, use a private environment file outside the checkout. Checkout stays unavailable when the Stripe key is absent in test mode. The service listens on `PORT` or 8080.

The default image runs simulated hardware in test mode. Set `TOORUS_TEST_RIGETTI_TARIFF=1` to commission holds and shot-based settlement using test credits. Live Rigetti dispatch needs AWS CLI v2 on the server and a Braket results bucket. Live IBM dispatch needs the quantum optional dependencies and a configured IBM instance. Include the relevant dependencies in your image before enabling those providers.

## Start the service

Run each command from the repository root.

| Target | Prepare once | Deploy |
| --- | --- | --- |
| Docker | Install Compose 2.23.1 or later. Set DNS to the host and open ports 80 and 443 for Caddy. | `docker compose --env-file /path/to/toorus.env -f lab-network/docker-compose.yml --profile tls up -d --build --wait` |
| Fly.io | Create an app. Create one volume named `toorus_data` in the selected region. Set its secrets. | `fly deploy --app YOUR_APP --config lab-network/fly.toml --ha=false` |
| Railway | Link the CLI to the service. Keep the build root at the repository root. Set the [config file path](https://docs.railway.com/config-as-code/reference) to `/lab-network/railway.json`. Add an HTTPS domain and mount one volume at `/data`. Set `RAILWAY_RUN_UID=0` for volume setup. | `railway up` |

The container prepares the data mount at startup and runs the server as UID 10001. For an existing Docker TLS proxy, omit `--profile tls` and connect it to the loopback port 8080. Check `GET /health` and open `/pay`, `/supplier` and `/admin`. Add `?api=https://YOUR_HOST` to the public storefront to connect its wallet links and public catalog.

Use [Compose profiles](https://docs.docker.com/compose/how-tos/profiles), [Fly volume setup](https://fly.io/volumes/) or [Railway volume setup](https://docs.railway.com/volumes) for provider details.

## Connect Stripe

1. In the selected Stripe mode, add a webhook for platform account events at `<origin>/stripe/webhook`.
2. Select `checkout.session.completed` and `checkout.session.async_payment_succeeded`. Copy the endpoint signing secret to `TOORUS_STRIPE_WEBHOOK_SECRET`. Redeploy. [Stripe Checkout fulfillment](https://docs.stripe.com/checkout/fulfillment)
3. In test mode, sign in at `/pay` and complete a test top-up. Check the Stripe delivery for HTTP 200. Refresh the wallet and check the credited amount.
4. For payouts, enter the supplier's existing Stripe Connect account ID in `/admin`. Check pending transfers in the payout queue.
