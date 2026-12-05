"""Common HTTP transport, authenticated MCP and wallet assets."""

import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit
from ipaddress import IPv6Address

import uvicorn
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecurityMiddleware
from starlette.concurrency import run_in_threadpool
from starlette.responses import Response
from starlette.requests import Request
from wallet_identity import buyer_account


def configure_public_origin(settings, value):
    """Extend FastMCP's loopback allowlists with one operator-owned HTTPS origin."""
    if value is None:
        return
    parts = urlsplit(value)
    if (
        any(char.isspace() for char in value)
        or any(char in value for char in "?#@%*\\")
        or parts.scheme != "https"
        or not parts.hostname
        or parts.path not in ("", "/")
    ):
        raise ValueError("Configure one exact HTTPS origin for the private wallet")
    hostname = parts.hostname
    if ":" in hostname:
        hostname = "[" + IPv6Address(hostname).compressed + "]"
    elif len(hostname) > 253 or not all(
        re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
        for label in hostname.split(".")
    ):
        raise ValueError("Invalid public origin hostname")
    port = parts.port
    if port == 0 or parts.netloc.endswith(":"):
        raise ValueError("Invalid public origin port")
    host = hostname if port in (None, 443) else f"{hostname}:{port}"
    settings.allowed_hosts.append(host)
    settings.allowed_origins.append("https://" + host)


def buyer_app(
    accounts_path, tools, public_origin, registration=None, supplier_app=None
):
    root = Path(accounts_path).resolve().parent
    accounts = json.loads(Path(accounts_path).read_text())
    buyers = {}
    for row in accounts:
        digest = row["token_sha256"]
        name = row["buyer"]
        limit = row.get("order_limit", 0)
        if (
            not re.fullmatch("[0-9a-f]{64}", digest)
            or digest in buyers
            or not re.fullmatch("[A-Za-z0-9_-]{1,64}", name)
            or type(limit) is not int
            or limit < 0
        ):
            raise ValueError("Invalid buyer account")
        if registration and re.fullmatch("research-[a-f0-9]{40}", name, re.IGNORECASE):
            raise ValueError("The research-<40 hex> account namespace is reserved")
        buyers[digest] = (str(root / (name + ".sqlite")), limit)
    if len({str(Path(db).resolve()).casefold() for db, _ in buyers.values()}) != len(
        buyers
    ):
        raise ValueError("Each buyer must have a separate database")
    api = FastMCP("toorus", stateless_http=True, json_response=True)
    configure_public_origin(api.settings.transport_security, public_origin)
    transport = TransportSecurityMiddleware(api.settings.transport_security)
    for tool in tools:
        api.tool()(tool)
    inner = api.streamable_http_app()

    async def app(scope, receive, send):
        if scope["type"] == "lifespan":
            return await inner(scope, receive, send)
        # Only the portal shell is public. Its calls use the existing buyer-authenticated MCP endpoint.
        portal_assets = {
            "/pay": ("wallet.html", "text/html"),
            "/wallet.js": ("wallet.js", "text/javascript"),
            "/wallet.css": ("wallet.css", "text/css"),
        }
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
            return await Response(
                b"" if scope["method"] == "HEAD" else data,
                media_type=mime,
                headers=headers,
            )(scope, receive, send)
        if registration and scope["type"] == "http" and scope.get("path") == "/stripe/webhook":
            from funding_events import webhook
            request = Request(scope, receive)
            invalid = await transport.validate_request(request, is_post=True)
            if invalid:
                return await invalid(scope, receive, send)
            return await webhook(scope, receive, send)
        if (
            supplier_app
            and scope["type"] == "http"
            and scope.get("path", "").startswith("/supplier/")
        ):
            request = Request(scope, receive)
            invalid = await transport.validate_request(
                request, is_post=request.method == "POST"
            )
            if invalid:
                return await invalid(scope, receive, send)
            return await supplier_app(scope, receive, send)
        if (
            registration
            and scope.get("path") == "/accounts"
            and scope["type"] == "http"
        ):
            return await registration.respond(scope, receive, send, transport, buyers)
        header = dict(scope.get("headers", [])).get(b"authorization", b"")
        scheme, _, secret = header.partition(b" ")
        identity = None
        if scheme.lower() == b"bearer" and secret:
            digest = hashlib.sha256(secret).hexdigest()
            identity = buyers.get(digest)
            if identity is None and registration:
                identity = await run_in_threadpool(registration.lookup, digest)
        if identity is None:
            return await Response(
                status_code=401, headers={"WWW-Authenticate": "Bearer"}
            )(scope, receive, send)
        token = buyer_account.set(identity)
        try:
            await inner(scope, receive, send)
        finally:
            buyer_account.reset(token)

    return app
