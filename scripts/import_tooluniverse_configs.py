"""Offline compiler for Apache-2.0 Harvard ToolUniverse declarative REST configs.

Compiles a directory of ToolUniverse ``tool_config`` JSON files into a compact,
deterministic, security-vetted TOORUS declarative REST pack
(``toorus.declarative_rest_pack.v1``).

Strictly filters to remote HTTPS GET/POST REST tools:
- Rejects local Python, ML, PyTorch, HuggingFace, shell, and subprocess tools.
- Rejects non-HTTPS URLs, URL userinfo, non-443 ports, path traversal, and
  private/loopback/link-local/metadata/reserved hosts.
- Normalizes parameter schemas to valid JSON Schema Draft 2020-12.
- Attaches ``capability``, ``provider``, ``rate_limit_rps``, and
  ``response_projection`` metadata.

Also provides ``--validate <pack.json>`` to verify an existing pack against all
schema and security invariants.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from jsonschema import Draft202012Validator, SchemaError

PACK_SCHEMA_VERSION = "toorus.declarative_rest_pack.v1"
DRAFT_2020_12 = "https://json-schema.org/draft/2020-12/schema"
ALLOWED_METHODS = frozenset({"GET", "POST"})
ALLOWED_RESPONSE_FORMATS = frozenset({"json", "text"})
TEXT_RETURN_FORMATS = frozenset({"text", "txt", "tsv", "csv", "fasta", "xml", "embl", "plain", "rdf"})
BINARY_RETURN_FORMATS = frozenset({"png", "jpg", "jpeg", "gif", "pdf", "svg", "zip", "gz", "binary", "octet-stream", "webp", "tiff"})
SKIP_DATA_SUBDIRS = frozenset({"schemas", "broken_apis", "remote_tools", "packages"})
MAX_DESCRIPTION_CHARS = 300
REQUIRED_TOKEN_OPTIONAL_KEYS = frozenset({"WAQI_API_KEY"})

# Verified HTTPS base URLs derived from ToolUniverse v1.6.4 REST tool classes.
TOOL_CLASS_BASE_URLS: dict[str, str] = {
    "ChEMBLRESTTool": "https://www.ebi.ac.uk/chembl/api/data",
    "PubChemRESTTool": "https://pubchem.ncbi.nlm.nih.gov/rest/pug",
    "IEDBTool": "https://query-api.iedb.org",
    "OpenAlexRESTTool": "https://api.openalex.org",
    "STRINGRESTTool": "https://string-db.org/api",
    "AlphaFoldRESTTool": "https://alphafold.ebi.ac.uk/api",
    "CDCRESTTool": "https://data.cdc.gov",
    "ICD10Tool": "https://clinicaltables.nlm.nih.gov/api",
    "ClinVarSearchVariants": "https://eutils.ncbi.nlm.nih.gov/entrez/eutils",
    "ClinVarGetVariantDetails": "https://eutils.ncbi.nlm.nih.gov/entrez/eutils",
    "ClinVarGetClinicalSignificance": "https://eutils.ncbi.nlm.nih.gov/entrez/eutils",
    "dbSNPGetVariantByRsID": "https://eutils.ncbi.nlm.nih.gov/entrez/eutils",
    "dbSNPSearchByGene": "https://eutils.ncbi.nlm.nih.gov/entrez/eutils",
    "dbSNPGetFrequencies": "https://eutils.ncbi.nlm.nih.gov/entrez/eutils",
    "GEOSearchDatasets": "https://eutils.ncbi.nlm.nih.gov/entrez/eutils",
    "GEOGetDatasetInfo": "https://eutils.ncbi.nlm.nih.gov/entrez/eutils",
    "GEOGetSampleInfo": "https://eutils.ncbi.nlm.nih.gov/entrez/eutils",
    "KEGGSearchPathway": "https://rest.kegg.jp",
    "KEGGGetPathwayInfo": "https://rest.kegg.jp",
    "KEGGFindGenes": "https://rest.kegg.jp",
    "KEGGGetGeneInfo": "https://rest.kegg.jp",
    "KEGGListOrganisms": "https://rest.kegg.jp",
    "ODPHPMyHealthfinder": "https://odphp.health.gov/myhealthfinder/api/v4",
    "ODPHPItemList": "https://odphp.health.gov/myhealthfinder/api/v4",
    "ODPHPTopicSearch": "https://odphp.health.gov/myhealthfinder/api/v4",
    "ODPHPOutlinkFetch": "https://odphp.health.gov/myhealthfinder/api/v4",
}

CIVIC_GRAPHQL_URL = "https://civicdb.org/api/graphql"

TOOL_ID_RE = re.compile(r"^[a-zA-Z0-9_.:/-]{1,200}$")
PLACEHOLDER_RE = re.compile(r"\{([^{}]+)\}")
PARAM_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")

FORBIDDEN_TOOL_TYPE_MARKERS = (
    "python",
    "local",
    "shell",
    "bash",
    "subprocess",
    "command",
    "cli",
    "exec",
    "script",
    "torch",
    "pytorch",
    "tensorflow",
    "jax",
    "huggingface",
    "transformers",
    "sklearn",
    "mlmodel",
    "ml_tool",
    "modeltool",
    "embed",
    "llm",
    "agent",
    "docker",
    "mcp",
)

FORBIDDEN_FIELD_KEYS = frozenset(
    {
        "command",
        "cmd",
        "shell",
        "script",
        "code",
        "source_code",
        "python_path",
        "module",
        "callable",
        "entrypoint",
        "model_path",
        "weights_path",
        "torch_device",
        "executable",
        "binary",
        "working_dir",
        "env_exec",
        "subprocess",
    }
)

FORBIDDEN_HOSTS = frozenset(
    {
        "localhost",
        "metadata",
        "metadata.google.internal",
        "metadata.goog",
        "instance-data",
    }
)

FORBIDDEN_HOST_SUFFIXES = (
    ".localhost",
    ".local",
    ".internal",
    ".home.arpa",
    ".localdomain",
)

STRIPPED_HEADER_NAMES = frozenset(
    {
        "host",
        "cookie",
        "set-cookie",
        "authorization",
        "proxy-authorization",
        "x-api-key",
        "connection",
        "content-length",
        "transfer-encoding",
    }
)

TYPE_ALIASES = {
    "str": "string",
    "text": "string",
    "int": "integer",
    "long": "integer",
    "float": "number",
    "double": "number",
    "bool": "boolean",
    "list": "array",
    "dict": "object",
    "map": "object",
    "any": "string",
}

HOST_DEFAULTS: dict[str, tuple[str, float]] = {
    "rest.uniprot.org": ("UniProt", 5.0),
    "data.rcsb.org": ("RCSB PDB", 5.0),
    "alphafold.ebi.ac.uk": ("AlphaFold DB", 5.0),
    "reactome.org": ("Reactome", 4.0),
    "rest.ensembl.org": ("Ensembl", 5.0),
    "www.ebi.ac.uk": ("EMBL-EBI", 5.0),
    "clinicaltrials.gov": ("ClinicalTrials.gov", 3.0),
    "pubchem.ncbi.nlm.nih.gov": ("PubChem", 4.0),
    "eutils.ncbi.nlm.nih.gov": ("NCBI E-utilities", 3.0),
    "string-db.org": ("STRING DB", 2.0),
    "rest.kegg.jp": ("KEGG", 2.0),
    "api.platform.opentargets.org": ("Open Targets", 4.0),
    "myvariant.info": ("MyVariant.info", 5.0),
    "mygene.info": ("MyGene.info", 5.0),
    "mychem.info": ("MyChem.info", 5.0),
    "api.crossref.org": ("Crossref", 5.0),
    "api.datacite.org": ("DataCite", 5.0),
    "api.ror.org": ("ROR", 5.0),
    "api.openalex.org": ("OpenAlex", 5.0),
    "api.semanticscholar.org": ("Semantic Scholar", 1.0),
    "api.fda.gov": ("OpenFDA", 3.0),
    "optimade.materialsproject.org": ("Materials Project OPTIMADE", 3.0),
    "www.cbioportal.org": ("cBioPortal", 3.0),
    "www.proteinatlas.org": ("Human Protein Atlas", 3.0),
    "gnomad.broadinstitute.org": ("gnomAD", 2.0),
    "civicdb.org": ("CIViC", 3.0),
    "query-api.iedb.org": ("IEDB", 3.0),
    "www.encodeproject.org": ("ENCODE", 3.0),
    "jaspar.elixir.no": ("JASPAR", 4.0),
    "rxnav.nlm.nih.gov": ("NLM RxNorm", 4.0),
    "api.cpicpgx.org": ("CPIC", 3.0),
    "api.gbif.org": ("GBIF", 4.0),
    "api.obis.org": ("OBIS", 4.0),
    "api.catalogueoflife.org": ("Catalogue of Life", 3.0),
    "www.marinespecies.org": ("WoRMS", 3.0),
    "ccmc.gsfc.nasa.gov": ("NASA CCMC", 2.0),
    "api.worldbank.org": ("World Bank", 4.0),
    "zenodo.org": ("Zenodo", 3.0),
    "datadryad.org": ("Dryad", 3.0),
    "api.figshare.com": ("Figshare", 3.0),
    "data.cdc.gov": ("CDC Open Data", 3.0),
    "clinicaltables.nlm.nih.gov": ("NLM Clinical Tables", 4.0),
    "odphp.health.gov": ("ODPHP Health.gov", 3.0),
    "neurovault.org": ("NeuroVault", 3.0),
    "modeldb.science": ("ModelDB", 3.0),
    "massbank.eu": ("MassBank Europe", 3.0),
    "www.crystallography.net": ("Crystallography Open Database", 2.0),
    "paleobiodb.org": ("Paleobiology Database", 3.0),
    "api.bmrb.io": ("BMRB", 3.0),
    "www.sasbdb.org": ("SASBDB", 3.0),
    "rnacentral.org": ("RNAcentral", 4.0),
    "gtexportal.org": ("GTEx Portal", 3.0),
    "ratgtex.org": ("RatGTEx", 3.0),
    "api.gdc.cancer.gov": ("NCI GDC", 3.0),
    "services.cancerimagingarchive.net": ("TCIA", 2.0),
    "bio.tools": ("bio.tools", 4.0),
    "www.omicsdi.org": ("OmicsDI", 3.0),
    "www.guidetopharmacology.org": ("GtoPdb", 3.0),
    "icite.od.nih.gov": ("NIH iCite", 3.0),
    "dailymed.nlm.nih.gov": ("DailyMed", 3.0),
    "klifs.net": ("KLIFS", 3.0),
    "www.humanmine.org": ("HumanMine", 3.0),
    "www.mousemine.org": ("MouseMine", 3.0),
    "ghoapi.azureedge.net": ("WHO GHO", 3.0),
    "ssd.jpl.nasa.gov": ("NASA JPL Horizons", 2.0),
    "api.weather.gov": ("NWS Weather", 3.0),
    "coastwatch.pfeg.noaa.gov": ("NOAA ERDDAP", 3.0),
    "api.opencitations.net": ("OpenCitations", 4.0),
    "dataverse.harvard.edu": ("Harvard Dataverse", 3.0),
    "rest.variantvalidator.org": ("VariantValidator", 3.0),
    "genenetwork.org": ("GeneNetwork", 3.0),
    "www.openml.org": ("OpenML", 3.0),
    "www.fpbase.org": ("FPbase", 3.0),
    "pdb-redo.eu": ("PDB-REDO", 3.0),
    "huggingface.co": ("Hugging Face Hub", 3.0),
    "api.open-meteo.com": ("Open-Meteo", 4.0),
    "disease.sh": ("disease.sh", 3.0),
}

CAPABILITY_HINTS: tuple[tuple[str, str], ...] = (
    ("uniprot", "protein.uniprot"),
    ("alphafold", "protein.structure"),
    ("rcsb", "protein.structure"),
    ("pdbe", "protein.structure"),
    ("emdb", "protein.structure"),
    ("sasbdb", "protein.structure"),
    ("bmrb", "protein.nmr"),
    ("interpro", "protein.domain"),
    ("stringdb", "protein.interaction"),
    ("string_", "protein.interaction"),
    ("intact", "protein.interaction"),
    ("proteins_api", "protein.annotation"),
    ("proteinatlas", "protein.expression"),
    ("hpa_", "protein.expression"),
    ("reactome", "bio.pathway"),
    ("kegg", "bio.pathway"),
    ("biomodels", "bio.modeling"),
    ("modeldb", "neuro.modeling"),
    ("neurovault", "neuro.imaging"),
    ("ensembl", "genomics.ensembl"),
    ("mygene", "genomics.gene"),
    ("myvariant", "genomics.variant"),
    ("clinvar", "genomics.variant"),
    ("dbsnp", "genomics.variant"),
    ("gnomad", "genomics.variant"),
    ("eva_", "genomics.variant"),
    ("civic", "genomics.oncology"),
    ("cbioportal", "genomics.oncology"),
    ("gdc_", "genomics.oncology"),
    ("encode", "genomics.epigenetics"),
    ("remap", "genomics.epigenetics"),
    ("regulomedb", "genomics.regulation"),
    ("jaspar", "genomics.regulation"),
    ("gtex", "genomics.expression"),
    ("arrayexpress", "genomics.expression"),
    ("geo_", "genomics.expression"),
    ("rnacentral", "genomics.rna"),
    ("ena_", "genomics.sequence"),
    ("dbfetch", "genomics.sequence"),
    ("metabolights", "metabolomics.studies"),
    ("massbank", "chemistry.spectra"),
    ("pride_", "proteomics.studies"),
    ("mgnify", "microbiome.metagenomics"),
    ("iedb", "immunology.epitope"),
    ("chembl", "chemistry.bioactivity"),
    ("pubchem", "chemistry.properties"),
    ("chebi", "chemistry.ontology"),
    ("mychem", "chemistry.properties"),
    ("lotus", "chemistry.natural_products"),
    ("klifs", "chemistry.kinase"),
    ("cod_", "materials.crystallography"),
    ("optimade", "materials.structure"),
    ("opentargets", "drug.targets"),
    ("gtopdb", "drug.pharmacology"),
    ("cpic", "drug.pharmacogenomics"),
    ("rxnorm", "drug.nomenclature"),
    ("rxnav", "drug.nomenclature"),
    ("dailymed", "drug.labels"),
    ("openfda", "regulatory.fda"),
    ("fda_", "regulatory.fda"),
    ("icd10", "clinical.coding"),
    ("cdc_", "epidemiology.public_health"),
    ("disease_", "epidemiology.public_health"),
    ("odphp", "clinical.guidelines"),
    ("magicapp", "clinical.guidelines"),
    ("medlineplus", "clinical.health_info"),
    ("clinicaltrials", "clinical.trials"),
    ("tcia", "imaging.medical"),
    ("idr_", "imaging.microscopy"),
    ("europepmc", "literature.search"),
    ("epmc_", "literature.search"),
    ("pubmed", "literature.search"),
    ("openalex", "literature.search"),
    ("semanticscholar", "literature.search"),
    ("dblp", "literature.search"),
    ("icite", "literature.citations"),
    ("crossref", "literature.audit"),
    ("datacite", "literature.doi"),
    ("zenodo", "literature.repository"),
    ("dryad", "literature.repository"),
    ("figshare", "literature.repository"),
    ("biostudies", "bio.repository"),
    ("omicsdi", "bio.repository"),
    ("biotools", "bio.software"),
    ("bioconductor", "bio.software"),
    ("anaconda", "software.packages"),
    ("github", "software.repository"),
    ("gbif", "ecology.biodiversity"),
    ("obis", "ecology.marine"),
    ("worms", "ecology.taxonomy"),
    ("catalogueoflife", "ecology.taxonomy"),
    ("paleobio", "earth.paleobiology"),
    ("nasa", "astro.space_weather"),
    ("ccmc", "astro.space_weather"),
    ("donki", "astro.space_weather"),
    ("worldbank", "earth.economics"),
    ("ceda", "earth.climate"),
    ("ror", "facilities.global"),
    ("panelapp", "clinical.genetics"),
    ("mousemine", "genomics.model_organism"),
    ("humanmine", "genomics.gene"),
    ("flymine", "genomics.model_organism"),
    ("variantvalidator", "genomics.variant"),
    ("ncbigene", "genomics.gene"),
    ("genenetwork", "genomics.genetics"),
    ("litvar", "literature.variants"),
    ("opencitations", "literature.citations"),
    ("dataverse", "literature.repository"),
    ("whogho", "epidemiology.public_health"),
    ("diseasesh", "epidemiology.public_health"),
    ("jplhorizons", "astro.ephemeris"),
    ("nws_", "earth.weather"),
    ("open-meteo", "earth.weather"),
    ("erddap", "earth.oceanography"),
    ("nominatim", "earth.geocoding"),
    ("openml", "ml.datasets"),
    ("huggingface", "ml.registry"),
    ("fpbase", "protein.fluorescence"),
    ("pdb_redo", "protein.structure"),
    ("channelsdb", "protein.structure"),
    ("col_", "ecology.taxonomy"),
    ("ebird", "ecology.biodiversity"),
    ("powo", "ecology.botany"),
    ("mibig", "microbiome.biosynthesis"),
    ("cran_", "software.packages"),
    ("identifiersorg", "bio.identifiers"),
)

DEFAULT_PROJECTION: dict[str, Any] = {
    "max_bytes": 16384,
    "max_list_items": 20,
    "max_depth": 6,
}


def validate_https_url(url: str) -> str:
    """Validate that a declarative URL template is safe public HTTPS only."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("url must be a non-empty string")
    raw = url.strip()
    if any(ch.isspace() or ord(ch) < 0x20 for ch in raw):
        raise ValueError("url contains control characters or whitespace")
    parts = urlsplit(raw)
    if parts.scheme.lower() != "https":
        raise ValueError(f"only https:// URLs are allowed, got {parts.scheme!r}")
    if parts.username is not None or parts.password is not None:
        raise ValueError("url must not contain userinfo credentials")
    if parts.fragment:
        raise ValueError("url must not contain a fragment")
    if parts.query:
        raise ValueError(
            "url template must not embed query parameters; use static_query_params"
        )
    if parts.port is not None and parts.port != 443:
        raise ValueError(f"only port 443 is allowed for HTTPS URLs, got {parts.port}")

    host = (parts.hostname or "").lower().rstrip(".")
    if not host:
        raise ValueError("url is missing a hostname")
    if host in FORBIDDEN_HOSTS or host.endswith(FORBIDDEN_HOST_SUFFIXES):
        raise ValueError(f"disallowed internal or local host: {host!r}")

    # Reject raw IP literals that are non-global (private, loopback, link-local, etc.).
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        addr = None
    if addr is not None:
        if (
            addr.is_private
            or addr.is_loopback
            or addr.is_link_local
            or addr.is_multicast
            or addr.is_reserved
            or addr.is_unspecified
        ):
            raise ValueError(f"disallowed non-public IP host: {host!r}")
        raise ValueError(f"raw IP literals are disallowed for REST packs: {host!r}")

    # Ensure hostname has a dot (blocks single-label internal DNS names).
    if "." not in host:
        raise ValueError(f"single-label host disallowed: {host!r}")

    # Validate path segments for traversal.
    for segment in parts.path.split("/"):
        if segment in {".", ".."}:
            raise ValueError("url path contains traversal segment")

    # Validate placeholders appear only in path and match strict identifiers.
    placeholders = PLACEHOLDER_RE.findall(raw)
    path_placeholders = PLACEHOLDER_RE.findall(parts.path)
    if len(placeholders) != len(path_placeholders):
        raise ValueError("placeholders are only permitted inside the URL path")
    for name in path_placeholders:
        if not PARAM_NAME_RE.match(name):
            raise ValueError(f"invalid URL path placeholder: {name!r}")

    return raw


