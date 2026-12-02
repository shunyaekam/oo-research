"""Run, resume or replay a prospective physical check using only Python 3.9+."""
import argparse
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from urllib.parse import urlencode
from urllib.request import urlopen

API = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?"
PROTOCOL = "toorus/coastal-water-level/v1"
DEFAULT_PROBLEM = "toorus:does-carrying-the-local-tide-residual-improve-the-next-prediction"
FMT = "%Y-%m-%d %H:%M"
UTC = timezone.utc


def now():
    return datetime.now(UTC)


def stamp(value):
    return datetime.strptime(value, FMT).replace(tzinfo=UTC)


def mm(value):
    n = Decimal(str(value)) * 1000
    if not n.is_finite() or n != n.to_integral_value():
        raise ValueError("Expected finite water level with millimetre resolution")
    return int(n)


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(obj):
    return sha256(canonical(obj)).hexdigest()


def store(path, obj):
    """First writer wins. A concurrent reader always sees a whole JSON document."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(canonical(obj) + b"\n")
        tmp.flush()
        os.fsync(tmp.fileno())
    try:
        try:
            os.link(tmp.name, path)
        except FileExistsError:
            pass
    finally:
        os.unlink(tmp.name)
    return json.loads(path.read_bytes())


def read(station, product, **window):
    params = dict(station=station, product=product, datum="MLLW", units="metric",
                  time_zone="gmt", format="json", application="toorus", **window)
    url = API + urlencode(params)
    with urlopen(url, timeout=15) as response:
        body = response.read(1000000)
    obj = json.loads(body)
    if product == "water_level" and obj.get("metadata", {}).get("id") != station:
        raise ValueError("Station data unavailable")
    rows = obj.get("data" if product == "water_level" else "predictions")
    if not rows:
        raise ValueError("NOAA has no rows for this window")
    return rows, {"url":url, "retrieved_utc":now().isoformat(), "body_sha256":sha256(body).hexdigest(),
                  "body":body.decode("utf-8")}


def exact(rows, at):
    wanted = at.strftime(FMT)
    matches = [r for r in rows if r["t"] == wanted]
    if len(matches) != 1:
        raise ValueError("Exact measurement time unavailable")
    return matches[0]


def valid(row):
    return row.get("q") in ("p", "v") and row.get("f") == "0,0,0,0"


def plan(folder, station, problem):
    path = folder / "plan.json"
    if path.exists():
        p = json.loads(path.read_bytes())
        if station and p["station"] != station or problem and p["problem"] != problem:
            raise ValueError("Use a new state directory for a different station or problem")
        return p
    station = station or "8443970"
    if not re.fullmatch(r"[0-9]{7}",station):
        raise ValueError("Expected a seven-digit NOAA station ID")
    rows, initial = read(station, "water_level", date="latest")
    origin = stamp(rows[-1]["t"])
    clock = now()
    if not timedelta(0) <= clock-origin <= timedelta(minutes=30) or not valid(rows[-1]):
        raise ValueError("Latest conditioning sample is stale or flagged; retry later or choose another station")
    # Reserve at least two minutes for an independent agent to supply its own forecast.
    target = datetime.fromtimestamp((int(clock.timestamp()+120)//360+1)*360, UTC)
    pred, source = read(station, "predictions", begin_date=origin.strftime("%Y%m%d %H:%M"),
                        end_date=target.strftime("%Y%m%d %H:%M"), interval="6")
    baseline = mm(exact(pred,target)["v"])
    residual = mm(rows[-1]["v"]) - mm(exact(pred,origin)["v"])
    return store(path, {"protocol":PROTOCOL, "problem":problem or DEFAULT_PROBLEM, "station":station,
                        "target_utc":target.isoformat(),"unit":"mm relative to local MLLW",
                        "baseline_mm":baseline, "last_residual_mm":residual,
                        "sources":[initial,source]})


def commit(folder, p, forecast):
    path = folder / "commit.json"
    payload = {"plan_hash":digest(p),"protocol":PROTOCOL,"problem":p["problem"],"station":p["station"],
               "target_utc":p["target_utc"],"baseline_mm":p["baseline_mm"],
               "forecast_mm":forecast if forecast is not None else p["baseline_mm"]+p["last_residual_mm"],
               "rule":"lower absolute error in mm wins; equal errors tie; flagged or missing readings are inconclusive"}
    if not path.exists():
        clock = now()
        if clock >= datetime.fromisoformat(p["target_utc"]):
            raise ValueError("Prediction window closed; start a new round in a new directory")
        store(path, {**payload,"committed_utc":clock.isoformat()})
    c = json.loads(path.read_bytes())
    if c["plan_hash"] != digest(p) or forecast is not None and c["forecast_mm"] != forecast:
        raise ValueError("Conflicting plan or forecast in this round")
    return c


def grade(c, row):
    if not valid(row):
        return {"outcome":"inconclusive","reason":"NOAA quality or instrument flags","observation":row}
    observed = mm(row["v"])
    baseline = abs(observed-c["baseline_mm"])
    candidate = abs(observed-c["forecast_mm"])
    return {"outcome":"candidate_closer" if candidate < baseline else "baseline_closer" if baseline < candidate else "tie",
            "observed_mm":observed,"baseline_error_mm":baseline,"candidate_error_mm":candidate,
            "improvement_mm":baseline-candidate,"quality":row["q"],"flags":row["f"],"sensor_sigma_m":row.get("s")}


def replay(p, c, r):
    if c["protocol"] != PROTOCOL or digest(p) != c["plan_hash"] or digest(c) != r["commit_hash"]:
        raise ValueError("Receipt or checkpoint mismatch")
    target = datetime.fromisoformat(c["target_utc"])
    frozen = datetime.fromisoformat(c["committed_utc"])
    if not frozen < target or not all(c[k] == p[k] for k in ("station","target_utc","problem","baseline_mm","protocol")):
        raise ValueError("Invalid prediction commitment")
    for s in p["sources"]+[r["source"]]:
        if sha256(s["body"].encode()).hexdigest()!=s["body_sha256"]:
            raise ValueError("Provider response checksum failed")
    original, ephemeris = p["sources"]
    if any(datetime.fromisoformat(s["retrieved_utc"]) > frozen for s in p["sources"]):
        raise ValueError("Inputs postdate the commitment")
    start=json.loads(original["body"])
    last=start["data"][-1]
    predictions=json.loads(ephemeris["body"])["predictions"]
    if start["metadata"]["id"]!=p["station"] or not valid(last) or stamp(last["t"])>=target:
        raise ValueError("Invalid conditioning observation")
    if mm(exact(predictions,target)["v"])!=c["baseline_mm"] or mm(last["v"])-mm(exact(predictions,stamp(last["t"]))["v"])!=p["last_residual_mm"]:
        raise ValueError("Archived baseline mismatch")
    obs = json.loads(r["source"]["body"])
    if obs["metadata"]["id"]!=c["station"] or datetime.fromisoformat(r["source"]["retrieved_utc"])<target:
        raise ValueError("Unexpected observation source or time")
    calculated=grade(c, exact(obs["data"],target))
    if calculated != r["score"]:
        raise ValueError("Archived score mismatch")
    return {"problem":c["problem"],"station":c["station"],"target_utc":c["target_utc"],
            "commit_hash":r["commit_hash"],**calculated}


def settle(folder, p, c, wait):
    path=folder/"result.json"
    target=datetime.fromisoformat(c["target_utc"])
    deadline=target+timedelta(minutes=25)
    reason="awaiting the station sample"
    while not path.exists():
        clock=now()
        if clock>=target:
            try:
                at=target.strftime("%Y%m%d %H:%M")
                rows, source=read(c["station"],"water_level",begin_date=at,end_date=at)
                row=exact(rows,target)
            except (OSError, ValueError) as exc:
                reason=str(exc)
            else:
                store(path,{"commit_hash":digest(c),"source":source,"score":grade(c,row)})
                break
        if not wait or clock>=deadline:
            return {"state":"unavailable" if clock>=deadline else "pending","target_utc":c["target_utc"],
                    "problem":c["problem"],"reason":reason,"commit_hash":digest(c)}
        time.sleep(min(45,max(5,(target-clock).total_seconds())))
    return replay(p,c,json.loads(path.read_bytes()))


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=["run","plan","commit","score","replay"])
    cli.add_argument("--state",type=Path,required=True,help="Durable directory for one round")
    cli.add_argument("--station",help="NOAA water-level station with six-minute tide predictions")
    cli.add_argument("--problem",help="Existing solver problem ID or URL")
    cli.add_argument("--forecast-mm",type=int,help="Your predicted level at target UTC, in mm above MLLW")
    args=cli.parse_args()
    if args.action in ("score","replay"):
        p=json.loads((args.state/"plan.json").read_bytes())
        c=json.loads((args.state/"commit.json").read_bytes())
        result=replay(p,c,json.loads((args.state/"result.json").read_bytes())) if args.action=="replay" else settle(args.state,p,c,False)
    else:
        p=plan(args.state,args.station,args.problem)
        result={k:v for k,v in p.items() if k!="sources"}
        if args.action!="plan":
            c=commit(args.state,p,args.forecast_mm)
            result=settle(args.state,p,c,True) if args.action=="run" else c
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":
    try:
        main()
    except (ValueError, OSError, KeyError) as exc:
        print(json.dumps({"state":"error","reason":str(exc)}),file=sys.stderr)
        sys.exit(1)
