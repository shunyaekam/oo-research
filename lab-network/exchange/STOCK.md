# Supplier-held microscope stock

The operator loads the material and dedicates its current field of view for the lifetime of the offer. The buyer can then search by material, trigger one exposure and fetch the original JPEG. A buyer supplies a question and round ID. Each lot covers one zero-cost capture. The receipt records the operator's sample identity, device, time window, image dimensions and hash. The preview has no calibrated length scale.

Use a dedicated operator account per buyer or shared research group. Keep the stock file and its adjacent SQLite ledger on the operator host, writable only by the operator service. Keep the same ledger when restarting. The agent can use the operator's MCP over an authenticated transport such as SSH stdio. Never share this stock service across mutually private buyers. The supplier controls the stock file and microscope endpoint. The buyer has no shell on that host.

Install the release wheel with the `optics` extra on the operator host. Point `TOORUS_OPTICS_STOCK` at a file in this form. Set the real sample, device, verified mount, and expiry before enabling a physical offer. Retire the offer before moving the mount. Each mounted field can have only one active offer at a time.

```json
{"lots":[{"lot":"quartz-field-1","material":"quartz","sample_id":"supplier-slide-17","supplier":"Example operator","instrument":"OFM-01","api_base":"http://microscope.local:5000/api/v2","valid_until":"2020-01-01T00:00:00Z","buyer_cost_cents":0,"mode":"fixture"}]}
```

Run `toorus mcp` under this account. An agent calls `list_stocked_optics`, `capture_stocked_optics` and `read_stocked_image`. Repeating the same round retrieves the original receipt. A timeout or crash after allocation consumes the offer until the supplier reconciles the instrument. This prevents an automatic duplicate capture. A fixture returns `fixture_image`. Only operator-declared physical stock can return `image_received`. Physical stock availability depends on the connected operator.

The adapter uses the OpenFlexure v2 preview-port RAM capture documented by the [OpenFlexure Python client](https://pypi.org/project/openflexure-microscope-client/0.1.8/).
