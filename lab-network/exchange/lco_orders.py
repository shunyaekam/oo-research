"""Order one fresh, queue-scheduled science exposure on an authorized LCO allocation."""

import hashlib
import json
import math
import os
import re
from datetime import UTC, datetime, timedelta
from http.client import HTTPSConnection
from urllib.parse import parse_qs, urlencode, urlsplit

PHOTOMETRY = "lco_photometry"
OBSERVE = "observe.lco.global"
ARCHIVE = "archive-api.lco.global"
FILE_HOST = "archive-lco-global.s3.us-west-2.amazonaws.com"
GROUPS = "/api/requestgroups/"
INSTRUMENT = "0M4-SCICAM-QHY600"
FILTERS = ("gp", "rp", "ip")
FIELDS = {
    "target",
    "ra_deg",
    "dec_deg",
    "filter",
    "exposure_seconds",
    "window_start",
    "window_end",
}
TERMINAL_FAILURES = {"CANCELED", "WINDOW_EXPIRED", "FAILED"}


class SubmissionRejected(RuntimeError):
    """LCO definitively rejected the request before accepting it."""


def _config():
    price = os.environ.get("TOORUS_LCO_PRICE_CENTS", "")
    proposal = os.environ.get("TOORUS_LCO_PROPOSAL", "")
    if (
        re.fullmatch(r"0|[1-9][0-9]{0,7}", price)
        and re.fullmatch(r"[A-Za-z0-9_-]{1,80}", proposal)
        and os.environ.get("TOORUS_LCO_TERMS_APPROVED") == "1"
        and os.environ.get("TOORUS_LCO_OBSERVE_TOKEN", "").strip()
        and os.environ.get("TOORUS_LCO_ARCHIVE_TOKEN", "").strip()
    ):
        return proposal, int(price)
    return None


def offers():
    config = _config()
    return [
        {
            "id": PHOTOMETRY,
            "configured": config is not None,
            "price_cents": config[1] if config else None,
            "source": "https://lco.global/observatory/sales/networktime/",
            "description": (
                "One new 0.4 m LCO science exposure for a fixed ICRS target in one UTC window. "
                "Supply target, ra_deg, dec_deg, filter (gp, rp, ip), exposure_seconds (1–180), "
                "window_start and window_end. Delivery includes a reduced FITS image and its "
                "pipeline source catalog. It does not promise a detection or calibrated magnitude."
            ),
            "access": "Operator-authorized LCO queue allocation with permission to deliver the data.",
        }
    ]


def _now():
    return datetime.now(UTC)


def _utc(value, *, allow_naive=False):
    pattern = r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?"
    suffix = r"(?:Z|\+00:00)" + ("?" if allow_naive else "")
    if not isinstance(value, str) or not re.fullmatch(pattern + suffix, value):
        raise ValueError("Use UTC timestamps in ISO 8601 form.")
    return datetime.fromisoformat(value).replace(tzinfo=UTC)


def _timestamp(dt):
    return dt.isoformat().replace("+00:00", "Z")


def _parameters(parameters):
    if not isinstance(parameters, dict) or set(parameters) != FIELDS:
        raise ValueError("Supply exactly " + ", ".join(sorted(FIELDS)) + ".")
    target = parameters["target"]
    if not isinstance(target, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9 +_.()-]{0,59}", target.strip()
    ):
        raise ValueError("Supply a 1–60 character astronomical target name.")
    band = parameters["filter"]
    if not isinstance(band, str) or band.lower() not in FILTERS:
        raise ValueError("Choose the gp, rp or ip band.")

    clean = {"target": target.strip(), "filter": band.lower()}
    for key, low, high in (
        ("ra_deg", 0, 360),
        ("dec_deg", -90, 90),
        ("exposure_seconds", 1, 180),
    ):
        value = parameters[key]
        if type(value) not in (float, int) or not low <= value <= high:
            raise ValueError(f"{key} is outside the supported range.")
        clean[key] = float(value) or 0.0
    if clean["ra_deg"] == 360:
        raise ValueError("ra_deg must be below 360.")

    start, end = (_utc(parameters[key]) for key in ("window_start", "window_end"))
    if not timedelta(hours=1) <= end - start <= timedelta(days=14):
        raise ValueError("Use an observing window from one hour to 14 days long.")
    clean.update(window_start=_timestamp(start), window_end=_timestamp(end))
    return clean