def _is_forbidden_local_tool(config: dict[str, Any]) -> str | None:
    """Return a rejection reason if a ToolUniverse config represents a local/ML/shell tool."""
    tool_type = str(
        config.get("type")
        or config.get("tool_type")
        or config.get("toolType")
        or config.get("category")
        or ""
    ).lower()
    for marker in FORBIDDEN_TOOL_TYPE_MARKERS:
        if marker in tool_type:
            return f"rejected_local_or_ml_tool_type:{tool_type}"

    fields = config.get("fields")
    if isinstance(fields, dict):
        bad_keys = sorted(FORBIDDEN_FIELD_KEYS & {k.lower() for k in fields})
        if bad_keys:
            return f"rejected_forbidden_fields:{','.join(bad_keys)}"

    bad_top = sorted(FORBIDDEN_FIELD_KEYS & {k.lower() for k in config})
    if bad_top:
        return f"rejected_forbidden_top_fields:{','.join(bad_top)}"

    if config.get("is_local") is True or config.get("local") is True:
        return "rejected_local_flag"
    if config.get("requires_gpu") is True or config.get("requires_torch") is True:
        return "rejected_ml_runtime_flag"
    return None


def _normalize_schema_node(node: Any) -> dict[str, Any]:
    """Recursively normalize a ToolUniverse JSON Schema node to Draft 2020-12."""
    if not isinstance(node, dict):
        return {"type": "string"}
    out: dict[str, Any] = {}
    for key, value in node.items():
        if key in {"$schema", "required"}:
            continue
        if key == "type":
            if isinstance(value, str):
                out["type"] = TYPE_ALIASES.get(value.lower(), value.lower())
            elif isinstance(value, list):
                out["type"] = [
                    TYPE_ALIASES.get(str(v).lower(), str(v).lower()) for v in value
                ]
            continue
        if key == "properties" and isinstance(value, dict):
            nested_props: dict[str, Any] = {}
            nested_req: list[str] = []
            for pname, pschema in value.items():
                if isinstance(pschema, dict) and pschema.get("required") is True:
                    nested_req.append(pname)
                nested_props[pname] = _normalize_schema_node(pschema)
            out["properties"] = nested_props
            raw_req = node.get("required")
            if isinstance(raw_req, list):
                for item in raw_req:
                    if (
                        isinstance(item, str)
                        and item in nested_props
                        and item not in nested_req
                    ):
                        nested_req.append(item)
            if nested_req:
                out["required"] = nested_req
            continue
        if key == "items":
            if isinstance(value, dict):
                out["items"] = _normalize_schema_node(value)
            elif isinstance(value, list):
                out["prefixItems"] = [_normalize_schema_node(v) for v in value]
            continue
        if key in {"anyOf", "oneOf", "allOf"} and isinstance(value, list):
            out[key] = [_normalize_schema_node(v) for v in value]
            continue
        if key == "exclusiveMinimum" and isinstance(value, bool):
            if value and "minimum" in node and isinstance(node["minimum"], (int, float)):
                out["exclusiveMinimum"] = node["minimum"]
            continue
        if key == "exclusiveMaximum" and isinstance(value, bool):
            if value and "maximum" in node and isinstance(node["maximum"], (int, float)):
                out["exclusiveMaximum"] = node["maximum"]
            continue
        if key == "nullable" and isinstance(value, bool):
            continue
        out[key] = value
    if "required" not in out and isinstance(node.get("required"), list):
        props = out.get("properties")
        if isinstance(props, dict):
            valid_req = [
                r
                for r in dict.fromkeys(node["required"])
                if isinstance(r, str) and r in props
            ]
            if valid_req:
                out["required"] = valid_req
    return out


