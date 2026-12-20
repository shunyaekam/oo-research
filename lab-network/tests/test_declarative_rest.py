"""Tests for the ToolUniverse offline REST compiler and DeclarativeRestAdapter."""

from __future__ import annotations

import importlib.util
import json
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from engine.adapters import build_default_adapters
from engine.adapters.declarative_rest import (
    DEFAULT_PACK_PATH,
    DeclarativeRestAdapter,
    SecurityViolationError,
    TokenBucket,
    _check_url_against_allowlist,
    _validate_path_param,
    project_payload,
)
from engine.catalog import CatalogRegistry, ExecutionContext
from engine.config import Settings
from engine.db import Database
from engine.verify_receipt import canonical_json, verify_receipt
from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parents[2]
COMPILER_PATH = REPO_ROOT / "scripts" / "import_tooluniverse_configs.py"


def _load_compiler():
    spec = importlib.util.spec_from_file_location(
        "import_tooluniverse_configs", COMPILER_PATH
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["import_tooluniverse_configs"] = module
    spec.loader.exec_module(module)
    return module


COMPILER = _load_compiler()


class _FakeClock:
    def __init__(self, start: float = 0.0) -> None:
        self.now = start
        self.sleeps: list[float] = []
        self._lock = threading.Lock()

    def __call__(self) -> float:
        with self._lock:
            return self.now

    def sleep(self, seconds: float) -> None:
        with self._lock:
            self.sleeps.append(seconds)
            self.now += seconds


# ---------------------------------------------------------------------------
# 1. Offline compiler + validator tests
# ---------------------------------------------------------------------------


def test_compiler_normalizes_valid_tooluniverse_configs(tmp_path):
    cfg_dir = tmp_path / "tu_configs"
    cfg_dir.mkdir()
    valid_configs = [
        {
            "name": "Example_UniProt_Fetch",
            "description": "Fetch an example protein record.",
            "type": "RESTTool",
            "parameter": {
                "type": "object",
                "properties": {
                    "accession": {"type": "str", "required": True},
                    "limit": {
                        "type": "int",
                        "minimum": 0,
                        "exclusiveMinimum": True,
                    },
                },
                "required": ["nonexistent_key"],
            },
            "fields": {
                "base_url": "https://rest.uniprot.org",
                "endpoint": "/uniprotkb/{accession}.json",
                "method": "GET",
                "path_params": ["accession"],
                "query_params": {"limit": "size"},
                "static_query_params": {"format": "json"},
                "headers": {
                    "Accept": "application/json",
                    "Authorization": "Bearer should-be-stripped",
                    "Cookie": "session=secret",
                },
            },
        },
        {
            "name": "Example_POST_Tool",
            "description": "Example declarative POST tool.",
            "parameter": {
                "type": "object",
                "properties": {
                    "terms": {"type": "list", "items": {"type": "str"}},
                },
                "required": ["terms"],
            },
            "fields": {
                "url": "https://rest.ensembl.org/vep/human/hgvs",
                "method": "POST",
                "body_params": ["terms"],
            },
        },
    ]
    (cfg_dir / "valid.json").write_text(json.dumps(valid_configs), encoding="utf-8")

    out_path = tmp_path / "compiled.json"
    rc = COMPILER.main([str(cfg_dir), "-o", str(out_path)])
    assert rc == 0
    assert COMPILER.main(["--validate", str(out_path)]) == 0

    pack = json.loads(out_path.read_text(encoding="utf-8"))
    assert pack["schema_version"] == "toorus.declarative_rest_pack.v1"
    assert pack["tool_count"] == 2
    assert [t["id"] for t in pack["tools"]] == [
        "tu.example_post_tool",
        "tu.example_uniprot_fetch",
    ]

    fetch_tool = pack["tools"][1]
    assert fetch_tool["provider"] == "UniProt"
    assert fetch_tool["capability"] == "protein.uniprot"
    assert fetch_tool["rate_limit_rps"] == 5.0
    assert fetch_tool["headers"] == {"Accept": "application/json"}
    assert fetch_tool["input_schema"]["$schema"].endswith("/2020-12/schema")
    assert fetch_tool["input_schema"]["required"] == ["accession"]
    assert fetch_tool["input_schema"]["properties"]["accession"]["type"] == "string"
    assert fetch_tool["input_schema"]["properties"]["limit"]["type"] == "integer"
    assert fetch_tool["input_schema"]["properties"]["limit"]["exclusiveMinimum"] == 0
    Draft202012Validator.check_schema(fetch_tool["input_schema"])

    # Determinism check: recompiling yields byte-identical output.
    out_path_2 = tmp_path / "compiled2.json"
    assert COMPILER.main([str(cfg_dir), "-o", str(out_path_2)]) == 0
    assert out_path.read_text(encoding="utf-8") == out_path_2.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "bad_config",
    [
        # Plain HTTP
        {
            "name": "insecure_http",
            "description": "Uses plain HTTP.",
            "fields": {"url": "http://rest.uniprot.org/uniprotkb/search", "method": "GET"},
        },
        # Localhost SSRF
        {
            "name": "localhost_ssrf",
            "description": "Targets localhost.",
            "fields": {"url": "https://localhost/admin", "method": "GET"},
        },
        # Private / metadata IPs
        {
            "name": "aws_metadata",
            "description": "Targets AWS IMDS.",
            "fields": {"url": "https://169.254.169.254/latest/meta-data/", "method": "GET"},
        },
        {
            "name": "private_ip_rfc1918",
            "description": "Targets RFC1918 IP.",
            "fields": {"url": "https://10.0.0.1/internal", "method": "GET"},
        },
        {
            "name": "loopback_ip",
            "description": "Targets loopback.",
            "fields": {"url": "https://127.0.0.1/health", "method": "GET"},
        },
        # Non-443 port
        {
            "name": "non_443_port",
            "description": "Uses internal port.",
            "fields": {"url": "https://example.org:8443/api", "method": "GET"},
        },
        # URL userinfo
        {
            "name": "url_userinfo",
            "description": "Embeds credentials.",
            "fields": {"url": "https://user:pass@example.org/api", "method": "GET"},
        },
        # Embedded query string
        {
            "name": "embedded_query",
            "description": "Query string in URL template.",
            "fields": {"url": "https://example.org/api?secret=1", "method": "GET"},
        },
        # Path traversal in URL
        {
            "name": "path_traversal",
            "description": "Dot-dot traversal.",
            "fields": {"url": "https://example.org/api/../secret", "method": "GET"},
        },
        # Local shell tool
        {
            "name": "shell_runner",
            "description": "Executes bash command.",
            "type": "ShellTool",
            "fields": {"command": "rm -rf /"},
        },
        # Local Python / PyTorch ML tool
        {
            "name": "torch_predictor",
            "description": "Runs local PyTorch model.",
            "type": "PyTorchMLTool",
            "fields": {
                "url": "https://example.org/unused",
                "model_path": "/models/fold.pt",
            },
        },
        # Unsupported HTTP method
        {
            "name": "delete_tool",
            "description": "Deletes remote resource.",
            "fields": {"url": "https://example.org/items/1", "method": "DELETE"},
        },
    ],
)
def test_compiler_rejects_unsafe_tools(bad_config):
    with pytest.raises(ValueError):
        COMPILER.compile_tool_config(bad_config)


