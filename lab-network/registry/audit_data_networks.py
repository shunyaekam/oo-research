"""Probe each public source. With --retry FILE, retain prior records and recheck transient failures."""

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic, sleep

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evidence"))
from data_networks import CATALOG, search_one


def probe(sid):
    result = search_one(sid, "", 0, 1)
    summary = {k: v for k, v in result.items() if k != "records"}
    summary["checked_utc"] = datetime.now(timezone.utc).isoformat()
    if result.get("records"):
        row = result["records"][0]
        summary["sample_record"] = next(
            (row[k] for k in ("key", "id", "file_id") if k in row), None
        )
    return summary


def needs_retry(row):
    return row["status"] == "unavailable" or row.get("http_status") in (
        301,
        302,
        303,
        307,
        308,
        429,
        500,
        502,
        503,
        504,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retry", type=Path)
    parser.add_argument(
        "--summarize",
        type=Path,
        help="Emit a compact release status index from an audit",
    )
    args = parser.parse_args()
    if args.summarize:
        report = json.loads(args.summarize.read_bytes())
        print(
            json.dumps(
                {
                    "tested_utc": report["tested_utc"],
                    "sources": {
                        r["source_id"]: str(r.get("http_status", r["status"]))
                        for r in report["results"]
                    },
                },
                separators=(",", ":"),
            )
        )
        sys.exit(0)
    # The other source families use matched bulk rows and grouped DOI witnesses.
    roster = json.loads(CATALOG.read_bytes())
    date, sources = roster["as_of"], dict.fromkeys(row["id"] for row in roster["sources"])
    rows = {}
    if args.retry:
        old = json.loads(args.retry.read_text())
        if old["roster_as_of"] != date:
            raise ValueError("The previous audit used another roster")
        rows = {r["source_id"]: r for r in old["results"] if r["source_id"] in sources}
        for row in rows.values():
            row.setdefault("checked_utc", old["tested_utc"])
    todo = [sid for sid in sources if sid not in rows or needs_retry(rows[sid])]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for row in pool.map(probe, [s for s in todo if not s.startswith("gbif:")]):
            rows[row["source_id"]] = row
    # All GBIF publishers share one API. Pace aggregate reads, even across publishers.
    for sid in (s for s in todo if s.startswith("gbif:")):
        before = monotonic()
        rows[sid] = probe(sid)
        delay = 0.45
        if rows[sid].get("http_status") == 429:
            retry = str(rows[sid].get("retry_after", ""))
            delay = max(10, int(retry)) if retry.isdecimal() else 10
        sleep(max(0, delay - (monotonic() - before)))
    print(
        json.dumps(
            {
                "tested_utc": datetime.now(timezone.utc).isoformat(),
                "roster_as_of": date,
                "method": "Requested one record from every source ID. Each successful GBIF result matched its publisher and HUMAN_OBSERVATION. A retry keeps earlier successful checks.",
                "results": [rows[sid] for sid in sources],
            },
            ensure_ascii=False,
            indent=1,
        )
    )
