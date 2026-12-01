"""Curated directory and two read-only instrument discovery adapters."""
from datetime import date, datetime, timezone
from functools import lru_cache
import json
from pathlib import Path
import re
from time import monotonic
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
PUBLIC = "https://research.shunyaekam.com/lab-network/registry/catalog.json"
BR = "https://docs.aws.amazon.com/braket/latest/developerguide/braket-devices.md"
LCO = "https://observe.lco.global/api/instruments/"
BR_LABS = {"aqt", "ionq", "iqm", "quera", "rigetti"}
MODES = {"api", "provider_sdk", "proposal", "staff_quote", "remote_ui", "prospective", "facility_intake"}


def fetch(url):
    req = Request(url, headers={"User-Agent": "oo-research/1.0 (+https://research.shunyaekam.com)"})
    with urlopen(req, timeout=6) as response:
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("Source exceeds supported size")
    return raw


def check(doc):
    if doc["schema_version"] != 1 or not isinstance(doc["labs"], list) or not doc["labs"]:
        raise ValueError("Expected a version 1 lab directory")
    ids = set()
    for lab in doc["labs"]:
        key = lab["id"]
        if key in ids or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key):
            raise ValueError(f"Duplicate or invalid lab ID: {key}")
        ids.add(key)
        date.fromisoformat(lab["reviewed_on"])
        strings = [lab["name"], lab["sample_or_input"]]
        for field in ("fields", "capabilities", "routes"):
            if not isinstance(lab[field], list) or not lab[field]:
                raise ValueError(f"Missing {field} for {key}")
        strings.extend(lab["fields"] + lab["capabilities"])
        channels = set()
        for route in lab["routes"]:
            if route["mode"] not in MODES or route["channel"] in channels:
                raise ValueError(f"Invalid route for {key}")
            if route["exchange_booking"] != "unconnected":
                raise ValueError("Directory entries cannot grant booking authority")
            channels.add(route["channel"])
            strings.extend([route["channel"], route["requires"], route["pricing"]])
            if not isinstance(route["sources"], list) or not route["sources"]:
                raise ValueError(f"Missing evidence for {key}")
            for url in route["sources"]:
                parts = urlsplit(url)
                if parts.scheme != "https" or not parts.hostname:
                    raise ValueError(f"Invalid source for {key}")
        if not all(isinstance(s, str) and s.strip() for s in strings):
            raise ValueError(f"Empty field in {key}")
    return doc


@lru_cache(maxsize=1)
def catalog(bucket):
    bundled = check(json.loads((HERE / "catalog.json").read_text()))
    try:
        published = check(json.loads(fetch(PUBLIC)))
        if published.get("revision", 0) < bundled.get("revision", 0):
            return bundled, "newer_bundled_snapshot"
        return published, "public_registry"
    except (OSError, ValueError, TypeError, KeyError):
        return bundled, "bundled_snapshot"


def search(query="", mode=""):
    if mode and mode not in MODES:
        raise ValueError("Unknown access mode. Use one of " + ", ".join(sorted(MODES)))
    doc, source = catalog(int(monotonic() // 300))
    results = []
    for row in doc["labs"]:
        routes = [r for r in row["routes"] if not mode or r["mode"] == mode]
        terms = [row["id"], row["name"], *row["fields"], *row["capabilities"], *(r["channel"] for r in routes)]
        corpus = " ".join(terms).casefold()
        if routes and all(w in corpus for w in query.casefold().split()):
            results.append(dict(id=row["id"], name=row["name"], fields=row["fields"],
                                capabilities=row["capabilities"], modes=sorted({r["mode"] for r in routes}),
                                reviewed_on=row["reviewed_on"]))
    return dict(source=source, count=len(results), labs=results)


def details(lab_id):
    doc, source = catalog(int(monotonic() // 300))
    for lab in doc["labs"]:
        if lab["id"] == lab_id:
            return dict(source=source, lab=lab)
    raise ValueError("Unknown lab ID")


def read_inventory(lab_id, read=fetch):
    if lab_id == "lco":
        source, evidence = LCO, "provider_api"
        data = json.loads(read(source))
        rows = sorted(({"id": k, "name": v["name"]} for k,v in data.items()), key=lambda r:r["id"])
    elif lab_id in BR_LABS:
        source, evidence = BR, "provider_device_documentation"
        rows = []
        for line in read(source).decode().splitlines():
            cells = [s.strip() for s in line.strip().strip("|").split("|")]
            if len(cells) == 6 and cells[3] == "QPU" and f"/qpu/{lab_id}/" in cells[4]:
                rows.append(dict(id=cells[4], name=cells[1], region=cells[5], technique=cells[2]))
    else:
        return dict(lab_id=lab_id, status="no_discovery_adapter", instruments=[])
    if not rows or any(not r["id"] or not r["name"] for r in rows):
        raise ValueError("Provider inventory empty or format changed")
    return dict(lab_id=lab_id, status="catalogue_read", evidence=evidence,
                source=source, observed_at=datetime.now(timezone.utc).isoformat(),
                availability="unknown", instruments=rows)


def instruments(lab_id):
    try:
        return read_inventory(lab_id)
    except (OSError, TypeError, KeyError, AttributeError, ValueError):
        snapshots = json.loads((HERE / "instruments.json").read_text())
        if lab_id in snapshots:
            return dict(snapshots[lab_id], status="last_observation_provider_unavailable")
        return dict(lab_id=lab_id, status="provider_unavailable", availability="unknown", instruments=[])


if __name__ == "__main__":
    doc = check(json.loads((HERE / "catalog.json").read_text()))
    print(f'{len(doc["labs"])} operator records validated')
