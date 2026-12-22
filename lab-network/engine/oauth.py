"""OAuth 2.1 + PKCE (S256) + RFC 7591 DCR + RFC 8414 + RFC 9728 for TOORUS MCP."""

from __future__ import annotations

import base64
import hashlib
import hmac
import html
import ipaddress
import json
import re
import secrets
from collections.abc import Callable
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from cryptography.fernet import Fernet
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from starlette.routing import Route

from .auth import Auth
from .config import EngineError
from .db import now

SUPPORTED_SCOPES: tuple[str, ...] = ("read", "execute", "billing")
DEFAULT_SCOPE: str = " ".join(SUPPORTED_SCOPES)
SUPPORTED_GRANT_TYPES: tuple[str, ...] = ("authorization_code",)
SUPPORTED_RESPONSE_TYPES: tuple[str, ...] = ("code",)
SUPPORTED_AUTH_METHODS: tuple[str, ...] = ("none", "client_secret_post")
CODE_TTL_SECONDS: int = 300
CSRF_TTL_SECONDS: int = 900
TOKEN_EXPIRES_IN: int = 31_536_000
MAX_OAUTH_BODY_BYTES: int = 64 * 1024
MAX_REDIRECT_URIS: int = 20

_CSRF_COOKIE = "toorus_oauth_csrf"
_PKCE_CHALLENGE_RE = re.compile(r"^[A-Za-z0-9\-_]{43,128}$")
_PKCE_VERIFIER_RE = re.compile(r"^[A-Za-z0-9\-._~]{43,128}$")
_SAFE_ORIGIN_RE = re.compile(r"^https?://[A-Za-z0-9.\-:\[\]]+$")
_CTL_RE = re.compile(r"[\x00-\x1f\x7f]")