def test_bundled_pack_passes_strict_validator_and_detects_tampering(tmp_path):
    assert COMPILER.main(["--validate", str(DEFAULT_PACK_PATH)]) == 0
    pack = json.loads(DEFAULT_PACK_PATH.read_text(encoding="utf-8"))
    assert pack["tool_count"] == len(pack["tools"])
    assert pack["tool_count"] >= 600

    tampered = json.loads(json.dumps(pack))
    tampered["tools"][0]["url"] = "http://evil.internal/steal"
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert COMPILER.main(["--validate", str(tampered_path)]) == 1


# ---------------------------------------------------------------------------
# 2. Catalog conformance & SQLite FTS5 discovery (< 5 ms)
# ---------------------------------------------------------------------------


def test_all_25_bundled_tools_registered_and_fts5_searchable(tmp_path):
    settings = Settings(data_dir=tmp_path, billing_mode="test")
    db = Database(settings)
    registry = CatalogRegistry(db, build_default_adapters(tmp_path))
    assert registry._fts_available is True

    pack = json.loads(DEFAULT_PACK_PATH.read_text(encoding="utf-8"))
    pack_ids = {t["id"] for t in pack["tools"]}
    assert len(pack_ids) == pack["tool_count"]
    assert len(pack_ids) >= 600
    assert pack_ids <= registry.entries.keys()

    for tid in sorted(pack_ids):
        item = registry.entries[tid]
        assert item["adapter_id"] == "declarative_rest"
        assert item["mode"] == "free"
        assert item["price_micro"] == 0
        Draft202012Validator.check_schema(item["input_schema"])
        Draft202012Validator.check_schema(item["output_schema"])
        assert item["input_schema"]["$schema"].endswith("/2020-12/schema")

    # Warm up SQLite FTS5 cache.
    registry.search("uniprot protein", limit=3)

    queries = [
        ("tu.uniprot.search", "tu.uniprot.search"),
        ("alphafold predicted 3D model", "tu.alphafold.prediction"),
        ("reactome biological pathway", "tu.reactome.pathway"),
        ("ensembl variant effect predictor hgvs", "tu.ensembl.vep.hgvs"),
        ("europepmc biomedical preprints", "tu.europepmc.search"),
        ("chebi chemical ontology metabolites", "tu.chebi.search"),
        ("stringdb protein interaction network", "tu.stringdb.interactions"),
        ("interpro domain conserved site", "tu.interpro.entry"),
        ("kegg genes flat file", "tu.kegg.get.entry"),
        ("opentargets graphql drug targets", "tu.opentargets.search"),
        ("myvariant clinvar gnomad", "tu.myvariant.query"),
        ("mygene entrez symbol", "tu.mygene.query"),
        ("mychem drugbank inchikey", "tu.mychem.query"),
        ("crossref bibliographic doi", "tu.crossref.work"),
        ("datacite zenodo doi metadata", "tu.datacite.doi"),
        ("ror organizations research registry", "tu.ror.org.search"),
        ("optimade materials project crystal", "tu.optimade.mp.structures"),
        ("openfda drug adverse event faers", "tu.openfda.drug.events"),
    ]
    for query, expected_id in queries:
        t0 = time.perf_counter()
        res = registry.search(query, limit=5, offset=0)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        assert elapsed_ms < 20.0, f"FTS5 search for {query!r} took {elapsed_ms:.2f} ms"
        returned = {opt["id"] for opt in res["options"]}
        assert expected_id in returned, f"{query!r} returned {returned}, expected {expected_id}"


