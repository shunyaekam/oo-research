"""Build the downloadable SQLite directory from the released source collections."""

import argparse
import json
import sqlite3
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE / (name + ".json")).read_bytes())


def build(out):
    tmp = out.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    counts = {}
    try:
        db.executescript("""
            PRAGMA foreign_keys=ON;
            CREATE TABLE facilities(id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL,
                location TEXT, source TEXT NOT NULL, reviewed TEXT NOT NULL, record_json TEXT NOT NULL);
            CREATE TABLE capabilities(facility_id TEXT REFERENCES facilities(id), scope TEXT NOT NULL,
                PRIMARY KEY(facility_id,scope));
            CREATE INDEX scope_index ON capabilities(scope);
            CREATE TABLE providers(id TEXT PRIMARY KEY, record_json TEXT NOT NULL);
            CREATE TABLE services(id TEXT PRIMARY KEY, provider TEXT REFERENCES providers(id),
                name TEXT NOT NULL, source TEXT NOT NULL, price_json TEXT, record_json TEXT NOT NULL);
            CREATE VIRTUAL TABLE facility_search USING fts5(id UNINDEXED,name,location,scope);
        """)

        def add(lab, kind, location, source, reviewed, scopes):
            scopes = sorted(set(scopes))
            db.execute(
                "INSERT INTO facilities VALUES(?,?,?,?,?,?,?)",
                (
                    lab["id"],
                    lab["name"],
                    kind,
                    location,
                    source,
                    reviewed,
                    json.dumps(lab, ensure_ascii=False),
                ),
            )
            db.executemany(
                "INSERT INTO capabilities VALUES(?,?)", ((lab["id"], s) for s in scopes)
            )
            db.execute(
                "INSERT INTO facility_search VALUES(?,?,?,?)",
                (lab["id"], lab["name"], location, " | ".join(scopes)),
            )

        for r in load("catalog")["labs"]:
            source = r["routes"][0]["sources"][0]
            add(
                r,
                "operator",
                "",
                source,
                r["reviewed_on"],
                r["fields"] + r["capabilities"],
            )
            for site in r.get("locations", []):
                add(
                    site,
                    "supplier_location",
                    site["region"] + " " + site["country"],
                    source,
                    r["reviewed_on"],
                    site["techniques"],
                )
        cpsc = load("cpsc")
        for r in cpsc["labs"]:
            add(
                r,
                "cpsc_registration",
                r["location"],
                cpsc["source"],
                cpsc["reviewed_on"],
                [cpsc["scopes"][i] for i in r["scope_ids"]],
            )
        elap = load("elap")
        for r in elap["labs"]:
            add(
                r,
                "elap_registration",
                r["location"],
                elap["source"],
                elap["reviewed_on"],
                ["water testing", r["lab_type"]],
            )
        jjm = load("jjm")
        for lab in jjm["labs"]:
            add(lab, "jjm_water_testing_lab", lab["location"], lab["source"], jjm["reviewed_on"],
                ["drinking water testing", "Jal Jeevan Mission"])
        materials = load("measurements")
        db.executemany(
            "INSERT INTO providers VALUES(?,?)",
            ((k, json.dumps(v)) for k, v in materials["providers"].items()),
        )
        db.executemany(
            "INSERT INTO services VALUES(?,?,?,?,?,?)",
            (
                (
                    r["id"],
                    r["provider"],
                    r["name"],
                    r["source"],
                    json.dumps(r["price"]) if r["price"] is not None else None,
                    json.dumps(r, ensure_ascii=False),
                )
                for r in materials["measurements"]
            ),
        )
        db.commit()
        if (
            db.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
            or db.execute("PRAGMA foreign_key_check").fetchone()
        ):
            raise ValueError("Facility index failed validation")
        counts = dict(db.execute("SELECT kind,count(*) FROM facilities GROUP BY kind"))
        counts["service_listings"] = db.execute(
            "SELECT count(*) FROM services"
        ).fetchone()[0]
        counts["capability_links"] = db.execute(
            "SELECT count(*) FROM capabilities"
        ).fetchone()[0]
    finally:
        db.close()
    tmp.replace(out)
    return {
        "counts": counts,
        "sha256": sha256(out.read_bytes()).hexdigest(),
        "bytes": out.stat().st_size,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    print(json.dumps(build(p.parse_args().output), indent=2))
