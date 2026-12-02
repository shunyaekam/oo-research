"""Fetch and search paper-linked plot digitizations from NIMS Starrydata."""

from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import gzip
from io import BytesIO, TextIOWrapper
import json
import math
from urllib.parse import quote
from urllib.request import urlopen

MANIFEST = "https://starrydata.github.io/starrydata_datasets/manifest.json"
RELEASE = "https://github.com/starrydata/starrydata_datasets/releases/latest/download/"
PROJECT = "HighThermalConductivityMaterials"
LICENSE = "https://creativecommons.org/licenses/by/4.0/"


def download(url, max_bytes):
    with urlopen(url, timeout=15) as response:
        payload = response.read(max_bytes + 1)
    if len(payload) > max_bytes:
        raise ValueError("Starrydata response exceeds the byte limit")
    return payload


def parse_table(kind, raw, manifest, project):
    source = manifest["projects"][project][kind]
    digest = sha256(raw).hexdigest()
    if len(raw) != source["bytes"] or digest != source["sha256"]:
        raise ValueError(
            f"Starrydata {kind} disagrees with manifest. Retry after refresh."
        )
    with TextIOWrapper(
        gzip.GzipFile(fileobj=BytesIO(raw)), encoding="utf-8-sig"
    ) as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != source["rows"]:
        raise ValueError(f"Starrydata {kind} row count disagrees with manifest")
    return rows


def category(sample_info):
    value = sample_info.get("DataType")
    return value.get("category") if isinstance(value, dict) else None


def search_curves(
    manifest, payloads, composition, property_name, limit=5, project=PROJECT
):
    """Find exact composition and y-property matches. Return provider-native axes."""
    if not 1 <= limit <= 20 or not all(
        1 <= len(value.strip()) <= 100 for value in (composition, property_name)
    ):
        raise ValueError(
            "Use 1–100 composition and property characters and a limit of 1–20"
        )
    tables = {
        kind: parse_table(kind, payloads[kind], manifest, project)
        for kind in ("papers", "samples", "curves")
    }
    papers = {row["SID"]: row for row in tables["papers"]}
    samples = {(row["SID"], row["sample_id"]): row for row in tables["samples"]}
    if len(papers) != len(tables["papers"]) or len(samples) != len(tables["samples"]):
        raise ValueError(
            "Starrydata paper or composite sample identifiers are ambiguous"
        )

    records = []
    for curve in tables["curves"]:
        if (
            curve["composition"].strip() != composition.strip()
            or curve["prop_y"].strip().casefold() != property_name.strip().casefold()
        ):
            continue
        sid, sample_id = curve["SID"], curve["sample_id"]
        paper = papers.get(sid)
        sample = samples.get((sid, sample_id))
        doi = curve["DOI"].strip().lower()
        if not paper or not sample or not doi.startswith("10."):
            continue
        if any(row["DOI"].strip().lower() != doi for row in (paper, sample)):
            continue
        sample_info = json.loads(sample["sample_info"] or "{}")
        data_type = category(sample_info)
        if data_type and data_type.casefold() != "experiment":
            continue
        x, y = (json.loads(curve[axis]) for axis in ("x", "y"))
        if (
            not x
            or len(x) != len(y)
            or not all(
                type(value) in (float, int) and math.isfinite(value) for value in x + y
            )
        ):
            continue
        records.append(
            {
                "evidence": "digitized_published_plot",
                "sample_data_type": data_type or None,
                "paper_doi": doi,
                "paper_url": "https://doi.org/" + quote(doi, safe="/"),
                "paper_title": json.loads(paper["title"])
                if paper["title"].startswith('"')
                else paper["title"],
                "paper_id": sid,
                "sample_id": sample_id,
                "sample_name": sample["sample_name"],
                "composition": sample["composition"],
                "sample_metadata": sample_info,
                "figure_id": curve["figure_id"],
                "figure": curve["figure_name"],
                "x": {
                    "property": curve["prop_x"],
                    "unit": curve["unit_x"],
                    "values": x,
                },
                "y": {
                    "property": curve["prop_y"],
                    "unit": curve["unit_y"],
                    "values": y,
                },
            }
        )
        if len(records) >= limit:
            break

    return {
        "provider": "NIMS Starrydata",
        "license": LICENSE,
        "project": project,
        "manifest_url": MANIFEST,
        "snapshot": manifest["db_snapshot"],
        "files": {
            kind: {
                **manifest["projects"][project][kind],
                "url": RELEASE + manifest["projects"][project][kind]["filename"],
            }
            for kind in tables
        },
        "records": records,
    }


def starrydata_curves(
    composition: str, property_name: str, limit: int = 5, project: str = PROJECT
) -> dict:
    """Return paper-linked digitized curves, including provider-native units and sample metadata."""
    manifest = json.loads(download(MANIFEST, 100_000))
    if project not in {
        PROJECT,
        "AirBatteryMaterials",
        "SolidStateBatteryMaterials",
        "BatteryMaterials",
    }:
        raise ValueError(
            "Choose HighThermalConductivityMaterials, AirBatteryMaterials, SolidStateBatteryMaterials or BatteryMaterials"
        )
    files = manifest["projects"][project]

    def get_table(kind):
        return download(RELEASE + files[kind]["filename"], 12_000_000)

    kinds = ("papers", "samples", "curves")
    with ThreadPoolExecutor(max_workers=3) as pool:
        payloads = dict(zip(kinds, pool.map(get_table, kinds)))
    return search_curves(manifest, payloads, composition, property_name, limit, project)
