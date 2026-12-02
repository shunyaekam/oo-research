"""One prepaid or free preview capture per supplier-stocked OpenFlexure v2 lot."""

import base64
import io
import json
import os
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit

import httpx

MAX_IMAGE = 8 * 1024 * 1024


def stock():
    path = os.getenv("TOORUS_OPTICS_STOCK")
    if not path:
        return None, {}
    path = Path(path).resolve()
    offers = {}
    active_instruments = set()
    for row in json.loads(path.read_text())["lots"]:
        if not all(
            isinstance(row.get(k), str) and row[k].strip()
            for k in (
                "lot",
                "material",
                "sample_id",
                "instrument",
                "api_base",
                "valid_until",
                "supplier",
                "mode",
            )
        ):
            raise ValueError("Incomplete operator stock record")
        if (
            row["lot"] in offers
            or row["mode"] not in ("fixture", "physical")
            or row.get("buyer_cost_cents") != 0
        ):
            raise ValueError("Invalid stock terms")
        addr = urlsplit(row["api_base"])
        if (
            addr.scheme not in {"http", "https"}
            or not addr.hostname
            or addr.query
            or addr.fragment
            or addr.username
        ):
            raise ValueError("Invalid operator microscope endpoint")
        if datetime.fromisoformat(row["valid_until"]).tzinfo is None:
            raise ValueError("Stock expiry must include a timezone")
        if datetime.fromisoformat(row["valid_until"]) > datetime.now(timezone.utc):
            device = row["api_base"].rstrip("/")
            if device in active_instruments:
                raise ValueError("Only one mounted field may be offered per microscope")
            active_instruments.add(device)
        offers[row["lot"]] = row
    return path.parent / "toorus-optics.sqlite", offers


def public(row):
    return {
        k: v
        for k, v in row.items()
        if k
        in {
            "lot",
            "material",
            "sample_id",
            "instrument",
            "valid_until",
            "supplier",
            "mode",
            "buyer_cost_cents",
        }
    }


def connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.execute("""CREATE TABLE IF NOT EXISTS captures
        (lot TEXT PRIMARY KEY, round TEXT UNIQUE, terms TEXT, receipt TEXT, image BLOB)""")
    return db


def list_stocked_optics(material: str = "") -> dict:
    """Find unconsumed, zero-cost microscope lots held and mounted by this operator."""
    path, offers = stock()
    if not path:
        return {"status": "no_operator_stock_connected", "lots": []}
    with closing(connect(path)) as db:
        used = {x[0] for x in db.execute("SELECT lot FROM captures")}
    now = datetime.now(timezone.utc)
    return {
        "status": "connected",
        "lots": [
            public(r)
            for k, r in offers.items()
            if k not in used
            and material.casefold() in r["material"].casefold()
            and now < datetime.fromisoformat(r["valid_until"])
        ],
    }


def image_from_device(row):
    from PIL import Image

    url = row["api_base"].rstrip("/") + "/actions/camera/ram-capture"
    with httpx.Client(timeout=20, trust_env=False, follow_redirects=False) as client:
        with client.stream(
            "POST",
            url,
            json={"use_video_port": True, "bayer": False},
            headers={"Accept": "image/jpeg"},
        ) as response:
            response.raise_for_status()
            if (
                response.headers.get("content-type", "").split(";")[0].strip().lower()
                != "image/jpeg"
            ):
                raise ValueError("Instrument did not return a JPEG")
            buf = bytearray()
            for chunk in response.iter_bytes():
                if len(buf) + len(chunk) > MAX_IMAGE:
                    raise ValueError("Image exceeds capture limit")
                buf.extend(chunk)
    with Image.open(io.BytesIO(buf)) as image:
        if image.format != "JPEG" or image.width * image.height > 32_000_000:
            raise ValueError("Unsupported image")
        image.load()
        return bytes(buf), list(image.size)


def capture_stocked_optics(lot: str, round_id: str, problem: str) -> dict:
    """Acquire the specified supplier-held field of view once. Repeat the same arguments to recover the receipt."""
    if (
        not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", round_id)
        or not 1 <= len(problem.strip()) <= 300
    ):
        raise ValueError("Provide a stable round ID and a short problem")
    path, offers = stock()
    if not path:
        return {"status": "no_operator_stock_connected"}
    with closing(connect(path)) as db:
        db.execute("BEGIN IMMEDIATE")
        prior = db.execute(
            "SELECT lot,terms,receipt FROM captures WHERE round=?", (round_id,)
        ).fetchone()
        if prior:
            if prior[:2] != (lot, problem):
                raise ValueError("Round already committed to other terms")
            return (
                json.loads(prior[2])
                if prior[2]
                else {"status": "capture_reserved", "round_id": round_id}
            )
        row = offers.get(lot)
        if not row or datetime.now(timezone.utc) >= datetime.fromisoformat(
            row["valid_until"]
        ):
            raise ValueError("Unknown or expired stock offer")
        try:
            db.execute(
                "INSERT INTO captures(lot,round,terms) VALUES(?,?,?)",
                (lot, round_id, problem),
            )
        except sqlite3.IntegrityError:
            raise ValueError("Stock lot already used") from None
        db.commit()
        start = datetime.now(timezone.utc).isoformat()
        receipt = dict(
            **public(row), round_id=round_id, problem=problem, requested_utc=start
        )
        raw = None
        try:
            raw, shape = image_from_device(row)
            receipt.update(
                status="fixture_image"
                if row["mode"] == "fixture"
                else "image_received",
                received_utc=datetime.now(timezone.utc).isoformat(),
                pixels=shape,
                bytes=len(raw),
                sha256=sha256(raw).hexdigest(),
                method="OpenFlexure v2 preview-port capture",
                identity_basis="supplier stock declaration",
                next_action="read_stocked_image",
            )
        except (ImportError, OSError, httpx.HTTPError, ValueError) as exc:
            receipt.update(status="capture_unconfirmed", reason=type(exc).__name__)
        db.execute(
            "UPDATE captures SET receipt=?, image=? WHERE round=?",
            (json.dumps(receipt), raw, round_id),
        )
        db.commit()
        return receipt


def read_stocked_image(round_id: str, offset: int = 0, limit: int = 16384) -> dict:
    """Fetch a byte range of a completed original JPEG, encoded as base64. Verify the reassembled SHA-256."""
    path, _ = stock()
    if not path or offset < 0 or not 1 <= limit <= 65536:
        raise ValueError("Missing operator stock or invalid byte range")
    with closing(connect(path)) as db:
        row = db.execute(
            "SELECT length(image),substr(image,?,?) FROM captures WHERE round=?",
            (offset + 1, limit, round_id),
        ).fetchone()
    if not row or row[0] is None or offset >= row[0]:
        raise ValueError("No image bytes at requested offset")
    end = offset + len(row[1])
    return {
        "offset": offset,
        "total": row[0],
        "content": base64.b64encode(row[1]).decode(),
        "next_offset": end if end < row[0] else None,
    }
