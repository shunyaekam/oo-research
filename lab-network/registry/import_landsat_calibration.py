# /// script
# requires-python = ">=3.11"
# dependencies = ["tifffile", "pyproj", "numpy"]
# ///
"""Audit fixed Landsat desert calibration scenes using an anonymous mirror and official USGS checksums."""

import argparse
import hashlib
import json
import math
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlencode
from urllib.request import urlopen

import numpy as np
import tifffile
from pyproj import Transformer

DATES = ("2019-06-20", "2020-06-22", "2021-06-25")
TARGET = (23.39, 28.55)
USGS = "https://landsatlook.usgs.gov/stac-server"
MIRROR = "https://planetarycomputer.microsoft.com/api/stac/v1"
OUTPUT = Path(__file__).with_name("landsat-calibration.json")


def json_url(url):
    with urlopen(url, timeout=45) as remote:
        return json.load(remote)


def one_scene(day, cache):
    filters = {
        "bbox": "23.38,28.54,23.40,28.56",
        "datetime": day + "T00:00:00Z/" + day + "T23:59:59Z",
    }

    def item(base, collection):
        query = base + "/search?" + urlencode({**filters, "collections": collection})
        matches = [
            obj
            for obj in json_url(query)["features"]
            if obj["id"].startswith("LC08_L2SP_181040_")
        ]
        if len(matches) != 1:
            raise ValueError("Expected a single calibration scene on " + day)
        return matches[0]

    us = item(USGS, "landsat-c2l2-sr")
    ms = item(MIRROR, "landsat-c2-l2")
    product = us["id"].removesuffix("_SR")
    props = ms["properties"]
    epsg = props["proj:epsg"]
    a, _, x0, _, b, y0 = props["proj:transform"]
    x, y = Transformer.from_crs(4326, epsg, always_xy=True).transform(*TARGET)
    col, row = math.floor((x - x0) / a), math.floor((y - y0) / b)
    # Use the same 32x32 array of UTM pixel centers across dates.
    # Center ten pixels (300 m) east of the published reference coordinate so the
    # same ground window fits within one compressed tile on every acquisition.
    firstcol, firstrow = col + 10 - 16, row - 16
    if (epsg, a, b) != (32634, 30.0, -30.0):
        raise ValueError("Unexpected grid for calibration target")
    files = {}
    reports = {}
    for name in ("red", "qa_pixel", "qa_radsat"):
        src = us["assets"][name]
        url = ms["assets"][name]["href"]
        if (
            not url.startswith(
                "https://landsateuwest.blob.core.windows.net/landsat-c2/"
            )
            or product not in url
        ):
            raise ValueError("Mirror product identifier mismatch")
        key = src["alternate"]["s3"]["href"]
        if (
            not key.startswith(
                "s3://usgs-landsat/collection02/level-2/standard/oli-tirs/"
            )
            or url.split("/landsat-c2/", 1)[1] != key.split("collection02/", 1)[1]
        ):
            raise ValueError("USGS and mirror differ on asset identity")
        target = cache / (day + "-" + name + ".tif")
        if not target.exists():
            signed = json_url(
                "https://planetarycomputer.microsoft.com/api/sas/v1/sign?"
                + urlencode({"href": url})
            )["href"]
            if signed.split("?", 1)[0] != url:
                raise ValueError("Unexpected signed mirror asset")
            with urlopen(signed, timeout=90) as obj:
                target.write_bytes(obj.read())
        raw = target.read_bytes()
        digest = hashlib.sha512(raw).hexdigest()
        if src["file:checksum"] != "1340" + digest:
            raise ValueError(
                "Full mirror file checksum differs from official USGS STAC"
            )
        with tifffile.TiffFile(target) as image:
            pg = image.pages[0]
            if (
                image.byteorder,
                pg.tilewidth,
                pg.tilelength,
                pg.bitspersample,
                int(pg.compression),
                int(pg.predictor),
            ) != ("<", 256, 256, 16, 8, 1):
                raise ValueError("Unsupported TIFF layout")
            if (
                firstcol // 256 != (firstcol + 31) // 256
                or firstrow // 256 != (firstrow + 31) // 256
            ):
                raise ValueError("Requested window crosses a tile boundary on " + day)
            pos = (firstrow // 256) * ((pg.imagewidth + 255) // 256) + firstcol // 256
            off, n = pg.dataoffsets[pos], pg.databytecounts[pos]
        tile = raw[off : off + n]
        data = np.frombuffer(zlib.decompress(tile), dtype="<u2").reshape((256, 256))
        sub = data[
            firstrow % 256 : firstrow % 256 + 32, firstcol % 256 : firstcol % 256 + 32
        ]
        files[name] = sub
        reports[name] = {
            "s3_uri": key,
            "full_sha512": digest,
            "full_size": len(raw),
            "mirror": url,
            "offset": off,
            "length": n,
            "tile_sha256": hashlib.sha256(tile).hexdigest(),
        }
    qa = files["qa_pixel"]
    # Bit 6 clear; reject fill, cloud, dilated cloud, cirrus, shadow, snow and water.
    valid = ((qa & 0b10111111) == 0) & ((qa & 64) != 0) & (files["qa_radsat"] == 0)
    if not np.all(valid) or np.any(files["red"] == 0):
        raise ValueError(
            "Incomplete clear, unsaturated calibration footprint on " + day
        )
    digest = lambda arr: hashlib.sha256(arr.astype("<u2").tobytes()).hexdigest()
    return {
        "date": day,
        "product": product,
        "acquired_utc": props["datetime"],
        "usgs_item": next(
            link["href"] for link in us["links"] if link["rel"] == "self"
        ),
        "utm_epsg": epsg,
        "upper_left_edge_m": [int(x0 + a * firstcol), int(y0 + b * firstrow)],
        "pixel_size_m": 30,
        "tile_window_xy": [firstcol % 256, firstrow % 256],
        "pixels_per_side": 32,
        "assets": reports,
        "qa_pixel_codes": sorted(map(int, np.unique(qa))),
        "qa_radsat_codes": sorted(map(int, np.unique(files["qa_radsat"]))),
        "sample_dn_sha256": digest(files["red"]),
        "audited_dn_sum": int(files["red"].sum()),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path)
    args = p.parse_args()
    with TemporaryDirectory() as tmp:
        cache = args.cache or Path(tmp)
        cache.mkdir(exist_ok=True, parents=True)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda day: one_scene(day, cache), DATES))
        if len({tuple(r["upper_left_edge_m"]) for r in results}) != 1:
            raise ValueError("Date cohorts use different pixel footprints")
        out = {
            "site": "Libya 4 CEOS desert calibration site",
            "site_reference": "https://calval.cr.usgs.gov/apps/libya-4",
            "band": "Landsat 8 OLI red, collection 2 level-2 surface reflectance",
            "scale": 0.0000275,
            "offset": -0.2,
            "scenes": results,
        }
        OUTPUT.write_text(json.dumps(out, indent=2) + "\n")
        print(
            [
                (r["date"], r["assets"]["red"]["length"], r["audited_dn_sum"])
                for r in results
            ]
        )
