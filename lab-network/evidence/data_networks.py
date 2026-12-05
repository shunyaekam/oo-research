"""Search public source namespaces and retrieve scoped evidence and observed instrument stations."""

import hashlib
import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from functools import lru_cache
from http.client import HTTPException
from pathlib import Path
from time import sleep
from urllib.error import HTTPError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

if __package__:
    from . import source_expansion as expansion
else:
    import source_expansion as expansion

CATALOG = Path(__file__).resolve().parents[1] / "registry" / "data-networks.json"
GBIF = "https://api.gbif.org/v1/occurrence"
CMR = "https://cmr.earthdata.nasa.gov/search"
DATAONE = "https://cn.dataone.org/cn/v2"
DEFAULT = (
    "gbif",
    "cmr",
    "dataone",
    "datacite",
    "dataverse:dataverse.harvard.edu",
    "dataverse:borealisdata.ca",
)
NETWORKS = ("gbif", "cmr", "dataone", "dataverse", "datacite", "ghcn")
# The installation roster retains these old hostnames. Each redirects its API to the successor.
DATAVERSE_HOSTS = {
    "data.cifor.org": "data.cifor-icraf.org",
    "dataverse.rhi.hi.is": "gagnis.hi.is",
    "dataspace.ust.hk": "dataspace.hkust.edu.hk",
    "edmond.mpdl.mpg.de": "edmond.mpg.de",
}


def repository_base(key):
    return "https://" + DATAVERSE_HOSTS.get(key, key)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, maximum, timeout=12):
    req = Request(
        url,
        headers={"User-Agent": "Toorus/0.2 (+https://research.shunyaekam.com/toorus/)"},
    )
    with build_opener(NoRedirect).open(req, timeout=timeout) as response:
        data = response.read(maximum + 1)
        if len(data) > maximum:
            raise ValueError("Response exceeds the inline read limit")
        return data, response.headers


def api(url, params):
    address = url + "?" + urlencode(params, doseq=True)
    try:
        raw, headers = request(address, 4_000_000)
    except HTTPError as exc:
        wait = exc.headers.get("Retry-After", "2")
        if exc.code != 429 or not wait.isdigit() or int(wait) > 5:
            raise
        sleep(max(1, int(wait)))
        raw, headers = request(address, 4_000_000)
    return json.loads(raw), address, headers


@lru_cache(maxsize=1)
def catalog():
    data = json.loads(CATALOG.read_bytes())
    sources = {row["id"]: row for row in data["sources"]}
    sources.update((row["id"], row) for row in expansion.extension_sources())
    return data["as_of"], sources


@lru_cache(maxsize=1)
def availability():
    return json.loads(CATALOG.with_name("data-network-status.json").read_bytes())


def list_data_sources(
    query: str = "",
    network: str = "",
    offset: int = 0,
    limit: int = 15,
    verified_only: bool = False,
) -> dict:
    """Find source IDs by organization, location or network. Set verified_only to require a returned record in the release audit."""
    if network and network not in NETWORKS:
        raise ValueError("Choose " + ", ".join(NETWORKS))
    if offset < 0 or not 1 <= limit <= 100:
        raise ValueError("Use offset >= 0 and limit 1–100")
    date, sources = catalog()
    audit = availability()
    words = query.casefold().split()
    selected = []
    totals = Counter()
    for sid, row in sources.items():
        if network and not sid.startswith(network + ":"):
            continue
        haystack = " ".join([sid, row["name"], row.get("country") or ""]).casefold()
        status = row.get("verification") or audit["sources"].get(sid, "unchecked")
        if all(word in haystack for word in words) and (
            not verified_only or status in ("ok", "archived_observation", "dataset_doi")
        ):
            if offset <= totals.total() < offset + limit:
                selected.append({**row, "last_record_probe": status})
            totals[sid.partition(":")[0]] += 1
    return {
        "roster_as_of": date,
        "audit_as_of": audit["tested_utc"],
        "audit_by_network": {
            "ghcn": expansion.weather()[0]["checked_utc"],
            "datacite": expansion.repositories()["checked_utc"],
            **{
                key: audit["tested_utc"]
                for key in NETWORKS
                if key not in ("ghcn", "datacite")
            },
        },
        "matching_sources": totals.total(),
        "by_network": dict(totals),
        "sources": selected,
    }


