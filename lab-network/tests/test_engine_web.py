"""Verify portal delivery, storefront structure, and container browser policy."""

import base64
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from time import time
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import httpx
import pytest
import tomllib
from starlette.testclient import TestClient

LAB = Path(__file__).resolve().parents[1]
ROOT = LAB.parent
STOREFRONT = ROOT / "toorus"
DOCKERFILE = (LAB / "Dockerfile").read_text()
ROLES = ("pay", "supplier", "admin")
sys.path.insert(0, str(LAB))


class Markup(HTMLParser):
    void = frozenset(
        {
            "area",
            "base",
            "br",
            "col",
            "embed",
            "hr",
            "img",
            "input",
            "link",
            "meta",
            "param",
            "source",
            "track",
            "wbr",
        }
    )

    def __init__(self, content):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.ids = {}
        self.stack = []
        self.declarations = []
        self.feed(content)
        self.close()
        assert not self.stack
        assert self.declarations == ["doctype html"]
        assert self.select("html") == [{"lang": "en"}]
        assert len(self.select("head")) == len(self.select("body")) == 1

    def handle_decl(self, decl):
        self.declarations.append(decl.lower())

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        assert len(values) == len(attrs), (tag, attrs)
        assert not any(name.startswith("on") or name == "style" for name in values)
        if tag == "script":
            assert values.get("src")
        if "id" in values:
            assert values["id"] not in self.ids
            self.ids[values["id"]] = tag
        self.tags.append((tag, values))
        if tag not in self.void:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        assert self.stack and self.stack.pop() == tag

    def handle_data(self, data):
        if self.stack and self.stack[-1] == "script":
            assert not data.strip()

    def select(self, name):
        return [attrs for tag, attrs in self.tags if tag == name]


def docker_source(delimiter, destination):
    start = f"COPY <<'{delimiter}' {destination}\n"
    return DOCKERFILE.split(start, 1)[1].split(f"\n{delimiter}\n", 1)[0]


@pytest.fixture
def engine(tmp_path):
    from engine import Settings, create_app

    return create_app(
        Settings(data_dir=tmp_path, admin_token="operator-test"), adapters=[]
    )


