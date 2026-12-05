"""Look up measured field coverage without sending an agent the entire audit."""

import json
from functools import lru_cache
from pathlib import Path
from urllib.parse import urljoin

BASE = "https://research.shunyaekam.com/toorus/routes/"


@lru_cache(maxsize=1)
def report():
    return json.loads(Path(__file__).with_name("science-coverage.json").read_text())


def science_field_coverage(query: str = "", offset: int = 0, limit: int = 8) -> dict:
    """Look up an OECD field or specialty by name or code. A specialty title match only confirms a catalogue search. Returns direct examples and previous instrument runs when documented."""
    if offset < 0 or not 1 <= limit <= 42:
        raise ValueError("Use a nonnegative offset and a limit from 1 to 42")
    dataset = report()
    terms = query.lower().split()
    matches = []
    for field in dataset["fields"]:
        broad = f"{field['code']} {field['field']} {field['group']}".lower()
        direct = all(t in broad for t in terms)
        specialties = []
        if terms:
            for s in field["specialties"]:
                text = f"{s['code']} {s['label']} {s['query']}".lower()
                if all(t in text for t in terms):
                    result = {
                        "code": s["code"],
                        "name": s["label"],
                        "title_search": s["state"],
                    }
                    if s.get("url"):
                        result["dataset_record"] = s["url"]
                    example = s.get("graded_example")
                    if example:
                        result["graded_example"] = {
                            **example,
                            "evidence": urljoin(BASE, example["evidence"]),
                        }
                    specialties.append(result)
        if not direct and not specialties:
            continue
        row = {
            "field": field["field"],
            "code": field["code"],
            "field_level": field["level"],
        }
        if direct:
            if field.get("example"):
                row.update(
                    example=field["example"], evidence=urljoin(BASE, field["evidence"])
                )
            row["new_observations"] = [
                {**r, "href": urljoin(BASE, r["href"])}
                for r in field["new_observations"]
            ]
        if specialties:
            row["matching_specialties"] = specialties
        matches.append(row)
    return {
        "as_of": dataset["tested_utc"],
        "matching_fields": len(matches),
        "fields": matches[offset : offset + limit],
        "counts": dataset["counts"],
        "public_prepaid_specimen_order_verified": False,
    }