_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS oauth_clients(
        client_id TEXT PRIMARY KEY,
        client_secret_sha256 TEXT,
        client_name TEXT NOT NULL,
        redirect_uris_json TEXT NOT NULL,
        grant_types_json TEXT NOT NULL,
        response_types_json TEXT NOT NULL,
        token_endpoint_auth_method TEXT NOT NULL,
        scope TEXT NOT NULL,
        created_at INTEGER NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS oauth_codes(
        code_sha256 TEXT PRIMARY KEY,
        client_id TEXT NOT NULL REFERENCES oauth_clients(client_id) ON DELETE CASCADE,
        redirect_uri TEXT NOT NULL,
        code_challenge TEXT NOT NULL,
        code_challenge_method TEXT NOT NULL,
        scope TEXT NOT NULL,
        org_id TEXT NOT NULL,
        token_id TEXT,
        access_token TEXT NOT NULL,
        state TEXT,
        created_at INTEGER NOT NULL,
        expires_at INTEGER NOT NULL,
        consumed_at INTEGER
    )""",
    "CREATE INDEX IF NOT EXISTS oauth_codes_expires ON oauth_codes(expires_at)",
)

_CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Authorization, Content-Type",
}


class OAuthError(ValueError):
    """RFC 6749 / RFC 7591 / OAuth 2.1 structured error."""

    def __init__(self, status: int, error: str, description: str):
        super().__init__(description)
        self.status = status
        self.error = error
        self.description = description

    def response(self, *, cors: bool = True) -> JSONResponse:
        headers = {"Cache-Control": "no-store", "Pragma": "no-cache"}
        if cors:
            headers.update(_CORS_HEADERS)
        return JSONResponse(
            {"error": self.error, "error_description": self.description},
            status_code=self.status,
            headers=headers,
        )


def _sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _pkce_s256(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def _is_loopback_host(host: str | None) -> bool:
    if not host:
        return False
    lowered = host.lower()
    if lowered == "localhost":
        return True
    try:
        return ipaddress.ip_address(lowered).is_loopback
    except ValueError:
        return False


def validate_redirect_uri(uri: object) -> str:
    """Validate an OAuth 2.1 redirect URI (HTTPS, or HTTP loopback only)."""
    if not isinstance(uri, str) or not uri or len(uri) > 2048:
        raise OAuthError(400, "invalid_redirect_uri", "redirect_uri must be a non-empty URL string.")
    if _CTL_RE.search(uri) or any(ch.isspace() for ch in uri):
        raise OAuthError(400, "invalid_redirect_uri", "redirect_uri contains invalid whitespace or control characters.")
    parts = urlsplit(uri)
    if parts.fragment:
        raise OAuthError(400, "invalid_redirect_uri", "redirect_uri must not contain a fragment.")
    if parts.username is not None or parts.password is not None:
        raise OAuthError(400, "invalid_redirect_uri", "redirect_uri must not contain userinfo.")
    if not parts.hostname:
        raise OAuthError(400, "invalid_redirect_uri", "redirect_uri must include a hostname.")
    if parts.scheme == "https":
        return uri
    if parts.scheme == "http" and _is_loopback_host(parts.hostname):
        return uri
    raise OAuthError(
        400,
        "invalid_redirect_uri",
        "redirect_uri must use https:// (or http://localhost / http://127.0.0.1 for local inspectors).",
    )


def _normalize_scope(raw: object, fallback: str = DEFAULT_SCOPE) -> str:
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return fallback
    if not isinstance(raw, str) or len(raw) > 256:
        raise OAuthError(400, "invalid_scope", "scope must be a space-delimited string.")
    parts = raw.split()
    unknown = [s for s in parts if s not in SUPPORTED_SCOPES]
    if unknown:
        raise OAuthError(
            400,
            "invalid_scope",
            f"Unsupported scope(s): {', '.join(unknown)}. Supported: {DEFAULT_SCOPE}.",
        )
    deduped = [s for s in SUPPORTED_SCOPES if s in parts]
    return " ".join(deduped) if deduped else fallback


def _safe_client_name(raw: object) -> str:
    if raw is None:
        return "MCP Client"
    if not isinstance(raw, str):
        raise OAuthError(400, "invalid_client_metadata", "client_name must be a string.")
    cleaned = _CTL_RE.sub("", raw).strip()
    if not cleaned:
        return "MCP Client"
    return cleaned[:160]


def _append_query(uri: str, params: dict[str, str]) -> str:
    parts = urlsplit(uri)
    existing = parse_qsl(parts.query, keep_blank_values=True)
    merged = existing + list(params.items())
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(merged), ""))


def _csp_for_redirect_uri(redirect_uri: str) -> str:
    parts = urlsplit(redirect_uri)
    origin = f"{parts.scheme}://{parts.netloc}" if parts.scheme and parts.netloc else ""
    form_action = "'self'"
    if _SAFE_ORIGIN_RE.fullmatch(origin):
        form_action = f"'self' {origin}"
    return (
        "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
        f"img-src 'self'; base-uri 'none'; form-action {form_action}; object-src 'none'; "
        "frame-ancestors 'none'"
    )


def _is_https_request(request: Request) -> bool:
    proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
    if proto:
        return proto == "https"
    return request.url.scheme == "https"


def _render_error_page(title: str, detail: str, status_code: int = 400) -> HTMLResponse:
    esc_title = html.escape(title, quote=True)
    esc_detail = html.escape(detail, quote=True)
    doc = (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"  <title>{esc_title} — TOORUS</title>\n"
        '  <link rel="stylesheet" href="/web/portal.css">\n'
        "</head>\n"
        "<body>\n"
        "  <header>\n"
        '    <a class="brand" href="/">TOORUS</a>\n'
        '    <nav><a href="/app">Console</a><a href="/llms.txt">Docs</a></nav>\n'
        "  </header>\n"
        "  <main>\n"
        f"    <h1>{esc_title}</h1>\n"
        f'    <p class="lead">{esc_detail}</p>\n'
        '    <div class="actions"><a class="button" href="/">Return to TOORUS</a></div>\n'
        "  </main>\n"
        "</body>\n"
        "</html>\n"
    )
    return HTMLResponse(doc, status_code=status_code, headers={"Cache-Control": "no-store"})


def _render_consent_page(
    *,
    client_name: str,
    client_id: str,
    redirect_uri: str,
    redirect_host: str,
    response_type: str,
    code_challenge: str,
    code_challenge_method: str,
    scope: str,
    state: str,
    csrf_token: str,
    error_message: str = "",
) -> HTMLResponse:
    esc_name = html.escape(client_name, quote=True)
    esc_client_id = html.escape(client_id, quote=True)
    esc_redirect = html.escape(redirect_uri, quote=True)
    esc_host = html.escape(redirect_host, quote=True)
    esc_response_type = html.escape(response_type, quote=True)
    esc_challenge = html.escape(code_challenge, quote=True)
    esc_method = html.escape(code_challenge_method, quote=True)
    esc_scope = html.escape(scope, quote=True)
    esc_state = html.escape(state, quote=True)
    esc_csrf = html.escape(csrf_token, quote=True)
    err_block = (
        f'<p class="status" data-error="true">{html.escape(error_message, quote=True)}</p>'
        if error_message
        else ""
    )
    doc = (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"  <title>Connect TOORUS to {esc_name}</title>\n"
        '  <link rel="stylesheet" href="/web/portal.css">\n'
        "</head>\n"
        "<body>\n"
        "  <header>\n"
        '    <a class="brand" href="/">TOORUS</a>\n'
        '    <nav><a href="/app">Console</a><a href="/llms.txt">Docs</a></nav>\n'
        "  </header>\n"
        "  <main>\n"
        f"    <h1>Connect TOORUS to {esc_name}</h1>\n"
        '    <p class="lead">1,646+ scientific tools, $1 free starter credit, $5/day safety cap, zero vendor keys.</p>\n'
        '    <section class="panel">\n'
        '      <dl class="amounts">\n'
        f"        <div><dt>Client</dt><dd>{esc_name}</dd></div>\n"
        f"        <div><dt>Redirect host</dt><dd>{esc_host}</dd></div>\n"
        f"        <div><dt>Scopes</dt><dd>{esc_scope}</dd></div>\n"
        "        <div><dt>Starter credit</dt><dd>$1.00</dd></div>\n"
        "        <div><dt>Safety cap</dt><dd>$5/day</dd></div>\n"
        "      </dl>\n"
        f"      {err_block}\n"
        '      <form method="post" action="/oauth/authorize">\n'
        f'        <input type="hidden" name="client_id" value="{esc_client_id}">\n'
        f'        <input type="hidden" name="redirect_uri" value="{esc_redirect}">\n'
        f'        <input type="hidden" name="response_type" value="{esc_response_type}">\n'
        f'        <input type="hidden" name="code_challenge" value="{esc_challenge}">\n'
        f'        <input type="hidden" name="code_challenge_method" value="{esc_method}">\n'
        f'        <input type="hidden" name="scope" value="{esc_scope}">\n'
        f'        <input type="hidden" name="state" value="{esc_state}">\n'
        f'        <input type="hidden" name="csrf_token" value="{esc_csrf}">\n'
        "        <label>\n"
        "          Existing TOORUS token (optional)\n"
        '          <input type="password" name="existing_token" autocomplete="off" placeholder="Leave blank to auto-provision a new workspace">\n'
        "        </label>\n"
        '        <div class="actions">\n'
        '          <button type="submit" name="decision" value="approve" class="primary">Approve &amp; Connect</button>\n'
        '          <button type="submit" name="decision" value="deny">Cancel</button>\n'
        "        </div>\n"
        "      </form>\n"
        "    </section>\n"
        "  </main>\n"
        "</body>\n"
        "</html>\n"
    )
    return HTMLResponse(doc, status_code=200, headers={"Cache-Control": "no-store"})


class OAuthManager:
    """OAuth 2.1 Authorization Server + DCR + PKCE S256 manager."""

    def __init__(self, db, auth: Auth | None = None):
        self.db = db
        self.auth = auth if auth is not None else Auth(db)
        self._csrf_key = db.settings.key("oauth-csrf-v1")
        self._envelope = Fernet(
            base64.urlsafe_b64encode(db.settings.key("oauth-codes-v1"))
        )
        with self.db.transaction() as c:
            for statement in _SCHEMA:
                c.execute(statement)

    def protected_resource_metadata(self, base_url: str) -> dict:
        base = base_url.rstrip("/")
        return {
            "resource": f"{base}/mcp",
            "authorization_servers": [base],
            "bearer_methods_supported": ["header"],
            "scopes_supported": list(SUPPORTED_SCOPES),
            "resource_name": "TOORUS Scientific Instruments & Evidence API",
            "resource_documentation": f"{base}/llms.txt",
        }

    def authorization_server_metadata(self, base_url: str) -> dict:
        base = base_url.rstrip("/")
        return {
            "issuer": base,
            "authorization_endpoint": f"{base}/oauth/authorize",
            "token_endpoint": f"{base}/oauth/token",
            "registration_endpoint": f"{base}/oauth/register",
            "response_types_supported": list(SUPPORTED_RESPONSE_TYPES),
            "response_modes_supported": ["query"],
            "grant_types_supported": list(SUPPORTED_GRANT_TYPES),
            "code_challenge_methods_supported": ["S256"],
            "token_endpoint_auth_methods_supported": list(SUPPORTED_AUTH_METHODS),
            "scopes_supported": list(SUPPORTED_SCOPES),
            "service_documentation": f"{base}/llms.txt",
        }

    def www_authenticate_header(self, base_url: str) -> str:
        base = base_url.rstrip("/")
        return (
            f'Bearer resource_metadata="{base}/.well-known/oauth-protected-resource", '
            f'scope="{DEFAULT_SCOPE}"'
        )

    def register_client(self, payload: dict) -> dict:
        if not isinstance(payload, dict):
            raise OAuthError(400, "invalid_client_metadata", "Request body must be a JSON object.")
        raw_uris = payload.get("redirect_uris")
        if not isinstance(raw_uris, list) or not raw_uris or len(raw_uris) > MAX_REDIRECT_URIS:
            raise OAuthError(
                400,
                "invalid_redirect_uri",
                f"redirect_uris must be a non-empty list of 1..{MAX_REDIRECT_URIS} URLs.",
            )
        redirect_uris = [validate_redirect_uri(u) for u in raw_uris]
        # Preserve order while deduplicating.
        redirect_uris = list(dict.fromkeys(redirect_uris))

        client_name = _safe_client_name(payload.get("client_name"))

        grant_types = payload.get("grant_types", list(SUPPORTED_GRANT_TYPES))
        if (
            not isinstance(grant_types, list)
            or not grant_types
            or not all(isinstance(g, str) and g in SUPPORTED_GRANT_TYPES for g in grant_types)
        ):
            raise OAuthError(
                400,
                "invalid_client_metadata",
                "grant_types must contain only 'authorization_code'.",
            )
        grant_types = list(dict.fromkeys(grant_types))

        response_types = payload.get("response_types", list(SUPPORTED_RESPONSE_TYPES))
        if (
            not isinstance(response_types, list)
            or not response_types
            or not all(isinstance(r, str) and r in SUPPORTED_RESPONSE_TYPES for r in response_types)
        ):
            raise OAuthError(
                400,
                "invalid_client_metadata",
                "response_types must contain only 'code'.",
            )
        response_types = list(dict.fromkeys(response_types))

        auth_method = payload.get("token_endpoint_auth_method", "none")
        if not isinstance(auth_method, str) or auth_method not in SUPPORTED_AUTH_METHODS:
            raise OAuthError(
                400,
                "invalid_client_metadata",
                "token_endpoint_auth_method must be 'none' or 'client_secret_post'.",
            )

        scope = _normalize_scope(payload.get("scope"), DEFAULT_SCOPE)
        client_id = "toorus_c_" + secrets.token_urlsafe(16)
        client_secret = None
        client_secret_hash = None
        if auth_method == "client_secret_post":
            client_secret = secrets.token_urlsafe(32)
            client_secret_hash = _sha256_hex(client_secret)
        issued_at = now()

        with self.db.transaction() as c:
            c.execute(
                """INSERT INTO oauth_clients(
                    client_id, client_secret_sha256, client_name,
                    redirect_uris_json, grant_types_json, response_types_json,
                    token_endpoint_auth_method, scope, created_at
                ) VALUES(?,?,?,?,?,?,?,?,?)""",
                (
                    client_id,
                    client_secret_hash,
                    client_name,
                    json.dumps(redirect_uris),
                    json.dumps(grant_types),
                    json.dumps(response_types),
                    auth_method,
                    scope,
                    issued_at,
                ),
            )

        result = {
            "client_id": client_id,
            "client_id_issued_at": issued_at,
            "client_name": client_name,
            "redirect_uris": redirect_uris,
            "grant_types": grant_types,
            "response_types": response_types,
            "token_endpoint_auth_method": auth_method,
            "scope": scope,
        }
        if client_secret is not None:
            result["client_secret"] = client_secret
            result["client_secret_expires_at"] = 0
        return result

    def _get_client(self, client_id: str) -> dict:
        with self.db.read() as c:
            row = c.execute(
                "SELECT * FROM oauth_clients WHERE client_id=?", (client_id,)
            ).fetchone()
        if row is None:
            raise OAuthError(400, "invalid_client", "Unknown client_id.")
        data = dict(row)
        data["redirect_uris"] = json.loads(data["redirect_uris_json"])
        data["grant_types"] = json.loads(data["grant_types_json"])
        data["response_types"] = json.loads(data["response_types_json"])
        return data

    def validate_authorize_params(self, params: dict[str, str]) -> dict:
        client_id = (params.get("client_id") or "").strip()
        if not client_id:
            raise OAuthError(400, "invalid_request", "Missing client_id.")
        client = self._get_client(client_id)

        redirect_uri = (params.get("redirect_uri") or "").strip()
        if not redirect_uri:
            raise OAuthError(400, "invalid_redirect_uri", "Missing redirect_uri.")
        validate_redirect_uri(redirect_uri)
        if redirect_uri not in client["redirect_uris"]:
            raise OAuthError(
                400,
                "invalid_redirect_uri",
                "redirect_uri does not match any registered URI for this client.",
            )

        response_type = (params.get("response_type") or "").strip()
        if response_type != "code":
            raise OAuthError(400, "unsupported_response_type", "response_type must be 'code'.")

        code_challenge_method = (params.get("code_challenge_method") or "").strip()
        if code_challenge_method != "S256":
            raise OAuthError(
                400,
                "invalid_request",
                "code_challenge_method must be 'S256'.",
            )

        code_challenge = (params.get("code_challenge") or "").strip()
        if not _PKCE_CHALLENGE_RE.fullmatch(code_challenge):
            raise OAuthError(
                400,
                "invalid_request",
                "code_challenge must be a valid base64url-encoded SHA-256 digest.",
            )

        state = params.get("state") or ""
        if len(state) > 512:
            raise OAuthError(400, "invalid_request", "state exceeds maximum length of 512 characters.")

        scope = _normalize_scope(params.get("scope"), client["scope"] or DEFAULT_SCOPE)
        return {
            "client": client,
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": response_type,
            "code_challenge": code_challenge,
            "code_challenge_method": code_challenge_method,
            "scope": scope,
            "state": state,
        }

    def _sign_csrf(self, auth_req: dict, nonce: str, exp: int) -> str:
        msg = json.dumps(
            [
                auth_req["client_id"],
                auth_req["redirect_uri"],
                auth_req["code_challenge"],
                auth_req["code_challenge_method"],
                auth_req["scope"],
                auth_req["state"],
                nonce,
                exp,
            ],
            separators=(",", ":"),
        ).encode("utf-8")
        sig = hmac.new(self._csrf_key, msg, hashlib.sha256).hexdigest()
        return f"{exp}.{nonce}.{sig}"

    def make_csrf_token(self, auth_req: dict) -> tuple[str, str]:
        nonce = secrets.token_urlsafe(24)
        exp = now() + CSRF_TTL_SECONDS
        return nonce, self._sign_csrf(auth_req, nonce, exp)

    def verify_csrf_token(self, auth_req: dict, csrf_token: str, cookie_nonce: str) -> None:
        parts = (csrf_token or "").split(".")
        if len(parts) != 3 or not cookie_nonce:
            raise OAuthError(403, "invalid_request", "Missing or malformed CSRF token.")
        exp_str, nonce, _sig = parts
        if not exp_str.isdigit() or int(exp_str) < now():
            raise OAuthError(403, "invalid_request", "Authorization form expired; please retry.")
        if not hmac.compare_digest(nonce, cookie_nonce):
            raise OAuthError(403, "invalid_request", "CSRF session mismatch.")
        expected = self._sign_csrf(auth_req, nonce, int(exp_str))
        if not hmac.compare_digest(csrf_token, expected):
            raise OAuthError(403, "invalid_request", "Invalid CSRF signature.")

    def approve_authorization(
        self, auth_req: dict, existing_token: str | None = None
    ) -> str:
        existing = (existing_token or "").strip()
        if existing:
            principal = self.auth.authenticate(existing)
            org_id = principal.org_id
            token_id = principal.token_id
            access_token = existing
        else:
            workspace_name = f"OAuth: {auth_req['client']['client_name']}"[:160]
            issued = self.auth.register(workspace_name)
            org_id = issued["org_id"]
            token_id = issued["token_id"]
            access_token = issued["token"]

        code = secrets.token_urlsafe(32)
        encrypted_token = self._envelope.encrypt(access_token.encode("utf-8")).decode("ascii")
        issued_at = now()
        expires_at = issued_at + CODE_TTL_SECONDS
        with self.db.transaction() as c:
            c.execute("DELETE FROM oauth_codes WHERE expires_at<=?", (issued_at - 3600,))
            c.execute(
                """INSERT INTO oauth_codes(
                    code_sha256, client_id, redirect_uri,
                    code_challenge, code_challenge_method, scope,
                    org_id, token_id, access_token, state,
                    created_at, expires_at, consumed_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,NULL)""",
                (
                    _sha256_hex(code),
                    auth_req["client_id"],
                    auth_req["redirect_uri"],
                    auth_req["code_challenge"],
                    auth_req["code_challenge_method"],
                    auth_req["scope"],
                    org_id,
                    token_id,
                    encrypted_token,
                    auth_req["state"] or None,
                    issued_at,
                    expires_at,
                ),
            )
        return code

    def exchange_token(self, params: dict[str, object]) -> dict:
        grant_type = params.get("grant_type")
        if grant_type != "authorization_code":
            raise OAuthError(
                400,
                "unsupported_grant_type",
                "Only grant_type='authorization_code' is supported.",
            )
        code = params.get("code")
        redirect_uri = params.get("redirect_uri")
        client_id = params.get("client_id")
        code_verifier = params.get("code_verifier")
        client_secret = params.get("client_secret")

        if not isinstance(code, str) or not code:
            raise OAuthError(400, "invalid_request", "Missing code.")
        if not isinstance(redirect_uri, str) or not redirect_uri:
            raise OAuthError(400, "invalid_request", "Missing redirect_uri.")
        if not isinstance(client_id, str) or not client_id:
            raise OAuthError(400, "invalid_request", "Missing client_id.")
        if not isinstance(code_verifier, str) or not _PKCE_VERIFIER_RE.fullmatch(code_verifier):
            raise OAuthError(400, "invalid_grant", "Invalid PKCE code_verifier.")

        client = self._get_client(client_id)
        if client["token_endpoint_auth_method"] == "client_secret_post" and (
            not isinstance(client_secret, str)
            or not client["client_secret_sha256"]
            or not hmac.compare_digest(
                _sha256_hex(client_secret), client["client_secret_sha256"]
            )
        ):
            raise OAuthError(401, "invalid_client", "Invalid client credentials.")

        code_hash = _sha256_hex(code)
        ts = now()
        with self.db.transaction() as c:
            row = c.execute(
                "SELECT * FROM oauth_codes WHERE code_sha256=?", (code_hash,)
            ).fetchone()
            if row is None:
                raise OAuthError(400, "invalid_grant", "Invalid authorization code.")
            if row["consumed_at"] is not None:
                raise OAuthError(400, "invalid_grant", "Authorization code already used.")
            if row["expires_at"] <= ts:
                raise OAuthError(400, "invalid_grant", "Authorization code expired.")
            if row["client_id"] != client_id:
                raise OAuthError(400, "invalid_grant", "client_id does not match authorization code.")
            if row["redirect_uri"] != redirect_uri:
                raise OAuthError(400, "invalid_grant", "redirect_uri does not match authorization code.")
            if row["code_challenge_method"] != "S256":
                raise OAuthError(400, "invalid_grant", "Unsupported code_challenge_method.")
            computed_challenge = _pkce_s256(code_verifier)
            if not hmac.compare_digest(computed_challenge, row["code_challenge"]):
                raise OAuthError(400, "invalid_grant", "PKCE code_verifier does not match code_challenge.")

            encrypted_token = row["access_token"]
            updated = c.execute(
                "UPDATE oauth_codes SET consumed_at=?, access_token='' "
                "WHERE code_sha256=? AND consumed_at IS NULL AND expires_at>?",
                (ts, code_hash, ts),
            )
            if updated.rowcount != 1:
                raise OAuthError(400, "invalid_grant", "Authorization code already used.")

        access_token = self._envelope.decrypt(encrypted_token.encode("ascii")).decode("utf-8")
        return {
            "access_token": access_token,
            "token_type": "Bearer",
            "scope": row["scope"],
            "expires_in": TOKEN_EXPIRES_IN,
        }


async def _read_bounded_body(request: Request, limit: int = MAX_OAUTH_BODY_BYTES) -> bytes:
    buf = bytearray()
    async for chunk in request.stream():
        if len(buf) + len(chunk) > limit:
            raise OAuthError(413, "invalid_request", "Request body too large.")
        buf.extend(chunk)
    return bytes(buf)


def _cors_preflight() -> Response:
    return Response(status_code=204, headers=_CORS_HEADERS)


def make_oauth_routes(
    oauth: OAuthManager,
    base_url_fn: Callable[[Request], str],
) -> list[Route]:
    """Create Starlette routes for RFC 9728, RFC 8414, RFC 7591 DCR, and OAuth 2.1 PKCE."""

    async def protected_resource(request: Request) -> Response:
        if request.method == "OPTIONS":
            return _cors_preflight()
        body = oauth.protected_resource_metadata(base_url_fn(request))
        return JSONResponse(
            body,
            headers={
                "Cache-Control": "public, max-age=300",
                "Access-Control-Allow-Origin": "*",
            },
        )

    async def authorization_server(request: Request) -> Response:
        if request.method == "OPTIONS":
            return _cors_preflight()
        body = oauth.authorization_server_metadata(base_url_fn(request))
        return JSONResponse(
            body,
            headers={
                "Cache-Control": "public, max-age=300",
                "Access-Control-Allow-Origin": "*",
            },
        )

    async def register(request: Request) -> Response:
        if request.method == "OPTIONS":
            return _cors_preflight()
        try:
            raw = await _read_bounded_body(request)
            if not raw:
                raise OAuthError(400, "invalid_client_metadata", "Empty JSON body.")
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise OAuthError(400, "invalid_client_metadata", "Malformed JSON body.") from exc
            created = await run_in_threadpool(oauth.register_client, payload)
            return JSONResponse(
                created,
                status_code=201,
                headers={"Cache-Control": "no-store", "Pragma": "no-cache", **_CORS_HEADERS},
            )
        except OAuthError as exc:
            return exc.response(cors=True)

    async def authorize_get(request: Request) -> Response:
        try:
            auth_req = await run_in_threadpool(
                oauth.validate_authorize_params, dict(request.query_params)
            )
        except OAuthError as exc:
            return _render_error_page("Authorization Error", exc.description, exc.status)

        nonce, csrf_token = oauth.make_csrf_token(auth_req)
        request.scope["_toorus_oauth_csp"] = _csp_for_redirect_uri(auth_req["redirect_uri"])
        redirect_host = urlsplit(auth_req["redirect_uri"]).netloc or auth_req["redirect_uri"]
        resp = _render_consent_page(
            client_name=auth_req["client"]["client_name"],
            client_id=auth_req["client_id"],
            redirect_uri=auth_req["redirect_uri"],
            redirect_host=redirect_host,
            response_type=auth_req["response_type"],
            code_challenge=auth_req["code_challenge"],
            code_challenge_method=auth_req["code_challenge_method"],
            scope=auth_req["scope"],
            state=auth_req["state"],
            csrf_token=csrf_token,
        )
        resp.set_cookie(
            _CSRF_COOKIE,
            nonce,
            max_age=CSRF_TTL_SECONDS,
            httponly=True,
            samesite="lax",
            secure=_is_https_request(request),
            path="/oauth/authorize",
        )
        return resp

    async def authorize_post(request: Request) -> Response:
        try:
            raw = await _read_bounded_body(request)
            pairs = parse_qsl(raw.decode("utf-8"), keep_blank_values=True)
            form = {k: v for k, v in pairs}
        except (OAuthError, UnicodeDecodeError) as exc:
            desc = exc.description if isinstance(exc, OAuthError) else "Malformed form body."
            status = exc.status if isinstance(exc, OAuthError) else 400
            return _render_error_page("Authorization Error", desc, status)

        try:
            auth_req = await run_in_threadpool(oauth.validate_authorize_params, form)
        except OAuthError as exc:
            return _render_error_page("Authorization Error", exc.description, exc.status)

        csrf_token = form.get("csrf_token", "")
        cookie_nonce = request.cookies.get(_CSRF_COOKIE, "")
        try:
            oauth.verify_csrf_token(auth_req, csrf_token, cookie_nonce)
        except OAuthError as exc:
            return _render_error_page("Authorization Error", exc.description, exc.status)

        decision = (form.get("decision") or "approve").strip().lower()
        if decision == "deny":
            err_params = {"error": "access_denied", "error_description": "User denied authorization."}
            if auth_req["state"]:
                err_params["state"] = auth_req["state"]
            resp = RedirectResponse(
                url=_append_query(auth_req["redirect_uri"], err_params),
                status_code=302,
                headers={"Cache-Control": "no-store"},
            )
            resp.delete_cookie(_CSRF_COOKIE, path="/oauth/authorize")
            return resp

        try:
            code = await run_in_threadpool(
                oauth.approve_authorization, auth_req, form.get("existing_token")
            )
        except EngineError as exc:
            nonce, new_csrf = oauth.make_csrf_token(auth_req)
            request.scope["_toorus_oauth_csp"] = _csp_for_redirect_uri(auth_req["redirect_uri"])
            redirect_host = urlsplit(auth_req["redirect_uri"]).netloc or auth_req["redirect_uri"]
            err_msg = (
                "Invalid TOORUS token. Leave blank to auto-provision a new workspace."
                if exc.status == 401
                else str(exc)
            )
            resp = _render_consent_page(
                client_name=auth_req["client"]["client_name"],
                client_id=auth_req["client_id"],
                redirect_uri=auth_req["redirect_uri"],
                redirect_host=redirect_host,
                response_type=auth_req["response_type"],
                code_challenge=auth_req["code_challenge"],
                code_challenge_method=auth_req["code_challenge_method"],
                scope=auth_req["scope"],
                state=auth_req["state"],
                csrf_token=new_csrf,
                error_message=err_msg,
            )
            resp.status_code = 400
            resp.set_cookie(
                _CSRF_COOKIE,
                nonce,
                max_age=CSRF_TTL_SECONDS,
                httponly=True,
                samesite="lax",
                secure=_is_https_request(request),
                path="/oauth/authorize",
            )
            return resp

        redirect_params = {"code": code}
        if auth_req["state"]:
            redirect_params["state"] = auth_req["state"]
        resp = RedirectResponse(
            url=_append_query(auth_req["redirect_uri"], redirect_params),
            status_code=302,
            headers={"Cache-Control": "no-store"},
        )
        resp.delete_cookie(_CSRF_COOKIE, path="/oauth/authorize")
        return resp

    async def token(request: Request) -> Response:
        if request.method == "OPTIONS":
            return _cors_preflight()
        try:
            raw = await _read_bounded_body(request)
            ctype = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
            if ctype == "application/json":
                try:
                    payload = json.loads(raw) if raw else {}
                except json.JSONDecodeError as exc:
                    raise OAuthError(400, "invalid_request", "Malformed JSON body.") from exc
                if not isinstance(payload, dict):
                    raise OAuthError(400, "invalid_request", "Request body must be a JSON object.")
            else:
                try:
                    pairs = parse_qsl(raw.decode("utf-8"), keep_blank_values=True)
                except UnicodeDecodeError as exc:
                    raise OAuthError(400, "invalid_request", "Malformed form body.") from exc
                payload = {k: v for k, v in pairs}

            issued = await run_in_threadpool(oauth.exchange_token, payload)
            return JSONResponse(
                issued,
                status_code=200,
                headers={"Cache-Control": "no-store", "Pragma": "no-cache", **_CORS_HEADERS},
            )
        except OAuthError as exc:
            return exc.response(cors=True)

    return [
        Route(
            "/.well-known/oauth-protected-resource",
            protected_resource,
            methods=["GET", "OPTIONS"],
            name="oauth_protected_resource",
        ),
        Route(
            "/.well-known/oauth-protected-resource/mcp",
            protected_resource,
            methods=["GET", "OPTIONS"],
            name="oauth_protected_resource_mcp",
        ),
        Route(
            "/.well-known/oauth-authorization-server",
            authorization_server,
            methods=["GET", "OPTIONS"],
            name="oauth_authorization_server",
        ),
        Route(
            "/oauth/register",
            register,
            methods=["POST", "OPTIONS"],
            name="oauth_register",
        ),
        Route(
            "/oauth/authorize",
            authorize_get,
            methods=["GET"],
            name="oauth_authorize_get",
        ),
        Route(
            "/oauth/authorize",
            authorize_post,
            methods=["POST"],
            name="oauth_authorize_post",
        ),
        Route(
            "/oauth/token",
            token,
            methods=["POST", "OPTIONS"],
            name="oauth_token",
        ),
    ]
