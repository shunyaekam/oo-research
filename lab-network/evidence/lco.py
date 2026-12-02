"""Read public astronomical observations from Las Cumbres Observatory."""

from hashlib import sha256
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE = "https://archive-api.lco.global/"
DOCS = "https://developers.lco.global/#archive-api"
FRAME_FIELDS = (
    "id",
    "filename",
    "target_name",
    "observation_date",
    "site_id",
    "telescope_id",
    "instrument_id",
    "primary_optical_element",
    "configuration_type",
    "reduction_level",
    "exposure_time",
    "public_date",
    "proposal_id",
)
HEADER_FIELDS = (
    "OBJECT",
    "DATE-OBS",
    "EXPTIME",
    "FILTER",
    "INSTRUME",
    "TELESCOP",
    "BUNIT",
    "NAXIS",
    "NAXIS1",
    "NAXIS2",
    "SEEING",
    "AIRMASS",
    "RADESYS",
    "CTYPE1",
    "CTYPE2",
    "CRVAL1",
    "CRVAL2",
    "CRPIX1",
    "CRPIX2",
    "CD1_1",
    "CD1_2",
    "CD2_1",
    "CD2_2",
)


def read(path):
    url = BASE + path
    with urlopen(
        Request(url, headers={"Accept": "application/json"}), timeout=12
    ) as response:
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("LCO response exceeds the byte limit")
    return json.loads(raw), {"source": url, "sha256": sha256(raw).hexdigest()}


def frame_id(value):
    if type(value) is not int or value <= 0 or value > 2**63 - 1:
        raise ValueError("Use a positive numeric LCO frame ID")
    return value


def frame_record(row):
    result = {field: row.get(field) for field in FRAME_FIELDS}
    result["detail_url"] = BASE + f"frames/{frame_id(row['id'])}/"
    return result


def lco_public_frames(
    target: str, limit: int = 5, offset: int = 0, reduction_level: int | None = 91
) -> dict:
    """Find public LCO frames by exact object name (91 is the default fully reduced product)."""
    target = target.strip()
    if (
        not 1 <= len(target) <= 80
        or type(limit) is not int
        or not 1 <= limit <= 20
        or type(offset) is not int
        or not 0 <= offset <= 10_000
    ):
        raise ValueError(
            "Use a target of 1–80 characters, limit 1–20, and offset 0–10000"
        )
    query = {
        "target_name_exact": target,
        "public": "true",
        "limit": limit,
        "offset": offset,
    }
    if reduction_level is not None:
        if type(reduction_level) is not int or not 0 <= reduction_level <= 99:
            raise ValueError("Use an integer reduction level from 0 to 99 or null")
        query["reduction_level"] = reduction_level
    payload, receipt = read("frames/?" + urlencode(query))
    records = [frame_record(row) for row in payload["results"]]
    return {
        "provider": "Las Cumbres Observatory",
        "evidence": "public_observation_archive",
        "count": payload.get("count"),
        "count_estimated": payload.get("count_estimated"),
        "next_offset": offset + limit
        if payload.get("next") and offset + limit <= 10_000
        else None,
        "records": records,
        **receipt,
    }


def lco_public_frame(id: int, include_headers: bool = True) -> dict:
    """Resolve a public LCO frame to dated observation metadata and an expiring FITS link."""
    path = f"frames/{frame_id(id)}/"
    row, receipt = read(path)
    if row.get("id") != id:
        raise ValueError("LCO did not return the requested frame")
    result = {
        "provider": "Las Cumbres Observatory",
        "evidence": "public_observation_archive",
        **frame_record(row),
        **receipt,
        "fits_url": row.get("url"),
        "fits_url_expires": True,
        "versions": [
            {key: version.get(key) for key in ("id", "extension", "md5", "created")}
            for version in row.get("version_set", [])
        ],
    }
    if include_headers:
        headers, headers_receipt = read(path + "headers/")
        result["fits_headers"] = {
            key: headers["data"][key] for key in HEADER_FIELDS if key in headers["data"]
        }
        result["fits_headers_receipt"] = headers_receipt
    return result


def lco_public_related_frames(id: int, limit: int = 5) -> dict:
    """Read public calibration, raw and reduced frames related to an LCO frame."""
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("Use a limit from 1 to 20")
    path = f"frames/{frame_id(id)}/related/"
    payload, receipt = read(path)
    rows = payload.get("results") if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        raise ValueError("LCO returned an unexpected related frame response")
    return {
        "provider": "Las Cumbres Observatory",
        "frame_id": id,
        "count": payload.get("count", len(rows))
        if isinstance(payload, dict)
        else len(rows),
        "records": [frame_record(row) for row in rows[:limit]],
        **receipt,
    }


def lco_public_thumbnails(id: int, size: str | None = None, limit: int = 5) -> dict:
    """Get stored public thumbnail links for an LCO frame."""
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("Use a limit from 1 to 20")
    if size not in (None, "small", "large"):
        raise ValueError("Use thumbnail size small, large or null")
    row, detail_receipt = read(f"frames/{frame_id(id)}/")
    basename = row.get("basename")
    if row.get("id") != id or not isinstance(basename, str) or not basename:
        raise ValueError("LCO did not return a basename for the requested frame")
    query = {"frame_basename": basename, "limit": limit}
    if size is not None:
        query["size"] = size
    payload, receipt = read("thumbnails/?" + urlencode(query))
    rows = payload.get("results")
    if not isinstance(rows, list):
        raise ValueError("LCO returned an unexpected thumbnail response")
    records = [
        {key: item.get(key) for key in ("id", "frame", "basename", "extension", "url")}
        for item in rows
        if item.get("frame") == id
    ][:limit]
    return {
        "provider": "Las Cumbres Observatory",
        "frame_id": id,
        "count": payload.get("count"),
        "count_estimated": payload.get("count_estimated"),
        "records": records,
        "links_expire": True,
        "frame_receipt": detail_receipt,
        **receipt,
    }
