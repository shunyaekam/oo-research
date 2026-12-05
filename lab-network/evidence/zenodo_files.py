"""Read files from a Zenodo dataset and bind the bytes to a specific version."""

import hashlib
import json
import re
from urllib.error import HTTPError
from urllib.parse import quote, urljoin

from data_networks import file_receipt, request

BASE = "https://zenodo.org/api/records/"
INLINE_LIMIT = 8_000_000
DOI = re.compile(r"10\.5281/zenodo\.([0-9]+)")


def manifest(doi):
    key = doi.strip().lower()
    match = DOI.fullmatch(key)
    if not match:
        raise ValueError("Use a Zenodo dataset DOI")
    url = BASE + match[1]
    try:
        raw, _ = request(url, 4_000_000)
    except HTTPError as exc:
        if exc.code not in (301, 302, 303, 307, 308):
            raise
        # A concept DOI redirects to the current version on the same API.
        target = urljoin(url, exc.headers.get("Location", ""))
        if target == url or not re.fullmatch(re.escape(BASE) + r"[0-9]+", target):
            raise ValueError("Unexpected version redirect") from exc
        url = target
        raw, _ = request(url, 4_000_000)
    doc = json.loads(raw)
    version = str(doc["id"])
    if (url != BASE + version or doc["doi"] != "10.5281/zenodo." + version
            or key not in (doc["doi"], doc.get("conceptdoi"))
            or doc["metadata"]["resource_type"]["type"] != "dataset"):
        raise ValueError("Provider did not return the requested Zenodo dataset")
    files = []
    for item in doc.get("files") or []:
        name = item["key"]
        if not name or name in (".", "..") or "/" in name or "\\" in name:
            continue
        endpoint = url + "/files/" + quote(name, safe="") + "/content"
        files.append({"name": name, "size": item["size"], "checksum": item["checksum"],
                      "download_url": endpoint, "inline_limit": INLINE_LIMIT})
    return {"requested_doi": key, "doi": doc["doi"], "title": doc["metadata"]["title"],
            "source": url, "license": doc["metadata"].get("license"), "files": files}


def read_zenodo_file(doi: str, name: str) -> dict:
    """Read a named Zenodo dataset file up to 8 MB and verify its size and provider MD5. Returns SHA-256, text for small UTF-8 files and an excerpt for larger text files. Use a version DOI to replay."""
    doc = manifest(doi)
    matches = [f for f in doc["files"] if f["name"] == name]
    if len(matches) != 1:
        raise ValueError("Choose an exact file name from get_dataset_files")
    item = matches[0]
    receipt = {"doi": doc["doi"], "source": doc["source"], **item}
    if item["size"] > INLINE_LIMIT:
        return {**receipt, "status": "external_download_required"}
    if not re.fullmatch(r"md5:[0-9a-f]{32}", item["checksum"]):
        raise ValueError("Unsupported provider checksum")
    raw, headers = request(item["download_url"], INLINE_LIMIT, timeout=30)
    if len(raw) != item["size"] or "md5:" + hashlib.md5(raw).hexdigest() != item["checksum"]:
        raise ValueError("File does not match Zenodo size and checksum")
    checked = file_receipt(receipt, raw, headers)
    if "text" not in checked and headers.get_content_type().startswith("text/"):
        # Only complete lines enter the preview. The link resolves the full file.
        prefix = raw[:4096].rsplit(b"\n", 1)
        if len(prefix) == 2 and b"\x00" not in prefix[0]:
            try:
                checked["text_excerpt"] = prefix[0].decode("utf-8")
            except UnicodeDecodeError:
                pass
    return checked
