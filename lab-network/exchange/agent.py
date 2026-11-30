# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp==1.30.0"]
# ///
"""Agent-facing interface. A trusted host provisions one identity per stdio session."""
import os
from mcp.server.fastmcp import FastMCP
from market import Market

market = Market(os.environ["OO_MARKET_DB"])
buyer = os.environ["OO_BUYER"]
server = FastMCP("oo measurement exchange")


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
