"""Exercise the published read routes through a clean compact MCP client.

Run with uv run --with mcp==1.30.0 --python 3.12 python check_coverage.py WHEEL [--ibm].
An operator IBM account is required for the optional hardware inventory checks.
"""

import argparse
import asyncio
from hashlib import md5
import json
from pathlib import Path
import shutil

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def check(wheel, ibm):
    executable = shutil.which("uvx") or str(Path.home() / ".local/bin/uvx")
    params = StdioServerParameters(
        command=executable,
        args=[
            "--isolated",
            "--python",
            "3.12",
            "--from",
            str(Path(wheel).resolve()),
            "toorus",
            "mcp",
        ],
    )
    async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
        await client.initialize()

        async def call(action, args):
            response = await client.call_tool("run", {"action": action, "args": args})
            if response.isError:
                raise RuntimeError(response.content[0].text)
            return response.structuredContent or json.loads(response.content[0].text)

        async def route(provider, name, args, key):
            row = await call(
                "upstream_read",
                {"provider": provider, "operation": name, "arguments": args},
            )
            data = row["data"]
            if isinstance(data, dict):
                assert data.get(key) is not None and data.get("status") != "error", name
            else:
                assert key in data, name
            print(
                json.dumps({"provider": provider, "tool": name, "verified_field": key}),
                flush=True,
            )

        lake = {
            "location_query": "Lake Erie",
            "start_date": "2025-06-01",
            "end_date": "2025-06-10",
        }
        for name, args, marker in [
            ("get_offerings", {"limit": 2}, "Product"),
            ("get_satellites", {"include_details": False}, "Satellite"),
            (
                "calculate_pricing",
                {**lake, "resolution": "medium", "tasking": False},
                "Pricing Estimate",
            ),
            (
                "search_archive_imagery",
                {**lake, "limit": 2, "resolution_preference": "medium"},
                "Results Found",
            ),
        ]:
            await route("skywatch", name, args, marker)

        search = await call("lco_public_frames", {"target": "M 31", "limit": 2})
        observation = await call("lco_public_frame", {"id": 100280287})
        assert search["count"] >= 1 and observation["fits_headers"]["OBJECT"] == "M 31"
        async with httpx.AsyncClient(timeout=25, follow_redirects=True) as http:
            image = await http.get(observation["fits_url"])
            image.raise_for_status()
        assert image.content.startswith(b"SIMPLE  =") and md5(
            image.content
        ).hexdigest() in {v["md5"] for v in observation["versions"]}
        related = await call("lco_public_related_frames", {"id": 100280031, "limit": 2})
        thumb = await call(
            "lco_public_thumbnails", {"id": 73077487, "size": "small", "limit": 1}
        )
        assert related["records"] and thumb["records"]
        print(
            json.dumps(
                {
                    "provider": "lco",
                    "matched_frames": search["count"],
                    "fits_bytes": len(image.content),
                    "fits_md5": md5(image.content).hexdigest(),
                    "related_records": len(related["records"]),
                    "thumbnails": len(thumb["records"]),
                }
            ),
            flush=True,
        )
        if ibm:
            dev = {"backend_name": "ibm_kingston"}
            for name, args, key in [
                ("list_backends_tool", {}, "backends"),
                ("least_busy_backend_tool", {}, "backend_name"),
                ("get_backend_properties_tool", dev, "basis_gates"),
                (
                    "get_backend_calibration_tool",
                    {**dev, "qubit_indices": [0, 1]},
                    "qubit_calibration",
                ),
                ("get_coupling_map_tool", dev, "edges"),
                (
                    "find_optimal_qubit_chains_tool",
                    {**dev, "chain_length": 2, "num_results": 1},
                    "chains",
                ),
                (
                    "find_optimal_qv_qubits_tool",
                    {**dev, "num_qubits": 2, "num_results": 1},
                    "subgraphs",
                ),
            ]:
                await route("ibm-quantum", name, args, key)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel")
    parser.add_argument("--ibm", action="store_true")
    args = parser.parse_args()
    asyncio.run(check(args.wheel, args.ibm))