def subset(row, keys):
    return {k: row[k] for k in keys.split() if row.get(k) is not None}


def observation(row, scope):
    if row.get("basisOfRecord") != "HUMAN_OBSERVATION" or (
        scope and row["publishingOrgKey"] != scope
    ):
        raise ValueError("Observation is outside the requested source")
    return {
        **subset(
            row,
            "key scientificName eventDate individualCount countryCode occurrenceStatus datasetKey publishingOrgKey license basisOfRecord",
        ),
        "kind": "field_observation",
        "record_url": f"{GBIF}/{row['key']}",
    }


def search_one(sid, query, offset, limit):
    family, _, key = sid.partition(":")
    if sid not in catalog()[1] and sid not in ("cmr", "dataone", "gbif", "datacite"):
        return {"source_id": sid, "status": "unknown_source"}
    try:
        if family == "ghcn":
            return expansion.search_station(request, key, query, offset, limit)
        if family == "datacite":
            return expansion.repository_search(api, key, query, offset, limit)
        if family == "gbif":
            params = {
                "basisOfRecord": "HUMAN_OBSERVATION",
                "offset": offset,
                "limit": limit,
            }
            if key:
                params["publishingOrg"] = key
            if query:
                params["q"] = query
            data, url, _ = api(GBIF + "/search", params)
            rows = [observation(r, key) for r in data["results"]]
            total = data["count"]
        elif family == "cmr":
            params = {"has_granules": "true", "offset": offset, "page_size": limit}
            if key:
                params["provider"] = key
            if query:
                params["keyword"] = query
            data, url, headers = api(CMR + "/collections.json", params)
            rows = [
                {
                    "kind": "earth_observation_collection",
                    **subset(r, "id title time_start time_end platforms"),
                    "record_url": CMR + "/concepts/" + r["id"] + ".json",
                }
                for r in data["feed"]["entry"]
            ]
            total = int(headers["CMR-Hits"])
        elif family == "dataone":
            params = {
                "q": "formatType:DATA",
                "rows": limit,
                "start": offset,
                "wt": "json",
                "sort": "id asc",
                "fl": "id,title,fileName,formatId,size,checksum,checksumAlgorithm,authoritativeMN",
            }
            filters = []
            if key:
                filters.append('authoritativeMN:"' + key + '"')
            if query:
                words = re.findall(r"[^\W_]+", query)
                if not words:
                    raise ValueError("Use at least one word in the search")
                filters.extend(
                    f'(fileName:*{word}* OR text:"{word}")' for word in words
                )
            params["fq"] = filters
            data, url, _ = api(DATAONE + "/query/solr/", params)
            rows = [
                {
                    "kind": "indexed_data_file",
                    **r,
                    "resolver_url": DATAONE + "/resolve/" + quote(r["id"], safe=""),
                }
                for r in data["response"]["docs"]
            ]
            total = data["response"]["numFound"]
        else:
            params = {
                "q": query or "*",
                "type": "file",
                "fq": "fileAccess:Public",
                "start": offset,
                "per_page": limit,
            }
            data, url, _ = api(repository_base(key) + "/api/search", params)
            if data.get("status") != "OK":
                raise ValueError("Repository did not accept search")
            rows = [
                {
                    "kind": "repository_file_record",
                    **subset(
                        r,
                        "name dataset_name dataset_persistent_id checksum size_in_bytes file_content_type",
                    ),
                    "file_id": int(r["file_id"]),
                    "download_url": repository_base(key)
                    + "/api/access/datafile/"
                    + str(r["file_id"]),
                }
                for r in data["data"]["items"]
                if r["type"] == "file" and r.get("restricted") is not True
            ]
            total = data["data"]["total_count"]
        return {
            "source_id": sid,
            "status": "ok" if rows else "empty",
            "matches": total,
            "query_url": url,
            "records": rows,
        }
    except HTTPError as exc:
        failure = {"source_id": sid, "status": "http_error", "http_status": exc.code}
        if exc.code == 429:
            failure["retry_after"] = exc.headers.get("Retry-After", "retry later")
        return failure
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        EOFError,
        ArithmeticError,
        HTTPException,
    ) as exc:
        return {"source_id": sid, "status": "unavailable", "reason": str(exc)[:180]}