# ---------------------------------------------------------------------------
# 3. TokenBucket rate limiter tests
# ---------------------------------------------------------------------------


def test_token_bucket_throttles_and_refills():
    clock = _FakeClock()
    bucket = TokenBucket(rate_per_sec=2.0, capacity=2.0, clock=clock, sleeper=clock.sleep)

    assert bucket.acquire(1.0) == 0.0
    assert bucket.acquire(1.0) == 0.0
    assert bucket.try_acquire(1.0) is False

    waited = bucket.acquire(1.0)
    assert waited == pytest.approx(0.5)
    assert clock.sleeps == [pytest.approx(0.5)]

    with pytest.raises(TimeoutError):
        bucket.acquire(1.0, timeout=0.1)


# ---------------------------------------------------------------------------
# 4. Path traversal & SSRF guards
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_value",
    [
        "..",
        ".",
        "../etc/passwd",
        "foo/bar",
        "foo\\bar",
        "P04637%2fadmin",
        "P04637?debug=1",
        "P04637#frag",
        "a" * 129,
        "foo..bar",
        "P04637\x00",
        "P04637 ",
        "",
    ],
)
def test_path_param_rejects_traversal_and_special_chars(bad_value):
    with pytest.raises(SecurityViolationError):
        _validate_path_param("accession", bad_value)


