# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp==1.30.0"]
# ///
"""Test an installable beta wheel over MCP. Pass a local wheel path or published wheel URL."""

import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def check(wheel):
    if not wheel.startswith("https://"):
        wheel = str(Path(wheel).resolve(strict=True))
    with tempfile.TemporaryDirectory() as empty:
        server = StdioServerParameters(
            command=shutil.which("uvx"),
            cwd=empty,
            args=["--isolated", "--python", "3.12", "--from", wheel, "oo-science-labs"],
        )
        async with stdio_client(server) as (r, w), ClientSession(r, w) as client:
            await client.initialize()
            names = {tool.name for tool in (await client.list_tools()).tools}
            assert {
                "plan_material_measurement",
                "search_reference_structures",
                "replay_reference_quantum",
            } <= names

            async def call(tool, args):
                result = await client.call_tool(tool, args)
                if result.isError:
                    raise RuntimeError(result.content[0].text)
                return result.structuredContent or json.loads(result.content[0].text)

            fresh, references, run, coverage = await asyncio.gather(
                call(
                    "plan_material_measurement",
                    dict(
                        decision="Identify the phase of one powder sample",
                        method="powder XRD",
                        budget=250,
                        currency="EUR",
                        evidence_policy="fresh_specimen",
                        formula="SiO2",
                    ),
                ),
                call("search_reference_structures", dict(formula="SiO2", limit=1)),
                call("replay_reference_quantum", dict(include_shots=True)),
                call("directory_coverage", {}),
            )
            prices = [row["low"] for row in fresh["indicative_prices"]]
            assert (
                prices == [66.2, 194.0]
                and fresh["spent"] == 0
                and fresh["reference_structures"] is None
            )
            supplier = fresh["additional_supplier_search"]
            assert supplier["status"] in ("ok", "unavailable")
            if supplier["status"] == "ok":
                assert supplier["matches"] >= len(supplier["examples"])
            assert (
                fresh["quote_request"]["status"] == "draft"
                and len(fresh["quote_request"]["candidate_services"]) == 2
            )
            assert coverage["cpsc_registrations"] >= 743
            receipt = run["receipt"]
            assert len(receipt["raw_shots"]) == 256
            assert (
                sha256(("\n".join(receipt["raw_shots"]) + "\n").encode()).hexdigest()
                == receipt["raw_sha256"]
            )
            assert references["formula"] == "O2Si"
            available = {
                s["provider"]: s["records"][0]
                for s in references["sources"]
                if s.get("records")
            }
            assert available, references
            # Independently resolve one original record to verify the returned artifact link.
            original = next(iter(available.values()))
            async with httpx.AsyncClient(timeout=15, follow_redirects=True) as http:
                response = await http.get(original["raw_url"])
                response.raise_for_status()
                data = response.json()["data"]
                assert (
                    data["id"] == original["id"]
                    and data["attributes"]["chemical_formula_reduced"] == "O2Si"
                )
            print(
                json.dumps(
                    dict(
                        mcp_tools=len(names),
                        lower_prices_eur=prices,
                        supplier_network_status=supplier["status"],
                        supplier_matches=supplier.get("matches"),
                        reference_providers=list(available),
                        verified_reference=original["id"],
                        verified_ibm_shots=len(receipt["raw_shots"]),
                        wallet_spend=0,
                    ),
                    indent=2,
                )
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel")
    asyncio.run(check(parser.parse_args().wheel))
