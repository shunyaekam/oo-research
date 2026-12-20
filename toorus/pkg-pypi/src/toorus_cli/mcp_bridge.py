"""Zero-heavy-dep stdio-to-Streamable-HTTP MCP bridge for TOORUS."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Iterator
from urllib.parse import urlsplit, urlunsplit

import httpx

from . import DEFAULT_URL

MCP_ACCEPT = "application/json, text/event-stream"
REQUEST_TIMEOUT = 120.0
REDIRECT_OR_SLASH_STATUSES = frozenset({301, 302, 307, 308, 405})


def normalize_endpoints(raw_url: str | None = None) -> tuple[str, str]:
    """Return (api_base_url, mcp_url) from a base or /mcp URL."""
    value = (raw_url or os.getenv("TOORUS_URL") or DEFAULT_URL).strip()
    parts = urlsplit(value)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        raise ValueError(f"Invalid TOORUS_URL (expected http(s) URL): {value!r}")
    path = parts.path.rstrip("/")
    if path.endswith("/mcp"):
        base_path = path[:-4]
        mcp_path = path
    else:
        base_path = path
        mcp_path = f"{path}/mcp"
    base_url = urlunsplit((parts.scheme, parts.netloc, base_path, "", "")).rstrip("/")
    mcp_url = urlunsplit((parts.scheme, parts.netloc, mcp_path, "", ""))
    return base_url, mcp_url


def _iter_sse_json(text: str) -> Iterator[str]:
    """Yield complete JSON payloads from a text/event-stream response body."""
    data_lines: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.rstrip("\r")
        if not line:
            if data_lines:
                payload = "\n".join(data_lines).strip()
                data_lines.clear()
                if payload and payload != "[DONE]":
                    yield payload
            continue
        if line.startswith("data:"):
            data_lines.append(line[5:].lstrip(" "))
    if data_lines:
        payload = "\n".join(data_lines).strip()
        if payload and payload != "[DONE]":
            yield payload


def _extract_messages(response: httpx.Response) -> list[str]:
    """Return compact single-line JSON-RPC response strings from HTTP response."""
    if response.status_code in {202, 204} or not response.content:
        return []
    ctype = (response.headers.get("content-type") or "").lower()
    if "text/event-stream" in ctype:
        messages: list[str] = []
        for raw in _iter_sse_json(response.text):
            parsed = json.loads(raw)
            messages.append(json.dumps(parsed, ensure_ascii=False, separators=(",", ":")))
        return messages
    parsed = response.json()
    return [json.dumps(parsed, ensure_ascii=False, separators=(",", ":"))]


def _error_response(req_id: object, code: int, message: str) -> str:
    return json.dumps(
        {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": code, "message": message},
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )


class _McpBridge:
    def __init__(
        self,
        raw_url: str | None = None,
        token: str | None = None,
        *,
        client: httpx.Client | None = None,
    ) -> None:
        self.base_url, self.mcp_url = normalize_endpoints(raw_url)
        self.explicit_token = token if token is not None else os.getenv("TOORUS_TOKEN")
        self.token = self.explicit_token or None
        self.session_id: str | None = None
        self._owns_client = client is None
        self.client = client or httpx.Client(
            timeout=REQUEST_TIMEOUT, follow_redirects=False
        )

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def _bootstrap_guest(self) -> str:
        resp = self.client.post(
            f"{self.base_url}/orgs/guest",
            json={},
            headers={"Accept": "application/json"},
            timeout=30.0,
        )
        resp.raise_for_status()
        data = resp.json()
        tok = data.get("token") if isinstance(data, dict) else None
        if not tok or not isinstance(tok, str):
            raise RuntimeError("TOORUS guest bootstrap did not return a bearer token.")
        self.token = tok
        return tok

    def _ensure_token(self) -> str:
        return self.token or self._bootstrap_guest()

    def _post_mcp(self, body: bytes, token: str) -> httpx.Response:
        headers = {
            "Content-Type": "application/json",
            "Accept": MCP_ACCEPT,
            "Authorization": f"Bearer {token}",
        }
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
        resp = self.client.post(self.mcp_url, content=body, headers=headers)
        if resp.status_code in REDIRECT_OR_SLASH_STATUSES:
            alt_url = (
                self.mcp_url.rstrip("/")
                if self.mcp_url.endswith("/")
                else f"{self.mcp_url}/"
            )
            loc = resp.headers.get("location")
            if loc and loc.startswith("http"):
                alt_url = loc
            elif loc and loc.startswith("/"):
                parts = urlsplit(self.mcp_url)
                alt_url = urlunsplit((parts.scheme, parts.netloc, loc, "", ""))
            retry = self.client.post(alt_url, content=body, headers=headers)
            if retry.status_code < 400 or retry.status_code == 401:
                self.mcp_url = alt_url
                return retry
        return resp

    def handle_line(self, line: str) -> list[str]:
        """Forward one JSON-RPC line to TOORUS Streamable HTTP MCP endpoint."""
        try:
            payload = json.loads(line)
        except ValueError as exc:
            return [_error_response(None, -32700, f"Parse error: {exc}")]

        req_id = payload.get("id") if isinstance(payload, dict) else None
        is_notification = isinstance(payload, dict) and "id" not in payload
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode(
            "utf-8"
        )

        try:
            token = self._ensure_token()
            resp = self._post_mcp(body, token)
            if resp.status_code == 401 and not self.explicit_token:
                token = self._bootstrap_guest()
                resp = self._post_mcp(body, token)
            if sid := resp.headers.get("mcp-session-id"):
                self.session_id = sid
            if resp.status_code >= 400:
                if is_notification:
                    return []
                detail = resp.text.strip()[:400] or f"HTTP {resp.status_code}"
                return [_error_response(req_id, -32000, f"Upstream HTTP {resp.status_code}: {detail}")]
            if is_notification:
                return []
            return _extract_messages(resp)
        except (httpx.HTTPError, RuntimeError, ValueError) as exc:
            if is_notification:
                return []
            return [_error_response(req_id, -32000, str(exc))]


def run(raw_url: str | None = None, token: str | None = None) -> int:
    """Run the stdio MCP proxy until EOF on stdin."""
    bridge = _McpBridge(raw_url=raw_url, token=token)
    try:
        for raw_line in sys.stdin:
            line = raw_line.strip()
            if not line:
                continue
            for msg in bridge.handle_line(line):
                sys.stdout.write(msg + "\n")
                sys.stdout.flush()
    except KeyboardInterrupt:
        return 130
    finally:
        bridge.close()
    return 0