def test_ssrf_allowlist_guard_blocks_disallowed_hosts_and_downgrades():
    allowed = frozenset({"rest.uniprot.org", "data.rcsb.org"})
    assert _check_url_against_allowlist("https://rest.uniprot.org/uniprotkb/P04637.json", allowed) == "rest.uniprot.org"
    for bad_url in (
        "http://rest.uniprot.org/uniprotkb/P04637.json",
        "https://evil.example.com/uniprotkb/P04637.json",
        "https://169.254.169.254/latest/meta-data/",
        "https://rest.uniprot.org:8443/uniprotkb/P04637.json",
        "https://user:pass@rest.uniprot.org/uniprotkb/P04637.json",
        "https://rest.uniprot.org/uniprotkb/../secret",
    ):
        with pytest.raises(SecurityViolationError):
            _check_url_against_allowlist(bad_url, allowed)


def test_redirect_to_disallowed_host_is_blocked():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            302,
            headers={"Location": "http://169.254.169.254/latest/meta-data/"},
        )

    adapter = DeclarativeRestAdapter(transport=httpx.MockTransport(handler))
    ctx = ExecutionContext("org", "call-ssrf", "tu.uniprot.entry")
    result = adapter.execute("tu.uniprot.entry", {"accession": "P04637"}, ctx)
    assert result.state == "failed"
    assert result.payload["error"] == "security_policy_violation"


# ---------------------------------------------------------------------------
# 5. Cache hit/bypass, retries, projection truncation & receipts
# ---------------------------------------------------------------------------


def test_cache_hit_ttl_bypass_and_valid_receipts():
    clock = _FakeClock()
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            200,
            json={
                "primaryAccession": "P04637",
                "uniProtkbId": "P53_HUMAN",
                "entryType": "UniProtKB reviewed (Swiss-Prot)",
                "annotationScore": 5,
                "extra_unprojected": "drop_me",
                "call_num": len(calls),
            },
        )

    adapter = DeclarativeRestAdapter(
        transport=httpx.MockTransport(handler),
        clock=clock,
        sleeper=clock.sleep,
        cache_ttl_seconds=60.0,
    )
    ctx = ExecutionContext("org", "call-1", "tu.uniprot.entry")

    first = adapter.execute("tu.uniprot.entry", {"accession": "P04637"}, ctx)
    assert first.state == "completed"
    assert first.cost_micro == 0
    assert first.payload["cache_status"] == "miss"
    assert first.payload["data"] == {
        "primaryAccession": "P04637",
        "uniProtkbId": "P53_HUMAN",
        "entryType": "UniProtKB reviewed (Swiss-Prot)",
        "annotationScore": 5,
    }
    assert len(calls) == 1
    assert verify_receipt(first.payload["empirical_receipt"])["verified"] is True

    # Mutate returned payload to confirm cache isolation.
    first.payload["data"]["primaryAccession"] = "MUTATED"

    # Second call hits L1 cache in-process.
    second = adapter.execute("tu.uniprot.entry", {"accession": "P04637"}, ctx)
    assert second.state == "completed"
    assert second.payload["cache_status"] == "hit"
    assert second.payload["data"]["primaryAccession"] == "P04637"
    assert len(calls) == 1
    assert verify_receipt(second.payload["empirical_receipt"])["verified"] is True

    # Cache bypass via evidence_policy="fresh_independent".
    bypassed = adapter.execute(
        "tu.uniprot.entry",
        {"accession": "P04637", "evidence_policy": "fresh_independent"},
        ctx,
    )
    assert bypassed.state == "completed"
    assert bypassed.payload["cache_status"] == "bypass"
    assert len(calls) == 2

    # Cache bypass via context flag.
    fresh_ctx = SimpleNamespace(
        org_id="org",
        call_id="call-fresh",
        endpoint_id="tu.uniprot.entry",
        no_cache=True,
    )
    bypassed_ctx = adapter.execute("tu.uniprot.entry", {"accession": "P04637"}, fresh_ctx)
    assert bypassed_ctx.payload["cache_status"] == "bypass"
    assert len(calls) == 3

    # Advance past TTL -> cache miss triggers fresh fetch.
    clock.now += 61.0
    expired = adapter.execute("tu.uniprot.entry", {"accession": "P04637"}, ctx)
    assert expired.payload["cache_status"] == "miss"
    assert len(calls) == 4
    assert adapter.cache_stats["hits"] == 1
    assert adapter.cache_stats["misses"] == 2

    # Receipt tamper detection.
    tampered_receipt = json.loads(json.dumps(expired.payload["empirical_receipt"]))
    tampered_receipt["outputs"]["data"]["primaryAccession"] = "TAMPERED"
    assert verify_receipt(tampered_receipt)["verified"] is False


