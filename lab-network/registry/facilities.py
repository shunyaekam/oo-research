"""Search operator records, named network locations and scoped laboratory registrations."""
import json
from collections import Counter
from functools import lru_cache
from time import monotonic
from urllib.parse import quote

from registry import HERE, catalog, details


@lru_cache(maxsize=1)
def cpsc_snapshot():
    return json.loads((HERE / "cpsc.json").read_text())


@lru_cache(maxsize=1)
def elap_snapshot():
    return json.loads((HERE / "elap.json").read_text())


@lru_cache(maxsize=1)
def jjm_snapshot():
    return json.loads((HERE / "jjm.json").read_text())


def directory_coverage() -> dict:
    """Count supplier directory entries, locations, scoped registrations and services separately."""
    directory, origin = catalog(int(monotonic() // 300))
    cpsc = cpsc_snapshot()
    services = json.loads((HERE / "measurements.json").read_text())
    return {"directory_source": origin, "directory_revision": directory.get("revision"),
                "directory_entries": len(directory["labs"]), "access_routes": sum(len(r["routes"]) for r in directory["labs"]),
                "named_locations_by_supplier": {r["id"]:len(r["locations"]) for r in directory["labs"] if r.get("locations")},
                "rosters": {k:len(r["lab_ids"]) for k,r in directory.get("rosters",{}).items()},
                "jjm_water_labs": len(jjm_snapshot()["labs"]), "jjm_source": jjm_snapshot()["source"],
                "jjm_reviewed_on": jjm_snapshot()["reviewed_on"],
                "elap_registrations": len(elap_snapshot()["labs"]),
                "elap_commercial": sum(r["lab_type"] == "Commercial" for r in elap_snapshot()["labs"]),
                "elap_source": elap_snapshot()["source"], "elap_reviewed_on": elap_snapshot()["reviewed_on"],
                "cpsc_registrations": len(cpsc["labs"]), "cpsc_source_total": cpsc["source_total"],
                "cpsc_reviewed_on": cpsc["reviewed_on"], "cpsc_source": cpsc["source"],
                "cpsc_by_body": dict(Counter(r["body"] for r in cpsc["labs"])), "cpsc_scopes": len(cpsc["scopes"]),
                "measurement_listings": len(services["measurements"]), "measurement_providers": len(services["providers"]),
                "counting_basis": "Source record counts overlap across networks and corporate groups. Booking requires separate evidence."}


def search_facilities(query: str = "", source: str = "all", offset: int = 0, limit: int = 15) -> dict:
    """Search all directories by name, location, technique, scope or ID. Sources include directory, element, cpsc, elap and jjm (India drinking water)."""
    if source not in {"all","directory","element","cpsc","elap","jjm"} or offset < 0 or not 1 <= limit <= 100:
        raise ValueError("Choose all, directory, element, cpsc, elap or jjm, a nonnegative offset and a limit of 1–100.")
    rows = matching_facilities(query, source)
    return {"count": len(rows),"offset": offset,"results": rows[offset:offset+limit],
                "next_offset": offset+limit if offset+limit<len(rows) else None,"booking": "discovery_only"}


def matching_facilities(query, source, *, directory=None):
    """Return all matching registry rows. Pass the bundled directory for offline reads."""
    words = query.casefold().split()
    rows = []

    def matches(values):
        text = " ".join(values).casefold()
        return all(word in text for word in words)

    if source in {"all","directory","element"}:
        if directory is None:
            directory, _ = catalog(int(monotonic() // 300))
        for lab in directory["labs"]:
            terms = [lab["id"],lab["name"],*lab["fields"],*lab["capabilities"]]
            if source in {"all","directory"} and matches(terms):
                rows.append({"id": lab["id"],"name": lab["name"],"kind": "directory_entry","techniques": lab["capabilities"],
                                 "source": lab["routes"][0]["sources"][0]})
            if source in {"all","element"} and lab["id"] == "element":
                for site in lab.get("locations", []):
                    if matches([lab["name"],site["id"],site["name"],site["region"],site["country"],*site["techniques"]]):
                        rows.append(dict(**site,kind="supplier_location",supplier=lab["id"],
                                         source=lab["routes"][0]["sources"][0]+"#:~:text="+quote(site["name"],safe="")))
    if source in {"all","cpsc"}:
        snapshot = cpsc_snapshot()
        for lab in snapshot["labs"]:
            base = [lab["id"],lab["name"],lab["location"],lab["body"]]
            scopes = [snapshot["scopes"][i] for i in lab["scope_ids"]]
            matching = scopes if matches(base) else [s for s in scopes if matches([*base,s])]
            if matching:
                rows.append({"id": lab["id"],"name": lab["name"],"kind": "cpsc_registration","location": lab["location"],
                                 "registered_body": lab["body"],"matching_scopes": len(matching),"scope_examples": matching[:2],
                                 "source": snapshot["source"]})
    if source in {"all","elap"}:
        elap = elap_snapshot()
        for lab in elap["labs"]:
            if matches(["water testing", *[str(v or "") for v in lab.values()]]):
                rows.append(dict(**lab, kind="elap_registration", source=elap["source"]))
    if source in {"all","jjm"}:
        for lab in jjm_snapshot()["labs"]:
            if matches(["drinking water testing jal jeevan mission",lab["id"],lab["name"],lab["location"],lab["lab_type"] or ""]):
                rows.append(dict(**lab,kind="jjm_water_testing_lab"))
    return rows

def facility_details(lab_id):
    """Resolve every identifier returned by search_facilities."""
    if lab_id.startswith("jjm/"):
        roster = jjm_snapshot()
        for lab in roster["labs"]:
            if lab["id"] == lab_id:
                return {"lab": lab,"source": lab["source"],"reviewed_on": roster["reviewed_on"],"booking": "discovery_only"}
        raise ValueError("Unknown JJM water laboratory")
    if lab_id.startswith("elap/"):
        snapshot = elap_snapshot()
        for lab in snapshot["labs"]:
            if lab["id"] == lab_id:
                return {"lab": lab, "source": snapshot["source"], "reviewed_on": snapshot["reviewed_on"],
                            "scope": snapshot["basis"], "booking": "discovery_only"}
        raise ValueError("Unknown ELAP registration")
    if lab_id.startswith("cpsc/"):
        snapshot = cpsc_snapshot()
        for row in snapshot["labs"]:
            if row["id"] == lab_id:
                return {"source": snapshot["source"], "reviewed_on": snapshot["reviewed_on"],
                            "lab": {k:v for k,v in row.items() if k != "scope_ids"},
                            "scopes": [snapshot["scopes"][i] for i in row["scope_ids"]], "booking": "discovery_only"}
        raise ValueError("Unknown CPSC registration")
    if lab_id.startswith("element/"):
        row = details("element")["lab"]
        for site in row.get("locations", []):
            if site["id"] == lab_id:
                return {"lab": site,"supplier": row["id"],"source": row["routes"][0]["sources"][0],
                            "reviewed_on": row["reviewed_on"],"booking": "discovery_only"}
        raise ValueError("Unknown Element location")
    result = details(lab_id)
    if "locations" in result["lab"]:
        record = result["lab"]
        return {"source": result["source"],"lab": {k:v for k,v in record.items() if k != "locations"},
                    "location_count": len(record["locations"])}
    return result
