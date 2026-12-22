"""End-to-end tests for OAuth 2.1 + PKCE S256 + RFC 7591 DCR + MCP /mcp (no slash)."""

from __future__ import annotations

import base64
import hashlib
import html
import re
import secrets
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from starlette.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
LAB_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(REPO_ROOT), str(LAB_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from engine.config import Settings
from engine.db import Database, now
from engine.oauth import OAuthManager
from engine.server import create_app


def _make_pkce() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest())
        .rstrip(b"=")
        .decode("ascii")
    )
    return verifier, challenge


def _extract_hidden_inputs(markup: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for tag in re.findall(r"<input\b[^>]*>", markup):
        name_m = re.search(r'name="([^"]+)"', tag)
        val_m = re.search(r'value="([^"]*)"', tag)
        if name_m and 'type="hidden"' in tag:
            out[name_m.group(1)] = html.unescape(val_m.group(1)) if val_m else ""
    return out


@pytest.fixture()
def oauth_env(tmp_path):
    base_url = "https://toorus.shunyaekam.com"
    settings = Settings(
        data_dir=tmp_path,
        public_origin=base_url,
        signup_credit_micro=1_000_000,
    )
    app = create_app(settings, adapters=[])
    with TestClient(app, base_url=base_url) as client:
        yield client, app, base_url


def _register_client(
    client: TestClient,
    *,
    client_name: str = "Claude Connector",
    redirect_uris: list[str] | None = None,
    auth_method: str = "none",
) -> dict:
    resp = client.post(
        "/oauth/register",
        json={
            "client_name": client_name,
            "redirect_uris": redirect_uris
            or ["https://claude.ai/api/mcp/auth_callback"],
            "grant_types": ["authorization_code"],
            "response_types": ["code"],
            "token_endpoint_auth_method": auth_method,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _authorize_and_get_code(
    client: TestClient,
    *,
    client_id: str,
    redirect_uri: str,
    code_challenge: str,
    state: str = "xyz-state-123",
    scope: str = "read execute billing",
    decision: str = "approve",
    existing_token: str = "",
) -> tuple[str, dict[str, list[str]]]:
    get_resp = client.get(
        "/oauth/authorize",
        params={
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "state": state,
            "scope": scope,
        },
    )
    assert get_resp.status_code == 200, get_resp.text
    fields = _extract_hidden_inputs(get_resp.text)
    assert fields["csrf_token"]
    form = {**fields, "decision": decision}
    if existing_token:
        form["existing_token"] = existing_token

    post_resp = client.post(
        "/oauth/authorize",
        data=form,
        follow_redirects=False,
    )
    assert post_resp.status_code == 302, post_resp.text
    location = post_resp.headers["location"]
    parsed = urlsplit(location)
    return location, parse_qs(parsed.query)


def test_oauth_tables_do_not_bump_user_version(tmp_path):
    settings = Settings(data_dir=tmp_path, public_origin="https://toorus.shunyaekam.com")
    db = Database(settings)
    with db.read() as c:
        before = c.execute("PRAGMA user_version").fetchone()[0]
    OAuthManager(db)
    OAuthManager(db)  # idempotent re-init
    with db.read() as c:
        after = c.execute("PRAGMA user_version").fetchone()[0]
        tables = {
            r[0]
            for r in c.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
    assert after == before
    assert {"oauth_clients", "oauth_codes"} <= tables


def test_full_oauth_pkce_dcr_to_mcp_no_trailing_slash(oauth_env):
    client, app, base_url = oauth_env

    # 0. Unauthenticated POST /mcp (NO trailing slash!) must return 401 + RFC 9728 WWW-Authenticate, never 405/307.
    unauth = client.post(
        "/mcp",
        headers={"Accept": "application/json, text/event-stream"},
        json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        follow_redirects=False,
    )
    assert unauth.status_code == 401
    www_auth = unauth.headers.get("www-authenticate", "")
    assert "Bearer " in www_auth
    assert (
        f'resource_metadata="{base_url}/.well-known/oauth-protected-resource"'
        in www_auth
    )

    # 1. RFC 9728 Protected Resource Metadata (both root and /mcp suffix).
    for path in (
        "/.well-known/oauth-protected-resource",
        "/.well-known/oauth-protected-resource/mcp",
    ):
        prm = client.get(path)
        assert prm.status_code == 200
        assert prm.headers.get("access-control-allow-origin") == "*"
        body = prm.json()
        assert body["resource"] == f"{base_url}/mcp"
        assert body["authorization_servers"] == [base_url]
        assert body["bearer_methods_supported"] == ["header"]
        assert body["scopes_supported"] == ["read", "execute", "billing"]

    # 2. RFC 8414 Authorization Server Metadata.
    asm = client.get("/.well-known/oauth-authorization-server")
    assert asm.status_code == 200
    assert asm.headers.get("access-control-allow-origin") == "*"
    meta = asm.json()
    assert meta["issuer"] == base_url
    assert meta["authorization_endpoint"] == f"{base_url}/oauth/authorize"
    assert meta["token_endpoint"] == f"{base_url}/oauth/token"
    assert meta["registration_endpoint"] == f"{base_url}/oauth/register"
    assert meta["response_types_supported"] == ["code"]
    assert meta["grant_types_supported"] == ["authorization_code"]
    assert meta["code_challenge_methods_supported"] == ["S256"]
    assert meta["token_endpoint_auth_methods_supported"] == [
        "none",
        "client_secret_post",
    ]
    assert meta["scopes_supported"] == ["read", "execute", "billing"]

    # 3. RFC 7591 Dynamic Client Registration (also verifies XSS escaping on consent page).
    redirect_uri = "https://claude.ai/api/mcp/auth_callback"
    reg = _register_client(
        client,
        client_name="ChatGPT <script>alert(1)</script>",
        redirect_uris=[redirect_uri],
    )
    assert reg["client_id"].startswith("toorus_c_")
    assert reg["redirect_uris"] == [redirect_uri]
    assert reg["token_endpoint_auth_method"] == "none"
    assert "client_secret" not in reg

    # 4. GET /oauth/authorize renders strict-CSP consent page with portal.css.
    verifier, challenge = _make_pkce()
    state = "state-abc-987"
    consent = client.get(
        "/oauth/authorize",
        params={
            "client_id": reg["client_id"],
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "state": state,
        },
    )
    assert consent.status_code == 200
    assert 'href="/web/portal.css"' in consent.text
    assert "<script" not in consent.text.lower()
    assert "style=" not in consent.text.lower()
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in consent.text
    assert "1,646+ scientific tools" in consent.text
    assert "$1 free starter credit" in consent.text
    assert "$5/day safety cap" in consent.text
    assert "zero vendor keys" in consent.text
    assert "Approve &amp; Connect" in consent.text
    csp = consent.headers.get("content-security-policy", "")
    assert "script-src 'self'" in csp
    assert "style-src 'self'" in csp
    assert "form-action 'self' https://claude.ai" in csp
    assert consent.headers.get("x-frame-options") == "DENY"

    # 5. POST /oauth/authorize issues 302 redirect with single-use code + state.
    fields = _extract_hidden_inputs(consent.text)
    approve = client.post(
        "/oauth/authorize",
        data={**fields, "decision": "approve"},
        follow_redirects=False,
    )
    assert approve.status_code == 302
    loc = urlsplit(approve.headers["location"])
    assert f"{loc.scheme}://{loc.netloc}{loc.path}" == redirect_uri
    qs = parse_qs(loc.query)
    assert qs["state"] == [state]
    code = qs["code"][0]

    # Verify stored access_token is NOT plaintext in SQLite.
    code_hash = hashlib.sha256(code.encode("utf-8")).hexdigest()
    with app.state.db.read() as c:
        stored_row = c.execute(
            "SELECT access_token, consumed_at FROM oauth_codes WHERE code_sha256=?",
            (code_hash,),
        ).fetchone()
    assert stored_row is not None
    assert stored_row["consumed_at"] is None
    assert stored_row["access_token"].startswith("gAAAAA")

    # 6. POST /oauth/token (application/x-www-form-urlencoded).
    tok_resp = client.post(
        "/oauth/token",
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": reg["client_id"],
            "code_verifier": verifier,
        },
    )
    assert tok_resp.status_code == 200, tok_resp.text
    assert tok_resp.headers.get("cache-control") == "no-store"
    tok_body = tok_resp.json()
    access_token = tok_body["access_token"]
    assert tok_body["token_type"] == "Bearer"
    assert tok_body["scope"] == "read execute billing"
    assert tok_body["expires_in"] == 31_536_000

    # Verify code row is consumed and encrypted token scrubbed.
    with app.state.db.read() as c:
        after_row = c.execute(
            "SELECT access_token, consumed_at FROM oauth_codes WHERE code_sha256=?",
            (code_hash,),
        ).fetchone()
    assert after_row["consumed_at"] is not None
    assert after_row["access_token"] == ""

    # Confirm $1 starter credit was provisioned automatically.
    bal = client.get("/balance", headers={"Authorization": f"Bearer {access_token}"})
    assert bal.status_code == 200
    assert bal.json()["available_micro"] == 1_000_000

    # 7. Replay of consumed code must fail with 400 invalid_grant.
    replay = client.post(
        "/oauth/token",
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": reg["client_id"],
            "code_verifier": verifier,
        },
    )
    assert replay.status_code == 400
    assert replay.json()["error"] == "invalid_grant"

    # 8. Authenticated POST /mcp (NO trailing slash!) initialize + initialized + tools/list.
    mcp_headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json, text/event-stream",
    }
    init_resp = client.post(
        "/mcp",
        headers=mcp_headers,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "claude-connector", "version": "1.0"},
            },
        },
        follow_redirects=False,
    )
    assert init_resp.status_code == 200, init_resp.text
    hello = init_resp.json()["result"]
    assert hello["serverInfo"]["name"] == "toorus"
    mcp_headers["MCP-Protocol-Version"] = hello["protocolVersion"]

    notif = client.post(
        "/mcp",
        headers=mcp_headers,
        json={"jsonrpc": "2.0", "method": "notifications/initialized"},
        follow_redirects=False,
    )
    assert notif.status_code == 202

    tools_resp = client.post(
        "/mcp",
        headers=mcp_headers,
        json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        follow_redirects=False,
    )
    assert tools_resp.status_code == 200, tools_resp.text
    tool_names = {t["name"] for t in tools_resp.json()["result"]["tools"]}
    assert {"catalog_search", "catalog_get", "call", "balance"} <= tool_names

    # Trailing slash /mcp/ continues to work identically.
    slash_resp = client.post(
        "/mcp/",
        headers=mcp_headers,
        json={"jsonrpc": "2.0", "id": 3, "method": "tools/list", "params": {}},
        follow_redirects=False,
    )
    assert slash_resp.status_code == 200


