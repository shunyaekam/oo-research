"""Index station IDs with actual daily readings in NOAA's annual GHCN-Daily file."""

import argparse
import gzip
import hashlib
import json
import shutil
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

BUCKET = "https://noaa-ghcn-pds.s3.amazonaws.com"
REGISTRY = Path(__file__).resolve().parent
ELEMENTS = {b"TMAX", b"TMIN", b"PRCP", b"SNOW", b"SNWD"}
FIELDS = [
    "id",
    "name",
    "country_code",
    "latitude",
    "longitude",
    "observations",
    "sample",
]


def fetch(url, dest):
    if not dest.exists():
        temp = dest.with_suffix(".partial")
        with urlopen(url, timeout=90) as remote, temp.open("wb") as out:
            shutil.copyfileobj(remote, out)
        temp.replace(dest)


def build(directory, year):
    urls = {
        f"{year}.csv.gz": f"{BUCKET}/csv.gz/by_year/{year}.csv.gz",
        **{
            name: f"{BUCKET}/{name}"
            for name in ("ghcnd-stations.txt", "ghcnd-countries.txt")
        },
    }
    inputs = {}
    for name, url in urls.items():
        path = directory / name
        fetch(url, path)
        with path.open("rb") as f:
            inputs[name] = {
                "url": url,
                "sha256": hashlib.file_digest(f, "sha256").hexdigest(),
            }
    stations = {}
    for line in (
        (directory / "ghcnd-stations.txt").read_text(encoding="latin-1").splitlines()
    ):
        stations[line[:11]] = (
            line[41:71].strip(),
            float(line[12:20]),
            float(line[21:30]),
        )
    countries = {
        line[:2]: line[3:].strip()
        for line in (directory / "ghcnd-countries.txt")
        .read_text(encoding="latin-1")
        .splitlines()
        if line
    }
    samples = {}
    counts = Counter()
    unmatched = Counter()
    with gzip.open(directory / f"{year}.csv.gz", "rb") as raw:
        for line in raw:
            sid, day, element, value, measurement, quality, source, time = line.rstrip(
                b"\r\n"
            ).split(b",")
            if (
                element not in ELEMENTS
                or quality.strip()
                or not value.lstrip(b"-").isdigit()
                or value == b"-9999"
            ):
                continue
            if sid not in counts:
                code = sid.decode("ascii")
                if code not in stations:
                    unmatched[code] += 1
                    continue
                samples[sid] = [
                    v.decode("ascii")
                    for v in (day, element, value, measurement, source, time)
                ]
            counts[sid] += 1
    rows = []
    for sid, count in sorted(counts.items()):
        code = sid.decode("ascii")
        name, lat, lon = stations[code]
        rows.append([code, name, code[:2], lat, lon, count, samples[sid]])
    return {
        "schema_version": 1,
        "year": year,
        "checked_utc": datetime.now(timezone.utc).isoformat(),
        "doi": "10.7289/V5D21VHZ",
        "inputs": inputs,
        "fields": FIELDS,
        "sample_fields": [
            "date",
            "element",
            "raw_value",
            "measurement_flag",
            "source_flag",
            "observation_time",
        ],
        "method": "Count TMIN, TMAX, PRCP, SNOW and SNWD rows with a blank quality flag and a non-missing value. Keep the first qualifying row per station. Preserve trace and other measurement flags. Each station must have matching coordinates and a name in the NOAA station file.",
        "station_count": len(rows),
        "observation_rows": sum(counts.values()),
        "unmatched_station_ids": len(unmatched),
        "unmatched_rows": sum(unmatched.values()),
        "countries": countries,
        "stations": rows,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--year", type=int, default=2025)
    p.add_argument(
        "--cache", type=Path, help="Reuse downloaded NOAA inputs from this directory"
    )
    p.add_argument(
        "--output", type=Path, default=REGISTRY / "measurement-stations.json"
    )
    args = p.parse_args()
    with TemporaryDirectory() as tmp:
        directory = args.cache or Path(tmp)
        directory.mkdir(parents=True, exist_ok=True)
        data = build(directory, args.year)
        out = args.output.with_suffix(".tmp")
        out.write_text(
            json.dumps(data, separators=(",", ":"), ensure_ascii=False) + "\n"
        )
        out.replace(args.output)
        print(
            {
                k: data[k]
                for k in ("year", "station_count", "observation_rows", "unmatched_rows")
            }
        )