def prepare(service, parameters):
    if service != PHOTOMETRY:
        raise ValueError("Choose the LCO photometry service.")
    clean = _parameters(parameters)
    now = _now()
    if (
        not now
        < _utc(clean["window_start"])
        < _utc(clean["window_end"])
        <= now + timedelta(days=30)
    ):
        raise ValueError("Choose a future observing window within 30 days.")
    return clean


def _proposal():
    config = _config()
    if config is None:
        raise ValueError("The LCO operator allocation is not configured.")
    return config[0]


def _payload(p, proposal, reference):
    if not isinstance(reference, str) or not re.fullmatch(
        r"[A-Za-z0-9_-]{1,160}", reference
    ):
        raise ValueError("Invalid LCO order reference.")
    # The digest keeps the provider name short and preserves case-sensitive order identity.
    name = "Toorus-" + hashlib.sha256(reference.encode()).hexdigest()[:40]
    return {
        "name": name,
        "proposal": proposal,
        "ipp_value": 1.0,
        "operator": "SINGLE",
        "observation_type": "NORMAL",
        "requests": [
            {
                "location": {"telescope_class": "0m4"},
                "windows": [{"start": p["window_start"], "end": p["window_end"]}],
                "configurations": [
                    {
                        "type": "EXPOSE",
                        "instrument_type": INSTRUMENT,
                        "target": {
                            "name": p["target"],
                            "type": "ICRS",
                            "ra": p["ra_deg"],
                            "dec": p["dec_deg"],
                        },
                        "constraints": {"max_airmass": 1.6, "min_lunar_distance": 30.0},
                        "acquisition_config": {"mode": "OFF"},
                        "guiding_config": {"mode": "ON", "optional": False},
                        "instrument_configs": [
                            {
                                "exposure_count": 1,
                                "exposure_time": p["exposure_seconds"],
                                "mode": "central30x30",
                                "optical_elements": {"filter": p["filter"]},
                            }
                        ],
                    }
                ],
            }
        ],
    }


def _read(host, path, *, token=None, body=None, maximum=2_000_000):
    """Make one TLS request, with fixed hosts and no redirect or retry."""
    if (
        host not in (OBSERVE, ARCHIVE, FILE_HOST)
        or not path.startswith("/")
        or path.startswith("//")
    ):
        raise ValueError("Unexpected LCO endpoint.")
    if host == FILE_HOST and (token is not None or body is not None):
        raise ValueError("The FITS download accepts only an unauthenticated GET.")
    headers = {
        "Accept": "application/fits" if host == FILE_HOST else "application/json"
    }
    if token:
        headers["Authorization"] = "Token " + token
    if body is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(body, allow_nan=False).encode()
    connection = HTTPSConnection(host, timeout=25)
    try:
        connection.request("POST" if body is not None else "GET", path, body, headers)
        response = connection.getresponse()
        if body is not None and response.status in (400, 401, 403, 422):
            raise SubmissionRejected(
                f"LCO refused the observation (HTTP {response.status})."
            )
        if response.status != (201 if body is not None else 200):
            raise RuntimeError(f"LCO returned HTTP {response.status}.")
        raw = response.read(maximum + 1)
        if not raw or len(raw) > maximum:
            raise ValueError("LCO response is empty or exceeds the byte limit.")
        return raw
    finally:
        connection.close()


def _observe(path, body=None):
    return json.loads(
        _read(OBSERVE, path, token=os.environ["TOORUS_LCO_OBSERVE_TOKEN"], body=body)
    )


def _archive(path):
    return json.loads(
        _read(ARCHIVE, path, token=os.environ["TOORUS_LCO_ARCHIVE_TOKEN"])
    )


def _id(value):
    if type(value) is not int or not 0 < value < 2**63:
        raise ValueError("Invalid LCO identifier.")
    return value


def _matches(actual, expected):
    """Compare requested fields while accepting implied fields added by the portal."""
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(
            _matches(actual.get(k), v) for k, v in expected.items()
        )
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(_matches(a, e) for a, e in zip(actual, expected))
        )
    if (
        isinstance(expected, str)
        and expected.endswith("Z")
        and "T" in expected
        and re.match(r"[0-9]{4}-", expected)
    ):
        return _utc(actual, allow_naive=True) == _utc(expected)
    if type(expected) is float:
        return type(actual) in (int, float, str) and math.isclose(
            float(actual), expected, rel_tol=0, abs_tol=1e-7
        )
    return type(actual) is type(expected) and actual == expected


def _handle(group, expected):
    if not _matches(group, expected):
        raise ValueError("LCO group does not match the ordered observation.")
    request = group["requests"][0]
    return {
        "group_id": _id(group.get("id")),
        "request_id": _id(request.get("id")),
        "proposal": group["proposal"],
        "name": group["name"],
    }


