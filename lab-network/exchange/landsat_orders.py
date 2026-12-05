"""Retrieve one audited Landsat optical calibration window from an immutable scene."""

import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import zlib
from datetime import datetime, timezone
from functools import lru_cache
from http.client import HTTPSConnection
from urllib.parse import urlencode, urlsplit
from pathlib import Path
from tempfile import TemporaryDirectory

SERVICE = "landsat_red_calibration"
FREE = "landsat_red_calibration_free"
MANIFEST = Path(__file__).resolve().parents[1] / "registry" / "landsat-calibration.json"
REFERENCE = "https://registry.opendata.aws/usgs-landsat/"


@lru_cache(maxsize=1)
def catalog():
    return json.loads(MANIFEST.read_bytes())


def offer():
    raw = os.environ.get("TOORUS_LANDSAT_PRICE_CENTS", "")
    cents = int(raw) if re.fullmatch(r"[1-9][0-9]{0,7}", raw) else None
    profile = os.environ.get("TOORUS_LANDSAT_AWS_PROFILE", "")
    return {
        "id": SERVICE,
        "price_cents": cents,
        "source": REFERENCE,
        "configured": bool(
            cents
            and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}", profile)
            and os.environ.get("TOORUS_LANDSAT_REQUESTER_PAYS_APPROVED") == "1"
            and shutil.which("aws")
        ),
        "description": "One fixed 960 m square of Saharan desert. Return mean red-band surface reflectance from Landsat 8, with QA and checksums. AWS charges the operator for a single range read. Public mirror files are available for independent replay.",
        "available_dates": [r["date"] for r in catalog()["scenes"]],
        "example": {"date": catalog()["scenes"][0]["date"]},
    }


def free_offer():
    return {
        **offer(),
        "id": FREE,
        "configured": True,
        "price_cents": 0,
        "source": "https://planetarycomputer.microsoft.com/dataset/landsat-c2-l2",
        "description": "Read the same audited 960 m Landsat desert calibration footprint from a free public mirror. Return red-band reflectance, QA and checksum.",
    }


def prepare(parameters):
    if (
        not isinstance(parameters, dict)
        or set(parameters) != {"date"}
        or parameters["date"] not in [r["date"] for r in catalog()["scenes"]]
    ):
        raise ValueError(
            "Choose one of the audited Landsat calibration dates in the offer."
        )
    return {"date": parameters["date"]}


