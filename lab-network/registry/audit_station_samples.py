"""Compare a geographic sample from the NOAA bulk archive with independent NCEI API reads."""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evidence"))
from data_networks import request
from source_expansion import buffered_sample, station_days, weather


def main():
    data, stations = weather()
    # Pick the station with the most qualifying records in each of these NOAA country codes.
    countries = ["US", "CA", "MX", "BR", "AS", "SF", "IN", "JA", "UK", "FR"]

    def replay(country):
        row = max(
            (r for r in stations.values() if r[2] == country),
            key=lambda r: (r[5], r[0]),
        )
        code = row[0]
        sample = buffered_sample(code)
        live = station_days(
            request, code, sample["date"], sample["date"], [sample["element"]]
        )
        keys = (
            "station",
            "date",
            "element",
            "value",
            "unit",
            "measurement_flag",
            "quality_flag",
            "source_flag",
            "observation_time",
        )
        current = live["records"][0] if live["records"] else {}
        return {
            "station": code,
            "country": data["countries"].get(country, country),
            "archived": {k: sample[k] for k in keys},
            "served": {k: current.get(k) for k in keys},
            "query_url": live["query_url"],
            "response_sha256": live["response_sha256"],
            "measurement_match": all(
                sample[k] == current.get(k) for k in keys if k != "observation_time"
            ),
            "all_fields_match": all(sample[k] == current.get(k) for k in keys),
        }

    with ThreadPoolExecutor(max_workers=3) as pool:
        replays = list(pool.map(replay, countries))
    result = {
        "checked_utc": datetime.now(timezone.utc).isoformat(),
        "selection": "One station per listed NOAA country code, chosen by most qualifying rows, station ID breaking ties. First qualifying row in the annual file, independently fetched from NCEI Daily Summaries. Compare date, station, value, unit and flags.",
        "archive": data["inputs"][str(data["year"]) + ".csv.gz"],
        "matched_measurements": sum(row["measurement_match"] for row in replays),
        "matched_all_fields": sum(row["all_fields_match"] for row in replays),
        "attempted": len(replays),
        "replays": replays,
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return any(not row["measurement_match"] for row in replays)


if __name__ == "__main__":
    sys.exit(main())
