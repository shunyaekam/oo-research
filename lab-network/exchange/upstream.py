"""Operator-side MCP clients for physical-science catalogue lookups."""

import asyncio
from contextlib import AsyncExitStack
from functools import lru_cache
import json
from pathlib import Path
import os
import shutil
from typing import Annotated, Literal

from jsonschema import Draft202012Validator
import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client
from pydantic import Field


MaterialMethod = Literal[
    "X-ray diffraction",
    "X-ray fluorescence",
    "electron microscopy",
    "infrared spectroscopy",
    "thermal analysis",
    "mechanical testing",
]
Limit = Annotated[int, Field(ge=1, le=20)]
ENDPOINTS = {
    "physical-validation": "https://physicalvalidation.com/mcp",
    "skywatch": "https://api.skywatch.co/mcp",
}
IBM_PACKAGE = "qiskit-ibm-runtime-mcp-server"
IBM_VERSION = "0.6.2"
LOCAL_SERVERS = {
    "ibm-quantum": (
        IBM_PACKAGE,
        IBM_VERSION,
        ("QISKIT_IBM_TOKEN", "QISKIT_IBM_RUNTIME_MCP_INSTANCE"),
    ),
    "coda": ("coda-mcp", "0.2.2", ("CODA_API_TOKEN",)),
}


def upstream_connections() -> dict:
    """List configured upstream science MCP adapters, access requirements and buyer operations."""
    return {
        "operations": [
            {
                "provider": "physical-validation",
                "operation": "upstream_material_labs",
                "access": "public",
                "source": ENDPOINTS["physical-validation"],
            },
            {
                "provider": "skywatch",
                "operation": "upstream_imagery_products",
                "access": "public",
                "source": ENDPOINTS["skywatch"],
            },
            {
                "provider": "ibm-quantum",
                "operation": "upstream_quantum_devices",
                "access": "operator IBM account",
                "source": f"{IBM_PACKAGE}=={IBM_VERSION}",
            },
            {
                "provider": "coda",
                "operation": "upstream_quantum_devices",
                "access": "operator CODA_API_TOKEN",
                "credential_configured": bool(os.environ.get("CODA_API_TOKEN")),
                "source": "coda-mcp==0.2.2",
            },
        ],
        "read_catalogue": {
            "action": "upstream_read",
            "providers": list(read_catalogue()),
        },
        "billing": "catalogue reads only",
        "status_basis": "configuration; call an operation for live data",
    }


async def _read(provider, name, arguments):
    """Open an isolated session. Only this module chooses the host, tool and credential transport."""
    try:
        async with asyncio.timeout(40), AsyncExitStack() as stack:
            if provider in LOCAL_SERVERS:
                package, version, keys = LOCAL_SERVERS[provider]
                uv = shutil.which("uv") or shutil.which(
                    "uv", path=os.path.expanduser("~/.local/bin")
                )
                if not uv:
                    raise ValueError(
                        "Local MCP adapters require uv on the operator host."
                    )
                env = {k: os.environ[k] for k in keys if k in os.environ}
                params = StdioServerParameters(
                    command=uv,
                    args=[
                        "tool",
                        "run",
                        "--python",
                        "3.12",
                        "--with",
                        "mcp==1.30.0",
                        "--from",
                        f"{package}=={version}",
                        package,
                    ],
                    env=env,
                )
                reader, writer = await stack.enter_async_context(stdio_client(params))
            else:
                http = await stack.enter_async_context(
                    httpx.AsyncClient(timeout=18, follow_redirects=False)
                )
                reader, writer, _ = await stack.enter_async_context(
                    streamable_http_client(ENDPOINTS[provider], http_client=http)
                )
            session = await stack.enter_async_context(ClientSession(reader, writer))
            await session.initialize()
            result = await session.call_tool(name, arguments)
            if result.isError:
                raise ValueError("Provider rejected the catalogue request.")
            return result
    except Exception:
        raise ValueError(
            f"{provider} catalogue unavailable. Check upstream availability and operator access."
        ) from None


async def upstream_material_labs(
    method: MaterialMethod, limit: Limit = 5, cursor: str = ""
) -> dict:
    """Search Physical Validation's live materials directory. Continue with the returned cursor."""
    if len(cursor) > 2048:
        raise ValueError("Cursor is too long.")
    args = {"q": method, "limit": limit}
    if cursor:
        args["cursor"] = cursor
    result = await _read("physical-validation", "search_companies", args)
    data = result.structuredContent
    if not isinstance(data, dict) or not isinstance(data.get("companies"), list):
        raise ValueError("Physical Validation returned an unexpected catalogue format.")
    companies = [
        {k: row[k] for k in ("id", "name", "url", "countries", "match") if k in row}
        for row in data["companies"][:limit]
    ]
    return dict(
        provider="physical-validation",
        method=method,
        total_matches=data.get("total"),
        companies=companies,
        next_cursor=data.get("nextCursor"),
        booking="discovery_only",
    )