def aws_tile(asset):
    key = asset["s3_uri"].removeprefix("s3://usgs-landsat/")
    if not re.fullmatch(
        r"collection02/level-2/standard/oli-tirs/20[0-9]{2}/181/040/(LC08_L2SP_181040_[0-9]{8}_[0-9]{8}_02_T1)/\1_SR_B4\.TIF",
        key,
    ):
        raise ValueError("Unexpected calibration archive key.")
    first, n = asset["offset"], asset["length"]
    if n < 1 or n > 200_000 or first < 0 or first + n > asset["full_size"]:
        raise ValueError("Invalid calibration archive range.")
    end = first + n - 1
    env = {
        **os.environ,
        "AWS_RETRY_MODE": "standard",
        "AWS_MAX_ATTEMPTS": "1",
        "AWS_PAGER": "",
        "AWS_CLI_AUTO_PROMPT": "off",
        "AWS_IGNORE_CONFIGURED_ENDPOINT_URLS": "true",
    }
    with TemporaryDirectory() as tmp:
        file = Path(tmp) / "tile"
        cmd = [
            "aws",
            "--profile",
            os.environ["TOORUS_LANDSAT_AWS_PROFILE"],
            "--region",
            "us-west-2",
            "--endpoint-url",
            "https://s3.us-west-2.amazonaws.com",
            "--output",
            "json",
            "s3api",
            "get-object",
            "--bucket",
            "usgs-landsat",
            "--key",
            key,
            "--range",
            f"bytes={first}-{end}",
            "--request-payer",
            "requester",
            str(file),
        ]
        result = subprocess.run(
            cmd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=45,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError("AWS did not confirm the requested delivery.")
        info = json.loads(result.stdout)
        if (
            info.get("RequestCharged") != "requester"
            or info.get("ContentLength") != n
            or info.get("ContentRange") != f"bytes {first}-{end}/{asset['full_size']}"
            or file.stat().st_size != n
        ):
            raise ValueError(
                "AWS returned an unconfirmed charge or different byte range."
            )
        return file.read_bytes(), {
            k: info[k]
            for k in ("RequestCharged", "ContentRange", "ETag", "VersionId")
            if k in info
        }


def mirror_tile(asset):
    # The official anonymous signer grants temporary access to this public Azure blob.
    # Only the query string of the returned signature may differ from the pinned blob URL.
    mirror = asset["mirror"]
    parts = urlsplit(mirror)
    if (
        parts.scheme != "https"
        or parts.netloc != "landsateuwest.blob.core.windows.net"
        or parts.query
        or parts.fragment
    ):
        raise ValueError("Unexpected mirror asset.")
    signer = HTTPSConnection("planetarycomputer.microsoft.com", timeout=20)
    try:
        signer.request("GET", "/api/sas/v1/sign?" + urlencode({"href": mirror}))
        resp = signer.getresponse()
        if resp.status != 200:
            raise ValueError("The public mirror did not issue access.")
        payload = resp.read(8193)
        if len(payload) > 8192:
            raise ValueError("Unexpected public mirror signature.")
        signed = json.loads(payload)["href"]
    finally:
        signer.close()
    parsed = urlsplit(signed)
    if signed.split("?", 1)[0] != mirror or not parsed.query or parsed.fragment:
        raise ValueError("The public mirror signed a different location.")
    first, n = asset["offset"], asset["length"]
    end = first + n - 1
    request_range = f"bytes={first}-{end}"
    connection = HTTPSConnection(parts.netloc, timeout=30)
    try:
        connection.request(
            "GET", parts.path + "?" + parsed.query, headers={"Range": request_range}
        )
        resp = connection.getresponse()
        expected = f"bytes {first}-{end}/{asset['full_size']}"
        if resp.status != 206 or resp.getheader("Content-Range") != expected:
            raise ValueError("The public mirror returned a different range.")
        tile = resp.read(n + 1)
        if len(tile) != n:
            raise ValueError("Partial mirror response.")
        return tile, {
            "archive": "Microsoft Planetary Computer",
            "ContentRange": expected,
        }
    finally:
        connection.close()


def summarize(scene, tile):
    asset = scene["assets"]["red"]
    if (
        len(tile) != asset["length"]
        or hashlib.sha256(tile).hexdigest() != asset["tile_sha256"]
    ):
        raise ValueError("The red tile differs from the audited USGS asset.")
    # Hash before decompression. The importer verifies 16-bit little-endian TIFF with DEFLATE and predictor 1.
    pixels = zlib.decompress(tile)
    if len(pixels) != 256 * 256 * 2:
        raise ValueError("Unexpected decoded tile dimensions.")
    x, y = scene["tile_window_xy"]
    n = scene["pixels_per_side"]
    window = b"".join(
        pixels[((y + j) * 256 + x) * 2 : ((y + j) * 256 + x + n) * 2] for j in range(n)
    )
    codes = [item[0] for item in struct.iter_unpack("<H", window)]
    total = sum(codes)
    if (
        hashlib.sha256(window).hexdigest() != scene["sample_dn_sha256"]
        or total != scene["audited_dn_sum"]
        or 0 in codes
    ):
        raise ValueError("Science window failed independent replay.")
    meta = catalog()

    def scale(code):
        return code * meta["scale"] + meta["offset"]

    return {
        "record_count": len(codes),
        "unit": "dimensionless surface reflectance",
        "value": scale(total / len(codes)),
        "statistic": "arithmetic mean",
        "minimum": scale(min(codes)),
        "maximum": scale(max(codes)),
        "dn_sum": total,
        "scale": meta["scale"],
        "offset": meta["offset"],
        "sample_dn_sha256": scene["sample_dn_sha256"],
        "qa_pixel_codes": scene["qa_pixel_codes"],
        "qa_radsat_codes": scene["qa_radsat_codes"],
    }


def deliver(service, parameters):
    p = prepare(parameters)
    if service not in (SERVICE, FREE) or (
        service == SERVICE and not offer()["configured"]
    ):
        raise ValueError(
            "The operator has not configured the Landsat requester-pays service."
        )
    scene = next(s for s in catalog()["scenes"] if s["date"] == p["date"])
    asset = scene["assets"]["red"]
    tile, details = aws_tile(asset) if service == SERVICE else mirror_tile(asset)
    return {
        "service": service,
        "parameters": p,
        "status": "delivered",
        "retrieved_utc": datetime.now(timezone.utc).isoformat(),
        "source": asset["s3_uri"] if service == SERVICE else asset["mirror"],
        "source_sha256": asset["tile_sha256"],
        "hash_scope": "compressed red-band TIFF byte range",
        "archive_object_sha512": asset["full_sha512"],
        "delivery": details,
        "origin": "USGS Landsat 8 OLI, Collection 2 Level 2 red surface reflectance",
        "site": catalog()["site"],
        "acquired_utc": scene["acquired_utc"],
        "product": scene["product"],
        "utm_epsg": scene["utm_epsg"],
        "upper_left_edge_m": scene["upper_left_edge_m"],
        "footprint_m": [960, 960],
        "usgs_catalog": scene["usgs_item"],
        "quality": "All 1,024 pixels passed archived cloud, cirrus, shadow, snow, water, fill and radiometric-saturation checks.",
        "public_mirror": asset["mirror"],
        "records": [summarize(scene, tile)],
    }
