"""Build the public Toorus source roster from four network operators."""

import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
GBIF = "https://api.gbif.org/v1"
DV = "https://raw.githubusercontent.com/IQSS/dataverse-installations/master/data/data.json"
CMR = "https://cmr.earthdata.nasa.gov/search/providers?format=json"
SOLR = "https://cn.dataone.org/cn/v2/query/solr/"


def fetch(url):
    with urlopen(
        Request(
            url,
            headers={
                "User-Agent": "Toorus/0.2 (+https://research.shunyaekam.com/toorus/)"
            },
        ),
        timeout=45,
    ) as r:
        return json.load(r)


NODE_LIST = "https://cn.dataone.org/cn/v2/node"


def member_nodes(raw):
    nodes = {}
    for node in ElementTree.fromstring(raw).findall("node"):
        if node.get("type") != "mn":
            continue
        item = {"name": node.findtext("name")}
        base = node.findtext("baseURL") or ""
        versions = {
            service.get("version")
            for service in node.findall("./services/service")
            if service.get("name") == "MNRead" and service.get("available") == "true"
        }
        version = next((v for v in ("v2", "v1") if v in versions), None)
        if version and base.startswith("https://"):
            item["object_base"] = base.rstrip("/") + "/" + version + "/object/"
        nodes[node.findtext("identifier")] = item
    return nodes


def build():
    sources = []
    orgs = {}
    offset = 0
    while True:
        page = fetch(f"{GBIF}/organization?limit=1000&offset={offset}")
        orgs.update({r["key"]: r["title"] for r in page["results"]})
        if page["endOfRecords"]:
            break
        offset += len(page["results"])
        if not page["results"]:
            raise ValueError("Incomplete GBIF organization pagination")
    offset = 0
    counts = {}
    while True:
        url = (
            GBIF
            + "/occurrence/search?"
            + urlencode(
                {
                    "limit": 0,
                    "facet": "publishingOrg",
                    "facetLimit": 1000,
                    "facetOffset": offset,
                    "basisOfRecord": "HUMAN_OBSERVATION",
                }
            )
        )
        page = fetch(url)
        rows = page["facets"][0]["counts"]
        counts.update({r["name"]: r["count"] for r in rows if r["count"] > 0})
        if len(rows) < 1000:
            break
        offset += len(rows)
    for key, count in counts.items():
        sources.append(
            {
                "id": "gbif:" + key,
                "name": orgs.get(key, key),
                "observation_records": count,
            }
        )
    for row in fetch(DV)["installations"]:
        host = row["hostname"].strip().lower().rstrip("/")
        sources.append(
            {
                "id": "dataverse:" + host,
                "name": row["name"],
                "country": row.get("country"),
            }
        )
    for row in fetch(CMR)["items"]:
        names = [
            o.get("LongName") for o in row.get("Organizations", []) if o.get("LongName")
        ]
        sources.append(
            {
                "id": "cmr:" + row["ProviderId"],
                "name": ", ".join(dict.fromkeys(names)) or row["ProviderId"],
            }
        )
    params = {"q": "formatType:DATA", "rows": 0, "facet": "true", "wt": "json"}
    params.update(
        {"facet.field": "authoritativeMN", "facet.limit": -1, "facet.mincount": 1}
    )
    facet = fetch(SOLR + "?" + urlencode(params))["facet_counts"]["facet_fields"][
        "authoritativeMN"
    ]
    with urlopen(NODE_LIST, timeout=45) as response:
        members = member_nodes(response.read())
    for key, count in zip(facet[::2], facet[1::2]):
        if key not in members:
            continue
        sources.append(
            dict(
                id="dataone:" + key,
                **members[key],
                data_objects=count,
            )
        )
    sources.sort(key=lambda r: r["id"])
    if len({r["id"] for r in sources}) != len(sources):
        raise ValueError("Duplicate network source")
    return {
        "as_of": datetime.now(timezone.utc).isoformat(),
        "upstreams": {
            "dataverse": DV,
            "cmr": CMR,
            "gbif": GBIF,
            "dataone": SOLR,
            "dataone_members": NODE_LIST,
        },
        "sources": sources,
    }


if __name__ == "__main__":
    dest = HERE / "data-networks.json"
    roster = build()
    dest.with_suffix(".tmp").write_text(
        json.dumps(roster, ensure_ascii=False, indent=1) + "\n"
    )
    dest.with_suffix(".tmp").replace(dest)
