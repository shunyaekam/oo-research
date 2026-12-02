"""Refresh California ELAP lab records from the State Water Board's public GIS."""

import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

SOURCE = "https://gispublic.waterboards.ca.gov/portalserver/rest/services/Drinking_Water_Accredited_Laboratories/FeatureServer/0"
FIELDS = "ILABID,SLABNAME,SLOCCITY,SLOCSTATE,SLABTYPE,SSTATUS,SCERTNO"


def query(**params):
    with urlopen(
        SOURCE + "/query?" + urlencode(dict(params, f="json")), timeout=25
    ) as response:
        return json.load(response)


def snapshot():
    ids = sorted(query(where="1=1", returnIdsOnly="true")["objectIds"])
    if not ids or len(set(ids)) != len(ids):
        raise ValueError("Invalid source identifiers")
    labs = []
    for start in range(0, len(ids), 150):
        batch = ids[start : start + 150]
        result = query(
            objectIds=",".join(map(str, batch)),
            outFields=FIELDS,
            returnGeometry="false",
        )
        if len(result["features"]) != len(batch) or result.get("exceededTransferLimit"):
            raise ValueError("Incomplete state registry response")
        for feature in result["features"]:
            r = feature["attributes"]
            labs.append(
                {
                    "id": f"elap/{int(r['ILABID'])}",
                    "name": r["SLABNAME"].strip(),
                    "location": ", ".join(
                        v for v in [r["SLOCCITY"], r["SLOCSTATE"]] if v
                    ),
                    "lab_type": r["SLABTYPE"] or "Unspecified",
                    "certificate": r["SCERTNO"],
                    "listed_status": r["SSTATUS"],
                }
            )
    if len({r["id"] for r in labs}) != len(ids):
        raise ValueError("Duplicate laboratory identifier")
    return {
        "source": SOURCE,
        "reviewed_on": datetime.now(timezone.utc).date().isoformat(),
        "basis": "California water-testing registry. Confirm the current method scope and external sample intake.",
        "labs": sorted(labs, key=lambda r: r["id"]),
    }


if __name__ == "__main__":
    path = Path(__file__).with_name("elap.json")
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(snapshot(), ensure_ascii=False, separators=(",", ":")) + "\n"
    )
    tmp.replace(path)
