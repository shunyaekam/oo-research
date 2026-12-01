# Buy a measurement from an agent

For the research wallet, Rigetti quotes and verified IBM measurements, use the [quantum MCP connector](QUANTUM.md).

The optical market MCP server exposes three public lab-discovery tools, four [science evidence tools](../evidence/README.md) and four optional paper-market tools. [Remote lab directory](../registry/README.md). A buyer can find an instrument slot, check its paper wallet, pledge a maximum and read the evidence. A supplier uses a separate CLI. The pilot market trades one measurement of visible-light absorbance on a non-biological reference solution already held by the lab. One award produces three blank-corrected readings and an uncertainty for their mean.

## Try the transaction

From this directory, run:

```sh
python3 demo.py
python3 -m unittest -v test_market
uv run --script replay_mcp.py
```

Two buyers pledge 500 and 400 paper cents for the same sample under the same method. A third pledges 700 for a different sample. The instrument's reserve is 600. The shared request wins the single slot and clears at 700. The first two buyers pay 389 and 311 paper cents. The third buyer's full hold is released. In the synthetic example, a mean of 0.450 absorbance units with expanded uncertainty 0.010 supports the first buyer's threshold of 0.40 and contradicts the second buyer's threshold of 0.48. Both buyers receive the same acquisition hash.

### Connect an agent

Run from a clone on a trusted host. Configure an MCP stdio server with executable `uv`, arguments `run --script /absolute/path/to/lab-network/exchange/agent.py`, and environment variables `OO_MARKET_DB` (absolute SQLite path) and `OO_BUYER` (host-assigned identity). The host provisions a wallet with `python3 supplier.py /path/to/market.sqlite grant alpha 1000`. The four additional market tools are `list_offers`, `get_balance`, `bid` and `get_result`. A new database starts empty. A buyer can inspect the offered method, sample inventory, available slot, reserve, and maximum uncertainty before choosing a lot. The bind between buyer and wallet assumes agent isolation from the database, supplier shell and host configuration. This stdio configuration is for trusted development.

### Connect a supplier

Run each command using the same database. The supplier's scheduler calls `clear` between the bidding deadline and slot start, and `expire` for outstanding jobs more than 24 hours past the delivery window.

| Supplier command after `python3 supplier.py DB` | Inputs and behavior |
| --- | --- |
| `offer` | Reads a JSON object matching `offer()` in [demo.py](demo.py). Use future UTC epoch seconds, an all-in reserve in cents, lab-controlled samples with the same method, and one versioned method covering optical path, geometry, blank, units and calibration. Overlapping windows on one instrument are rejected. |
| `clear LOT` | Allocates the slot once. Pledges for identical acquisitions pool. Competing groups bid for capacity. Group price is the higher of reserve and runner-up total. Arrival breaks exact ties. Individual costs are proportional to caps, using largest-remainder rounding to cents. |
| `ecl-packet LOT` | Reads the supplier's local inventory mapping (example in [demo.py](demo.py)). Emits a native ECL validity check and a held protocol with instrument, sample, blank, wavelength and replicate count. Demo IDs are placeholders. The supplier must verify the offered path length, vessel, method and full uncertainty budget in its own account before releasing any protocol. |
| `report LOT` | Reads `run_id`, `calibration`, three `readings_au`, the total 95% expanded uncertainty `u95_au` of their mean, and `provenance`. An `instrument` report also needs an `acquisition` object with matching `sample`, `blank`, `method`, `instrument`, `wavelength_nm`, a UTC epoch `measured_at`, an HTTPS `raw_uri` and the raw file's `raw_sha256`. The receipt records supplier assertions. Independent replay requires fetching and checking that artifact and calibration. |
| `expire LOT` | Releases remaining paper holds after the reporting deadline. A report with worse precision than the contract also returns the holds. A valid, precise result pays the lab even if the hypothesis fails or the interval straddles the buyer's threshold. |

Bids reserve paper funds across simultaneous lots. A retry with the same terms is idempotent. After clearing, excess and losing holds return to buyers. SQLite transactions protect allocation, wallet balances and immutable result receipts across retries. Real settlement, hosted buyer authentication, supplier signatures, automated QC and provider-side execution reconciliation are launch dependencies. The code makes no outbound payment or instrument call.

## Where to source capacity

| Facility or platform | Verified capability | Access still needed |
| --- | --- | --- |
| Emerald Cloud Lab | Software commands for visible absorbance and a native validity check. The packet generator targets this interface. [Measurement](https://www.emeraldcloudlab.com/helpfiles/experimentabsorbanceintensity) · [Validation](https://www.emeraldcloudlab.com/helpfiles/validexperimentabsorbanceintensityq) | Eligible account, supplier-controlled slots, physical sample IDs, native validation, price and written commercial terms |
| Amazon Braket | Programmable quantum processors. Offers on-demand task and shot pricing and dedicated reservations. [Provider](https://aws.amazon.com/braket/pricing/) | Customer-approved account and spending authority. A bookable QPU is separate from an opt-in marketplace supplier. |
| Utah AURORA | Development program for a remote 2D-materials lab, including optical characterization and cryogenic transport. [Project](https://www.flux.utah.edu/project/aurora/) | Confirm external availability, eligible users, supported protocols and any commercial allocation |

Litmus already documents agent-facing cloud-lab protocol translation, validation and submission tracking. That establishes competition for this workflow. Our commercial hypothesis is that an independent lab will publish comparable slots with a deadline and precision guarantee, and buyers will pay to pool measurements or obtain faster results. [Litmus documentation](https://docs.litmus.science/api-reference/cloud-labs)

## From prototype to a paid run

Start with one supplier, one buyer-owned sample or aliquot already onsite, a firm all-in quote and one buyer-authorized test. Hardware rights, sample custody, independent calibration, result ownership and the rights to share pooled data must be fixed in the offer. Start with a posted price. When different feasible requests compete for the same time window, test batch clearing against posted prices and first-come scheduling. Pool only buyers who opt into the same acquisition and data terms. Confidential tests get separate lots. For the pilot, track quote-to-usable-data time, cost per independently reproducible result, failed-delivery rate, provider utilization and repeat purchases.

Cloud capacity blocks demonstrate fixed-price reservations. EC2 removed active spot bidding to simplify access. Slurm can fill idle gaps with short jobs while preserving higher-priority reservations. These are separate mechanisms for different demand patterns. Physical slots need setup, cleanup and calibration included before backfilling. [AWS reservations](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/capacity-blocks-how.html) · [AWS spot design](https://aws.amazon.com/blogs/compute/new-amazon-ec2-spot-pricing/) · [Slurm backfill](https://slurm.schedmd.com/sched_config.html)

For a commercial pilot, a sponsor can authorize a maximum, a payment processor can hold eligible funds, and the exchange can capture the agreed amount on delivery and pay the supplier. Match processor authorization expiry to experimental turnaround. A payment hold does not establish equipment availability. Cooperating suppliers need idempotent job IDs and reconciliation with their instrument and billing systems. The proposed business model is a disclosed fee on delivered measurements. Demand and margins require a paid trial. [Payment authorization and capture](https://docs.stripe.com/payments/place-a-hold-on-a-payment-method)