@pytest.fixture
def production(engine, tmp_path):
    path = tmp_path / "toorus_web.py"
    path.write_text(docker_source("PY", "/app/toorus_web.py"))
    spec = importlib.util.spec_from_file_location("test_container", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.BrowserPolicy(engine)


@pytest.mark.parametrize("role", ROLES)
def test_portal_document_and_csp(engine, production, role):
    path = "/" + role
    with TestClient(engine) as client:
        direct = client.get(path)
    with TestClient(production) as client:
        response = client.get(path)
        alias = client.get(f"/web/{role}.html")
    assert response.status_code == direct.status_code == alias.status_code == 200
    assert response.text == direct.text == alias.text
    assert response.headers["content-type"].startswith("text/html")
    assert (
        alias.headers["content-security-policy"]
        == response.headers["content-security-policy"]
    )
    page = Markup(response.text)
    assert page.select("script") == [{"type": "module", "src": f"/web/{role}.js"}]
    assert any(link.get("href") == "/web/portal.css" for link in page.select("link"))
    assert set(page.ids) >= {
        "connect",
        "sign-in",
        "status",
        "workspace",
        "disconnect",
        "refresh",
    }
    meta_policy = next(
        meta["content"]
        for meta in page.select("meta")
        if meta.get("http-equiv") == "Content-Security-Policy"
    )
    assert "script-src 'self'" in meta_policy and "connect-src 'self'" in meta_policy
    assert "unsafe-inline" not in meta_policy
    assert (
        response.headers["content-security-policy"]
        == meta_policy + "; frame-ancestors 'none'"
    )
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"


@pytest.mark.parametrize(
    "asset", ("portal.css", "pay.js", "supplier.js", "admin.js", "console.js")
)
def test_portal_assets(production, asset):
    with TestClient(production) as client:
        response = client.get("/web/" + asset)
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert not re.search(r"<script\b|\bonclick\s*=", response.text, re.IGNORECASE)
    if asset.endswith(".js"):
        assert "javascript" in response.headers["content-type"]
        assert "addEventListener" in response.text
        if node := shutil.which("node"):
            subprocess.run(
                [node, "--input-type=module", "--check"],
                input=response.text,
                capture_output=True,
                text=True,
                check=True,
                timeout=10,
            )
    else:
        assert response.headers["content-type"].startswith("text/css")
        assert re.search(r":root\s*\{[^}]+\}", response.text)
        assert response.text.count("{") == response.text.count("}")
        assert "@media" in response.text


def test_only_public_catalog_has_cross_origin_read_access(production):
    headers = {"Origin": "https://research.shunyaekam.com"}
    with TestClient(production) as client:
        public = client.get("/catalog/search", headers=headers)
        assert public.status_code == 200
        assert public.json() == {"verdict": "none", "options": []}
        assert public.headers["access-control-allow-origin"] == "*"
        assert "access-control-allow-credentials" not in public.headers
        for path in ("/pay", "/balance", "/supplier/api/orders", "/admin/api/ledger"):
            response = client.get(path, headers=headers)
            assert "access-control-allow-origin" not in response.headers
        for key in ("X-Toorus-Token", "Authorization"):
            private = client.get(
                "/catalog/search", headers={**headers, key: "Bearer private"}
            )
            assert "access-control-allow-origin" not in private.headers


@pytest.mark.parametrize(
    "filename, required_ids, required_links",
    [
        (
            "index.html",
            {
                "title",
                "instruction",
                "copy",
                "connection-tabs",
                "tab-mcp",
                "tab-install",
                "tab-prompt",
                "trace",
                "time-index",
                "temperature",
                "catalog-search",
                "catalog-results",
                "receipts",
            },
            {
                "coverage.html",
                "pricing.html",
                "data.html",
                "labs.html?q=Jal+Jeevan+Mission",
                "labs.html?q=wet+lab",
                "experiments/data-networks/arctic-receipt.json",
                "experiments/cross-field/receipts.json",
            },
        ),
        (
            "pricing.html",
            {
                "activation-status",
                "mail-in-tests",
                "public-wallet",
                "open-wallet",
                "operator",
            },
            {
                "./",
                "coverage.html",
                "start.txt",
                "routes/payment.json",
                "https://mytapscore.com/products/lead-and-copper-water-test",
                "https://www.mysoiltesting.com/products/mysoil-test-kit",
            },
        ),
    ],
)
def test_storefront_documents(filename, required_ids, required_links):
    source = (STOREFRONT / filename).read_text()
    page = Markup(source)
    assert set(page.ids) >= required_ids
    assert {attrs.get("href") for attrs in page.select("a")} >= required_links
    assert {attrs.get("data-api-path") for attrs in page.select("a")} >= {
        "/pay",
        "/supplier",
        "/admin",
        "/catalog/search",
    }
    assert all(
        "hidden" in attrs and "href" not in attrs
        for attrs in page.select("a")
        if "data-api-path" in attrs
    )
    assert any(attrs.get("src") == "storefront.js" for attrs in page.select("script"))
    assert any("torus" in attrs.get("src", "") for attrs in page.select("img"))
    for href in required_links:
        link = urlsplit(href)
        if not link.scheme:
            assert (STOREFRONT / link.path).exists(), href
    if filename == "index.html":
        assert "One key for physical reality." in source
        assert (
            "Give your agent real measurements, labs, and verified evidence." in source
        )


def test_dockerfile_runtime_and_dependencies():
    assert re.search(r"^FROM python:3\.12-slim$", DOCKERFILE, re.MULTILINE)
    assert "TOORUS_DATA_DIR=/data" in DOCKERFILE
    assert "/health" in DOCKERFILE.split("HEALTHCHECK", 1)[1]
    assert "exec gosu toorus" in docker_source("SH", "/usr/local/bin/toorus-entrypoint")
    assert 'environ["TOORUS_HOST"] = "0.0.0.0"' in DOCKERFILE
    assert 'environ.get("PORT") or "8080"' in DOCKERFILE
    compile(docker_source("PY", "/app/toorus_web.py"), "toorus_web.py", "exec")
    for directive in ("ENTRYPOINT", "CMD"):
        match = re.search(rf"^{directive} (\[.*\])$", DOCKERFILE, re.MULTILINE)
        assert match and json.loads(match[1])
    if shell := shutil.which("sh"):
        subprocess.run(
            [shell, "-n"],
            input=docker_source("SH", "/usr/local/bin/toorus-entrypoint"),
            text=True,
            check=True,
            timeout=10,
        )


def test_fly_and_railway_deployment_files():
    fly = tomllib.loads((LAB / "fly.toml").read_text())
    assert fly["build"]["dockerfile"] == "lab-network/Dockerfile"
    assert fly["mounts"] == {"source": "toorus_data", "destination": "/data"}
    assert fly["http_service"]["internal_port"] == int(fly["env"]["PORT"])
    assert fly["http_service"]["force_https"]
    assert fly["http_service"]["checks"][0]["path"] == "/health"
    railway = json.loads((LAB / "railway.json").read_text())
    assert railway["build"] == {
        "builder": "DOCKERFILE",
        "dockerfilePath": "lab-network/Dockerfile",
    }
    assert railway["deploy"]["healthcheckPath"] == "/health"
    assert railway["deploy"]["numReplicas"] == 1


def test_compose_config():
    file = LAB / "docker-compose.yml"
    docker = shutil.which("docker")
    if docker:
        version = subprocess.run(
            [docker, "compose", "version"],
            capture_output=True,
            timeout=10,
            check=False,
        )
        if version.returncode == 0:
            clean_env = {
                k: v for k, v in os.environ.items() if not k.startswith("TOORUS_")
            }
            resolved = subprocess.check_output(
                [
                    docker,
                    "compose",
                    "-f",
                    str(file),
                    "--profile",
                    "tls",
                    "config",
                    "--format",
                    "json",
                ],
                text=True,
                timeout=15,
                env=clean_env,
            )
            config = json.loads(resolved)
            server = config["services"]["toorus"]
            assert Path(server["build"]["context"]).resolve() == ROOT
            assert server["build"]["dockerfile"] == "lab-network/Dockerfile"
            assert any(
                mount["source"] == "toorus_data" and mount["target"] == "/data"
                for mount in server["volumes"]
            )
            assert config["services"]["caddy"]["profiles"] == ["tls"]
            assert (
                "reverse_proxy toorus:8080" in config["configs"]["caddyfile"]["content"]
            )
            return
    pytest.skip(
        "Docker Compose CLI is required to resolve and validate the Compose file"
    )


def test_console_routes_and_csp(production):
    with TestClient(production) as client:
        pages = [client.get(path) for path in ("/console", "/app", "/web/console.html")]
        for page in pages:
            assert page.status_code == 200
            assert page.text == pages[0].text
            assert page.headers["cache-control"] == "no-store"
            assert page.headers["x-frame-options"] == "DENY"
            assert page.headers["referrer-policy"] == "no-referrer"
            assert "access-control-allow-origin" not in page.headers
    markup = Markup(pages[0].text)
    assert markup.select("script") == [{"type": "module", "src": "/web/console.js"}]
    assert markup.select("link") == [{"rel": "stylesheet", "href": "/web/portal.css"}]
    meta = next(
        node["content"]
        for node in markup.select("meta")
        if node.get("http-equiv") == "Content-Security-Policy"
    )
    for directive in (
        "default-src 'none'",
        "script-src 'self'",
        "style-src 'self'",
        "connect-src 'self'",
        "form-action 'none'",
    ):
        assert directive in meta.split("; ")
    assert "'unsafe-" not in meta
    assert all(
        page.headers["content-security-policy"] == meta + "; frame-ancestors 'none'"
        for page in pages
    )
    assert markup.ids.keys() >= {
        "login",
        "register",
        "disconnect",
        "mint",
        "mcp-config",
        "cli-setup",
        "balance",
        "topup",
        "ledger",
        "catalog",
        "run",
        "input-schema",
        "call-receipt",
        "review",
        "secret",
        "binding",
        "facility-search",
        "rfq",
        "rfqs",
        "orders",
    }

    storefront = Markup((STOREFRONT / "index.html").read_text())
    assert any(
        link.get("href") == "https://api.research.shunyaekam.com/console"
        and link.get("id") == "console-link"
        and link.get("class") == "source"
        for link in storefront.select("a")
    )


def test_console_customer_flow(tmp_path):
    from engine import Settings, create_app

    checkout_requests = []

    def stripe_checkout(request):
        assert request.url == "https://api.stripe.com/v1/checkout/sessions"
        checkout_requests.append(parse_qs(request.content.decode()))
        return httpx.Response(
            200,
            json={
                "id": "cs_test_console",
                "url": "https://checkout.stripe.com/c/pay/cs_test_console",
                "livemode": False,
            },
        )

    settings = Settings(
        tmp_path,
        public_origin="https://toorus.test",
        stripe_key="sk_test_console",
        signup_credit_micro=2_000_000,
    )
    app = create_app(settings, stripe_client=httpx.MockTransport(stripe_checkout))

    def credentials(token=None):
        return {"Authorization": "Bearer " + token} if token else {}

    with TestClient(app, base_url=settings.public_origin) as client:

        def change(path, data=None, *, token=None, method="POST", extra=None):
            return client.request(
                method,
                path,
                json=data,
                headers={
                    **credentials(token),
                    "Idempotency-Key": str(uuid4()),
                    **(extra or {}),
                },
            )

        def ok(response):
            assert response.is_success, response.text
            return response.json()

        login = {
            "email": "researcher@example.test",
            "password": "console-test-password",
        }
        owner = ok(change("/orgs", {"name": "Console Research", **login}))
        signed_in = ok(change("/login", login))
        token = signed_in["token"]
        buyer = credentials(token)
        assert ok(client.get("/orgs/me", headers=buyer))["org_id"] == owner["org_id"]

        endpoints = set()
        offset = 0
        while offset is not None:
            page = ok(
                client.get(
                    "/catalog/search",
                    headers=buyer,
                    params={"offset": offset, "limit": 20},
                )
            )
            ids = {row["id"] for row in page["options"]}
            assert not endpoints & ids
            endpoints.update(ids)
            offset = page["next_offset"]
        assert (
            len(endpoints) == len(app.state.registry.entries) == page["total_matches"]
        )
        assert len(endpoints) >= 130
        assert client.get("/catalog/search", params={"offset": -1}).status_code == 422
        search = "toorus.facilities.search"
        match = ok(
            client.get(
                "/catalog/search",
                headers=buyer,
                params={"query": search, "limit": 20, "offset": 0},
            )
        )
        assert match["options"][0]["id"] == search
        assert (
            "query"
            in ok(client.get("/catalog/" + search, headers=buyer))["input_schema"][
                "properties"
            ]
        )

        scoped = {
            "allowed_tools": [search],
            "daily_cap_micro": 0,
            "per_order_cap_micro": 0,
        }
        agent = ok(change("/orgs/agents", scoped, token=token))
        [listed] = ok(client.get("/orgs/agents", headers=buyer))
        assert listed["token_id"] == agent["token_id"]
        assert all(listed[key] == value for key, value in scoped.items())
        assert "token" not in listed
        assert (
            client.get("/wallet", headers=credentials(agent["token"])).status_code
            == 403
        )

        response = change(
            "/call/" + search,
            {"sources": ["ror"], "query": "observatory", "ror_mode": "snapshot"},
            token=agent["token"],
            extra={"X-Toorus-Route-Max-Cost": "0"},
        )
        assert ok(response)["execution_mode"] == "snapshot"
        assert response.headers["x-toorus-cost-micro"] == "0"
        call_path = "/calls/" + response.headers["x-toorus-call-id"]
        receipt = ok(client.get(call_path, headers=buyer))
        assert receipt["artifact_sha256"] == sha256(response.content).hexdigest()
        assert receipt["latency_ms"] >= 0
        assert receipt["charged_micro"] == 0
        assert ok(
            change(
                call_path + "/review",
                {"usefulness": True, "reason": "Reproducible"},
                token=token,
            )
        )["usefulness"]

        job = change(
            "/call/ibm.quantum.run",
            {
                "qubits": 2,
                "gates": ["h 0", "cx 0 1"],
                "shots": 256,
                "execute_live": True,
            },
            token=token,
            extra={"X-Toorus-Route-Max-Cost": "0"},
        )
        assert job.status_code == 202, job.text
        poll_path = "/calls/" + job.json()["call_id"] + "/poll"
        assert json.loads(job.headers["x-toorus-async"])["poll_url"] == poll_path
        result = client.post(poll_path, headers=buyer)
        assert ok(result)["simulated"] is True
        assert result.headers["x-toorus-cost-micro"] == "0"

        key = ok(
            change(
                "/secrets",
                {"name": "fixture", "value": "fixture-key", "kind": "bearer"},
                token=token,
            )
        )
        assert ok(client.get("/secrets", headers=buyer)) == [key]
        with app.state.db.read() as conn:
            assert (
                b"fixture-key"
                not in conn.execute("SELECT ciphertext FROM secrets").fetchone()[0]
            )
        binding = ok(
            change(
                "/tools",
                {
                    "endpoint_id": "facility_registry.search",
                    "secret_id": key["secret_id"],
                },
                token=token,
            )
        )
        assert (
            ok(client.get("/tools", headers=buyer))[0]["tool_id"] == binding["tool_id"]
        )
        assert ok(change("/secrets/" + key["secret_id"], token=token, method="DELETE"))[
            "deleted"
        ]
        assert (
            ok(client.get("/secrets", headers=buyer))
            == ok(client.get("/tools", headers=buyer))
            == []
        )

        facilities = ok(
            change(
                "/call/" + search,
                {
                    "sources": ["labs", "stations", "ror"],
                    "limit": 8,
                    "ror_mode": "snapshot",
                },
                token=token,
            )
        )
        lab = facilities["sources"]["labs"]["results"][0]
        assert facilities["sources"]["labs"]["indexed"] == 4323
        assert facilities["sources"]["stations"]["indexed"] == 44344
        assert (
            facilities["sources"]["stations"]["results"][0]["access"] == "archive_only"
        )
        assert facilities["sources"]["ror"]["snapshot_reported_total"] == 16325
        request = {
            "capability": "water chemistry",
            "description": "Measure tap water pH",
            "deliverables": "JSON",
        }
        stage = ok(
            change(
                "/call/toorus.facilities.rfq",
                {
                    "facility_ids": [lab["id"]],
                    "request": request,
                    "ror_mode": "snapshot",
                },
                token=token,
            )
        )
        assert stage["execution_mode"] == "staged_rfq" and stage["submitted"] is False

        rfq = ok(
            change(
                "/rfqs",
                {"staged_call_id": stage["call_id"], "lab_email": "lab@example.test"},
                token=token,
            )
        )
        assert [row["rfq_id"] for row in ok(client.get("/rfqs", headers=buyer))] == [
            rfq["rfq_id"]
        ]
        rfq_path = "/rfqs/" + rfq["rfq_id"]
        detail = ok(client.get(rfq_path, headers=buyer))
        assert detail["request"]["description"] == request["description"]
        assert detail["quotes"] == []
        assert detail["outbox"]["delivery_status"] == "queued_outbox"
        assert "email" not in detail["outbox"]
        magic = urlsplit(detail["outbox"]["magic_link"])
        query = parse_qs(magic.query)
        assert (magic.netloc, magic.path, query["rfq"]) == (
            "toorus.test",
            "/supplier",
            [rfq["rfq_id"]],
        )
        supplier_token = query["token"][0]
        supplier = credentials(supplier_token)
        supplier_rfq = "/supplier/rfq/" + rfq["rfq_id"]
        assert (
            ok(client.get(supplier_rfq, headers=supplier))["request_hash"]
            == rfq["request_hash"]
        )
        assert client.get("/supplier/api/rfqs", headers=supplier).status_code == 401

        other = ok(change("/orgs", {"name": "Other Research"}))
        assert (
            client.get(rfq_path, headers=credentials(other["token"])).status_code == 404
        )
        agent_reader = ok(
            change("/orgs/agents", {"allowed_tools": ["get_rfq"]}, token=token)
        )
        assert "outbox" not in ok(
            client.get(rfq_path, headers=credentials(agent_reader["token"]))
        )

        quote = ok(
            change(
                supplier_rfq + "/quote",
                {
                    "request_hash": rfq["request_hash"],
                    "price_micro": 300_000,
                    "payout_micro": 0,
                    "expires_at": int(time()) + 900,
                    "sample_policy": "digital",
                    "deliverables": {"format": "json"},
                },
                token=supplier_token,
            )
        )
        assert (
            ok(client.get(rfq_path, headers=buyer))["quotes"][0]["quote_id"]
            == quote["quote_id"]
        )
        order = ok(
            change(
                "/quotes/" + quote["quote_id"] + "/accept",
                {"max_total_micro": 300_000},
                token=token,
            )
        )
        order_path = "/orders/" + order["order_id"]
        supplier_order = "/supplier/api" + order_path
        assert (
            ok(client.get("/orders", headers=buyer))[0]["order_id"] == order["order_id"]
        )
        for state in ("accepted", "running"):
            ok(
                change(
                    supplier_order + "/state", {"state": state}, token=supplier_token
                )
            )

        raw = b'{"ph":7}'
        ok(
            change(
                supplier_order + "/deliver",
                {
                    "filename": "water.json",
                    "data_base64": base64.b64encode(raw).decode(),
                },
                token=supplier_token,
            )
        )
        assert ok(client.get(order_path, headers=buyer))["state"] == "settled"
        artifact = ok(client.get(order_path + "/result", headers=buyer))["artifact"]
        assert artifact["sha256"] == sha256(raw).hexdigest()
        assert client.get(artifact["url"]).content == raw

        wallet = ok(client.get("/wallet", headers=buyer))
        assert wallet["available_micro"] == 1_700_000
        assert wallet["spent_micro"] == 300_000
        assert wallet["held_micro"] == 0
        assert {"deposit", "hold", "debit"} <= {
            entry["kind"] for entry in wallet["entries"]
        }
        assert all(
            entry["ref"] == "signup"
            for entry in ok(client.get("/wallet", headers=credentials(other["token"])))[
                "entries"
            ]
        )
        assert client.get("/wallet").status_code == 401
        assert (
            change(
                "/topup",
                {"amount_micro": 1_000_000, "return_to": "https://other.test"},
                token=token,
            ).status_code
            == 422
        )
        assert (
            ok(
                change(
                    "/topup",
                    {"amount_micro": 1_000_000, "return_to": "/console"},
                    token=token,
                )
            )["session_id"]
            == "cs_test_console"
        )
        assert len(checkout_requests) == 1
        assert (
            checkout_requests[0]["success_url"]
            == checkout_requests[0]["cancel_url"]
            == [settings.public_origin + "/console"]
        )

        assert ok(
            change("/orgs/agents/" + agent["token_id"], token=token, method="DELETE")
        )["revoked"]
        assert (
            client.get("/orgs/me", headers=credentials(agent["token"])).status_code
            == 401
        )