def normalize_parameter_schema(raw_schema: Any) -> dict[str, Any]:
    """Convert any ToolUniverse parameter schema into a validated Draft 2020-12 object schema."""
    if raw_schema is None:
        raw_schema = {}
    if not isinstance(raw_schema, dict):
        raise TypeError("parameter schema must be a JSON object")

    normalized = _normalize_schema_node(raw_schema)
    props = normalized.get("properties")
    if not isinstance(props, dict):
        # Support flat shorthand {"param_name": {"type": "string"}} if no "properties" key.
        if normalized and "type" not in normalized:
            props = {k: _normalize_schema_node(v) for k, v in raw_schema.items()}
            required = [
                k
                for k, v in raw_schema.items()
                if isinstance(v, dict) and v.get("required") is True
            ]
            normalized = {"type": "object", "properties": props, "required": required}
        else:
            props = {}
            normalized["properties"] = props

    normalized.setdefault("type", "object")
    if normalized["type"] != "object":
        raise ValueError("top-level parameter schema must have type 'object'")

    req = normalized.get("required", [])
    if not isinstance(req, list):
        req = []
    normalized["required"] = [
        name for name in dict.fromkeys(req) if isinstance(name, str) and name in props
    ]
    normalized.setdefault("additionalProperties", False)

    schema = {"$schema": DRAFT_2020_12, **normalized}
    Draft202012Validator.check_schema(schema)
    return schema


