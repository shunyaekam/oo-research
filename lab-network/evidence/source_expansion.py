"""Scoped searches for DOI repositories and daily physical station readings."""

import hashlib
import json
import re
from datetime import date, timedelta
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

REGISTRY = Path(__file__).resolve().parents[1] / "registry"
NCEI = "https://www.ncei.noaa.gov/access/services/data/v1"
DATACITE = "https://api.datacite.org/dois"
METRICS = {
    "TMAX": ("°C", 10),
    "TMIN": ("°C", 10),
    "PRCP": ("mm", 10),
    "SNOW": ("mm", 1),
    "SNWD": ("mm", 1),
}


@lru_cache(maxsize=1)
def weather():
    data = json.loads((REGISTRY / "measurement-stations.json").read_bytes())
    return data, {row[0]: row for row in data["stations"]}


@lru_cache(maxsize=1)
def repositories():
    return json.loads((REGISTRY / "dataset-repositories.json").read_bytes())


def extension_sources():
    data, stations = weather()
    for code, row in stations.items():
        yield {
            "id": "ghcn:" + code,
            "name": row[1],
            "country": data["countries"].get(row[2], row[2]),
            "verification": "archived_observation",
            "unit": "physical station",
            "latitude": row[3],
            "longitude": row[4],
            "observations_in_audited_year": row[5],
        }
    for row in repositories()["repositories"]:
        yield {
            "id": "datacite:" + row["client_id"],
            "name": row["name"],
            "sample_doi": row["sample_doi"],
            "verification": "dataset_doi",
            "unit": "DOI repository account",
        }


def same_day_params(station, start, end, elements):
    return {
        "dataset": "daily-summaries",
        "stations": station,
        "startDate": start,
        "endDate": end,
        "dataTypes": ",".join(elements),
        "format": "json",
        "includeAttributes": "true",
        "units": "metric",
    }


def observation_url(station, day, element):
    return NCEI + "?" + urlencode(same_day_params(station, day, day, [element]))


def buffered_sample(code):
    data, stations = weather()
    row = stations[code]
    day, element, raw, flag, source, time = row[6]
    day = date.fromisoformat(day).isoformat()
    unit, divisor = METRICS[element]
    return {
        "kind": "archived_station_observation",
        "station": code,
        "date": day,
        "element": element,
        "value": float(Decimal(raw) / divisor),
        "unit": unit,
        "raw_value": raw,
        "measurement_flag": flag,
        "quality_flag": "",
        "source_flag": source,
        "observation_time": time,
        "record_id": day + "/" + element,
        "record_url": observation_url(code, day, element),
        "evidence_origin": "published annual bulk file",
        "archive_url": data["inputs"][str(data["year"]) + ".csv.gz"]["url"],
        "archive_sha256": data["inputs"][str(data["year"]) + ".csv.gz"]["sha256"],
    }


def station_days(fetch, code, start, end, elements):
    if code not in weather()[1]:
        raise ValueError("Unknown GHCN station")
    begin, finish = date.fromisoformat(start), date.fromisoformat(end)
    if finish < begin or finish - begin > timedelta(days=30):
        raise ValueError("Use a date range of one to 31 days")
    if not elements or set(elements) - METRICS.keys():
        raise ValueError("Use TMAX, TMIN, PRCP, SNOW or SNWD")
    url = (
        NCEI
        + "?"
        + urlencode(
            same_day_params(code, begin.isoformat(), finish.isoformat(), elements)
        )
    )
    raw, _ = fetch(url, 1_000_000)
    data = json.loads(raw)
    if not isinstance(data, list):
        raise ValueError("NOAA returned a non-tabular response")
    rows = []
    excluded = 0
    seen = set()
    for day in data:
        if (
            day.get("STATION") != code
            or not begin <= date.fromisoformat(day["DATE"]) <= finish
        ):
            raise ValueError("Returned station or date is outside the request")
        for element in elements:
            if element not in day or day[element] in (None, ""):
                continue
            flags = day.get(element + "_ATTRIBUTES")
            attrs = flags.split(",") if isinstance(flags, str) else []
            if len(attrs) < 3 or attrs[1].strip() or str(day[element]) == "-9999":
                excluded += 1
                continue
            identity = (day["DATE"], element)
            if identity in seen:
                raise ValueError("NOAA returned repeated station, day and element")
            seen.add(identity)
            value = Decimal(str(day[element]))
            if not value.is_finite():
                raise ValueError("NOAA returned a non-finite value")
            rows.append(
                {
                    "kind": "archived_station_observation",
                    "station": code,
                    "date": day["DATE"],
                    "element": element,
                    "value": float(value),
                    "unit": METRICS[element][0],
                    "measurement_flag": attrs[0],
                    "quality_flag": attrs[1],
                    "source_flag": attrs[2],
                    "observation_time": attrs[3] if len(attrs) > 3 else "",
                    "record_id": day["DATE"] + "/" + element,
                }
            )
    return {
        "source_id": "ghcn:" + code,
        "status": "ok" if rows else "empty",
        "query_url": url,
        "response_sha256": hashlib.sha256(raw).hexdigest(),
        "excluded_by_quality_or_missing_flags": excluded,
        "matches": len(rows),
        "records": rows,
    }


