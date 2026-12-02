"""Find cataloged physical material and the custodian's access terms."""

import gzip
import hashlib
import json
import os
import re
import shutil
import sqlite3
from functools import lru_cache
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
RELEASE = "https://github.com/shunyaekam/oo-research/releases/download/toorus-v0.2.0-beta.6/minerals.sqlite.gz"


@lru_cache(maxsize=1)
def specimen_manifest():
    return json.loads((HERE / "minerals-index.json").read_bytes())


def database():
    meta = specimen_manifest()
    folder = Path(os.getenv("TOORUS_DATA_CACHE", Path.home() / ".cache/toorus"))
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / (meta["sha256"] + ".sqlite")
    if target.is_file():
        return target
    with NamedTemporaryFile(dir=folder) as packed:
        digest = hashlib.sha256()
        with urlopen(RELEASE, timeout=45) as response:
            while chunk := response.read(256 * 1024):
                if packed.tell() + len(chunk) > meta["compressed_bytes"]:
                    raise ValueError("Unexpected specimen index size")
                digest.update(chunk)
                packed.write(chunk)
        if digest.hexdigest() != meta["sha256"]:
            raise ValueError("Specimen index checksum mismatch")
        packed.seek(0)
        with NamedTemporaryFile(dir=folder, delete=False) as out:
            staged = Path(out.name)
            try:
                with gzip.GzipFile(fileobj=packed) as stream:
                    shutil.copyfileobj(stream, out)
                out.flush()
                os.replace(staged, target)
            finally:
                staged.unlink(missing_ok=True)
    return target


def search_specimens(query: str, limit: int = 5, offset: int = 0) -> dict:
    """Find supplier-held mineral specimens by name or catalog number. Includes physical custodian, record and loan terms."""
    words = re.findall(r"[^\W_]+", query, re.UNICODE)
    if (
        not 1 <= len(words) <= 12
        or len(query) > 200
        or not 1 <= limit <= 50
        or offset < 0
    ):
        raise ValueError(
            "Use a mineral or catalog number, a limit of 1–50 and a nonnegative offset"
        )
    expr = " AND ".join('"' + word + '"' for word in words)
    db = sqlite3.connect(
        database().resolve().as_uri() + "?mode=ro&immutable=1", uri=True
    )
    db.row_factory = sqlite3.Row
    try:
        total = db.execute(
            "SELECT count(*) FROM names WHERE names MATCH ?", (expr,)
        ).fetchone()[0]
        rows = db.execute(
            """SELECT s.* FROM names JOIN specimens s ON s.rowid=names.rowid
            WHERE names MATCH ? ORDER BY s.id LIMIT ? OFFSET ?""",
            (expr, limit, offset),
        ).fetchall()
    finally:
        db.close()
    return {
        "count": total,
        "results": [
            dict(
                r,
                source_shard=specimen_manifest()["source"].rsplit("/", 1)[0]
                + "/"
                + r["shard"]
                + ".txt",
            )
            for r in rows
        ],
        "next_offset": offset + limit if offset + limit < total else None,
        "custodian": "Smithsonian National Museum of Natural History, Mineral Sciences",
        "access": "institutional_loan_review_required",
        "specimen_ownership": "custodian",
        "loan_terms": specimen_manifest()["loan_terms"],
        "order_placed": False,
    }