def search_data_networks(
    query: str = "",
    source_ids: list[str] | None = None,
    offset: int = 0,
    limit: int = 3,
) -> dict:
    """Search public scientific data. Default searches four network indexes and two Dataverse hosts. For GHCN use a date and optional element such as 2025-06-01 TMAX. Use list_data_sources to target up to eight sources. Offset and limit apply per source."""
    ids = DEFAULT if source_ids is None else list(dict.fromkeys(source_ids))
    if (
        not 1 <= len(ids) <= 8
        or not 1 <= limit <= 20
        or not 0 <= offset <= 9900
        or len(query) > 300
    ):
        raise ValueError(
            "Use 1–8 source IDs, limit 1–20, offset 0–9900 and a query up to 300 characters"
        )
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(
            pool.map(lambda sid: search_one(sid, query.strip(), offset, limit), ids)
        )
    return {"queried_utc": datetime.now(timezone.utc).isoformat(), "results": results}


def read_network_record(source_id: str, record_id: str) -> dict:
    """Read a GHCN station day/element, a DataCite Dataset DOI, a GBIF observation, a DataONE file or the NASA granules of a collection."""
    family, _, key = source_id.partition(":")
    if source_id not in catalog()[1] and source_id not in ("cmr", "gbif", "datacite"):
        raise ValueError("Unknown source")
    if family == "ghcn":
        day, _, element = record_id.partition("/")
        return expansion.station_days(request, key, day, day, [element.upper()])
    if family == "datacite":
        return expansion.repository_record(request, key, record_id)
    if family == "dataone" and key:
        return dataone_file(source_id, record_id)
    if family == "gbif" and re.fullmatch(r"[0-9]{1,15}", record_id):
        url = GBIF + "/" + record_id
        raw, _ = request(url, 1_000_000)
        row = json.loads(raw)
        if str(row["key"]) != record_id:
            raise ValueError("Record identity mismatch")
        return {
            "source_id": source_id,
            "record": observation(row, key),
            "source_sha256": hashlib.sha256(raw).hexdigest(),
        }
    if (
        family == "cmr"
        and re.fullmatch(r"C\d+-[\w-]+", record_id)
        and (not key or record_id.split("-", 1)[1] == key)
    ):
        data, url, _ = api(
            CMR + "/granules.json", {"collection_concept_id": record_id, "page_size": 3}
        )
        granules = [
            {
                "id": r["id"],
                "title": r.get("title"),
                "time_start": r.get("time_start"),
                "assets": [
                    link["href"]
                    for link in r.get("links", [])
                    if not link.get("inherited")
                    and link.get("rel", "").endswith("/data#")
                    and link.get("href", "").startswith("https://")
                ][:6],
            }
            for r in data["feed"]["entry"]
        ]
        return {
            "source_id": source_id,
            "collection_id": record_id,
            "query_url": url,
            "granules": granules,
            "access": "Provider links. Some assets require Earthdata Login.",
        }
    raise ValueError(
        "Use a GBIF occurrence key or NASA CMR collection ID belonging to the source"
    )


# Repositories hand off bytes to these documented or observed storage hosts.
STORAGE_HOSTS = {
    "dataverse:borealisdata.ca": "olrc2.scholarsportal.info",
    "dataverse:dataverse.harvard.edu": "dvn-cloud-iqss.s3.amazonaws.com",
}


def repository_bytes(source_id, url):
    try:
        return request(url, 1_000_000)
    except HTTPError as exc:
        location = exc.headers.get("Location", "")
        target = urlsplit(location)
        if (
            exc.code not in (301, 302, 303, 307, 308)
            or target.scheme != "https"
            or not target.netloc
            or target.netloc != STORAGE_HOSTS.get(source_id)
        ):
            raise
    return request(location, 1_000_000)


