# /// script
# dependencies = ["Pillow>=11,<14"]
# ///
"""Replay the three-slice test on two published ESRF stacks with uv run."""
import argparse
import hashlib
import io
import json
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

from PIL import Image

SOURCE = "https://zenodo.org/api/records/21820984/files/SegmentedTomographyData.zip/content"
DIGEST = "ab2ffe1d625b6cdefea075743f63fe2a4254817887bf11f293a6c78653ec25e4"
STACKS = {"cell6_region2": "60minDep", "cell5_edge": "60minDep_Cell2"}


def compare(archive, folder):
    prefix = f"SegmentedTomographyData/HighResolution_Holotomography/{folder}/"
    files = sorted(name for name in archive.namelist() if name.startswith(prefix) and name.endswith(".tif"))
    indices = [int(Path(name).stem.rsplit("_", 1)[1]) for name in files]
    if indices != list(range(len(files))) or not files:
        raise ValueError("Expected a complete stack in slice order")
    slices = []
    fractions = []
    for index in (len(files) // 4, len(files) // 2, 3 * len(files) // 4):
        data = archive.read(files[index])
        with Image.open(io.BytesIO(data)) as image:
            if image.mode != "L":
                raise ValueError("Expected one 8-bit label per pixel")
            counts = image.histogram()
            fraction = counts[1] / sum(counts)
        fractions.append(fraction)
        slices.append({"file": files[index], "sha256": hashlib.sha256(data).hexdigest(),
                       "label_counts": {i: n for i, n in enumerate(counts) if n},
                       "class_1_percent_of_frame": round(100 * fraction, 4)})
    return {"stack_length": len(files), "slices": slices,
            "both_quarters_within_one_percentage_point_of_middle":
                all(abs(fractions[i] - fractions[1]) <= 0.01 for i in (0, 2))}


def run(data):
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError("Archive checksum differs from the audited dataset")
    with ZipFile(io.BytesIO(data)) as archive:
        stacks = {cell: compare(archive, folder) for cell, folder in STACKS.items()}
    return {"source": SOURCE, "sha256": DIGEST, "publication": "https://doi.org/10.1038/s41467-026-78182-9",
            "acquisition": "Archived ESRF scans after 60 minutes of deposition.",
            "scope": "Descriptive test of class 1 over all pixels of each published frame. The fields of view and mask classes differ. Equivalence to the original deposit mask and physical slice orientation is unverified.",
            "stacks": stacks}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", nargs="?", type=Path, help="Previously downloaded Zenodo ZIP")
    args = parser.parse_args()
    if args.archive:
        data = args.archive.read_bytes()
    else:
        with urlopen(SOURCE, timeout=120) as response:
            data = response.read(46_865_769)
    print(json.dumps(run(data), indent=2))
