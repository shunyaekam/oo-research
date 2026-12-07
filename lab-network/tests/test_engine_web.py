"""Verify portal delivery, storefront structure, and container browser policy."""

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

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


@pytest.mark.parametrize("asset", ("portal.css", "pay.js", "supplier.js", "admin.js"))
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