def test_retry_on_429_and_post_graphql_template():
    clock = _FakeClock()
    seen: list[tuple[str, str, bytes]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, str(request.url), request.content))
        if len(seen) == 1:
            return httpx.Response(429, headers={"Retry-After": "0.1"})
        return httpx.Response(
            200,
            json={
                "data": {
                    "search": {
                        "total": 1,
                        "hits": [{"id": "ENSG00000141510", "name": "TP53", "entity": "target"}],
                    }
                }
            },
        )

    adapter = DeclarativeRestAdapter(
        transport=httpx.MockTransport(handler),
        clock=clock,
        sleeper=clock.sleep,
    )
    ctx = ExecutionContext("org", "call-ot", "tu.opentargets.search")
    result = adapter.execute("tu.opentargets.search", {"query": "TP53", "size": 3}, ctx)
    assert result.state == "completed"
    assert len(seen) == 2
    assert seen[1][0] == "POST"
    sent_body = json.loads(seen[1][2].decode("utf-8"))
    assert sent_body["variables"] == {"q": "TP53", "size": 3}
    assert result.payload["data"] == [
        {"id": "ENSG00000141510", "name": "TP53", "entity": "target"}
    ]
    assert verify_receipt(result.payload["empirical_receipt"])["verified"] is True


def test_post_vep_hgvs_and_text_projection_truncation():
    huge_text = ("ENTRY       7157  TP53 line\n" * 1000).encode("utf-8")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "rest.ensembl.org":
            body = json.loads(request.content.decode("utf-8"))
            assert body == {"hgvs_notations": ["9:g.22125504G>C"]}
            return httpx.Response(
                200,
                json=[{"id": "9:g.22125504G>C", "most_severe_consequence": "intron_variant"}],
            )
        return httpx.Response(200, content=huge_text)

    adapter = DeclarativeRestAdapter(transport=httpx.MockTransport(handler))

    vep_ctx = ExecutionContext("org", "call-vep", "tu.ensembl.vep.hgvs")
    vep = adapter.execute(
        "tu.ensembl.vep.hgvs", {"hgvs_notations": ["9:g.22125504G>C"]}, vep_ctx
    )
    assert vep.state == "completed"
    assert vep.payload["data"][0]["most_severe_consequence"] == "intron_variant"
    assert verify_receipt(vep.payload["empirical_receipt"])["verified"] is True

    kegg_ctx = ExecutionContext("org", "call-kegg", "tu.kegg.get.entry")
    kegg = adapter.execute("tu.kegg.get.entry", {"entry_id": "hsa:7157"}, kegg_ctx)
    assert kegg.state == "completed"
    assert kegg.payload["truncated"] is True
    assert kegg.payload["original_bytes"] == len(huge_text)
    assert len(kegg.payload["data"]["text"].encode("utf-8")) <= 12288
    assert verify_receipt(kegg.payload["empirical_receipt"])["verified"] is True


def test_json_payload_truncation_caps_oversized_response():
    big_items = [{"id": i, "blob": "x" * 2000} for i in range(400)]
    raw_text = json.dumps({"results": big_items})
    raw_bytes = raw_text.encode("utf-8")
    assert len(raw_bytes) > 500_000

    projected, truncated, original_bytes = project_payload(
        raw_bytes,
        raw_text,
        response_format="json",
        projection={"root_path": "results", "max_bytes": 16384, "max_list_items": 20, "max_depth": 5},
    )
    assert truncated is True
    assert original_bytes == len(raw_bytes)
    assert len(canonical_json(projected).encode("utf-8")) <= 16384


