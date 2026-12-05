"""Replay one spacecraft instrument sampling interval from a published Zenodo file."""

import json
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evidence"))
from zenodo_files import read_zenodo_file

DOI = "10.5281/zenodo.18710820"
NAME = "# BMSW data for the estiamtion of noise.txt"


def check():
    receipt = read_zenodo_file(DOI, NAME)
    lines = receipt.pop("text_excerpt").splitlines()
    header = "# YEAR MONTH DAY HOUR MIN SEC MICROSEC FC0 FC1 FC2"
    if header not in lines:
        raise ValueError("Expected BMSW column definitions")
    records = lines[lines.index(header) + 1:][:2]
    stamps = [datetime(*map(int, row.split()[:7])) for row in records]
    delta = stamps[1] - stamps[0]
    microseconds = ((delta.days * 86400 + delta.seconds) * 1000000 + delta.microseconds)
    ms = Decimal(microseconds) / 1000
    return {**receipt, "question": "Was the gap between the first two BMSW sample timestamps under 32 milliseconds?",
            "source_header": header, "source_rows": records, "interval_ms": str(ms),
            "below_32_ms": ms < 32, "scope": "First two recorded timestamps only. The file reports gaps and nonuniform sampling."}


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
