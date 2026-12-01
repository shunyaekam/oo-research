# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp==1.30.0", "tiktoken==0.14.0"]
# ///
"""Measure equivalent powder-XRD calls through both public MCP interfaces."""

import asyncio
import json
import shutil
import sys
import tempfile
from pathlib import Path

import tiktoken
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def check(wheel):
    encoding = tiktoken.get_encoding("o200k_base")

    def tokens(value):
        return len(
            encoding.encode(
                json.dumps(value, separators=(",", ":"), ensure_ascii=False)
            )
        )

    query = dict(
        query="qualitative powder XRD",
        currency="EUR",
        unit="sample",
        cheapest_first=True,
        view="prices",
    )
    stats = {}
    with tempfile.TemporaryDirectory() as cwd:
        for mode, cmd in [
            ("full", ["toorus-full-mcp"]),
            ("compact", ["toorus", "mcp"]),
        ]:
            proc = StdioServerParameters(
                command=shutil.which("uvx"),
                args=["--isolated", "--python", "3.12", "--from", wheel, *cmd],
                cwd=cwd,
            )
            async with stdio_client(proc) as (r, w), ClientSession(r, w) as client:
                await client.initialize()
                tools = (await client.list_tools()).tools
                advertised = [
                    {k: getattr(t, k) for k in ("name", "description", "inputSchema")}
                    for t in tools
                ]

                async def call(name, args):
                    reply = await client.call_tool(name, args)
                    assert not reply.isError, reply.content
                    return reply.structuredContent or json.loads(reply.content[0].text)

                if mode == "full":
                    expected = await call("search_measurements", query)
                    assert [row[1] for row in expected["rows"]] == [66.2, 194]
                    extra = 0
                else:
                    assert [t.name for t in tools] == ["run"]
                    actions = await call("run", {"action": "list"})
                    assert "bid" not in actions["actions"]
                    detail = await call(
                        "run",
                        {"action": "describe", "args": {"name": "search_measurements"}},
                    )
                    extra = tokens(actions) + tokens(detail)
                    actual = await call(
                        "run", {"action": "search_measurements", "args": query}
                    )
                    assert actual == expected
                    projection = await call(
                        "run",
                        {
                            "action": "search_measurements",
                            "args": query,
                            "select": "rows",
                        },
                    )
                    assert projection == {"value": expected["rows"]}
                    assert (
                        await client.call_tool("run", {"action": "bid", "args": {}})
                    ).isError
                stats[mode] = dict(
                    tools=len(tools),
                    advertised_schema_tokens=tokens(advertised),
                    list_and_describe_output_tokens=extra,
                )
    stats["equal_price_rows"] = expected["rows"]
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    wheel = sys.argv[1]
    asyncio.run(
        check(
            wheel
            if wheel.startswith("https://")
            else str(Path(wheel).resolve(strict=True))
        )
    )
