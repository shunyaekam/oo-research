# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp==1.30.0", "qiskit==2.6.2", "qiskit-ibm-runtime==0.52.1", "quickjs==1.19.4"]
# ///
"""Serve the operator-funded pilot on loopback behind a TLS reverse proxy."""
import hashlib
import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit
from ipaddress import IPv6Address

import uvicorn
from mcp.server.fastmcp import FastMCP
from starlette.responses import Response
from agent import find_labs, get_lab, discover_instruments, search_measurements, search_facilities, directory_coverage
from quantum_agent import buyer_account, prepare_rigetti_order, quantum_offers, submit_open_quantum, quantum_result, run
from research_wallet import WALLET_TOOLS
from upstream import UPSTREAM_TOOLS
from measurement_plan import BETA_TOOLS


def configure_public_origin(settings, value):
    """Extend FastMCP's loopback allowlists with one operator-owned HTTPS origin."""
    if value is None:
        return
    parts = urlsplit(value)
    if (any(char.isspace() for char in value) or any(char in value for char in "?#@%*\\")
            or parts.scheme != "https" or not parts.hostname or parts.path not in ("", "/")):
        raise ValueError("OO_QUANTUM_PUBLIC_ORIGIN must be an exact HTTPS origin")
    hostname = parts.hostname
    if ":" in hostname:
        hostname = "[" + IPv6Address(hostname).compressed + "]"
    elif (len(hostname) > 253 or not all(
            re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in hostname.split("."))):
        raise ValueError("Invalid public origin hostname")
    port = parts.port
    if port == 0 or parts.netloc.endswith(":"):
        raise ValueError("Invalid public origin port")
    host = hostname if port in (None, 443) else f"{hostname}:{port}"
    settings.allowed_hosts.append(host)
    settings.allowed_origins.append("https://" + host)


def build_app(accounts_path):
    root = Path(accounts_path).resolve().parent
    accounts = json.loads(Path(accounts_path).read_text())
    buyers = {}
    for row in accounts:
        digest = row["token_sha256"]
        name = row["buyer"]
        limit = row["order_limit"]
        if (not re.fullmatch("[0-9a-f]{64}", digest) or digest in buyers
                or not re.fullmatch("[A-Za-z0-9_-]{1,64}", name)
                or type(limit) is not int or limit < 0):
            raise ValueError("Invalid buyer account")
        buyers[digest] = (str(root / (name + ".sqlite")), limit)
    if len({db for db, _ in buyers.values()}) != len(buyers):
        raise ValueError("Each buyer must have a separate database")
    api = FastMCP("toorus", stateless_http=True, json_response=True)
    configure_public_origin(api.settings.transport_security, os.getenv("OO_QUANTUM_PUBLIC_ORIGIN"))
    for tool in [find_labs, get_lab, discover_instruments, search_measurements, search_facilities, directory_coverage,
                 quantum_offers, prepare_rigetti_order, submit_open_quantum, quantum_result, run, *WALLET_TOOLS, *UPSTREAM_TOOLS, *BETA_TOOLS]:
        api.tool()(tool)
    inner = api.streamable_http_app()

    async def app(scope, receive, send):
        if scope["type"] == "lifespan":
            return await inner(scope, receive, send)
        # Only the portal shell is public. Its calls use the existing buyer-authenticated MCP endpoint.
        portal_assets = {"/pay": ("wallet.html", "text/html"), "/wallet.js": ("wallet.js", "text/javascript"),
                         "/wallet.css": ("wallet.css", "text/css")}
        asset = portal_assets.get(scope.get("path"))
        if scope["type"] == "http" and asset and scope.get("method") in {"GET", "HEAD"}:
            filename, mime = asset
            data = (Path(__file__).resolve().parent / filename).read_bytes()
            headers = {
                "Cache-Control": "no-store",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": (
                    "default-src 'none'; script-src 'self'; connect-src 'self'; style-src 'self' https://research.shunyaekam.com; "
                    "font-src https://research.shunyaekam.com; frame-ancestors 'none'; form-action 'none'; base-uri 'none'"
                ),
            }
            return await Response(b"" if scope["method"] == "HEAD" else data, media_type=mime, headers=headers)(scope, receive, send)
        header = dict(scope.get("headers", [])).get(b"authorization", b"")
        scheme, _, secret = header.partition(b" ")
        identity = buyers.get(hashlib.sha256(secret).hexdigest())
        if scheme.lower() != b"bearer" or not secret or identity is None:
            return await Response(status_code=401, headers={"WWW-Authenticate": "Bearer"})(scope, receive, send)
        token = buyer_account.set(identity)
        try:
            await inner(scope, receive, send)
        finally:
            buyer_account.reset(token)
    return app


def serve():
    os.umask(0o077)
    uvicorn.run(build_app(os.environ["OO_QUANTUM_ACCOUNTS"]), host="127.0.0.1",
                port=int(os.getenv("OO_QUANTUM_PORT", "8765")), access_log=False)


if __name__ == "__main__":
    serve()