def test_token_json_body_and_client_secret_post(oauth_env):
    client, _app, _base_url = oauth_env
    redirect_uri = "http://127.0.0.1:6274/oauth/callback"
    reg = _register_client(
        client,
        client_name="MCP Inspector",
        redirect_uris=[redirect_uri, "http://localhost:3000/callback"],
        auth_method="client_secret_post",
    )
    assert reg["client_secret"]
    assert reg["client_secret_expires_at"] == 0

    verifier, challenge = _make_pkce()
    _, qs = _authorize_and_get_code(
        client,
        client_id=reg["client_id"],
        redirect_uri=redirect_uri,
        code_challenge=challenge,
    )
    code = qs["code"][0]

    # Wrong secret rejected with 401 invalid_client.
    bad_secret = client.post(
        "/oauth/token",
        json={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": reg["client_id"],
            "client_secret": "wrong-secret",
            "code_verifier": verifier,
        },
    )
    assert bad_secret.status_code == 401
    assert bad_secret.json()["error"] == "invalid_client"

    # Valid JSON body succeeds.
    ok = client.post(
        "/oauth/token",
        json={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": reg["client_id"],
            "client_secret": reg["client_secret"],
            "code_verifier": verifier,
        },
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["token_type"] == "Bearer"


def test_bad_pkce_verifier_and_redirect_and_client_mismatch(oauth_env):
    client, app, _base_url = oauth_env
    redirect_uri = "https://chatgpt.com/connector_platform_oauth_redirect"
    reg = _register_client(client, client_name="ChatGPT", redirect_uris=[redirect_uri])
    other = _register_client(client, client_name="Other", redirect_uris=[redirect_uri])

    verifier, challenge = _make_pkce()
    wrong_verifier, _ = _make_pkce()
    _, qs = _authorize_and_get_code(
        client,
        client_id=reg["client_id"],
        redirect_uri=redirect_uri,
        code_challenge=challenge,
    )
    code = qs["code"][0]

    # Bad PKCE verifier -> 400 invalid_grant.
    bad_pkce = client.post(
        "/oauth/token",
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": reg["client_id"],
            "code_verifier": wrong_verifier,
        },
    )
    assert bad_pkce.status_code == 400
    assert bad_pkce.json()["error"] == "invalid_grant"

    # Wrong redirect_uri -> 400 invalid_grant.
    bad_redir = client.post(
        "/oauth/token",
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": "https://evil.example/cb",
            "client_id": reg["client_id"],
            "code_verifier": verifier,
        },
    )
    assert bad_redir.status_code == 400
    assert bad_redir.json()["error"] == "invalid_grant"

    # Wrong client_id -> 400 invalid_grant.
    bad_client = client.post(
        "/oauth/token",
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": other["client_id"],
            "code_verifier": verifier,
        },
    )
    assert bad_client.status_code == 400
    assert bad_client.json()["error"] == "invalid_grant"

    # Expired code -> 400 invalid_grant.
    code_hash = hashlib.sha256(code.encode("utf-8")).hexdigest()
    with app.state.db.transaction() as c:
        c.execute(
            "UPDATE oauth_codes SET expires_at=? WHERE code_sha256=?",
            (now() - 10, code_hash),
        )
    expired = client.post(
        "/oauth/token",
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": reg["client_id"],
            "code_verifier": verifier,
        },
    )
    assert expired.status_code == 400
    assert expired.json()["error"] == "invalid_grant"