async def upstream_imagery_products(product_name: str = "", limit: Limit = 5) -> dict:
    """Read SkyWatch's live product catalogue, including published archive/tasking rates and minimum orders."""
    if len(product_name) > 120:
        raise ValueError("Use a product name of up to 120 characters.")
    args = {"limit": limit}
    if product_name:
        args["product_name"] = product_name
    result = await _read("skywatch", "get_offerings", args)
    # SkyWatch publishes this read as a Markdown table, including units in the column headings.
    raw = "\n".join(block.text for block in result.content if block.type == "text")
    lines = [line for line in raw.splitlines() if line.startswith("|")]
    if not lines:
        if (
            "0 found" in raw.lower()
            or "no " in raw[:100].lower()
            and "found" in raw[:150].lower()
        ):
            return dict(provider="skywatch", products=[], pricing="catalogue rates")
        raise ValueError("SkyWatch returned an unexpected product format.")
    table = [[c.strip() for c in line.strip().strip("|").split("|")] for line in lines]
    headers = table[0]
    if "Product" not in headers or "Provider" not in headers or len(table) < 2:
        raise ValueError("Missing SkyWatch product columns.")
    rows = []
    for cells in table[2 : 2 + limit]:
        if len(cells) != len(headers):
            raise ValueError("Incomplete SkyWatch product row.")
        rows.append(dict(zip(headers, cells)))
    return dict(
        provider="skywatch",
        products=rows,
        pricing="catalogue rates; order total requires a quote",
    )


async def upstream_quantum_devices(
    provider: Literal["ibm-quantum", "coda"] = "ibm-quantum",
) -> dict:
    """Read hardware inventory from IBM or Coda through the operator's provider account."""
    if provider == "coda":
        if not os.environ.get("CODA_API_TOKEN"):
            raise ValueError("The toorus operator has not connected a Coda account.")
        result = await _read(provider, "qpu_devices", {})
        data = result.structuredContent
        if data is None and result.content and result.content[0].type == "text":
            data = json.loads(result.content[0].text)
        if isinstance(data, dict):
            data = data.get("devices", data.get("qpus"))
        if not isinstance(data, list) or any(not isinstance(r, dict) for r in data):
            raise ValueError("Coda returned an unrecognized inventory format.")
        keys = (
            "id",
            "name",
            "backend",
            "provider",
            "technology",
            "num_qubits",
            "qubits",
            "status",
        )
        devices = [
            {k: row[k] for k in keys if isinstance(row.get(k), (str, int, float, bool))}
            for row in data
        ]
        if any(not device for device in devices):
            raise ValueError("Coda device records have an unrecognized format.")
        return dict(provider=provider, devices=devices, acquisition="inventory_only")
    result = await _read("ibm-quantum", "list_backends_tool", {})
    data = result.structuredContent
    if data is None and result.content and result.content[0].type == "text":
        data = json.loads(result.content[0].text)
    if not isinstance(data, dict) or not isinstance(data.get("backends"), list):
        raise ValueError(
            "IBM did not return a backend list. Check the operator's saved IBM account."
        )
    devices = [
        {
            k: row[k]
            for k in ("name", "num_qubits", "operational", "pending_jobs")
            if k in row
        }
        for row in data["backends"]
        if row.get("simulator") is False
    ]
    return dict(provider="ibm-quantum", devices=devices, acquisition="inventory_only")


@lru_cache(maxsize=1)
def read_catalogue():
    path = Path(__file__).resolve().parents[1] / "registry" / "upstream-reads.json"
    return json.loads(path.read_text())


async def upstream_read(
    provider: Literal["skywatch", "ibm-quantum"],
    operation: str = "",
    arguments: dict | None = None,
) -> dict:
    """List vetted supplier reads with provider alone. Add operation for its input schema. Pass arguments ({} for no inputs) to execute. SkyWatch returns supplier catalogue text; IBM returns device data under an operator allocation."""
    catalogue = read_catalogue()[provider]
    if not operation:
        if arguments is not None:
            raise ValueError("Choose the supplier operation before supplying arguments")
        return {"provider": provider, "operations": list(catalogue)}
    if operation not in catalogue:
        raise ValueError("Unknown read operation for this provider")
    schema = catalogue[operation]
    if arguments is None:
        return {"provider": provider, "operation": operation, "input": schema}
    if len(json.dumps(arguments, allow_nan=False).encode()) > 16384:
        raise ValueError("Supplier read arguments exceed 16 KiB")
    error = next(Draft202012Validator(schema).iter_errors(arguments), None)
    if error:
        raise ValueError(error.message)
    result = await _read(provider, operation, arguments)
    data = result.structuredContent
    if data is None:
        data = "\n".join(block.text for block in result.content if block.type == "text")
        if provider == "ibm-quantum":
            data = json.loads(data)
    if not data or (
        provider == "ibm-quantum"
        and (
            not isinstance(data, dict)
            or "error" in data
            or data.get("status") == "error"
        )
    ):
        raise ValueError("Supplier did not return the requested data")
    return {
        "provider": provider,
        "operation": operation,
        "data": data,
        "source": ENDPOINTS.get(provider, f"{IBM_PACKAGE}=={IBM_VERSION}"),
        "scope": "catalogue or estimate"
        if provider == "skywatch"
        else "backend telemetry or calibration-based calculation",
    }


UPSTREAM_TOOLS = (
    upstream_read,
    upstream_connections,
    upstream_material_labs,
    upstream_imagery_products,
    upstream_quantum_devices,
)