def read_repository_file(
    source_id: str, file_id: int, checksum_type: str, checksum_value: str
) -> dict:
    """Fetch a public Dataverse original file up to 1 MB. Compare its bytes with the checksum from search_data_networks. Return text up to 48 KB for direct analysis and a receipt for binary data."""
    if isinstance(file_id, str) and re.fullmatch(r"[0-9]{1,20}", file_id):
        file_id = int(file_id)
    if (
        source_id not in catalog()[1]
        or not source_id.startswith("dataverse:")
        or type(file_id) is not int
        or file_id <= 0
    ):
        raise ValueError("Use a known Dataverse source and positive file ID")
    algorithm = checksum_type.lower().replace("-", "")
    lengths = {"md5": 32, "sha1": 40, "sha256": 64, "sha512": 128}
    if algorithm not in lengths or not re.fullmatch(
        f"[0-9a-fA-F]{{{lengths[algorithm]}}}", checksum_value
    ):
        raise ValueError("Use the exact algorithm and checksum from the file record")
    url = (
        repository_base(source_id.partition(":")[2])
        + f"/api/access/datafile/{file_id}?format=original"
    )
    receipt = {"source_id": source_id, "file_id": file_id, "url": url}
    try:
        raw, headers = repository_bytes(source_id, url)
    except (HTTPError, OSError, ValueError, HTTPException) as exc:
        return {
            **receipt,
            "status": "external_download_required",
            "reason": str(exc)[:180],
        }
    if hashlib.new(algorithm, raw).hexdigest() != checksum_value.lower():
        # Ingested tables can be advertised with the checksum of the served tabular version.
        try:
            served_url = url.split("?", 1)[0]
            raw, headers = repository_bytes(source_id, served_url)
        except (OSError, ValueError, HTTPException):
            return {**receipt, "status": "checksum_mismatch"}
        if hashlib.new(algorithm, raw).hexdigest() != checksum_value.lower():
            return {**receipt, "status": "checksum_mismatch"}
        receipt["url"] = served_url
    return file_receipt(receipt, raw, headers)


def file_receipt(receipt, raw, headers, text_limit=48_000):
    receipt.update(
        status="verified_bytes",
        bytes=len(raw),
        sha256=hashlib.sha256(raw).hexdigest(),
        content_type=headers.get_content_type(),
    )
    if len(raw) <= text_limit and b"\x00" not in raw:
        try:
            receipt["text"] = raw.decode("utf-8")
        except UnicodeDecodeError:
            pass
    return receipt


def dataone_file(source_id, record_id, text_limit=48_000):
    if not source_id.startswith("dataone:") or source_id not in catalog()[1]:
        raise ValueError("Use a registered DataONE member ID")
    if not 1 <= len(record_id) <= 1500 or any(ord(c) < 32 for c in record_id):
        raise ValueError("Supply the exact DataONE file identifier")
    key = source_id.partition(":")[2]
    # Solr's raw-field parser matches the opaque PID without interpreting it as a query.
    data, url, _ = api(
        DATAONE + "/query/solr/",
        {
            "q": "formatType:DATA",
            "fq": ['authoritativeMN:"' + key + '"', "{!term f=id v=$pid}"],
            "pid": record_id,
            "wt": "json",
            "rows": 1,
            "fl": "id,size,checksum,checksumAlgorithm,authoritativeMN",
        },
    )
    docs = data["response"]["docs"]
    if (
        len(docs) != 1
        or docs[0]["id"] != record_id
        or docs[0]["authoritativeMN"] != key
    ):
        raise ValueError("No matching data object in this member's index")
    row = docs[0]
    encoded = quote(record_id, safe="")
    receipt = {
        "source_id": source_id,
        "record_id": record_id,
        "record_url": url,
        "url": DATAONE + "/resolve/" + encoded,
    }
    node = catalog()[1][source_id]
    algorithm = row.get("checksumAlgorithm", "").lower().replace("-", "")
    if (
        algorithm not in ("md5", "sha1", "sha256", "sha512")
        or not row.get("checksum")
        or row.get("size", 0) > 1_000_000
    ):
        return {
            **receipt,
            "status": "external_download_required",
            "reason": "Large file or no supported provider checksum",
        }
    base = node.get("object_base")
    if base and record_id not in (".", ".."):
        file_url = base + encoded
        try:
            raw, headers = request(file_url, 1_000_000)
        except (OSError, ValueError, HTTPException):
            pass
        else:
            if hashlib.new(algorithm, raw).hexdigest() != row["checksum"].lower():
                return {**receipt, "status": "checksum_mismatch"}
            return file_receipt({**receipt, "url": file_url}, raw, headers, text_limit)
    return {
        **receipt,
        "status": "external_download_required",
        "reason": "Member did not serve bounded public bytes",
    }
