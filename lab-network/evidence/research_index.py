"""Search scientific topics, retrieve classified dataset leads and read published country statistics."""

import hashlib
import json
import math
import re
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlencode

from data_networks import api, request

REGISTRY = Path(__file__).resolve().parents[1] / "registry"
ALEX = "https://api.openalex.org/works"
BANK = "https://api.worldbank.org/v2/"


@lru_cache(maxsize=1)
def topics():
    data = json.loads((REGISTRY / "research-topics.json").read_bytes())
    return data, {r["id"]: r for r in data["topics"]}


@lru_cache(maxsize=1)
def indicators():
    data = json.loads((REGISTRY / "world-development-indicators.json").read_bytes())
    return data, {r["id"]: r for r in data["series"]}


def validate_page(query, offset, limit):
    if len(query) > 250 or offset < 0 or not 1 <= limit <= 50:
        raise ValueError(
            "Use up to 250 query characters, a nonnegative offset and limit 1–50"
        )


def search_research_topics(query: str = "", offset: int = 0, limit: int = 8) -> dict:
    """Find OpenAlex research topics by subject, keyword or field. Counts refer to catalogue entries classified as datasets. Use topic_datasets with a returned ID."""
    validate_page(query, offset, limit)
    data, rows = topics()
    words = query.casefold().split()
    found = []
    for row in rows.values():
        family = data["subfields"][row["subfield"]]
        name = row["name"].casefold()
        haystack = " ".join(
            [name, row["id"], *family.values(), *row["keywords"]]
        ).casefold()
        if all(w in haystack for w in words):
            score = sum(w in name for w in words)
            found.append((score, row))
    found.sort(key=lambda pair: (-pair[0], -pair[1]["datasets"], pair[1]["id"]))
    return {
        "as_of": data["as_of"],
        "matches": len(found),
        "total_topics": len(rows),
        "topics": [
            {
                "id": r["id"],
                "name": r["name"],
                "dataset_records": r["datasets"],
                **data["subfields"][r["subfield"]],
            }
            for _, r in found[offset : offset + limit]
        ],
    }


def topic_datasets(
    topic_id: str, query: str = "", page: int = 1, limit: int = 5
) -> dict:
    """Search live dataset records assigned to one primary OpenAlex topic. Returns DOI or source links. Page size and page are per topic."""
    tid = topic_id.upper()
    if (
        tid not in topics()[1]
        or not 1 <= page <= 100
        or not 1 <= limit <= 25
        or len(query) > 200
    ):
        raise ValueError(
            "Use a known topic ID, page 1–100, limit 1–25 and a short query"
        )
    params = {
        "filter": "type:dataset,primary_topic.id:" + tid,
        "page": page,
        "per_page": limit,
        "select": "id,display_name,doi,type,primary_topic,primary_location,publication_year",
    }
    if query.strip():
        params["search"] = query.strip()
    data, url, _ = api(ALEX, params)
    rows = []
    for work in data["results"]:
        if (work.get("primary_topic") or {}).get(
            "id"
        ) != "https://openalex.org/" + tid or work.get("type") != "dataset":
            raise ValueError("Index returned a record outside the requested topic")
        doi = work.get("doi")
        row = {
            "work": work["id"],
            "title": work.get("display_name"),
            "year": work.get("publication_year"),
            "doi": doi,
            "landing_page": (work.get("primary_location") or {}).get(
                "landing_page_url"
            ),
        }
        if doi and re.fullmatch(
            r"https://doi\.org/(10\.5281/zenodo\.\d+|10\.6084/m9\.figshare\.\d+(?:\.v\d+)?)",
            doi,
            re.I,
        ):
            row["files"] = {
                "action": "get_dataset_files",
                "args": {"doi": doi.removeprefix("https://doi.org/")},
            }
        rows.append(row)
    return {
        "source": url,
        "topic_id": tid,
        "total_records": data["meta"]["count"],
        "records": rows,
    }


def search_indicators(query: str = "", offset: int = 0, limit: int = 8) -> dict:
    """Find World Development Indicator codes by name, subject or ID. Examples come from the dated World Bank bulk archive."""
    validate_page(query, offset, limit)
    data, rows = indicators()
    words = query.casefold().split()
    matches = [
        r
        for r in rows.values()
        if all(
            w in " ".join([r["id"], r["name"], *r["topics"]]).casefold() for w in words
        )
    ]
    matches.sort(
        key=lambda r: (not all(w in r["name"].casefold() for w in words), r["id"])
    )
    return {
        "as_of": data["as_of"],
        "matches": len(matches),
        "series": matches[offset : offset + limit],
    }


def read_indicator(indicator: str, economy: str, year: int) -> dict:
    """Retrieve one published World Bank value for a known indicator, 3-letter economy code and year. Returns the series name, period, source and response checksum. Estimates and aggregates occur in these statistics."""
    key = indicator.upper()
    code = economy.upper()
    if (
        key not in indicators()[1]
        or not re.fullmatch("[A-Z0-9]{3}", code)
        or not 1900 <= year <= 2100
    ):
        raise ValueError(
            "Use a listed indicator, three-character economy code, and year 1900–2100"
        )
    url = (
        BANK
        + f"country/{code}/indicator/{key}?"
        + urlencode({"source": 2, "date": year, "format": "json", "footnote": "y"})
    )
    raw, _ = request(url, 500_000)
    result = json.loads(raw)
    receipt = {
        "indicator": key,
        "series": indicators()[1][key]["name"],
        "economy": code,
        "year": year,
        "source": url,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "retrieved_utc": datetime.now(timezone.utc).isoformat(),
    }
    if not isinstance(result, list) or len(result) != 2 or not isinstance(result[0], dict):
        raise ValueError("Provider rejected the request or returned an unexpected response")
    if not result[1]:
        return {**receipt, "status": "no_record"}
    if len(result[1]) != 1:
        raise ValueError("Expected exactly one country-year observation")
    row = result[1][0]
    if (
        row["indicator"]["id"] != key
        or row["countryiso3code"] != code
        or row["date"] != str(year)
    ):
        raise ValueError("Country, year or indicator did not match the request")
    value = row["value"]
    if value is None:
        return {**receipt, "status": "no_value"}
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Expected a finite numeric observation")
    return {
        **receipt,
        "status": "reported_value",
        "value": value,
        "economy_name": row["country"]["value"],
        "unit_field": row.get("unit") or indicators()[1][key]["unit"],
        "observation_flag": row.get("obs_status"),
        "footnote": row.get("footnote"),
        "source_updated": result[0].get("lastupdated"),
        "definition_url": BANK + f"indicator/{key}?source=2&format=json",
    }
