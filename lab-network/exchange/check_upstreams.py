# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp==1.30.0"]
# ///
"""Live read-only acceptance check through an independent oo MCP client."""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main(check_ibm):
    params = StdioServerParameters(
        command=sys.executable, args=[str(Path(__file__).with_name("agent.py"))]
    )
    async with (
        stdio_client(params) as (reader, writer),
        ClientSession(reader, writer) as client,
    ):
        await client.initialize()

        async def call(tool, **kwargs):
            result = await client.call_tool(tool, kwargs)
            if result.isError:
                raise RuntimeError(result.content[0].text)
            return result.structuredContent or json.loads(result.content[0].text)

        materials, imagery = await asyncio.gather(
            call("upstream_material_labs", method="X-ray diffraction", limit=2),
            call("upstream_imagery_products", limit=2),
        )
        assert materials["companies"] and imagery["products"]
        print(
            "X-ray diffraction:",
            materials["total_matches"],
            "upstream matches;",
            materials["companies"][0]["name"],
        )
        print(
            "SkyWatch catalogue:",
            [(r["Product"], r["Provider"]) for r in imagery["products"]],
        )
        if materials["next_cursor"]:
            page = await call(
                "upstream_material_labs",
                method="X-ray diffraction",
                limit=2,
                cursor=materials["next_cursor"],
            )
            assert not {r["id"] for r in page["companies"]} & {
                r["id"] for r in materials["companies"]
            }
        if check_ibm:
            devices = (await call("upstream_quantum_devices"))["devices"]
            assert devices and all("name" in row for row in devices)
            print("IBM hardware:", [r["name"] for r in devices])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--ibm",
        action="store_true",
        help="Also check the operator's IBM hardware inventory.",
    )
    asyncio.run(main(parser.parse_args().ibm))
