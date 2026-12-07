"""Build the global science index from a saved crawl or refresh public sources.

Offline replay: python lab-network/registry/global_crawler.py --from-snapshot FILE
Live refresh: python lab-network/registry/global_crawler.py --checkpoint FILE
Re-run with the same checkpoint to resume. Use a new checkpoint for a new crawl.
"""

import argparse
import json
import re
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import sleep
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree

import httpx

INDEX = Path(__file__).with_name("global-science-index.json")
RE3DATA = "https://www.re3data.org/api/v40/repositories"
ROR = "https://api.ror.org/v2/organizations"
KIWI = "http://kiwisdr.com/public/"
KIWI_SCRIPT = "http://rx.linkfanel.net/kiwisdr_com.js"
SATNOGS = "https://network.satnogs.org/api/stations/"
ATLAS = "https://atlas.ripe.net/api/v2/probes/"

# OECD Frascati Manual 2015, table 2.2. These are inferred broad fields.
OECD_FIELDS = {
    "1": "Natural sciences",
    "2": "Engineering and technology",
    "3": "Medical and health sciences",
    "4": "Agricultural and veterinary sciences",
    "5": "Social sciences",
    "6": "Humanities and the arts",
}
FIELD_TERMS = {
    "1": r"astronom\w*|astro\w*|physic\w*|chemistry|geolog\w*|geophys\w*|"
    r"meteorolog\w*|climat\w*|ocean\w*|biolog\w*|biodivers\w*|"
    r"genom\w*|mathemat\w*|ecolog\w*|earth sciences?",
    "2": r"engineer\w*|technolog\w*|robot\w*|nanotech\w*|"
    r"material\w* science\w*|telecommunicat\w*|internet",
    "3": r"medic\w*|health|clinic\w*|oncolog\w*|epidemiolog\w*|"
    r"biomedic\w*|hospital\w*|cancer|neuroscien\w*",
    "4": r"agricultur\w*|agronom\w*|forestr\w*|fisher\w*|"
    r"veterinar\w*|crop\w*|livestock",
    "5": r"social scien\w*|social research|sociolog\w*|econom\w*|"
    r"demograph\w*|psycholog\w*|politic\w*|education\w*|law",
    "6": r"humanit\w*|histor\w*|archaeolog\w*|archeolog\w*|"
    r"linguist\w*|literatur\w*|philosoph\w*|cultural heritage|"
    r"music\w*|fine arts?|performing arts?",
}
FIELD_PATTERNS = {
    code: re.compile(rf"\b(?:{terms})\b", re.IGNORECASE)
    for code, terms in FIELD_TERMS.items()
}
COLLECTIONS = {
    "re3data_repositories": ("id", "re3data.org", RE3DATA, ()),
    "ror_facilities": ("ror_id", "ROR", ROR + "?filter=types:facility", ()),
    "kiwisdr_receivers": ("id", "KiwiSDR", KIWI, ("2",)),
    "satnogs_stations": ("id", "SatNOGS", SATNOGS, ("1", "2")),
    "ripe_atlas_probes": ("id", "RIPE Atlas", ATLAS, ("2",)),
}


def tagged(row, network_fields=()):
    terms = " ".join((row.get("name") or "", *(row.get("aliases") or [])))
    fields = network_fields or tuple(
        code for code, pattern in FIELD_PATTERNS.items() if pattern.search(terms)
    )
    return {
        **row,
        "oecd_fields": list(fields),
        "oecd_tag_basis": (
            "network_scope"
            if network_fields
            else "name_keywords"
            if fields
            else "unclassified"
        ),
    }


def ror_record(item):
    """Normalize the ROR v2 display name, links and first registered location."""
    names = item["names"]
    name = next(value["value"] for value in names if "ror_display" in value["types"])
    location = (item["locations"] or [{}])[0].get("geonames_details", {})
    website = next(
        (link["value"] for link in item["links"] if link["type"] == "website"), ""
    )
    return {
        "ror_id": item["id"],
        "name": name,
        "aliases": sorted({value["value"] for value in names} - {name}),
        "country": location.get("country_name", ""),
        "country_code": location.get("country_code", ""),
        "city": location.get("name", ""),
        "lat": location.get("lat"),
        "lng": location.get("lng"),
        "website": website,
        "status": item["status"],
    }


