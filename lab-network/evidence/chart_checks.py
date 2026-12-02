"""Replay three checks using the authors' public numerical data. Python 3.9+."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import io
import json
from math import isfinite, sqrt
from statistics import mean, median
from typing import Literal
import struct
from urllib.request import Request, urlopen
from zipfile import ZipFile

WASP = "https://static-content.springer.com/esm/art%3A10.1038%2Fs41586-022-05269-w/MediaObjects/41586_2022_5269_MOESM1_ESM.zip"
SPARC = "https://astroweb.case.edu/SPARC/Rotmod_LTG.zip"
CELL = "https://zenodo.org/records/7775918/files/"
STEPS = ((4.20, 4.45), (3.95, 4.10), (4.55, 4.70))


def archive(url, expected):
    with urlopen(url, timeout=30) as response:
        data = response.read(1_000_001)
    if sha256(data).hexdigest() != expected:
        raise ValueError("Publisher archive changed")
    return ZipFile(io.BytesIO(data))


def rows(source):
    for line in source.decode().splitlines():
        fields = line.split()
        if fields and fields[0][0].isdigit():
            yield [float(x) for x in fields]


def atmosphere():
    digest = "a79be00b58e4fb04fc309375e64a9e065bb7ba9d12591b60177e8cbcccdccc1f"
    reductions = {}
    with archive(WASP, digest) as files:
        for name, depth_col, err_cols in [
            ("FIREFLY", 1, [3]),
            ("EUREKA", 2, [3, 4]),
            ("TSHIRT", 1, [2]),
            ("TIBERIUS", 1, [2]),
        ]:
            bands = []
            data = list(
                rows(
                    files.read(
                        "ZENODO/TRANSMISSION_SPECTRA_DATA/" + name + "_REDUCTION.txt"
                    )
                )
            )
            for lower, upper in STEPS:
                pairs = [
                    (r[depth_col], mean(r[i] for i in err_cols))
                    for r in data
                    if lower <= r[0] < upper
                    and (name != "TIBERIUS" or r[3] == 0)
                    and isfinite(r[depth_col])
                    and all(isfinite(r[i]) and r[i] > 0 for i in err_cols)
                ]
                if len(pairs) < 2:
                    raise ValueError("Missing spectral bins")
                # Equal weight within each window. Errors below assume uncorrelated spectral bins.
                bands.append(
                    (
                        mean(v for v, _ in pairs),
                        sqrt(sum(e * e for _, e in pairs)) / len(pairs),
                        len(pairs),
                    )
                )
            peak, left, right = bands
            reductions[name] = dict(
                excess_ppm=round((peak[0] - (left[0] + right[0]) / 2) * 1e6, 1),
                nominal_error_ppm=round(
                    1e6 * sqrt(peak[1] ** 2 + (left[1] ** 2 + right[1] ** 2) / 4), 1
                ),
                bins=[b[2] for b in bands],
            )
        models = {}
        for model in ["ScCHIMERA_MODEL", "ScCHIMERA_MODEL_noCO2"]:
            data = list(rows(files.read("ZENODO/MODEL_FITS/" + model + ".txt")))
            bands = [mean(r[1] for r in data if lo <= r[0] < hi) for lo, hi in STEPS]
            models[model] = round(1e6 * (bands[0] - (bands[1] + bands[2]) / 2), 1)
    return dict(
        question="Does WASP-39b block more light around 4.3 micrometres than in the two flanking windows?",
        paper="https://doi.org/10.1038/s41586-022-05269-w",
        archive=WASP,
        sha256=digest,
        windows_micrometres=list(STEPS),
        reductions=reductions,
        model_window_contrasts_ppm=models,
        scope="Four reductions of one transit. Published model contrasts use their native grids. This descriptive comparison is not an independent detection significance or abundance estimate.",
    )


def galaxy():
    digest = "0a80cc90714828cc28b7dd57923576714d209f2490328c087c4a4ad607faf588"
    with archive(SPARC, digest) as files:
        data = list(rows(files.read("NGC3198_rotmod.dat")))
    outer = [r for r in data if r[0] >= 0.75 * max(r[0] for r in data)]
    points = []
    for radius, speed, error, gas, disk, bulge, *_ in outer:
        vbar = sqrt(gas * abs(gas) + 0.5 * disk * abs(disk) + 0.7 * bulge * abs(bulge))
        points.append(
            dict(
                radius_kpc=radius,
                observed_km_s=speed,
                reported_error_km_s=error,
                baryonic_km_s=round(vbar, 2),
                gap_km_s=round(speed - vbar, 2),
            )
        )
    return dict(
        question="Can the published gas and stellar mass model reproduce the outer rotation of NGC 3198?",
        paper="https://doi.org/10.3847/0004-6256/152/6/157",
        archive=SPARC,
        sha256=digest,
        outer_radius_rule="r >= 0.75 times maximum tabulated radius",
        model="Newtonian circular speeds, 3.6-micron disk M/L 0.5 and bulge M/L 0.7 in solar units",
        points=points,
        median_gap_km_s=round(median(p["gap_km_s"] for p in points), 1),
        scope="Test of these fixed baryonic mass, distance and inclination assumptions. Velocity errors alone omit mass-model uncertainty and cannot identify a dark matter particle.",
    )


def section(file, start, end):
    # A distinct query URL also permits intermediary caches that ignore Range in the cache key.
    req = Request(
        CELL + file + "?download=1&part=" + str(start),
        headers={"Range": f"bytes={start}-{end}"},
    )
    with urlopen(req, timeout=45) as response:
        size = 2710873932
        if (
            response.status != 206
            or response.headers.get("Content-Range") != f"bytes {start}-{end}/{size}"
        ):
            raise ValueError("Archive did not serve the exact requested range")
        raw = response.read(end - start + 2)
    if len(raw) != end - start + 1:
        raise ValueError("Incomplete TIFF range")
    return raw


def directory(raw, offset):
    n = struct.unpack_from("<H", raw, offset)[0]
    tags = {}
    for k in range(n):
        tag, kind, count, value = struct.unpack_from("<HHII", raw, offset + 2 + 12 * k)
        if count == 1 and kind in (3, 4):
            tags[tag] = value
    return tags, struct.unpack_from("<I", raw, offset + 2 + 12 * n)[0]


def read_slice(file, index=1924):
    header = section(file, 0, 303)
    if header[:4] != b"II*\x00":
        raise ValueError("Unexpected TIFF type")
    tags, next_ifd = directory(header, struct.unpack_from("<I", header, 4)[0])
    shape = json.loads(header[182:210].rstrip(b"\x00"))["shape"]
    if shape != [3849, 340, 2071] or next_ifd != 2710235164:
        raise ValueError("Unexpected TIFF layout")
    tail = section(file, next_ifd, 2710873931)
    base = next_ifd
    for _ in range(index):
        if next_ifd < base or next_ifd >= base + len(tail):
            raise ValueError("Broken TIFF directory chain")
        tags, next_ifd = directory(tail, next_ifd - base)
    w, h = tags[256], tags[257]
    if (h, w, tags[258], tags[259], tags[262], tags[278], tags[279]) != (
        340,
        2071,
        8,
        1,
        1,
        340,
        340 * 2071,
    ):
        raise ValueError("Unexpected pixel encoding")
    start = tags[273]
    data = section(file, start, start + w * h - 1)
    return data, dict(
        file=file,
        source=CELL + file,
        byte_range=[start, start + w * h - 1],
        slice_sha256=sha256(data).hexdigest(),
    )


def battery():
    files = [
        "vol_8_bit_240_gray_scale_RoI.tif",
        "pred_vol_tnet_more_data_240_dend_only.tif",
    ]
    with ThreadPoolExecutor(max_workers=2) as pool:
        (gray, g), (mask, m) = pool.map(read_slice, files)
    labels = sorted(set(mask))
    if len(labels) != 2 or labels[0] != 0:
        raise ValueError("Expected a binary deposit mask")
    n = mask.count(labels[1])
    selected = sum(i for i, v in zip(gray, mask) if v)
    held_out = []
    for index in [962, 2886]:
        other, evidence = read_slice(files[1], index)
        if set(other) != set(labels):
            raise ValueError("Unexpected held-out mask labels")
        count = other.count(labels[1])
        held_out.append(
            dict(
                index=index,
                labelled_pixels=count,
                labelled_percent=round(100 * count / len(other), 4),
                within_one_percentage_point=100 * abs(count - n) <= len(other),
                evidence=evidence,
            )
        )
    return dict(
        question="What fraction of the middle X-ray slice did the authors label as dendrites or other lithium deposits?",
        dataset="https://doi.org/10.6078/D1FM8J",
        paper="https://doi.org/10.3390/jimaging9060111",
        slice_index_zero_based=1924,
        pixels=len(mask),
        mask_values=labels,
        labelled_pixels=n,
        labelled_percent=round(100 * n / len(mask), 4),
        mean_grayscale_inside=round(selected / n, 2),
        mean_grayscale_outside=round((sum(gray) - selected) / (len(gray) - n), 2),
        files=[g, m],
        held_out_prediction="Both quarter slices are within one percentage point of the middle slice",
        held_out=held_out,
        prediction_matched=all(r["within_one_percentage_point"] for r in held_out),
        scope="Three slices of one post-cycling cell. The central image is measured; the deposit mask is a model prediction. This cannot separate dendrites from other deposits or estimate growth rate.",
    )


JOBS = {"battery": battery, "atmosphere": atmosphere, "galaxy": galaxy}


def check_paper_measurement(
    question: Literal["battery", "atmosphere", "galaxy"],
) -> dict:
    """Fetch source data to test a published battery, exoplanet or galaxy observation. Includes method, scope and file hashes."""
    if question not in JOBS:
        raise ValueError("Choose battery, atmosphere or galaxy")
    return JOBS[question]()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", choices=["all", *JOBS], nargs="?", default="all")
    choice = parser.parse_args().question
    print(
        json.dumps(
            {name: f() for name, f in JOBS.items() if choice in {"all", name}},
            indent=2,
            allow_nan=False,
        )
    )
