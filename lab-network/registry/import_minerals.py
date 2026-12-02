"""Build a compact, read-only index of Smithsonian mineral specimen records."""

import argparse
import gzip
import hashlib
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

ROOT = "https://smithsonian-open-access.s3-us-west-2.amazonaws.com/metadata/edan/nmnhminsci/"
LOANS = "https://naturalhistory.si.edu/research/mineral-sciences/collections-access/specimen-loans"


def fetch_index(cache):
    cache.mkdir(parents=True, exist_ok=True)
    with urlopen(ROOT + "index.txt", timeout=30) as response:
        urls = response.read().decode().splitlines()
    if sorted(urls) != [ROOT + f"{n:02x}.txt" for n in range(256)]:
        raise ValueError("Unexpected collection manifest")

    def fetch(url):
        path = cache / url.rsplit("/", 1)[1]
        with urlopen(url, timeout=60) as stream:
            data = stream.read()
        if not data.strip():
            raise ValueError("Empty collection shard")
        path.write_bytes(data)
        return path

    with ThreadPoolExecutor(max_workers=8) as pool:
        return list(pool.map(fetch, urls))


def record(row):
    c = row["content"]
    d = c["descriptiveNonRepeating"]
    if d["metadata_usage"]["access"] != "CC0" or row["unitCode"] != "NMNHMINSCI":
        return
    f = c.get("freetext", {})
    ids = [v["content"] for v in f.get("identifier", []) if v["label"] == "USNM Number"]
    if not ids:
        return
    terms = c.get("indexedStructured", {}).get("scientific_name", [])
    titles = row["title"]
    place = " | ".join(
        p["content"] for p in f.get("place", []) if p["label"] == "Place"
    )
    return (
        d["record_ID"],
        titles,
        " | ".join(ids),
        " | ".join(terms),
        place,
        d.get("record_link") or d.get("guid"),
        row["hash"][:2],
    )


def build(paths, output):
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = output.with_suffix(".sqlite.tmp")
    staging.unlink(missing_ok=True)
    db = sqlite3.connect(staging)
    digest = hashlib.sha256()
    try:
        db.execute(
            "CREATE TABLE specimens (id TEXT PRIMARY KEY, name TEXT, catalog TEXT, minerals TEXT, locality TEXT, source TEXT, shard TEXT)"
        )
        for path in sorted(paths):
            raw = path.read_bytes()
            digest.update(hashlib.sha256(raw).digest())
            rows = (
                record(json.loads(line)) for line in raw.splitlines() if line.strip()
            )
            db.executemany(
                "INSERT INTO specimens VALUES(?,?,?,?,?,?,?)", (r for r in rows if r)
            )
        db.execute(
            "CREATE VIRTUAL TABLE names USING fts5(name, catalog, minerals, content='specimens', content_rowid='rowid')"
        )
        db.execute("INSERT INTO names(names) VALUES('rebuild')")
        db.commit()
        count = db.execute("SELECT count(*) FROM specimens").fetchone()[0]
        if count == 0 or db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("Incomplete specimen database")
    finally:
        db.close()
    import shutil

    with staging.open("rb") as src, output.with_suffix(".part").open("wb") as sink:
        with gzip.GzipFile(filename="", fileobj=sink, mode="wb", mtime=0) as compressed:
            shutil.copyfileobj(src, compressed)
    output.with_suffix(".part").replace(output)
    staging.unlink()
    return {
        "records": count,
        "shards": len(paths),
        "source": ROOT + "index.txt",
        "source_sha256_of_shard_digests": digest.hexdigest(),
        "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "compressed_bytes": output.stat().st_size,
        "loan_terms": LOANS,
        "license": "CC0 metadata",
        "filter": "Mineral Sciences records with a USNM catalog number",
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    print(json.dumps(build(fetch_index(a.cache), a.output), indent=2))
