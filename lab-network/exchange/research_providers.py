"""Fixed-destination suppliers for historical station readings. Each delivery makes one GET."""

import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path
from datetime import date, datetime, timezone
from http.client import HTTPSConnection
from urllib.parse import urlencode, urlsplit

# The HTTP server also runs directly from a checkout before a wheel is installed.
if __package__ and __package__.startswith("toorus."):
    from . import landsat_orders
    from toorus.evidence.source_expansion import METRICS, station_days, weather
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evidence"))
    import landsat_orders
    from source_expansion import METRICS, station_days, weather


HOURLY = "meteostat_station_hourly"
DAILY = "noaa_station_daily"
TIDE = "noaa_tide_verified"
METEO_HOST = "meteostat.p.rapidapi.com"
METEO_URL = "https://" + METEO_HOST + "/stations/hourly"
DAILY_HOST = "www.ncei.noaa.gov"
TIDE_HOST = "api.tidesandcurrents.noaa.gov"
TIDE_URL = "https://" + TIDE_HOST + "/api/prod/datagetter"
HOURLY_DOC = "https://meteostat.net/docs/api/stations/hourly"
DAILY_DOC = "https://www.ncei.noaa.gov/access/services/data/v1"
TIDE_DOC = "https://api.tidesandcurrents.noaa.gov/api/prod/responseHelp.html"
UNITS = {
    "temp": "°C",
    "dwpt": "°C",
    "rhum": "%",
    "prcp": "mm",
    "snow": "mm",
    "wdir": "degrees",
    "wspd": "km/h",
    "wpgt": "km/h",
    "pres": "hPa",
    "tsun": "min",
}


def offers():
    """Return buyer prices in USD cents. A null price means the paid offer is unavailable."""
    raw = os.environ.get("TOORUS_METEOSTAT_PRICE_CENTS", "")
    cents = int(raw) if re.fullmatch(r"[1-9][0-9]{0,7}", raw) else None
    return [
        {
            "id": DAILY,
            "configured": True,
            "price_cents": 0,
            "source": DAILY_DOC,
            "description": "One archived NOAA station measurement. Supply station, date and element (TMAX, TMIN, PRCP, SNOW or SNWD).",
            "example": {
                "station": "USW00094728",
                "date": "2025-06-01",
                "element": "TMAX",
            },
        },
        {
            "id": TIDE,
            "configured": True,
            "price_cents": 0,
            "source": TIDE_DOC,
            "description": "One UTC day of verified six-minute NOAA coastal water levels, metres above local mean lower low water. Supply station and date.",
            "example": {"station": "8518750", "date": "2025-06-01"},
        },
        {
            "id": HOURLY,
            "configured": bool(
                re.fullmatch(
                    r"[A-Za-z0-9_.-]{1,255}",
                    os.environ.get("TOORUS_METEOSTAT_RAPIDAPI_KEY", ""),
                )
                and os.environ.get("TOORUS_METEOSTAT_TERMS_APPROVED") == "1"
                and cents
            ),
            "price_cents": cents,
            "source": HOURLY_DOC,
            "description": "One UTC day of hourly Meteostat station observations. Missing observations remain missing. The operator sets the buyer price.",
            "example": {"station": "10637", "date": "2025-06-01"},
        },
        landsat_orders.free_offer(),
        landsat_orders.offer(),
    ]


def prepare(service, parameters):
    """Validate input locally; do not contact the supplier or imply the station has data."""
    if service in (landsat_orders.SERVICE, landsat_orders.FREE):
        return landsat_orders.prepare(parameters)
    if service not in (DAILY, TIDE, HOURLY) or not isinstance(parameters, dict):
        raise ValueError("Use a listed research service and a parameter object.")
    fields = {"station", "date", "element"} if service == DAILY else {"station", "date"}
    if set(parameters) != fields or not all(
        isinstance(v, str) for v in parameters.values()
    ):
        raise ValueError(
            "Supply exactly these text fields: " + ", ".join(sorted(fields))
        )
    day = parameters["date"]
    if (
        not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day)
        or date.fromisoformat(day) >= datetime.now(timezone.utc).date()
    ):
        raise ValueError("Supply a completed historical date in YYYY-MM-DD form.")
    station = parameters["station"].strip().upper()
    pattern = {HOURLY: r"[A-Z0-9]{5}", DAILY: r"[A-Z0-9]{11}", TIDE: r"[0-9]{7}"}[
        service
    ]
    if not re.fullmatch(pattern, station):
        raise ValueError("The station ID has the wrong format for this service.")
    clean = {"station": station, "date": day}
    if service == DAILY:
        element = parameters["element"].strip().upper()
        if element not in METRICS or station not in weather()[1]:
            raise ValueError(
                "Choose a GHCN station in list_data_sources and a supported element."
            )
        clean["element"] = element
    return clean


def _read(host, url, limit, headers=None):
    """One TLS request; never follow a redirect, retry, or place account keys in a URL."""
    dest = urlsplit(url)
    if (
        dest.scheme != "https"
        or dest.netloc != host
        or host not in (METEO_HOST, DAILY_HOST, TIDE_HOST)
    ):
        raise ValueError("Unexpected supplier endpoint.")
    connection = HTTPSConnection(host, timeout=20)
    try:
        connection.request(
            "GET",
            dest.path + "?" + dest.query,
            headers={
                "Accept": "application/json",
                "User-Agent": "Toorus/0.2 (+https://research.shunyaekam.com/toorus/)",
                **(headers or {}),
            },
        )
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(
                f"Supplier returned HTTP {response.status}. Delivery was not confirmed."
            )
        raw = response.read(limit + 1)
        if not raw or len(raw) > limit:
            raise ValueError(
                "Supplier response is empty or exceeds the permitted size."
            )
        return raw
    finally:
        connection.close()


