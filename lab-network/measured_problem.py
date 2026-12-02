"""Solve or independently verify registered measurement problems. Python 3.9+, no dependencies."""

import argparse
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from statistics import median
import struct
import sys
import time
from urllib.parse import urlencode
from urllib.request import urlopen

FITS_URL = "https://archive.stsci.edu/missions/kepler/lightcurves/0114/011446443/kplr011446443-2009166043257_llc.fits"
FITS_HASH = "10bfca91bdd928deda2e638de7a27cdc940b879452408a96b5be6146944639e9"
COOPS = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?"
FIRST = datetime(2026, 12, 2, 1, 54, tzinfo=timezone.utc)
FORMAT = "%Y%m%dT%H%MZ"
VERSION = "toorus-measurement/1"
BASE = "https://research.shunyaekam.com/toorus/problems/"
VERIFIER = "https://github.com/shunyaekam/oo-research/blob/toorus-v0.2.0-beta.4/lab-network/measured_problem.py"
KEPLER = "KEP-001"
SEA = "SEA-001"


class EvidenceUnavailable(Exception):
    """The checker could not obtain admissible measurements."""


def encoded(obj):
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def get(url):
    with urlopen(url, timeout=20) as res:
        content = res.read(512001)
    if len(content) > 512000:
        raise EvidenceUnavailable("Unexpected provider response size")
    return content


def kepler(load):
    data = load(FITS_URL)
    if sha256(data).hexdigest() != FITS_HASH:
        raise EvidenceUnavailable(
            "MAST product does not match the registered FITS release"
        )
    # Layout of ONLY this hash-pinned BINTABLE, checked independently with astropy.io.fits.
    # Data starts at byte 20160. TIME, PDCSAP_FLUX and SAP_QUALITY are at offsets 0, 32 and 40.
    times, t0, period = (
        defaultdict(lambda: [[], [], []]),
        2454955.763305 - 2454833,
        2.470613377,
    )
    for offset in range(20160, 20160 + 1639 * 100, 100):
        t, flux, flags = struct.unpack_from(">d24xf4xi", data, offset)
        if flags or not math.isfinite(t) or not math.isfinite(flux) or flux <= 0:
            continue
        event = round((t - t0) / period)
        dt = t - (t0 + event * period)
        if abs(dt) <= 0.025:
            times[event][1].append(flux)
        elif 0.065 <= abs(dt) <= 0.13:
            times[event][0 if dt < 0 else 2].append(flux)
    events = []
    for event, (left, core, right) in sorted(times.items()):
        if min(len(left), len(core), len(right)) < 2:
            continue
        baseline = (median(left) + median(right)) / 2
        depth = round(1e6 * (1 - median(core) / baseline))
        events.append(
            dict(
                cycle=event, counts=[len(left), len(core), len(right)], depth_ppm=depth
            )
        )
    if len(events) < 8:
        raise EvidenceUnavailable("Fewer than eight usable events")
    depths = [e["depth_ppm"] for e in events]
    middle = median(depths)
    return {"median_depth_ppm": middle, "exceeded_one_percent": middle > 10000}, {
        "kind": "archived_telescope_photometry",
        "instrument": "Kepler",
        "target": "KIC 11446443",
        "quarter": 1,
        "source": FITS_URL,
        "file_sha256": FITS_HASH,
        "events": events,
        "event_range_ppm": [min(depths), max(depths)],
    }


def slot(instance):
    if not re.fullmatch(r"SEA-001@[0-9]{8}T[0-9]{4}Z", instance):
        raise ValueError("Expected SEA-001@YYYYMMDDTHHMMZ or KEP-001")
    t = datetime.strptime(instance.split("@")[1], FORMAT).replace(tzinfo=timezone.utc)
    if t < FIRST or t.minute % 6:
        raise ValueError("Time is outside the registered six-minute grid")
    return t


