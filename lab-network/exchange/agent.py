# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp==1.30.0"]
# ///
"""Agent-facing interface. A trusted host provisions one identity per stdio session."""
import os
import sys
from pathlib import Path
from mcp.server.fastmcp import FastMCP
from market import Market
from upstream import UPSTREAM_TOOLS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from field_checks import check_questions
from funded_quotes import allocate_lab_budget, compare_specimen_quotes

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "registry"))
import registry
from science_fields import science_field_coverage
from measurements import search_measurements
from stock_optics import list_stocked_optics, capture_stocked_optics, read_stocked_image
from specimens import search_specimens
from reference_clock import measure_reference_clock, verify_clock_receipt
from facilities import search_facilities, directory_coverage, facility_details

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evidence"))
from data_networks import list_data_sources, search_data_networks, read_network_record, read_repository_file
import science
from research_orders import list_research_services, read_free_research
from zenodo_files import read_zenodo_file
from research_index import search_research_topics, topic_datasets, search_indicators, read_indicator
from battery_lots import battery_lot_test
from chart_checks import check_paper_measurement
from htem import htem_sample
from lco import lco_public_frames, lco_public_frame, lco_public_related_frames, lco_public_thumbnails
from starrydata import starrydata_curves
from measurement_plan import BETA_TOOLS
from decision_test import choose_measurement, interpret_measurement

market = Market(os.environ["OO_MARKET_DB"]) if os.environ.get("OO_MARKET_DB") else None
buyer = os.environ.get("OO_BUYER")
server = FastMCP("toorus")
for tool in (*UPSTREAM_TOOLS, *BETA_TOOLS, choose_measurement, interpret_measurement):
    server.tool()(tool)
for data_tool in (list_data_sources, search_data_networks, read_network_record, read_repository_file):
    server.tool()(data_tool)
for index_tool in (search_research_topics, topic_datasets, search_indicators, read_indicator):
    server.tool()(index_tool)
server.tool()(list_research_services)
server.tool()(read_free_research)
server.tool()(science_field_coverage)
server.tool()(check_questions)
server.tool()(compare_specimen_quotes)
server.tool()(allocate_lab_budget)
server.tool()(search_measurements)
server.tool()(search_facilities)
for stock_tool in (list_stocked_optics, capture_stocked_optics, read_stocked_image):
    server.tool()(stock_tool)
server.tool()(search_specimens)
server.tool()(measure_reference_clock)
server.tool()(verify_clock_receipt)
server.tool()(directory_coverage)
for read_paper_data in (battery_lot_test, check_paper_measurement, htem_sample, starrydata_curves):
    server.tool()(read_paper_data)
for archive_read in (lco_public_frames, lco_public_frame, lco_public_related_frames, lco_public_thumbnails):
    server.tool()(archive_read)
server.tool()(science.find_evidence)
server.tool()(science.get_dataset_files)
server.tool()(read_zenodo_file)
server.tool()(science.check_window_delay)
server.tool()(science.check_water_level)


@server.tool()
def find_labs(query: str = "", mode: str = "") -> dict:
    """Search remote physical lab operators by technique, field or name. Optional mode: api, provider_sdk, proposal, staff_quote, remote_ui, facility_intake or prospective."""
    return registry.search(query, mode)


@server.tool()
def get_lab(lab_id: str) -> dict:
    """Read an operator's supported measurements, entry requirements, pricing basis and sources."""
    return facility_details(lab_id)


@server.tool()
def discover_instruments(lab_id: str) -> dict:
    """Read current instrument listings from a supported public source. Listings convey no reservation or current availability."""
    registry.details(lab_id)
    return registry.instruments(lab_id)


if (market is None) != (buyer is None):
    raise ValueError("For the paper market configure both OO_MARKET_DB and OO_BUYER")
if market is not None:
    @server.tool()
    def list_offers() -> list[dict]:
        """List available visible-absorbance slots. All amounts are paper USD cents; times are UTC epoch seconds."""
        return market.offers()


    @server.tool()
    def get_balance() -> dict:
        """Read available and reserved paper funds for your identity."""
        return market.wallet(buyer)


    @server.tool()
    def bid(lot: str, sample: str, cap_cents: int, threshold_au: float) -> dict:
        """Pledge toward one stocked sample and the listed method to test whether mean absorbance exceeds threshold_au."""
        return market.bid(lot, buyer, sample, cap_cents, threshold_au)


    @server.tool()
    def get_result(lot: str) -> dict:
        """Read your order, clearing price and evidence when the supplier reports."""
        return market.order(lot, buyer)


if __name__ == "__main__":
    server.run()