def search_station(fetch, code, query, offset, limit):
    if not query:
        sample = buffered_sample(code)
        return {
            "source_id": "ghcn:" + code,
            "status": "ok" if offset == 0 else "empty",
            "matches": 1,
            "query_url": sample["archive_url"],
            "records": [sample] if not offset else [],
        }
    # ISO date or ISO date plus an element. A date pair is an inclusive range.
    parts = query.upper().split()
    dates = [s for s in parts if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s)]
    elements = list(dict.fromkeys(s for s in parts if s not in dates))
    if len(dates) not in (1, 2):
        raise ValueError(
            "For a station, enter YYYY-MM-DD, optional end date and an optional element such as PRCP"
        )
    data = station_days(fetch, code, dates[0], dates[-1], elements or list(METRICS))
    data["records"] = data["records"][offset : offset + limit]
    return data


def safe_urls(value):
    items = value if isinstance(value, list) else [value]
    urls = []
    for url in items:
        if not isinstance(url, str) or len(url) > 2048:
            continue
        parts = urlsplit(url)
        if (
            parts.scheme == "https"
            and parts.hostname
            and not parts.username
            and not parts.password
        ):
            urls.append(url)
    return urls[:8]


def dataset_record(item, client):
    a = item["attributes"]
    owner = item.get("relationships", {}).get("client", {}).get("data") or {}
    if (
        a.get("types", {}).get("resourceTypeGeneral") != "Dataset"
        or not owner.get("id")
        or (client and owner["id"].lower() != client)
    ):
        raise ValueError("DataCite record is outside the requested repository or type")
    doi = item["id"].lower()
    result = {
        "kind": "dataset_doi_record",
        "id": doi,
        "source_id": "datacite:" + owner["id"].lower(),
        "title": next((r["title"][:350] for r in a["titles"] if r.get("title")), None),
        "year": a.get("publicationYear"),
        "record_url": "https://doi.org/" + quote(doi, safe="/"),
        "listed_content_urls": safe_urls(a.get("contentUrl")),
    }
    if re.fullmatch(r"10\.5281/zenodo\.\d+|10\.6084/m9\.figshare\.\d+(?:\.v\d+)?", doi):
        result["next_action"] = {"action": "get_dataset_files", "args": {"doi": doi}}
    return result


def repository_search(api, client, query, offset, limit):
    # The DataCite Public API accepts numbered pages. Read a second page only for an unaligned offset.
    params = {
        "resource-type-id": "dataset",
        "page[size]": limit,
        "page[number]": offset // limit + 1,
        "fields[dois]": "doi,titles,publicationYear,types,contentUrl,client",
    }
    if client:
        params["client-id"] = client
    if query:
        params["query"] = query
    result, url, _ = api(DATACITE, params)
    docs = [dataset_record(i, client) for i in result["data"]]
    skip = offset % limit
    total = result["meta"]["total"]
    if (
        skip
        and offset + limit > params["page[number]"] * limit
        and total > params["page[number]"] * limit
    ):
        params["page[number]"] += 1
        other, _, _ = api(DATACITE, params)
        docs.extend(dataset_record(i, client) for i in other["data"])
    rows = docs[skip : skip + limit]
    return {
        "source_id": "datacite" + (":" + client if client else ""),
        "status": "ok" if rows else "empty",
        "matches": total,
        "query_url": url,
        "records": rows,
    }


def repository_record(fetch, client, doi):
    if (
        len(doi) > 512
        or any(part in (".", "..") for part in doi.split("/"))
        or any(ord(c) < 32 or ord(c) == 127 for c in doi)
        or not re.fullmatch(r"10\.\d{4,9}/[^\s]+", doi, re.IGNORECASE)
    ):
        raise ValueError("Supply a DOI such as 10.5061/dryad.example")
    url = DATACITE + "/" + quote(doi, safe="/")
    raw, _ = fetch(url, 4_000_000)
    row = dataset_record(json.loads(raw)["data"], client)
    if row["id"] != doi.lower():
        raise ValueError("DataCite returned a different DOI")
    return {
        "status": "metadata_record",
        "source_id": row["source_id"],
        "record": row,
        "query_url": url,
        "response_sha256": hashlib.sha256(raw).hexdigest(),
    }