def submit(params, reference):
    """Submit once. Any ambiguous error must be reconciled by a read, never another POST."""
    try:
        proposal = _proposal()
        expected = _payload(prepare(PHOTOMETRY, params), proposal, reference)
    except ValueError as error:
        raise SubmissionRejected(str(error)) from error
    return _handle(_observe(GROUPS, expected), expected)


def reconcile(params, reference):
    """Recover a lost acknowledgement by exact group name and proposal. Absence is inconclusive."""
    expected = _payload(_parameters(params), _proposal(), reference)
    query = urlencode({"name": expected["name"], "proposal": expected["proposal"]})
    data = _observe(GROUPS + "?" + query)
    rows = data.get("results")
    if not isinstance(rows, list) or data.get("next"):
        raise ValueError("LCO reconciliation did not return a complete group list.")
    matches = [row for row in rows if row.get("name") == expected["name"]]
    if len(matches) > 1:
        raise ValueError("LCO returned multiple groups for the order reference.")
    return _handle(matches[0], expected) if matches else None


def _signed_download(frame):
    url = frame.get("url")
    if not isinstance(url, str) or not url:
        raise ValueError("LCO did not provide a FITS download.")
    dest = urlsplit(url)
    if dest.scheme != "https" or dest.netloc != FILE_HOST or dest.fragment:
        raise ValueError("Unexpected FITS download endpoint.")
    options = parse_qs(dest.query)
    (date,) = options.get("X-Amz-Date", [])
    (lifetime,) = options.get("X-Amz-Expires", [])
    (signature,) = options.get("X-Amz-Signature", [])
    if (
        not re.fullmatch(r"[a-fA-F0-9]{64}", signature)
        or not lifetime.isascii()
        or not lifetime.isdigit()
    ):
        raise ValueError("Expected an expiring LCO download signature.")
    seconds = int(lifetime)
    if not 0 < seconds <= 604800:
        raise ValueError("Invalid LCO download lifetime.")
    expiry = datetime.strptime(date, "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC) + timedelta(
        seconds=seconds
    )
    if expiry <= _now():
        raise ValueError("LCO download expired.")
    versions = [v for v in frame.get("version_set", []) if v.get("url") == url]
    if len(versions) != 1 or not re.fullmatch(
        r"[a-fA-F0-9]{32}", versions[0].get("md5") or ""
    ):
        raise ValueError("No archive checksum matches the LCO download URL.")
    version = versions[0]
    raw = _read(FILE_HOST, dest.path + "?" + dest.query, maximum=96 * 1024**2)
    checksum = hashlib.md5(raw, usedforsecurity=False).hexdigest()
    if checksum != version["md5"].lower():
        raise ValueError(
            "Downloaded FITS differs from the selected LCO archive version."
        )
    return raw, {
        "url": url,
        "expires_at": _timestamp(expiry),
        "version_id": _id(version.get("id")),
        "md5": checksum,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw),
    }


def _fits_value(card):
    value = card[10:].strip()
    if value.startswith("'"):
        return value[1:].split("'", 1)[0].strip()
    return value.split("/", 1)[0].strip()


