"""HTTP response policy for browser portals and the public catalog."""

from starlette.datastructures import Headers, MutableHeaders

PORTAL_CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
    "img-src 'self'; base-uri 'none'; form-action 'none'; object-src 'none'; "
    "frame-ancestors 'none'"
)


class BrowserPolicy:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope["path"]
        headers = Headers(scope=scope)
        public_catalog = (
            (path == "/catalog/search" or path.startswith("/catalog/"))
            and scope["method"] in {"GET", "HEAD"}
            and "authorization" not in headers
            and "x-toorus-token" not in headers
        )

        async def add_headers(message):
            if message["type"] == "http.response.start":
                response = MutableHeaders(scope=message)
                response["X-Content-Type-Options"] = "nosniff"
                response["Referrer-Policy"] = "no-referrer"
                if response.get("content-type", "").startswith("text/html"):
                    response["Content-Security-Policy"] = PORTAL_CSP
                    response["X-Frame-Options"] = "DENY"
                    response["Cache-Control"] = "no-store"
                if public_catalog:
                    response["Access-Control-Allow-Origin"] = "*"
            await send(message)

        await self.app(scope, receive, add_headers)