def next_slot(now):
    ts = (int(now.timestamp()) // 360 + 1) * 360
    return (
        SEA
        + "@"
        + max(datetime.fromtimestamp(ts, timezone.utc), FIRST).strftime(FORMAT)
    )


def noaa_row(load, product, t):
    date = t.strftime("%Y%m%d %H:%M")
    query = dict(
        station="8443970",
        product=product,
        datum="MLLW",
        units="metric",
        time_zone="gmt",
        format="json",
        begin_date=date,
        end_date=date,
    )
    if product == "predictions":
        # NOAA predictions return no rows for a zero-duration minute window.
        query["interval"] = "6"
        query["begin_date"] = (t - timedelta(minutes=6)).strftime("%Y%m%d %H:%M")
        query["end_date"] = (t + timedelta(minutes=6)).strftime("%Y%m%d %H:%M")
    source = COOPS + urlencode(query)
    doc = json.loads(load(source))
    obs = product == "water_level"
    if obs and doc.get("metadata", {}).get("id") != "8443970":
        raise EvidenceUnavailable("Registered station observation unavailable")
    rows = [
        r
        for r in doc.get("data" if obs else "predictions", [])
        if r.get("t") == t.strftime("%Y-%m-%d %H:%M")
    ]
    if len(rows) != 1:
        raise EvidenceUnavailable("Exact product/UTC row unavailable")
    row = rows[0]
    if obs and (row.get("q") not in ("p", "v") or row.get("f") != "0,0,0,0"):
        raise EvidenceUnavailable("Instrument quality rule failed")
    value = Decimal(row["v"]) * 1000
    if not value.is_finite() or value != value.to_integral_value():
        raise EvidenceUnavailable("Invalid instrument units or resolution")
    return int(value), {
        "source": source,
        "row": row,
        "row_sha256": sha256(encoded(row)).hexdigest(),
    }


def sea(load, t):
    observed, measurement = noaa_row(load, "water_level", t)
    predicted, reference = noaa_row(load, "predictions", t)
    residual = observed - predicted
    return {"departure_mm": residual, "reached_plus_100_mm": residual >= 100}, {
        "kind": "slot_specific_gauge_observation",
        "instrument": "NOAA 8443970",
        "target_utc": t.isoformat(),
        "unit": "mm above local MLLW",
        "measurement": measurement,
        "astronomical_reference": reference,
    }


def handle(action, problem="", submission=None, *, load=get, now=None):
    now = now or datetime.now(timezone.utc)
    if action == "list":
        return {
            "contracts": [BASE + "kepler.json", BASE + "boston.json"],
            "ready_example": KEPLER,
            "next_fresh_instance": next_slot(now),
            "runner": BASE + "index.json",
        }
    t = None if problem == KEPLER else slot(problem)
    contract = BASE + ("kepler.json" if t is None else "boston.json")
    if action == "describe":
        return {
            "id": problem,
            "contract": contract,
            "acquisition": "archived" if t is None else "slot_specific",
            "target_utc": None if t is None else t.isoformat(),
            "verify_requires": ["answer", "evidence"],
        }
    if action not in ("solve", "verify"):
        raise ValueError("Unknown action")
    if action == "verify":
        if (
            not isinstance(submission, dict)
            or submission.get("problem") != problem
            or submission.get("version") != VERSION
        ):
            return {
                "state": "rejected",
                "reason": "Missing or mismatched problem and contract version",
            }
        if (
            not isinstance(submission.get("answer"), dict)
            or not isinstance(submission.get("evidence"), dict)
            or not submission["evidence"]
        ):
            return {
                "state": "rejected",
                "reason": "Both an answer and an instrument witness are required",
            }
    if t and now < t:
        return {
            "state": "pending",
            "problem": problem,
            "target_utc": t.isoformat(),
            "reason": "Observation time is in the future",
        }
    try:
        answer, evidence = kepler(load) if t is None else sea(load, t)
    except (EvidenceUnavailable, OSError, ValueError, ArithmeticError, KeyError) as exc:
        return {
            "state": "unresolved",
            "problem": problem,
            "reason": str(exc),
            "contract": contract,
        }
    candidate = {
        "version": VERSION,
        "problem": problem,
        "answer": answer,
        "evidence": evidence,
    }
    if action == "solve":
        return candidate
    if encoded(submission["evidence"]) != encoded(evidence):
        return {
            "state": "rejected",
            "problem": problem,
            "reason": "Evidence differs from the registered instrument record or reduction",
        }
    # JSON bools are distinct from numbers; permit equivalent numeric representations for the measured median.
    a = submission["answer"]
    if set(a) != set(answer) or any(
        a[k] != v or isinstance(a[k], bool) != isinstance(v, bool)
        for k, v in answer.items()
    ):
        return {
            "state": "rejected",
            "problem": problem,
            "reason": "Answer differs from the independently reduced measurements",
        }
    return {
        "state": "verified",
        "version": VERSION,
        "verifier": VERIFIER,
        "problem": problem,
        "contract": contract,
        "answer": answer,
        "evidence_sha256": sha256(encoded(evidence)).hexdigest(),
        "checked_utc": now.isoformat(),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["list", "describe", "solve", "verify"])
    parser.add_argument("problem", nargs="?", default="")
    parser.add_argument(
        "witness", nargs="?", help="Submission JSON path or - for stdin"
    )
    parser.add_argument(
        "--wait",
        action="store_true",
        help="Wait for a registered future NOAA slot to publish, for up to 25 minutes after sampling",
    )
    args = parser.parse_args(argv)
    if args.problem == "next" and args.action != "verify":
        args.problem = next_slot(datetime.now(timezone.utc))
    if args.wait and (args.action != "solve" or not args.problem.startswith(SEA + "@")):
        parser.error("--wait requires solve and a coastal instance")
    candidate = None
    if args.action == "verify":
        if not args.witness:
            parser.error("verify needs a submission JSON path or -")
        candidate = json.loads(
            sys.stdin.read() if args.witness == "-" else Path(args.witness).read_text()
        )
    out = handle(args.action, args.problem, candidate)
    if args.wait:
        target = slot(args.problem)
        if target - datetime.now(timezone.utc) > timedelta(hours=1):
            parser.error(
                "For a slot more than one hour away, schedule the runner nearer its target"
            )
        while out.get("state") in ("pending", "unresolved"):
            clock = datetime.now(timezone.utc)
            if (
                clock >= target + timedelta(minutes=25)
                or out.get("reason") == "Instrument quality rule failed"
            ):
                break
            time.sleep(
                min(45, max(5, (target - clock).total_seconds()))
                if clock < target
                else 45
            )
            out = handle("solve", args.problem)

    print(json.dumps(out, indent=2, allow_nan=False))
    if args.action == "verify" and out.get("state") != "verified":
        return 1 if out.get("state") == "rejected" else 2
    return 2 if out.get("state") in ("pending", "unresolved") else 0


if __name__ == "__main__":
    sys.exit(main())
