# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp==1.30.0"]
# ///
"""Exercise the actual agent transport and wallet isolation with paper funds."""
import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from demo import offer
from market import Market


async def call(db, buyer, tool, arguments):
    params = StdioServerParameters(command=sys.executable, args=[str(Path(__file__).with_name("agent.py"))],
                                   env={"OO_MARKET_DB": str(db), "OO_BUYER": buyer})
    async with stdio_client(params) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            tools = await session.list_tools()
            assert {t.name for t in tools.tools} == {"list_offers", "get_balance", "bid", "get_result",
                                                   "find_labs", "get_lab", "discover_instruments", "search_measurements", "search_facilities", "directory_coverage",
                                                   "plan_material_measurement", "search_reference_structures", "replay_reference_quantum",
                                                   "upstream_connections", "upstream_material_labs", "upstream_imagery_products", "upstream_quantum_devices",
                                                   "find_evidence", "get_dataset_files", "check_window_delay", "check_water_level"}
            result = await session.call_tool(tool, arguments)
            assert not result.isError, result
            if result.structuredContent is not None:
                return result.structuredContent
            return json.loads(result.content[0].text)


async def main():
    with tempfile.TemporaryDirectory() as temp:
        db = Path(temp) / "market.sqlite"
        now = int(time.time())
        market = Market(db, lambda: now)
        lot = offer()["lot"]
        market.offer(**dict(offer(), closes=now+600, starts=now+700, finishes=now+800))
        prices = await call(db, "alpha", "search_measurements", dict(
            query="qualitative powder XRD", currency="EUR", unit="sample", cheapest_first=True))
        assert [r["listed_low_with_disclosed_fees"] for r in prices["measurements"]] == [66.2, 194]
        window = await call(db, "alpha", "check_window_delay", {})
        assert window["decision"] == "exceeds_budget"
        gauge = await call(db, "alpha", "check_water_level", dict(
            station="8443970", day_utc="2024-01-12", threshold_m=3.5, use_snapshot=True))
        assert gauge["decision"] == "observed_above"
        offers = await call(db, "alpha", "list_offers", {})
        assert offers["result"][0]["id"] == lot
        for buyer, sample, cap, threshold in [
            ("alpha", "red-standard", 500, .4), ("beta", "red-standard", 400, .48),
            ("gamma", "blue-standard", 700, .35),
        ]:
            market.grant(buyer, 1000)
            await call(db, buyer, "bid", dict(lot=lot, sample=sample, cap_cents=cap, threshold_au=threshold))
        now += 650
        assert market.clear(lot)["price_cents"] == 700
        now += 60
        market.report(lot, run_id="fixture", calibration="fixture", readings_au=[.45]*3,
                      u95_au=.01, provenance="fixture")
        for buyer, decision, balance in [("alpha", "supported", 611), ("beta", "contradicted", 689),
                                         ("gamma", None, 1000)]:
            result = await call(db, buyer, "get_result", {"lot": lot})
            assert result["decision"] == decision
            assert (await call(db, buyer, "get_balance", {}))["available_paper_cents"] == balance
        print("Three MCP buyers, one fixture measurement, two private decisions, 700 paper cents settled.")


if __name__ == "__main__":
    asyncio.run(main())
