"""Regenerate public GET resources from the release's source-linked catalogue and hardware receipt."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

SITE = Path(__file__).resolve().parent
LAB = SITE.parent / "lab-network"
ROUTES = SITE / "routes"


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")


def main():
    import sys

    sys.path.insert(0, str(LAB / "registry"))
    from measurements import search_measurements

    methods = {
        "powder-xrd": "qualitative powder XRD",
        "thin-film-gixrd": "GIXRD",
        "xrf": "XRF",
        "electron-microscopy": "electron microscopy",
        "infrared": "FTIR",
        "thermal": "thermal",
        "mechanical": "mechanical",
    }
    index = {}
    for key, query in methods.items():
        found = search_measurements(query, limit=100)
        assert 0 < len(found["measurements"]) == found["count"]
        rows = []
        for record in found["measurements"]:
            p = record["price"] or {}
            rows.append(
                {
                    "service": record["name"],
                    "supplier": found["providers"][record["provider"]]["name"],
                    "source": record["source"],
                    "currency": p.get("currency"),
                    "unit": p.get("unit"),
                    "indicative_minimum_with_fees": record[
                        "listed_low_with_disclosed_fees"
                    ],
                    "tax": p.get("tax"),
                    "turnaround": record["turnaround"],
                }
            )
        rows.sort(
            key=lambda r: (
                r["currency"] or "~",
                r["unit"] or "~",
                r["indicative_minimum_with_fees"] is None,
                r["indicative_minimum_with_fees"] or 0,
            )
        )
        write(
            ROUTES / "materials" / (key + ".json"),
            {
                "reviewed": found["reviewed_on"],
                "offers": rows,
                "basis": found["pricing_basis"],
                "next": "Draft a private RFQ for one specimen: include method, sample, budget, raw data, calibration, tax, freight and delivery. Supplier confirmation required.",
            },
        )
        index[key] = "materials/" + key + ".json"
    write(
        ROUTES / "materials.json",
        {
            "methods": index,
            "use": "GET the method path relative to this document. Compare within one currency and billing unit; retain tax, shipping and scope uncertainties.",
            "booking": "quote required",
        },
    )
    raw = (LAB / "evidence/quantum/kingston-bell-256.json").read_bytes()
    receipt = json.loads(raw)
    shots = receipt["raw_shots"]
    assert (
        dict(Counter(shots)) == receipt["counts"]
        and len(shots) == receipt["request"]["shots"]
    )
    assert (
        sha256(("\n".join(shots) + "\n").encode()).hexdigest() == receipt["raw_sha256"]
    )
    (ROUTES / "kingston.json").write_bytes(raw)
    write(
        ROUTES / "quantum.json",
        dict(
            kind="previous physical observation",
            device=receipt["device"],
            job=receipt["provider_job_id"],
            request=receipt["request"],
            bit_order=receipt["bit_order"],
            counts=receipt["counts"],
            measured_utc=receipt["finished_at"],
            raw="kingston.json",
            shots_sha256=receipt["raw_sha256"],
            hash_encoding="ordered bitstrings, each followed by LF, UTF-8",
            limitation="One measurement basis establishes correlation. A fresh replicate needs a new acquisition.",
        ),
    )


if __name__ == "__main__":
    main()
