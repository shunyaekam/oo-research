# Remote lab registry

[Browse all operators and access routes](LABS.md) · [Searchable source data](catalog.json) · [Public JSON endpoint](https://research.shunyaekam.com/lab-network/registry/catalog.json) · [Last instrument observations](instruments.json) · [Propose a correction or lab](https://github.com/shunyaekam/oo-research/issues/new?title=Remote+lab+registry+suggestion)

The directory records how a researcher can reach real physical equipment. Each operator has a stable ID. Its access routes describe the method, account or proposal needed, sample logistics, pricing basis and primary sources. A hardware listing supplies neither an available slot nor permission for oo research to sell one. All first-release records have exchange booking marked `unconnected`.

### Coverage on December 1, 2026

| Directory unit | Indexed | Scope of count |
| --- | ---: | --- |
| Supplier, facility and sourcing-network entries | 70 | 71 access routes. Includes all five providers in the separate measurement catalogue. |
| U.S. Consumer Product Safety Commission laboratory registrations | 743 of 743 | Deduplicated by CPSC lab ID. 652 independent, 55 governmental and 36 firewalled conformity assessment bodies. The official export contains 132 distinct scope descriptions. [Official register](https://www.cpsc.gov/cgi-bin/labsearch/) |
| Element named locations | 158 | Every named location in the public list view sampled. Subsidiaries, divisions and offices can appear. All belong to one network for counting purposes. [Location list](https://www.element.com/locations) |
| NNCI sites | 16 of 16 | These site or consortium records are included in the 70. [NNCI roster](https://nnci.net/sites/view-all) |
| Worldwide user portals on the APS list | 24 of 24 | These facilities are included in the 70. This dated reference roster is one subset of worldwide photon facilities. [Argonne roster](https://www.aps.anl.gov/node/16421) |
| Materials services and beamlines | 189 | 143 from Measurlabs, 29 APS beamlines, eight Milano-Bicocca services, seven Illinois State Geological Survey services and two Mineralanalytik services. |

The three searchable record classes contain 971 source records. The same supplier or site can occur in more than one class, and one parent can hold multiple registrations. The exact number of distinct corporate suppliers and distinct physical sites across all sources is unknown. Recognition describes the listed testing scope. Confirm external intake, pricing, availability and delivery rights for the individual job. The CPSC snapshot stores institutional names, locations, IDs, body types and accepted scopes.

For repeatable updates open **View all laboratories** on the CPSC register, record the displayed total and select **Download Data**. Run `python3 import_cpsc.py FILE --expected-count COUNT --observed-on YYYY-MM-DD`. A mismatch or malformed export stops the refresh before replacing the snapshot. For the manually reviewed rosters, compare the named membership and facility IDs on the linked official pages when updating the directory revision.

Remaining coverage gaps include environmental testing, national calibration and accreditation registers, analytical chemistry, geotechnical testing, and commercial suppliers outside these rosters. The environmental laboratory register can filter for commercial sample acceptance and active entries. International accreditation directories can identify facilities by country and accredited scope. These sources and procurement networks with private member lists receive no implied downstream count. [Environmental laboratory search](https://lams.nelac-institute.org/Search) · [International accreditation directories](https://ilac.org/contact-us/) · [Other supply networks](networks.md)

### Try it with an agent

Search the [measurement catalogue](measurements.json) with `search_measurements`. For example, use `query="qualitative powder XRD", currency="EUR", unit="sample", cheapest_first=True` to compare published one-sample prices including disclosed mandatory fees. Omit currency and unit to include unpriced listings and remote beamlines. Check the returned provider terms, tax and freight before seeking a binding offer. The snapshot ships with the local server. [Supplier networks and competing connectors](networks.md) lists the larger sourcing options and their access requirements.

Run `uv run --script /absolute/path/to/lab-network/exchange/agent.py` as a stdio MCP server. With no market environment variables it exposes the directory tools below and four [science evidence tools](../evidence/README.md). The directory is fetched centrally from the public JSON endpoint, cached in the process for up to five minutes. An older published revision or a failed read selects the bundled snapshot and the response identifies its origin. Use the market environment settings only to enable the separate paper auction.

| Tool call | Answer |
| --- | --- |
| `directory_coverage()` | Current source counts, review dates and counting basis. |
| `search_facilities(query="lead XRF", source="cpsc", limit=5)` | Laboratories whose accepted scope matches a lead measurement by X-ray fluorescence. Read any returned ID with `get_lab` for the full list of scopes. |
| `search_facilities(query="Germany calibration", source="element")` | Named supplier locations with matching geography and technique. A blank technique list means the index has no matching tags for the location. |
| `find_labs(query="powder", mode="proposal")` | Which facilities accept powder diffraction proposals? |
| `get_lab(lab_id="ionq")` | Which routes lead to this operator, who grants access, and what is the evidence? |
| `discover_instruments(lab_id="lco")` | Instrument types currently listed by the public telescope API, with source and observation time. |
| `discover_instruments(lab_id="quera")` | Physical QPUs in the current AWS device documentation for that operator. This route reads a published table, not a device's live status. |

Access modes are `api`, `provider_sdk`, `proposal`, `staff_quote`, `remote_ui`, `facility_intake` and `prospective`. Reports distinguish a fresh public listing, a dated fallback after a failed read, and the absence of an adapter. The inputs never control the destination of an outbound discovery call. Each adapter has a fixed provider source. Searches work without customer credentials, instrument calls or spending.

### Add coverage

Submit a pull request editing [catalog.json](catalog.json) or open a suggestion with the operator, physical measurement, official access instructions and a dated source. Reuse the operator ID when adding another gateway. Include restrictions that matter to a buyer, such as prior proposal approval or shipping a specimen. Use `prospective` for announced facilities until an operator documents access. Keep rates linked to the provider; a numeric quote and its expiry belong in a specific order.

From this directory, run `python3 registry.py` and `python3 -m unittest -v test_registry` to check the catalogue. After edits to the records, run `python3 index_catalog.py` to regenerate the human index before testing. Run `python3 audit.py` to compare the two public inventory sources against the checked-in observations. After reviewing any differences, `python3 audit.py --update` writes a complete new snapshot. An unsuccessful fetch leaves the previous snapshot intact.

### First connection to pursue

Emerald's visible absorbance measurement matches the exchange's existing protocol packet. The acceptance test for a physical connection is one supplier-authorized quote, one run ID, and a returned raw measurement with instrument, method and calibration that an independent reader can check. For a condensed-matter sample that needs powder diffraction, Diamond I11 and SSRL already document useful remote routes; their proposal processes remain with the facilities.

## Public datasets, station observations and drinking-water laboratories

The DataCite catalog retains active repository accounts that returned a findable Dataset DOI owned by that account. To repeat the grouped public queries, run `python import_dataset_repositories.py` in this directory. Each row in `dataset-repositories.json` includes an example DOI. The agent can search a repository and read a result by its DOI. A DOI identifies a dataset record. The publisher controls file access.

The GHCN catalog includes stations with at least one 2025 reading for daily maximum or minimum temperature, precipitation, snowfall or snow depth. The import excludes missing readings and readings with a quality flag. It retains measurement flags such as trace precipitation. Run `python import_weather_stations.py --year 2025` to process the three published NOAA inputs. The resulting file records each input hash, station coordinates, qualifying row counts and one observation per station. Run `python audit_station_samples.py` to compare a geographic sample with the separate NCEI Daily Summaries service. These commands require Python 3.11 or later. [NOAA documentation](https://www.ncei.noaa.gov/pub/data/ghcn/daily/readme.txt)

The Jal Jeevan Mission directory covers named drinking-water testing labs. Each result has its published parameter count, location and official parameter page. Search with `search_facilities(source="jjm", query="water")`. The source does not report a binding price or an automated order channel. Run `uv run import_jjm.py` to rebuild the directory from the public state search forms. [Government of India laboratory search](https://ejalshakti.gov.in/WQMIS/Main/location_lab)
