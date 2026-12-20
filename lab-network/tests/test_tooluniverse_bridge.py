"""Tests for the scaled Harvard ToolUniverse declarative REST bridge pack."""

from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
LAB_NETWORK = REPO_ROOT / "lab-network"
if str(LAB_NETWORK) not in sys.path:
    sys.path.insert(0, str(LAB_NETWORK))

from engine.adapters.declarative_rest import DEFAULT_PACK_PATH, DeclarativeRestAdapter
from engine.catalog import ExecutionContext
from engine.verify_receipt import verify_receipt
from jsonschema import Draft202012Validator

COMPILER_PATH = REPO_ROOT / "scripts" / "import_tooluniverse_configs.py"

ORIGINAL_CURATED_IDS = frozenset(
    {
        "tu.alphafold.prediction",
        "tu.chebi.search",
        "tu.clinicaltrials.search",
        "tu.crossref.work",
        "tu.datacite.doi",
        "tu.ensembl.gene.lookup",
        "tu.ensembl.vep.hgvs",
        "tu.europepmc.search",
        "tu.interpro.entry",
        "tu.kegg.find.gene",
        "tu.kegg.get.entry",
        "tu.mychem.query",
        "tu.mygene.query",
        "tu.myvariant.query",
        "tu.openfda.drug.events",
        "tu.opentargets.search",
        "tu.optimade.mp.structures",
        "tu.pdbe.summary",
        "tu.pubchem.compound.name",
        "tu.pubchem.compound.props",
        "tu.rcsb.pdb.entry",
        "tu.reactome.pathway",
        "tu.ror.org.search",
        "tu.stringdb.interactions",
        "tu.uniprot.entry",
        "tu.uniprot.search",
    }
)


