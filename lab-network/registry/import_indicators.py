"""Build the World Development Indicators catalog from the World Bank bulk archive.

Download https://databank.worldbank.org/data/download/WDI_CSV.zip and pass its path.
"""

import argparse
import csv
import hashlib
import io
import json
import math
import zipfile
from datetime import datetime, timezone
from pathlib import Path

BULK = "https://databank.worldbank.org/data/download/WDI_CSV.zip"


def snapshot(path):
    series = {}
    economies = set()
    with zipfile.ZipFile(path) as archive:
        def rows(name):
            with archive.open(name) as source:
                yield from csv.DictReader(io.TextIOWrapper(source, encoding="utf-8-sig"))

        # Regional and income-group aggregates have no region of their own.
        eligible = {r["Country Code"] for r in rows("WDICountry.csv") if r["Region"].strip()}
        for row in rows("WDISeries.csv"):
            key = row["Series Code"]
            if key in series:
                raise ValueError(f"Duplicate indicator {key}")
            series[key] = {"id": key, "name": row["Indicator Name"], "topics": [row["Topic"]],
                           "unit": row["Unit of measure"], "values": 0}
        for row in rows("WDICSV.csv"):
            country = row["Country Code"]
            if country not in eligible:
                continue
            indicator = series[row["Indicator Code"]]
            values = [(int(year), float(value)) for year, value in row.items()
                      if year and year.isdigit() and value.strip()]
            if not values:
                continue
            if not all(math.isfinite(value) for _, value in values):
                raise ValueError("Invalid numerical observation")
            economies.add(country)
            indicator["values"] += len(values)
            year, value = max(values)
            prior = indicator.get("example")
            if prior is None or year > prior["year"]:
                indicator["example"] = {"country": country, "year": year, "value": value}
    with path.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    return {"as_of": datetime.now(timezone.utc).isoformat(), "source": BULK,
            "sha256": digest, "economies_with_values": len(economies),
            "test": "Counted finite annual values for economies with a World Bank region. Regional and income-group aggregates excluded. One recent example per populated indicator.",
            "series": [series[k] for k in sorted(series)]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bulk_zip", type=Path)
    result = snapshot(parser.parse_args().bulk_zip)
    dest = Path(__file__).with_name("world-development-indicators.json")
    tmp = dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n")
    tmp.replace(dest)
    print(len(result["series"]), sum("example" in r for r in result["series"]),
          sum(r["values"] for r in result["series"]), result["economies_with_values"])