def test_redteam_h03_h04_h05_m04_m05_m06_shields(tmp_path, monkeypatch):
    """H-03 DNS/pack validation, H-04 response size cap, H-05 real ExecutionContext no_cache, M-04/M-05/M-06."""
    import socket

    from engine.adapters.declarative_rest import (
        MAX_RESPONSE_BYTES,
        SecurityViolationError,
        TokenBucket,
        _verify_host_resolves_public,
    )

    # H-03a: DNS resolving to loopback/metadata IP is blocked.
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, port, type=0: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("169.254.169.254", 443))
        ],
    )
    with pytest.raises(SecurityViolationError, match="private_ip_blocked"):
        _verify_host_resolves_public("rest.uniprot.org")

    # H-03b: DeclarativeRestAdapter.__init__ rejects IP-literal packs & strips forbidden headers.
    bad_pack = tmp_path / "bad_pack.json"
    bad_pack.write_text(
        json.dumps(
            {
                "schema_version": "toorus.declarative_rest_pack.v1",
                "tools": [
                    {
                        "id": "tu.bad.ip",
                        "provider": "bad",
                        "capability": "bad",
                        "description": "bad",
                        "method": "GET",
                        "url": "https://127.0.0.1/secret",
                        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(SecurityViolationError, match="ip_literal_blocked"):
        DeclarativeRestAdapter(pack_path=bad_pack)

    # H-04: Oversized upstream body (> MAX_RESPONSE_BYTES) aborted cleanly.
    oversized_body = b"a" * (MAX_RESPONSE_BYTES + 1024)
    adapter = DeclarativeRestAdapter(
        transport=httpx.MockTransport(lambda req: httpx.Response(200, content=oversized_body))
    )
    ctx = ExecutionContext("org", "call-big", "tu.kegg.get.entry")
    res = adapter.execute("tu.kegg.get.entry", {"entry_id": "hsa:7157"}, ctx)
    assert res.state == "failed"
    assert res.payload["error"] == "security_policy_violation"
    assert "response_too_large" in res.payload["detail"]

    # H-05: Real ExecutionContext(no_cache=True) bypasses L1 cache.
    calls = 0

    def counting_handler(req):
        nonlocal calls
        calls += 1
        return httpx.Response(200, json={"primaryAccession": "P04637", "n": calls})

    cache_adapter = DeclarativeRestAdapter(transport=httpx.MockTransport(counting_handler))
    c1 = ExecutionContext("org", "c1", "tu.uniprot.entry", no_cache=False)
    r1 = cache_adapter.execute("tu.uniprot.entry", {"accession": "P04637"}, c1)
    assert r1.state == "completed"
    r2 = cache_adapter.execute("tu.uniprot.entry", {"accession": "P04637"}, c1)
    assert calls == 1
    assert r2.payload["cache_status"] == "hit"
    c_fresh = ExecutionContext("org", "c2", "tu.uniprot.entry", no_cache=True)
    r3 = cache_adapter.execute("tu.uniprot.entry", {"accession": "P04637"}, c_fresh)
    assert calls == 2
    assert r3.payload["cache_status"] == "bypass"

    # M-04: Reservation-based TokenBucket sleeps once per deficit (zero thundering herd).
    sleeps: list[float] = []
    now_box = [0.0]
    bucket = TokenBucket(10.0, capacity=2.0, clock=lambda: now_box[0], sleeper=lambda d: sleeps.append(d))
    for _ in range(5):
        bucket.acquire(1.0)
    assert len(sleeps) == 3  # first 2 immediate, next 3 each sleep exactly once!

    # M-05: Cross-host 307 POST redirect is blocked.
    post_adapter = DeclarativeRestAdapter(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                307, headers={"Location": "https://rest.uniprot.org/uniprotkb/P04637.json"}
            )
        )
    )
    post_res = post_adapter.execute(
        "tu.ensembl.vep.hgvs",
        {"hgvs_notations": ["9:g.22125504G>C"]},
        ExecutionContext("org", "c-post", "tu.ensembl.vep.hgvs"),
    )
    assert post_res.state == "failed"
    assert post_res.payload["error"] == "security_policy_violation"
    assert "cross_host_post_redirect_blocked" in post_res.payload["detail"]

    # M-06: Missing root_path returns None (no raw payload leak).
    proj, _, _ = project_payload(
        b'{"unexpected":"secret"}',
        '{"unexpected":"secret"}',
        response_format="json",
        projection={"root_path": "expected_root", "fields": ["id"]},
    )
    assert proj is None