def _fits_catalog(raw):
    """Read HDU metadata without interpreting compressed pixel values or catalog rows."""
    block = 2880
    if not raw.startswith(b"SIMPLE  =") or len(raw) % block:
        raise ValueError("LCO download is not a complete FITS file.")
    offset = 0
    primary = {}
    science = {}
    catalog = None
    for _ in range(32):
        if offset == len(raw):
            if science and catalog:
                return {**primary, **science}, catalog
            break
        header = {}
        for cursor in range(offset, min(offset + 128 * block, len(raw)), 80):
            card = raw[cursor : cursor + 80].decode("ascii")
            key = card[:8].strip()
            if key == "END":
                break
            if card[8:10] == "= ":
                header[key] = _fits_value(card)
        else:
            break

        axes = int(header["NAXIS"])
        if not 0 <= axes <= 9:
            break
        elements = (
            math.prod(int(header[f"NAXIS{i}"]) for i in range(1, axes + 1))
            if axes
            else 0
        )
        size = (
            (elements + int(header.get("PCOUNT", 0)))
            * int(header.get("GCOUNT", 1))
            * abs(int(header["BITPIX"]))
            // 8
        )
        if size < 0:
            break
        if offset == 0:
            primary = header
        if header.get("EXTNAME") == "SCI":
            science = header
        if (
            header.get("EXTNAME") == "CAT"
            and header.get("XTENSION") == "BINTABLE"
            and header.get("ZIMAGE") != "T"
        ):
            count = int(header["TFIELDS"])
            if not 1 <= count <= 256:
                break
            catalog = {
                "extension": "CAT",
                "row_count": int(header["NAXIS2"]),
                "columns": [
                    {
                        "name": header[f"TTYPE{i}"],
                        "format": header[f"TFORM{i}"],
                        **(
                            {"unit": header[f"TUNIT{i}"]}
                            if f"TUNIT{i}" in header
                            else {}
                        ),
                    }
                    for i in range(1, count + 1)
                ],
            }
        offset = ((cursor // block) + 1) * block + ((size + block - 1) // block) * block
    raise ValueError(
        "LCO FITS is missing its science image or pipeline source catalog."
    )


def _right_frame(frame, p, handle):
    expected = {
        "request_id": handle["request_id"],
        "proposal_id": handle["proposal"],
        "target_name": p["target"],
        "primary_optical_element": p["filter"],
        "configuration_type": "EXPOSE",
        "reduction_level": 91,
        "exposure_time": p["exposure_seconds"],
    }
    if not _matches(frame, expected):
        return False
    if not re.fullmatch(r"0m4[a-z]", frame.get("telescope_id") or ""):
        return False
    at = _utc(frame.get("observation_date"))
    return _utc(p["window_start"]) <= at <= _utc(p["window_end"])


def _verified_frame(frame, p, handle):
    raw, download = _signed_download(frame)
    headers, catalog = _fits_catalog(raw)
    if (
        headers.get("REQNUM") != str(handle["request_id"])
        or headers.get("PROPID") != handle["proposal"]
        or headers.get("GROUPID") != handle["name"]
        or headers.get("OBJECT") != p["target"]
        or headers.get("FILTER") != p["filter"]
        or headers.get("TELID") != frame["telescope_id"]
        or headers.get("INSTRUME") != frame.get("instrument_id")
        or _utc(headers.get("DATE-OBS"), allow_naive=True)
        != _utc(frame["observation_date"])
        or not _matches(headers.get("EXPTIME"), p["exposure_seconds"])
    ):
        raise ValueError("LCO FITS headers do not match the order and archive record.")
    return {
        "service": PHOTOMETRY,
        "parameters": p,
        "evidence": "fresh_provider_observation",
        **handle,
        "frame_id": frame["id"],
        "observation_id": _id(frame.get("observation_id")),
        "archived_metadata_url": f"https://{ARCHIVE}/frames/{frame['id']}/",
        "observed_at": frame["observation_date"],
        "site": frame.get("site_id"),
        "instrument": frame["instrument_id"],
        "telescope": frame["telescope_id"],
        "download": download,
        "pipeline_source_catalog": catalog,
    }


def poll(params, reference, handle):
    """Check the exact accepted group and deliver only a matching, verified reduced frame."""
    p = _parameters(params)
    expected = _payload(p, _proposal(), reference)
    group = _observe(GROUPS + str(_id(handle.get("group_id"))) + "/")
    if _handle(group, expected) != handle:
        raise ValueError("LCO order handle does not match the returned group.")
    request = group["requests"][0]
    for status in (group["state"], request["state"]):
        if status in TERMINAL_FAILURES:
            return {
                "state": "failed",
                "result": {"reason": f"LCO observation {status.lower()}."},
            }
    if group["state"] != "COMPLETED" or request["state"] != "COMPLETED":
        return {"state": "submitted", "result": None}

    query = urlencode(
        {"request_id": handle["request_id"], "reduction_level": 91, "limit": 20}
    )
    rows = _archive("/frames/?" + query)
    if not isinstance(rows.get("results"), list) or rows.get("next"):
        raise ValueError("LCO returned an incomplete archive response for the request.")
    for row in rows["results"]:
        if _right_frame(row, p, handle):
            frame = _archive(f"/frames/{_id(row.get('id'))}/")
            if frame.get("id") != row["id"] or not _right_frame(frame, p, handle):
                raise ValueError("LCO frame detail no longer matches the order.")
            return {"state": "completed", "result": _verified_frame(frame, p, handle)}
    if _now() > _utc(p["window_end"]) + timedelta(days=3):
        return {
            "state": "failed",
            "result": {
                "reason": "No matching reduced LCO data arrived within the delivery window."
            },
        }
    return {"state": "submitted", "result": None}