def _base(service, params, url, digest):
    return {
        "service": service,
        "parameters": params,
        "source": url,
        "source_sha256": digest,
        "retrieved_utc": datetime.now(timezone.utc).isoformat(),
        "status": "delivered",
    }


def _hourly(p):
    url = (
        METEO_URL
        + "?"
        + urlencode(
            {
                "station": p["station"],
                "start": p["date"],
                "end": p["date"],
                "tz": "UTC",
                "units": "metric",
                "model": "false",
            }
        )
    )
    raw = _read(
        METEO_HOST,
        url,
        128_000,
        {
            "X-RapidAPI-Host": METEO_HOST,
            "X-RapidAPI-Key": os.environ["TOORUS_METEOSTAT_RAPIDAPI_KEY"],
        },
    )
    doc = json.loads(raw)
    rows = doc.get("data") if isinstance(doc, dict) else None
    if not isinstance(rows, list) or not 1 <= len(rows) <= 24:
        raise ValueError("No nonempty one-day station series returned.")
    observations = []
    seen = set()
    for row in rows:
        timestamp = row["time"]
        if (
            not re.fullmatch(
                re.escape(p["date"]) + r" (?:[01]\d|2[0-3]):00:00", timestamp
            )
            or timestamp in seen
        ):
            raise ValueError("Supplier returned a duplicate or out-of-scope hour.")
        if "station" in row and row["station"] != p["station"]:
            raise ValueError("Supplier echoed another station.")
        seen.add(timestamp)
        values = {key: row[key] for key in UNITS if row.get(key) is not None}
        if any(
            type(v) not in (int, float) or not math.isfinite(v) for v in values.values()
        ):
            raise ValueError("Invalid numeric station value.")
        if values:
            observations.append(
                {"time_utc": timestamp.replace(" ", "T") + "Z", "values": values}
            )
    if not observations:
        raise ValueError("The supplier returned no usable measurements.")
    return {
        **_base(HOURLY, p, url, hashlib.sha256(raw).hexdigest()),
        "origin": "Meteostat station observations; model substitution disabled",
        "station_binding": "Requested station ID in the authenticated supplier URL",
        "attribution": "Meteostat and its data providers",
        "providers_url": "https://meteostat.net/docs/providers",
        "license": "https://creativecommons.org/licenses/by/4.0/",
        "changes": "Selected metric fields and UTC hours; omitted missing values.",
        "units": UNITS,
        "records": sorted(observations, key=lambda row: row["time_utc"]),
    }


def _tide(p):
    day = p["date"].replace("-", "")
    url = (
        TIDE_URL
        + "?"
        + urlencode(
            {
                "product": "water_level",
                "application": "Toorus",
                "station": p["station"],
                "begin_date": day,
                "end_date": day,
                "datum": "MLLW",
                "units": "metric",
                "time_zone": "gmt",
                "format": "json",
            }
        )
    )
    raw = _read(TIDE_HOST, url, 160_000)
    doc = json.loads(raw)
    if (
        doc.get("metadata", {}).get("id") != p["station"]
        or not isinstance(doc.get("data"), list)
        or len(doc["data"]) > 240
    ):
        raise ValueError("NOAA did not return the requested station day.")
    rows = []
    seen = set()
    for r in doc["data"]:
        stamp = r["t"]
        if (
            not re.fullmatch(
                re.escape(p["date"])
                + r" (?:[01]\d|2[0-3]):(?:00|06|12|18|24|30|36|42|48|54)",
                stamp,
            )
            or stamp in seen
        ):
            raise ValueError("Unexpected or duplicate observation time.")
        seen.add(stamp)
        if r.get("q") != "v" or r.get("f") != "0,0,0,0" or not r.get("v"):
            continue
        value = float(r["v"])
        if not math.isfinite(value):
            raise ValueError("Invalid water level.")
        rows.append({"time_utc": stamp.replace(" ", "T") + ":00Z", "value": value})
    if not rows:
        raise ValueError("No verified, unflagged water-level readings.")
    return {
        **_base(TIDE, p, url, hashlib.sha256(raw).hexdigest()),
        "origin": "NOAA CO-OPS verified gauge observations",
        "station": doc["metadata"],
        "unit": "m",
        "datum": "MLLW",
        "quality": "q=v, flags 0,0,0,0",
        "records": rows,
        "hours_requested": 24,
        "expected_six_minute_samples": 240,
        "omitted_flagged_or_missing": 240 - len(rows),
    }


def deliver(service, params):
    """Return sourced observations. After dispatch any exception means delivery is unconfirmed."""
    if service in (landsat_orders.SERVICE, landsat_orders.FREE):
        return landsat_orders.deliver(service, params)
    p = prepare(service, params)
    if not next(o["configured"] for o in offers() if o["id"] == service):
        raise ValueError("The operator has not configured this supplier.")
    if service == HOURLY:
        return _hourly(p)
    if service == TIDE:
        return _tide(p)

    def fetch(url, limit):
        return _read(DAILY_HOST, url, limit), {}

    measured = station_days(fetch, p["station"], p["date"], p["date"], [p["element"]])
    if not measured["records"]:
        raise ValueError("No NOAA measurement with a blank quality flag was returned.")
    return {
        **_base(DAILY, p, measured["query_url"], measured["response_sha256"]),
        "origin": "NOAA GHCN-Daily archived station observation",
        "records": measured["records"],
    }
