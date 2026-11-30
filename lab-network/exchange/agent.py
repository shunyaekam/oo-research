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

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "registry"))
import registry

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evidence"))
import science

market = Market(os.environ["OO_MARKET_DB"]) if os.environ.get("OO_MARKET_DB") else None
buyer = os.environ.get("OO_BUYER")
server = FastMCP("oo measurement exchange")
server.tool()(science.find_evidence)
server.tool()(science.get_dataset_files)
server.tool()(science.check_window_delay)
server.tool()(science.check_water_level)


@server.tool()
def find_labs(query: str = "", mode: str = "") -> dict:
    """Search remote physical lab operators by technique, field or name. Optional mode: api, provider_sdk, proposal, staff_quote, remote_ui or prospective."""
    return registry.search(query, mode)


@server.tool()
def get_lab(lab_id: str) -> dict:
    """Read an operator's supported measurements, entry requirements, pricing basis and sources."""
    return registry.details(lab_id)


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