def _slug_tool_id(name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", ".", name.strip()).strip(".")
    cleaned = re.sub(r"\.{2,}", ".", cleaned).lower()
    if not cleaned:
        raise ValueError("tool name cannot be empty")
    if not cleaned.startswith("tu."):
        cleaned = f"tu.{cleaned}"
    if not TOOL_ID_RE.match(cleaned):
        raise ValueError(f"normalized tool id invalid: {cleaned!r}")
    return cleaned


def _infer_provider_and_rps(
    host: str, explicit_provider: Any, explicit_rps: Any, default_rps: float
) -> tuple[str, float]:
    default_provider, host_rps = HOST_DEFAULTS.get(
        host, (host.split(".")[-2].capitalize(), default_rps)
    )
    provider = (
        str(explicit_provider).strip()
        if isinstance(explicit_provider, str) and explicit_provider.strip()
        else default_provider
    )
    rps = host_rps
    if isinstance(explicit_rps, (int, float)) and not isinstance(explicit_rps, bool):
        rps = float(explicit_rps)
    if rps <= 0 or rps > 100:
        raise ValueError(f"rate_limit_rps must be in (0, 100], got {rps}")
    return provider, rps


def _infer_capability(tool_id: str, explicit_cap: Any) -> str:
    if isinstance(explicit_cap, str) and explicit_cap.strip():
        return explicit_cap.strip()
    lower = tool_id.lower()
    for needle, cap in CAPABILITY_HINTS:
        if needle in lower:
            return cap
    return "science.rest"


def _normalize_param_map(raw: Any) -> dict[str, str]:
    if raw is None:
        return {}
    if isinstance(raw, list):
        return {str(k): str(k) for k in raw if isinstance(k, str) and k.strip()}
    if isinstance(raw, dict):
        return {
            str(k): str(v)
            for k, v in raw.items()
            if isinstance(k, str) and isinstance(v, str) and k.strip() and v.strip()
        }
    raise ValueError("param mapping must be a list or dict")


def _sanitize_headers(raw: Any) -> dict[str, str]:
    if not isinstance(raw, dict):
        return {}
    safe: dict[str, str] = {}
    for k, v in raw.items():
        if not isinstance(k, str) or not isinstance(v, str):
            continue
        if k.lower() in STRIPPED_HEADER_NAMES:
            continue
        if any(ch in k or ch in v for ch in ("\r", "\n")):
            continue
        safe[k.strip()] = v.strip()
    return safe


def _check_requires_auth(config: dict[str, Any], fields: dict[str, Any]) -> str | None:
    """Reject tools that require API keys, tokens, or credentials."""
    req_keys = config.get("required_api_keys") or fields.get("required_api_keys")
    if req_keys:
        return f"rejected_requires_api_keys:{req_keys}"
    if config.get("auth_required") is True or fields.get("auth_required") is True:
        return "rejected_auth_required"
    if config.get("requires_auth") is True or fields.get("requires_auth") is True:
        return "rejected_auth_required"
    opt_raw = config.get("optional_api_keys") or fields.get("optional_api_keys") or []
    opt_keys = {str(k) for k in opt_raw} if isinstance(opt_raw, list) else set()
    for auth_key in ("auth_header", "auth_param"):
        auth_cfg = fields.get(auth_key)
        if not auth_cfg:
            continue
        env_var = auth_cfg.get("env_var") if isinstance(auth_cfg, dict) else None
        if not env_var or str(env_var) not in opt_keys or str(env_var) in REQUIRED_TOKEN_OPTIONAL_KEYS:
            return f"rejected_required_{auth_key}:{env_var or 'unknown'}"
    return None


def _truncate_description(desc: str, max_chars: int = MAX_DESCRIPTION_CHARS) -> str:
    clean = " ".join(desc.split())
    if len(clean) <= max_chars:
        return clean
    clipped = clean[: max_chars - 3]
    if " " in clipped[max_chars // 2 :]:
        clipped = clipped.rsplit(" ", 1)[0]
    return clipped.rstrip(" ,;:-") + "..."


def _split_embedded_query(raw_url: str) -> tuple[str, dict[str, str], dict[str, str]]:
    """Split pure static or simple {param} query items out of a ToolUniverse endpoint URL."""
    parts = urlsplit(raw_url)
    if not parts.query:
        return raw_url, {}, {}
    static_q: dict[str, str] = {}
    dyn_q: dict[str, str] = {}
    simple_ph = re.compile(r"^\{([A-Za-z_][A-Za-z0-9_]*)\}$")
    for k, v in parse_qsl(parts.query, keep_blank_values=True):
        if "{" in k:
            raise ValueError(f"unsupported templated query key: {k!r}")
        if "{" in v:
            m = simple_ph.match(v)
            if not m:
                raise ValueError(f"unsupported templated query value: {k}={v!r}")
            dyn_q[m.group(1)] = k
        else:
            static_q[k] = v
    clean_url = parts._replace(query="", fragment="").geturl()
    return clean_url, static_q, dyn_q


def _resolve_url_from_fields(
    fields: dict[str, Any], *, tool_type: str = "", allow_class_base_url: bool = False
) -> str:
    raw_url = fields.get("url") or fields.get("url_template")
    endpoint = fields.get("endpoint") or fields.get("path")
    base_url = fields.get("base_url")
    if isinstance(raw_url, str) and raw_url.strip():
        return raw_url.strip()
    if isinstance(endpoint, str) and endpoint.strip():
        ep = endpoint.strip()
        if ep.startswith(("http://", "https://", "ftp://", "file://")):
            return ep
        if isinstance(base_url, str) and base_url.strip():
            return base_url.strip().rstrip("/") + "/" + ep.lstrip("/")
        if allow_class_base_url and ep.startswith("/") and tool_type in TOOL_CLASS_BASE_URLS:
            bu = TOOL_CLASS_BASE_URLS[tool_type]
            if tool_type == "PubChemRESTTool" and fields.get("use_pugview"):
                bu = "https://pubchem.ncbi.nlm.nih.gov/rest/pug_view"
            return bu.rstrip("/") + "/" + ep.lstrip("/")
        raise ValueError("relative fields.endpoint requires fields.base_url")
    if allow_class_base_url and tool_type == "CIViCTool" and isinstance(fields.get("query"), str):
        return CIVIC_GRAPHQL_URL
    raise ValueError("missing fields.url or fields.endpoint")


def _infer_response_format(fields: dict[str, Any]) -> str:
    explicit = fields.get("response_format")
    if explicit is not None:
        fmt = str(explicit).lower().strip()
        if fmt not in ALLOWED_RESPONSE_FORMATS:
            raise ValueError(f"unsupported response_format {fmt!r}")
        return fmt
    ret_fmt = str(fields.get("return_format") or "").lower().strip()
    if not ret_fmt or ret_fmt == "json":
        return "json"
    if ret_fmt in TEXT_RETURN_FORMATS:
        return "text"
    if ret_fmt in BINARY_RETURN_FORMATS:
        raise ValueError(f"unsupported binary return_format {ret_fmt!r}")
    return "json"


def _build_graphql_body_template(
    query: str,
    fields: dict[str, Any],
    schema_props: set[str],
    required_props: set[str],
) -> tuple[dict[str, Any], str]:
    """Build a safe GraphQL json_body_template for ToolUniverse gnomAD/CIViC configs."""
    if fields.get("derived_variables") or fields.get("array_wrap"):
        raise ValueError("graphql tool uses derived_variables or array_wrap")
    var_map = fields.get("variable_map") or fields.get("param_map") or {}
    if not isinstance(var_map, dict):
        var_map = {}
    defaults = fields.get("default_variables") or fields.get("variable_defaults") or {}
    if not isinstance(defaults, dict):
        defaults = {}

    # Parse variable declarations from the GraphQL query header.
    header_match = re.search(r"\(([^)]*)\)", query)
    declared: dict[str, bool] = {}
    if header_match:
        for vm in re.finditer(r"\$([A-Za-z_][A-Za-z0-9_]*)\s*:\s*([^,)=\s]+)", header_match.group(1)):
            declared[vm.group(1)] = vm.group(2).endswith("!")

    reverse_map = {str(v): str(k) for k, v in var_map.items()}
    variables: dict[str, Any] = {}
    for gvar, is_non_null in declared.items():
        if gvar in schema_props:
            pkey = gvar
        elif gvar in reverse_map and reverse_map[gvar] in schema_props:
            pkey = reverse_map[gvar]
        else:
            # Also try camelCase -> snake_case match
            snake = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", gvar).lower()
            pkey = snake if snake in schema_props else ""

        if pkey:
            if gvar in defaults:
                variables[gvar] = f"${pkey}|{json.dumps(defaults[gvar])}"
            elif is_non_null and pkey not in required_props:
                raise ValueError(f"graphql non-null var ${gvar} lacks required param or default")
            else:
                variables[gvar] = f"${pkey}"
        elif gvar in defaults:
            variables[gvar] = defaults[gvar]
        elif is_non_null:
            raise ValueError(f"graphql non-null var ${gvar} cannot be bound")

    body: dict[str, Any] = {"query": " ".join(query.split()), "variables": variables}
    op_name = fields.get("operation_name")
    if isinstance(op_name, str) and op_name.strip():
        body["operationName"] = op_name.strip()
    return body, "POST"


def _normalize_projection(raw: Any) -> dict[str, Any]:
    base = dict(DEFAULT_PROJECTION)
    if isinstance(raw, dict):
        if isinstance(raw.get("max_bytes"), int) and 256 <= raw["max_bytes"] <= 262144:
            base["max_bytes"] = raw["max_bytes"]
        if (
            isinstance(raw.get("max_list_items"), int)
            and 1 <= raw["max_list_items"] <= 200
        ):
            base["max_list_items"] = raw["max_list_items"]
        if isinstance(raw.get("max_depth"), int) and 1 <= raw["max_depth"] <= 16:
            base["max_depth"] = raw["max_depth"]
        if isinstance(raw.get("fields"), list):
            base["fields"] = [
                str(f) for f in raw["fields"] if isinstance(f, str) and f.strip()
            ]
        if isinstance(raw.get("root_path"), str) and raw["root_path"].strip():
            base["root_path"] = raw["root_path"].strip()
    return base


def compile_tool_config(
    config: dict[str, Any],
    *,
    default_rps: float = 3.0,
    allow_embedded_query: bool = False,
    allow_class_base_url: bool = False,
) -> dict[str, Any]:
    """Compile a single ToolUniverse declarative REST tool_config into TOORUS pack format."""
    if not isinstance(config, dict):
        raise TypeError("tool config must be a JSON object")

    local_reason = _is_forbidden_local_tool(config)
    if local_reason is not None:
        raise ValueError(local_reason)

    fields = config.get("fields")
    if not isinstance(fields, dict):
        # Support flattened pack-style configs as well.
        fields = config

    auth_reason = _check_requires_auth(config, fields)
    if auth_reason is not None:
        raise ValueError(auth_reason)

    if fields.get("is_async") is True:
        raise ValueError("rejected_async_polling_tool")

    raw_name = config.get("id") or config.get("name")
    if not isinstance(raw_name, str) or not raw_name.strip():
        raise ValueError("missing tool name")
    tool_id = _slug_tool_id(raw_name)

    description = _truncate_description(str(config.get("description") or "").strip())
    if not description:
        raise ValueError(f"{tool_id}: missing description")

    tool_type = str(config.get("type") or "")
    raw_resolved_url = _resolve_url_from_fields(
        fields, tool_type=tool_type, allow_class_base_url=allow_class_base_url
    )
    split_static_q: dict[str, str] = {}
    split_dyn_q: dict[str, str] = {}
    if allow_embedded_query and "?" in raw_resolved_url:
        raw_resolved_url, split_static_q, split_dyn_q = _split_embedded_query(
            raw_resolved_url
        )

    url = validate_https_url(raw_resolved_url)
    host = (urlsplit(url).hostname or "").lower().rstrip(".")

    method = str(fields.get("method") or fields.get("http_method") or "GET").upper()
    if method not in ALLOWED_METHODS:
        raise ValueError(f"{tool_id}: unsupported HTTP method {method!r}")

    response_format = _infer_response_format(fields)

    raw_params = (
        config.get("parameter")
        if "parameter" in config
        else config.get("parameters")
        if "parameters" in config
        else config.get("input_schema")
    )
    input_schema = normalize_parameter_schema(raw_params)
    schema_props = set(input_schema.get("properties", {}))
    required_props = set(input_schema.get("required", []))

    json_body_template: dict[str, Any] | None = (
        fields["json_body_template"]
        if isinstance(fields.get("json_body_template"), dict)
        else None
    )
    gql_query = fields.get("query_schema") or (
        fields.get("query") if tool_type == "CIViCTool" else None
    )
    if json_body_template is None and isinstance(gql_query, str) and gql_query.strip():
        json_body_template, method = _build_graphql_body_template(
            gql_query, fields, schema_props, required_props
        )
    elif "graphql" in url.lower() and json_body_template is None:
        raise ValueError(f"{tool_id}: graphql endpoint lacks json_body_template")

    url_placeholders = PLACEHOLDER_RE.findall(urlsplit(url).path)
    explicit_path_params = _normalize_param_map(fields.get("path_params"))
    if explicit_path_params:
        path_params = explicit_path_params
    else:
        path_params = {name: name for name in url_placeholders}

    # Verify every placeholder has a corresponding schema property.
    mapped_targets = set(path_params.values())
    missing_placeholders = [p for p in url_placeholders if p not in mapped_targets]
    if missing_placeholders:
        raise ValueError(
            f"{tool_id}: URL placeholders missing from path_params: {missing_placeholders}"
        )
    missing_path_props = [p for p in path_params if p not in schema_props]
    if missing_path_props:
        raise ValueError(
            f"{tool_id}: path_params missing from parameter schema: {missing_path_props}"
        )

    query_params = _normalize_param_map(fields.get("query_params"))
    body_params = _normalize_param_map(fields.get("body_params"))
    param_remap = _normalize_param_map(
        fields.get("param_mapping") or fields.get("param_map")
    )

    static_query_params: dict[str, str] = dict(split_static_q)
    for src_key in ("params", "default_params", "static_query_params"):
        raw_sq = fields.get(src_key)
        if isinstance(raw_sq, dict):
            for k, v in raw_sq.items():
                if isinstance(k, str) and k.strip() and v is not None:
                    static_query_params[k.strip()] = (
                        json.dumps(v) if isinstance(v, (dict, list)) else str(v).lower() if isinstance(v, bool) else str(v)
                    )

    if split_dyn_q:
        for k, upstream in split_dyn_q.items():
            if k in schema_props and k not in path_params:
                query_params.setdefault(k, upstream)

    if not query_params and not body_params and json_body_template is None:
        remaining = sorted(schema_props - set(path_params))
        if method == "GET":
            query_params = {k: param_remap.get(k, k) for k in remaining}
        else:
            body_params = {k: param_remap.get(k, k) for k in remaining}
    elif query_params and param_remap:
        for k in list(query_params):
            if k in param_remap:
                query_params[k] = param_remap[k]

    for mapping_name, mapping in (
        ("query_params", query_params),
        ("body_params", body_params),
    ):
        missing = [k for k in mapping if k not in schema_props]
        if missing:
            raise ValueError(
                f"{tool_id}: {mapping_name} missing from parameter schema: {missing}"
            )

    provider, rps = _infer_provider_and_rps(
        host,
        config.get("provider") or fields.get("provider"),
        config.get("rate_limit_rps") or fields.get("rate_limit_rps"),
        default_rps,
    )
    capability = _infer_capability(
        tool_id, config.get("capability") or fields.get("capability")
    )
    projection = _normalize_projection(
        config.get("response_projection") or fields.get("response_projection")
    )

    cache_ttl = config.get("cache_ttl_seconds", fields.get("cache_ttl_seconds", 300))
    if not isinstance(cache_ttl, int) or isinstance(cache_ttl, bool) or cache_ttl < 0:
        cache_ttl = 300

    headers = _sanitize_headers(fields.get("headers"))
    if json_body_template is not None and not any(
        k.lower() == "content-type" for k in headers
    ):
        headers["Content-Type"] = "application/json"
    if not any(k.lower() == "accept" for k in headers):
        headers["Accept"] = "application/json" if response_format == "json" else "text/plain"

    compiled: dict[str, Any] = {
        "id": tool_id,
        "provider": provider,
        "capability": capability,
        "description": description,
        "method": method,
        "url": url,
        "path_params": dict(sorted(path_params.items())),
        "query_params": dict(sorted(query_params.items())),
        "static_query_params": dict(sorted(static_query_params.items())),
        "body_params": dict(sorted(body_params.items())),
        "headers": headers,
        "response_format": response_format,
        "rate_limit_rps": rps,
        "cache_ttl_seconds": cache_ttl,
        "response_projection": projection,
        "evidence_kind": "archive",
        "license": str(config.get("license") or "Apache-2.0"),
        "source_name": str(raw_name),
        "input_schema": input_schema,
    }
    if json_body_template is not None:
        compiled["json_body_template"] = json_body_template
    return compiled


def _iter_configs_from_file(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if isinstance(data, dict):
        if isinstance(data.get("tools"), list):
            return [item for item in data["tools"] if isinstance(item, dict)]
        return [data]
    return []


def compile_directory(
    input_dir: Path,
    *,
    default_rps: float = 3.0,
    preserve_pack: dict[str, Any] | None = None,
    allow_embedded_query: bool = True,
    allow_class_base_url: bool = True,
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Compile every eligible declarative REST tool config under input_dir."""
    if not input_dir.is_dir():
        raise FileNotFoundError(f"Input directory does not exist: {input_dir}")

    compiled_by_id: dict[str, dict[str, Any]] = {}
    preserved_source_names: set[str] = set()
    if preserve_pack and isinstance(preserve_pack.get("tools"), list):
        for tool in preserve_pack["tools"]:
            if isinstance(tool, dict) and isinstance(tool.get("id"), str):
                compiled_by_id[tool["id"]] = tool
                if isinstance(tool.get("source_name"), str):
                    preserved_source_names.add(tool["source_name"].lower())

    rejected: list[dict[str, str]] = []

    for json_path in sorted(input_dir.rglob("*.json")):
        rel_parts = json_path.relative_to(input_dir).parts
        if rel_parts and rel_parts[0] in SKIP_DATA_SUBDIRS:
            rejected.append(
                {"file": str(json_path), "reason": f"skipped_subdir:{rel_parts[0]}"}
            )
            continue
        try:
            configs = _iter_configs_from_file(json_path)
        except (OSError, json.JSONDecodeError) as exc:
            rejected.append({"file": str(json_path), "reason": f"json_error:{exc}"})
            continue
        for idx, cfg in enumerate(configs):
            raw_name = str(cfg.get("name") or cfg.get("id") or "")
            if raw_name and raw_name.lower() in preserved_source_names:
                rejected.append(
                    {
                        "file": f"{json_path}#{idx}",
                        "name": raw_name,
                        "reason": f"preserved_curated_source:{raw_name}",
                    }
                )
                continue
            try:
                tool = compile_tool_config(
                    cfg,
                    default_rps=default_rps,
                    allow_embedded_query=allow_embedded_query,
                    allow_class_base_url=allow_class_base_url,
                )
            except (ValueError, TypeError, SchemaError) as exc:
                rejected.append(
                    {
                        "file": f"{json_path}#{idx}",
                        "name": raw_name,
                        "reason": str(exc),
                    }
                )
                continue
            tid = tool["id"]
            if tid in compiled_by_id:
                rejected.append(
                    {
                        "file": f"{json_path}#{idx}",
                        "name": tid,
                        "reason": f"duplicate_tool_id:{tid}",
                    }
                )
                continue
            compiled_by_id[tid] = tool

    tools = [compiled_by_id[k] for k in sorted(compiled_by_id)]
    pack: dict[str, Any] = {
        "schema_version": PACK_SCHEMA_VERSION,
        "source": "harvard-tooluniverse-apache-2.0",
        "license": "Apache-2.0",
        "tool_count": len(tools),
        "tools": tools,
    }
    return pack, rejected


def validate_pack(pack: Any) -> list[str]:
    """Validate a compiled declarative REST pack against strict schema & security rules."""
    errors: list[str] = []
    if not isinstance(pack, dict):
        return ["pack must be a JSON object"]
    if pack.get("schema_version") != PACK_SCHEMA_VERSION:
        errors.append(
            f"schema_version must be {PACK_SCHEMA_VERSION!r}, got {pack.get('schema_version')!r}"
        )
    tools = pack.get("tools")
    if not isinstance(tools, list) or not tools:
        errors.append("tools must be a non-empty list")
        return errors
    if pack.get("tool_count") != len(tools):
        errors.append(
            f"tool_count ({pack.get('tool_count')!r}) does not match len(tools) ({len(tools)})"
        )

    seen_ids: set[str] = set()
    for idx, tool in enumerate(tools):
        prefix = f"tools[{idx}]"
        if not isinstance(tool, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        tid = tool.get("id")
        if not isinstance(tid, str) or not TOOL_ID_RE.match(tid):
            errors.append(f"{prefix}: invalid id {tid!r}")
            continue
        prefix = f"tools[{idx}]({tid})"
        if tid in seen_ids:
            errors.append(f"{prefix}: duplicate id")
        seen_ids.add(tid)

        bad_local = _is_forbidden_local_tool(tool)
        if bad_local is not None:
            errors.append(f"{prefix}: {bad_local}")

        for req_str in ("provider", "capability", "description"):
            if not isinstance(tool.get(req_str), str) or not tool[req_str].strip():
                errors.append(f"{prefix}: missing non-empty {req_str}")

        method = tool.get("method")
        if method not in ALLOWED_METHODS:
            errors.append(f"{prefix}: method must be GET or POST, got {method!r}")

        if tool.get("response_format", "json") not in ALLOWED_RESPONSE_FORMATS:
            errors.append(
                f"{prefix}: invalid response_format {tool.get('response_format')!r}"
            )

        url = tool.get("url")
        try:
            clean_url = validate_https_url(url)
        except ValueError as exc:
            errors.append(f"{prefix}: unsafe url: {exc}")
            clean_url = ""

        rps = tool.get("rate_limit_rps")
        if (
            not isinstance(rps, (int, float))
            or isinstance(rps, bool)
            or not (0 < float(rps) <= 100.0)
        ):
            errors.append(f"{prefix}: rate_limit_rps must be in (0, 100], got {rps!r}")

        ttl = tool.get("cache_ttl_seconds")
        if not isinstance(ttl, int) or isinstance(ttl, bool) or ttl < 0:
            errors.append(
                f"{prefix}: cache_ttl_seconds must be a non-negative integer, got {ttl!r}"
            )

        proj = tool.get("response_projection")
        if not isinstance(proj, dict):
            errors.append(f"{prefix}: response_projection must be an object")
        else:
            max_bytes = proj.get("max_bytes")
            if not isinstance(max_bytes, int) or not (256 <= max_bytes <= 262144):
                errors.append(
                    f"{prefix}: response_projection.max_bytes must be int in [256, 262144]"
                )

        schema = tool.get("input_schema")
        if not isinstance(schema, dict):
            errors.append(f"{prefix}: input_schema must be an object")
            continue
        if schema.get("$schema") != DRAFT_2020_12:
            errors.append(f"{prefix}: input_schema.$schema must be Draft 2020-12")
        try:
            Draft202012Validator.check_schema(schema)
        except SchemaError as exc:
            errors.append(f"{prefix}: invalid Draft 2020-12 input_schema: {exc.message}")
            continue

        props = set((schema.get("properties") or {}).keys())
        path_params = tool.get("path_params", {})
        query_params = tool.get("query_params", {})
        body_params = tool.get("body_params", {})
        for label, mapping in (
            ("path_params", path_params),
            ("query_params", query_params),
            ("body_params", body_params),
        ):
            if not isinstance(mapping, dict):
                errors.append(f"{prefix}: {label} must be an object")
                continue
            missing = sorted(set(mapping) - props)
            if missing:
                errors.append(f"{prefix}: {label} keys not in input_schema: {missing}")

        if clean_url and isinstance(path_params, dict):
            placeholders = set(PLACEHOLDER_RE.findall(urlsplit(clean_url).path))
            targets = set(path_params.values())
            if placeholders != targets:
                errors.append(
                    f"{prefix}: path placeholders {sorted(placeholders)} != path_params targets {sorted(targets)}"
                )

        headers = tool.get("headers", {})
        if isinstance(headers, dict):
            forbidden_hdrs = sorted(STRIPPED_HEADER_NAMES & {k.lower() for k in headers})
            if forbidden_hdrs:
                errors.append(f"{prefix}: forbidden static headers: {forbidden_hdrs}")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compile or validate a ToolUniverse declarative REST pack for TOORUS."
    )
    parser.add_argument(
        "input_dir",
        nargs="?",
        type=Path,
        help="Directory containing ToolUniverse declarative tool_config JSON files.",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Destination path for compiled deterministic pack JSON.",
    )
    parser.add_argument(
        "--validate",
        type=Path,
        help="Validate an existing pack JSON file against strict schema & security rules.",
    )
    parser.add_argument(
        "--report",
        type=Path,
        help="Optional path to write JSON compilation report (accepted/rejected details).",
    )
    parser.add_argument(
        "--preserve-pack",
        type=Path,
        help="Optional existing pack JSON whose curated tools take priority and are preserved verbatim.",
    )
    parser.add_argument(
        "--default-rps",
        type=float,
        default=3.0,
        help="Fallback per-provider rate limit in requests/second (default: 3.0).",
    )
    args = parser.parse_args(argv)

    if args.validate is not None:
        try:
            pack = json.loads(args.validate.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"INVALID: failed to load {args.validate}: {exc}", file=sys.stderr)
            return 1
        errors = validate_pack(pack)
        if errors:
            for err in errors:
                print(f"ERROR: {err}", file=sys.stderr)
            print(f"INVALID: {len(errors)} error(s) in {args.validate}", file=sys.stderr)
            return 1
        print(
            f"VALID: {args.validate} ({pack['tool_count']} tools, schema={pack['schema_version']})"
        )
        return 0

    if args.input_dir is None or args.output is None:
        parser.error("Provide input_dir and --output, or use --validate <pack.json>.")

    preserve_pack = None
    if args.preserve_pack is not None:
        preserve_pack = json.loads(args.preserve_pack.read_text(encoding="utf-8"))

    pack, rejected = compile_directory(
        args.input_dir,
        default_rps=args.default_rps,
        preserve_pack=preserve_pack,
    )
    validation_errors = validate_pack(pack)
    if validation_errors:
        for err in validation_errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    args.output.parent.mkdir(parents=True, exist_ok=True)
    rendered = json.dumps(pack, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    args.output.write_text(rendered, encoding="utf-8")

    summary = {
        "accepted": pack["tool_count"],
        "rejected": len(rejected),
        "rejected_details": rejected,
        "output": str(args.output),
    }
    if args.report is not None:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(summary, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    print(
        f"COMPILED: {pack['tool_count']} accepted, {len(rejected)} rejected -> {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
