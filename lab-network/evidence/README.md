# Science tools for agents

Start with a decision and the evidence it requires. For an existing observation, retrieve the readings and apply the decision rule. For a design prediction, return the model, assumptions, and the measurement needed to check the actual part. When evidence is missing, the same agent can [find a lab](../registry/README.md) and [request a measurement](https://github.com/shunyaekam/oo-research/issues/new?template=measurement.yml).

Run `uv run --script /absolute/path/to/lab-network/exchange/agent.py` as a stdio MCP server. These calls use public data and require no account. The examples use illustrative thresholds.

| Agent tool | What comes back |
| --- | --- |
| `find_evidence("fused silica refractive index")` | Crossref journal articles and DataCite datasets. Each hit has a DOI, title, year and landing page. Dataset search uses title words. A source outage is reported separately from zero hits. |
| `get_dataset_files("10.6084/m9.figshare.29263727.v1")` | Versioned Figshare dataset, file URLs, byte counts, provider checksums and reuse license. Other repositories can contribute file adapters. This particular dataset concerns mid-infrared measurements. Check spectral range before using it for a design. |
| `check_window_delay(thickness_mm=10, wavelength_nm=1550, budget_ps=10)` | A model prediction. The window adds 15.43 ps relative to vacuum. The nominal maximum thickness for a 10 ps allowance is 6.48 mm. |
| `check_water_level(station="8443970", day_utc="2024-01-12", threshold_m=3.5)` | A physical observation. Boston's highest hourly gauge reading that UTC day reached 3.667 m above local mean lower low water at 16:00. All 24 hourly records passed the flag check. |

### Reproduce a physical decision

**Optical design.** A 10 mm protective window exceeds the example allowance by 5.43 ps. For a narrowband pulse the relevant index is the group index, 1.46260. Differentiate the [published dispersion fit](https://doi.org/10.1364/JOSA.55.001205) to obtain group index from phase index. Multiply the excess above one by thickness and divide by the speed of light. The tool reads the [pinned CC0 fit](Malitson.yml) and returns its hash. A designer can change thickness or wavelength and rerun. For an installed part, measure differential pulse delay with and without the window at fixed separation. Include uncertainty before accepting a timing tolerance.

**Coastal instrumentation.** The Boston example asks whether *an observed hourly sample* crossed a specified height. The tool reads NOAA's verified hourly height product, reports the datum and UTC time, and excludes flagged readings. A single valid sample above the threshold settles that question. Evidence for a day with no hourly sample above the threshold needs all 24 valid hours. A street's flood exposure would also need its elevation on a compatible datum and a hydraulic connection to the gauge. Higher cadence would be needed to bound a peak between hourly samples. Use `use_snapshot=True` to replay the [original response](boston-20240112.json) offline. [NOAA product documentation](https://api.tidesandcurrents.noaa.gov/api/prod/)

**Three-port optics.** The [hardware figure replay](three-port/README.md) digitizes two settings from a published three-output length scan. It shows how fabrication imbalance can affect the return contrast and documents the evidence still needed for Measurement #29.

### Add a source

Implement an adapter in [science.py](science.py) and expose it in the [MCP server](../exchange/agent.py). Provide the official endpoint, a reproducible example and a test for missing evidence. For physical data, preserve units, reference frame or datum, quality flags and time. For models, include valid inputs and the observation needed to test the prediction. [Crossref documentation](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) · [DataCite public API](https://support.datacite.org/docs/api) · [Figshare API](https://docs.figshare.com/)