def encoded(document):
    return json.dumps(
        document,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def snapshot_digest(document):
    """Hash canonical UTF-8 JSON with the self-referential digest field omitted."""
    return sha256(
        encoded({key: value for key, value in document.items() if key != "sha256"})
    ).hexdigest()


def snapshot_index(snapshot, *, source_sha256=None):
    """Deduplicate by provider ID and record sample multiplicity separately."""
    result = {
        "schema_version": 1,
        "crawled_utc": snapshot["crawled_utc"],
        "oecd_fields": OECD_FIELDS,
        "sources": {},
        "ror_facilities_total": snapshot["ror_facilities_total"],
    }
    if source_sha256 is not None:
        result["source_snapshot_sha256"] = source_sha256
    for key, (id_key, provider, url, fields) in COLLECTIONS.items():
        if key not in snapshot:
            continue
        rows = snapshot[key]
        unique = {}
        counts = Counter()
        for row in rows:
            identifier = str(row[id_key]).rstrip("/").casefold()
            if not identifier:
                raise ValueError(f"{provider} returned an empty ID")
            counts[identifier] += 1
            unique.setdefault(identifier, row)
        result[key] = [
            tagged(unique[identifier], fields) for identifier in sorted(unique)
        ]
        source_url = snapshot.get("source_urls", {}).get(key, url)
        if key == "re3data_repositories":
            for record in result[key]:
                record["api_url"] = urljoin(source_url, record["api_url"])
        result["sources"][key] = {
            "provider": provider,
            "url": source_url,
            "sampled": len(rows),
            "indexed": len(unique),
            "duplicate_id_counts": {
                identifier: count
                for identifier, count in sorted(counts.items())
                if count > 1
            },
        }
    result["re3data_count"] = len(result["re3data_repositories"])
    result["ror_facilities_sampled"] = result["sources"]["ror_facilities"]["sampled"]
    result["ror_facilities_indexed"] = len(result["ror_facilities"])
    result["sha256"] = snapshot_digest(result)
    return result


def atomic_write(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
    try:
        temporary.write_bytes(encoded(document) + b"\n")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def import_snapshot(path, output=INDEX):
    raw = path.read_bytes()
    snapshot = json.loads(raw)
    for key, count in (
        ("re3data_repositories", "re3data_count"),
        ("ror_facilities", "ror_facilities_indexed"),
    ):
        if len(snapshot[key]) != snapshot[count]:
            raise ValueError(f"Snapshot count disagrees with {key}")
    snapshot.setdefault("source_urls", {}).setdefault(
        "re3data_repositories", "https://www.re3data.org/api/v1/repositories"
    )
    index = snapshot_index(snapshot, source_sha256=sha256(raw).hexdigest())
    atomic_write(output, index)
    return index


def request(client, url, params=None):
    for attempt in range(4):
        try:
            response = client.get(url, params=params)
            if response.status_code not in {429, 500, 502, 503, 504} or attempt == 3:
                return response.raise_for_status()
        except httpx.TransportError:
            if attempt == 3:
                raise
            delay = 2**attempt
        else:
            retry_after = response.headers.get("Retry-After", "")
            delay = min(60, int(retry_after)) if retry_after.isdigit() else 2**attempt
        sleep(delay)


def re3data_records(response):
    root = ElementTree.fromstring(response.content)
    records = []
    for item in root.findall(".//{*}repository"):
        identifier = item.findtext("{*}id")
        name = item.findtext("{*}name")
        if not identifier or not name:
            raise ValueError("re3data index entry is missing its ID or name")
        link = item.find("{*}link")
        href = link.get("href") if link is not None else None
        records.append(
            {
                "id": identifier,
                "name": name,
                "doi": item.findtext("{*}doi", ""),
                "api_url": href or f"/api/v40/repository/{identifier}",
            }
        )
    if not records:
        raise ValueError("No records found in the re3data repository index")
    return records


def kiwi_receivers(client):
    # The project directory and its mirror expose public URLs only.
    # Listing a receiver never opens a connection to the receiver itself.
    for source in (KIWI, KIWI_SCRIPT):
        try:
            document = request(client, source).text
        except httpx.HTTPError:
            if source == KIWI_SCRIPT:
                raise
            continue
        receivers = {}
        for address in re.findall(r"https?://[a-zA-Z0-9.\-]+(?::[0-9]+)?", document):
            candidate = urlsplit(address)
            try:
                is_receiver = candidate.port in {8073, 8074, 8075, 8076} or (
                    "kiwisdr" in candidate.netloc
                    and candidate.hostname != "kiwisdr.com"
                )
            except ValueError:
                continue
            if is_receiver:
                receivers[candidate.netloc.casefold()] = {
                    "id": candidate.netloc.casefold(),
                    "url": address,
                }
        if receivers:
            return list(receivers.values()), source
    raise ValueError("No receivers found in the KiwiSDR public directories")


def ror_page(client, page, max_pages):
    data = request(client, ROR, {"filter": "types:facility", "page": page}).json()
    total = data["number_of_results"]
    rows = [ror_record(row) for row in data["items"] if row["status"] == "active"]
    next_page = page + 1 if page < max_pages and page * 20 < total else None
    return rows, next_page, total


def network_page(client, url, cursor):
    # Pagination may supply relative links but must stay on the same API path.
    absolute = urljoin(url, cursor)
    expected, candidate = urlsplit(url), urlsplit(absolute)
    if (candidate.scheme, candidate.netloc, candidate.path) != (
        expected.scheme,
        expected.netloc,
        expected.path,
    ):
        raise ValueError(f"Unexpected pagination URL for {url}")
    response = request(client, absolute)
    document = response.json()
    if isinstance(document, list):
        return document, response.links.get("next", {}).get("url")
    return document["results"], document.get("next")


def crawl(client, checkpoint, *, ror_pages=25):
    if not 1 <= ror_pages <= 500:
        raise ValueError("ROR page budget must be between 1 and 500")
    state = (
        json.loads(checkpoint.read_bytes())
        if checkpoint.exists()
        else {
            "schema_version": 1,
            "ror_pages": ror_pages,
            "snapshot": {"source_urls": {}},
            "cursors": {},
        }
    )
    if state["schema_version"] != 1 or state["ror_pages"] != ror_pages:
        raise ValueError("Use a new checkpoint for a different crawl configuration")
    snapshot, cursors = state["snapshot"], state["cursors"]
    visited = state.setdefault("finished_pages", {})

    if "re3data_repositories" not in snapshot:
        snapshot["re3data_repositories"] = re3data_records(request(client, RE3DATA))
        atomic_write(checkpoint, state)
    page = cursors.get("ror_facilities", 1)
    while page is not None:
        rows, page, total = ror_page(client, page, ror_pages)
        snapshot.setdefault("ror_facilities", []).extend(rows)
        snapshot["ror_facilities_total"] = total
        cursors["ror_facilities"] = page
        atomic_write(checkpoint, state)
    if "kiwisdr_receivers" not in snapshot:
        rows, source = kiwi_receivers(client)
        snapshot["kiwisdr_receivers"] = rows
        snapshot["source_urls"]["kiwisdr_receivers"] = source
        atomic_write(checkpoint, state)
    for key, url, initial in (
        ("satnogs_stations", SATNOGS, SATNOGS),
        ("ripe_atlas_probes", ATLAS, ATLAS + "?page_size=500"),
    ):
        cursor = cursors.get(key, initial)
        finished = visited.setdefault(key, [])
        seen = set(finished)
        while cursor is not None:
            absolute = urljoin(url, cursor)
            if absolute in seen:
                raise ValueError(f"Pagination repeated a page for {url}")
            rows, next_cursor = network_page(client, url, cursor)
            snapshot.setdefault(key, []).extend(rows)
            seen.add(absolute)
            finished.append(absolute)
            cursors[key] = cursor = next_cursor
            atomic_write(checkpoint, state)
    if "crawled_utc" not in snapshot:
        snapshot["crawled_utc"] = datetime.now(timezone.utc).isoformat()
        atomic_write(checkpoint, state)
    return snapshot_index(snapshot)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--from-snapshot", type=Path, help="Replay an existing crawl offline"
    )
    parser.add_argument(
        "--checkpoint", type=Path, default=Path(".runtime/global-crawl/live.json")
    )
    parser.add_argument("--output", type=Path, default=INDEX)
    parser.add_argument(
        "--ror-pages",
        type=int,
        default=25,
        help="Live ROR sample size in pages (1–500)",
    )
    args = parser.parse_args()
    if args.from_snapshot is not None:
        result = import_snapshot(args.from_snapshot, args.output)
    else:
        if args.checkpoint.resolve() == args.output.resolve():
            parser.error("The live checkpoint and index output must be different files")
        with httpx.Client(
            timeout=25, headers={"User-Agent": "Toorus/0.3.0 global science index"}
        ) as client:
            result = crawl(client, args.checkpoint, ror_pages=args.ror_pages)
        atomic_write(args.output, result)
    print(f"{result['sha256']}  {args.output}")


if __name__ == "__main__":
    main()