def _load_compiler():
    spec = importlib.util.spec_from_file_location(
        "import_tooluniverse_configs_bridge_test", COMPILER_PATH
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["import_tooluniverse_configs_bridge_test"] = module
    spec.loader.exec_module(module)
    return module


COMPILER = _load_compiler()


@pytest.fixture(scope="module")
def compiled_pack() -> dict:
    return json.loads(DEFAULT_PACK_PATH.read_text(encoding="utf-8"))


def test_pack_scale_diversity_and_determinism(compiled_pack: dict):
    tools = compiled_pack["tools"]
    assert compiled_pack["schema_version"] == "toorus.declarative_rest_pack.v1"
    assert compiled_pack["tool_count"] == len(tools)
    assert len(tools) >= 1200

    ids = [t["id"] for t in tools]
    assert ids == sorted(ids)
    assert len(set(ids)) == len(ids)

    assert ORIGINAL_CURATED_IDS <= set(ids)

    hosts = {urlsplit(t["url"]).hostname for t in tools}
    domains = {t["capability"].split(".")[0] for t in tools}
    assert len(hosts) >= 200
    assert len(domains) >= 20

    # Compactness: every description stays bounded to <= 300 chars.
    for tool in tools:
        assert 0 < len(tool["description"]) <= 300


def test_pack_passes_strict_validator_and_zero_auth_invariants(compiled_pack: dict):
    errors = COMPILER.validate_pack(compiled_pack)
    assert errors == []

    for tool in compiled_pack["tools"]:
        parts = urlsplit(tool["url"])
        assert parts.scheme == "https"
        assert parts.port in (None, 443)
        assert not parts.query
        assert not parts.fragment
        assert parts.username is None and parts.password is None
        assert tool["method"] in {"GET", "POST"}
        assert tool["response_format"] in {"json", "text"}
        assert "authorization" not in {k.lower() for k in tool.get("headers", {})}
        assert "x-api-key" not in {k.lower() for k in tool.get("headers", {})}
        Draft202012Validator.check_schema(tool["input_schema"])


def test_compiler_rejects_auth_async_binary_and_complex_query():
    cases = [
        # Required API key
        {
            "name": "NeedsKey_Tool",
            "description": "Requires API key.",
            "required_api_keys": ["SECRET_API_KEY"],
            "fields": {"endpoint": "https://api.example.org/data"},
        },
        # Required auth_header not in optional_api_keys
        {
            "name": "HeaderAuth_Tool",
            "description": "Requires header token.",
            "fields": {
                "endpoint": "https://api.example.org/data",
                "auth_header": {"env_var": "MY_KEY", "header": "x-api-key"},
            },
        },
        # Optional key known to require token in practice
        {
            "name": "Waqi_Tool",
            "description": "Needs token.",
            "optional_api_keys": ["WAQI_API_KEY"],
            "fields": {
                "endpoint": "https://api.waqi.info/feed/here/",
                "auth_param": {"env_var": "WAQI_API_KEY", "param": "token"},
            },
        },
        # Async polling tool
        {
            "name": "Async_Tool",
            "description": "Needs polling.",
            "fields": {"endpoint": "https://api.example.org/job", "is_async": True},
        },
        # Binary image format
        {
            "name": "Image_Tool",
            "description": "Returns PNG image.",
            "fields": {
                "endpoint": "https://api.example.org/img",
                "return_format": "PNG",
            },
        },
        # Complex embedded query template
        {
            "name": "ComplexQuery_Tool",
            "description": "Uses prefix template in query value.",
            "parameter": {
                "type": "object",
                "properties": {"symbol": {"type": "string"}},
                "required": ["symbol"],
            },
            "fields": {"endpoint": "https://api.cpicpgx.org/v1/gene?symbol=eq.{symbol}"},
        },
    ]
    for cfg in cases:
        with pytest.raises(ValueError):
            COMPILER.compile_tool_config(cfg, allow_embedded_query=True)


def test_compiler_handles_optional_key_text_query_split_and_graphql(tmp_path: Path):
    cfg_dir = tmp_path / "tu"
    cfg_dir.mkdir()
    configs = [
        # Optional FDA key + param_mapping + static params + embedded query
        {
            "name": "Example_OpenFDA_Test",
            "description": "x " * 250,  # > 300 chars, should truncate cleanly
            "optional_api_keys": ["FDA_API_KEY"],
            "parameter": {
                "type": "object",
                "properties": {"query": {"type": "string"}, "limit": {"type": "integer"}},
                "required": ["query"],
            },
            "fields": {
                "endpoint": "https://api.fda.gov/drug/label.json?sort=effective_time:desc",
                "auth_param": {"env_var": "FDA_API_KEY", "param": "api_key"},
                "param_mapping": {"query": "search"},
                "params": {"skip": 0},
            },
        },
        # Text return format
        {
            "name": "Example_FASTA_Fetch",
            "description": "Fetch raw FASTA sequence.",
            "parameter": {
                "type": "object",
                "properties": {"accession": {"type": "string"}},
                "required": ["accession"],
            },
            "fields": {
                "endpoint": "https://www.ebi.ac.uk/ena/browser/api/fasta/{accession}",
                "return_format": "TEXT",
            },
        },
        # GraphQL POST tool
        {
            "name": "Example_CIViC_Search",
            "description": "Search CIViC oncology diseases via GraphQL.",
            "type": "CIViCTool",
            "parameter": {
                "type": "object",
                "properties": {"name": {"type": "string"}, "limit": {"type": "integer"}},
                "required": ["name"],
            },
            "fields": {
                "operation_name": "GetDiseases",
                "query": "query GetDiseases($name: String!, $limit: Int) { diseases(name: $name, first: $limit) { nodes { id name } } }",
            },
        },
        # Should be skipped due to broken_apis subdir
    ]
    (cfg_dir / "sample.json").write_text(json.dumps(configs), encoding="utf-8")
    broken_dir = cfg_dir / "broken_apis"
    broken_dir.mkdir()
    (broken_dir / "bad.json").write_text(
        json.dumps(
            [
                {
                    "name": "Broken_Tool",
                    "description": "Should never compile.",
                    "fields": {"endpoint": "https://api.example.org/dead"},
                }
            ]
        ),
        encoding="utf-8",
    )

    preserve = {
        "schema_version": "toorus.declarative_rest_pack.v1",
        "tools": [
            {
                "id": "tu.curated.keep",
                "provider": "Curated",
                "capability": "science.curated",
                "description": "Preserved curated tool.",
                "method": "GET",
                "url": "https://rest.uniprot.org/uniprotkb/{accession}.json",
                "path_params": {"accession": "accession"},
                "query_params": {},
                "static_query_params": {},
                "body_params": {},
                "headers": {"Accept": "application/json"},
                "response_format": "json",
                "rate_limit_rps": 5.0,
                "cache_ttl_seconds": 300,
                "response_projection": {"max_bytes": 16384, "max_list_items": 20, "max_depth": 6},
                "evidence_kind": "archive",
                "license": "Apache-2.0",
                "source_name": "Example_OpenFDA_Test",  # collisions must yield to curated
                "input_schema": {
                    "$schema": "https://json-schema.org/draft/2020-12/schema",
                    "type": "object",
                    "properties": {"accession": {"type": "string"}},
                    "required": ["accession"],
                    "additionalProperties": False,
                },
            }
        ],
    }
    pack, rejected = COMPILER.compile_directory(cfg_dir, preserve_pack=preserve)
    assert COMPILER.validate_pack(pack) == []
    by_id = {t["id"]: t for t in pack["tools"]}
    assert "tu.curated.keep" in by_id
    assert "tu.example_openfda_test" not in by_id
    assert "tu.broken_tool" not in by_id
    assert by_id["tu.example_fasta_fetch"]["response_format"] == "text"

    gql = by_id["tu.example_civic_search"]
    assert gql["method"] == "POST"
    assert gql["url"] == "https://civicdb.org/api/graphql"
    assert gql["json_body_template"]["operationName"] == "GetDiseases"
    assert gql["json_body_template"]["variables"] == {"name": "$name", "limit": "$limit"}

    # Without preserve_pack, verify truncation + query split + param_mapping.
    pack2, _ = COMPILER.compile_directory(cfg_dir)
    fda = {t["id"]: t for t in pack2["tools"]}["tu.example_openfda_test"]
    assert len(fda["description"]) <= 300
    assert fda["url"] == "https://api.fda.gov/drug/label.json"
    assert fda["static_query_params"] == {
        "skip": "0",
        "sort": "effective_time:desc",
    }
    assert fda["query_params"] == {"limit": "limit", "query": "search"}
    assert any("skipped_subdir:broken_apis" in r["reason"] for r in rejected)


def test_adapter_fast_load_and_graphql_receipt_replay():
    t0 = time.perf_counter()
    adapter = DeclarativeRestAdapter()
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert elapsed_ms < 250.0, f"DeclarativeRestAdapter load took {elapsed_ms:.1f} ms"
    assert len(adapter._specs) >= 1200
    assert ORIGINAL_CURATED_IDS <= set(adapter._specs)

    seen: list[tuple[str, str, dict]] = []

    def mock_handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            body = json.loads(request.content.decode("utf-8"))
            seen.append((request.method, str(request.url), body))
            return httpx.Response(200, json={"data": {"diseases": {"nodes": [{"id": 1, "name": "Melanoma"}]}}})
        seen.append((request.method, str(request.url), {}))
        return httpx.Response(200, json={"molecule_chembl_id": "CHEMBL25"})

    mock_adapter = DeclarativeRestAdapter(transport=httpx.MockTransport(mock_handler))

    # Exercise a newly compiled GraphQL POST tool
    civic_ctx = ExecutionContext("org", "c-civic", "tu.civic_search_diseases")
    civic_res = mock_adapter.execute("tu.civic_search_diseases", {"name": "melanoma"}, civic_ctx)
    assert civic_res.state == "completed"
    assert verify_receipt(civic_res.payload["empirical_receipt"])["verified"] is True
    assert seen[0][0] == "POST"
    assert seen[0][1] == "https://civicdb.org/api/graphql"
    assert seen[0][2]["variables"]["name"] == "melanoma"

    # Exercise a newly compiled slash-endpoint ChEMBL GET tool
    chembl_ctx = ExecutionContext("org", "c-chembl", "tu.chembl_get_molecule")
    chembl_res = mock_adapter.execute("tu.chembl_get_molecule", {"chembl_id": "CHEMBL25"}, chembl_ctx)
    assert chembl_res.state == "completed"
    assert chembl_res.payload["data"]["molecule_chembl_id"] == "CHEMBL25"
    assert verify_receipt(chembl_res.payload["empirical_receipt"])["verified"] is True


def test_python_class_ast_extractor_and_unlocked_providers(compiled_pack: dict):
    by_id = {t["id"]: t for t in compiled_pack["tools"]}
    # Verify newly unlocked Python-class REST/GraphQL tools exist with exact URLs & formats.
    assert by_id["tu.ensembl_get_alignment"]["url"].startswith("https://rest.ensembl.org/")
    assert by_id["tu.reactome_get_complex"]["url"].startswith("https://reactome.org/ContentService/")
    assert by_id["tu.get_assembly_info_by_pdb_id"]["url"] == "https://data.rcsb.org/rest/v1/core/entry/{id}"
    assert by_id["tu.get_assembly_info_by_pdb_id"]["path_params"] == {"pdb_id": "id"}
    assert by_id["tu.opentargets_drug_pharmacogenomics_data"]["url"] == "https://api.platform.opentargets.org/api/v4/graphql"
    assert by_id["tu.opentargets_drug_pharmacogenomics_data"]["method"] == "POST"
    assert by_id["tu.alliance_get_disease"]["url"] == "https://www.alliancegenome.org/api/disease/{disease_id}"
    assert by_id["tu.kegg_convert_ids"]["url"] == "https://rest.kegg.jp/conv/{target_db}/{kegg_id}"
    assert by_id["tu.kegg_convert_ids"]["response_format"] == "text"
    assert by_id["tu.openneuro_get_dataset"]["url"] == "https://openneuro.org/crn/graphql"
    assert by_id["tu.openneuro_get_dataset"]["method"] == "POST"
    assert by_id["tu.cellatlasapprox_data_sources"]["url"] == "https://api.atlasapprox.org/v1/data_sources"

    # Verify AST safety gates block hardcoded keys, local ML imports, and auth headers.
    assert COMPILER._module_is_unsafe_or_auth_gated('BIOPORTAL_API_KEY = "8b5b7825-538d-40e0-9e9e"')
    assert COMPILER._module_is_unsafe_or_auth_gated("import subprocess\n")
    assert COMPILER._module_is_unsafe_or_auth_gated("import torch\n")
    assert COMPILER._module_is_unsafe_or_auth_gated('headers = {"Authorization": f"Bearer {tok}"}')
    assert not COMPILER._module_is_unsafe_or_auth_gated(
        'BASE = "https://api.example.org/v1"\nrequests.get(f"{BASE}/items")'
    )