@pytest.mark.parametrize(
    "bad_uri",
    [
        "http://evil.example/callback",
        "javascript:alert(1)",
        "ftp://example.com/cb",
        "https://claude.ai/cb#fragment",
        "https://user:pass@claude.ai/cb",
        "not-a-url",
        "",
    ],
)
def test_register_rejects_bad_redirect_uris(oauth_env, bad_uri):
    client, _app, _base_url = oauth_env
    resp = client.post(
        "/oauth/register",
        json={"client_name": "Bad Client", "redirect_uris": [bad_uri]},
    )
    assert resp.status_code == 400
    assert resp.json()["error"] == "invalid_redirect_uri"


def test_authorize_validations_deny_csrf_and_existing_token(oauth_env):
    client, _app, _base_url = oauth_env
    redirect_uri = "https://claude.ai/api/mcp/auth_callback"
    reg = _register_client(client, redirect_uris=[redirect_uri])
    verifier, challenge = _make_pkce()

    # Unregistered redirect_uri rejected with 400 (no redirect).
    bad_r = client.get(
        "/oauth/authorize",
        params={
            "client_id": reg["client_id"],
            "redirect_uri": "https://attacker.example/cb",
            "response_type": "code",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        },
        follow_redirects=False,
    )
    assert bad_r.status_code == 400

    # Plain PKCE rejected.
    bad_m = client.get(
        "/oauth/authorize",
        params={
            "client_id": reg["client_id"],
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "code_challenge": challenge,
            "code_challenge_method": "plain",
        },
        follow_redirects=False,
    )
    assert bad_m.status_code == 400

    # Missing CSRF rejected with 403.
    bad_csrf = client.post(
        "/oauth/authorize",
        data={
            "client_id": reg["client_id"],
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "csrf_token": "forged",
            "decision": "approve",
        },
        follow_redirects=False,
    )
    assert bad_csrf.status_code == 403

    # Deny redirects with error=access_denied and state.
    _, deny_qs = _authorize_and_get_code(
        client,
        client_id=reg["client_id"],
        redirect_uri=redirect_uri,
        code_challenge=challenge,
        state="deny-state",
        decision="deny",
    )
    assert deny_qs["error"] == ["access_denied"]
    assert deny_qs["state"] == ["deny-state"]

    # Existing TOORUS token binding returns that exact token on exchange.
    existing = client.post("/orgs/guest", json={"name": "Existing WS"}).json()["token"]
    _, bind_qs = _authorize_and_get_code(
        client,
        client_id=reg["client_id"],
        redirect_uri=redirect_uri,
        code_challenge=challenge,
        existing_token=existing,
    )
    tok = client.post(
        "/oauth/token",
        data={
            "grant_type": "authorization_code",
            "code": bind_qs["code"][0],
            "redirect_uri": redirect_uri,
            "client_id": reg["client_id"],
            "code_verifier": verifier,
        },
    )
    assert tok.status_code == 200
    assert tok.json()["access_token"] == existing
