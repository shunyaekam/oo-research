"""One round-trip clock comparison against a public metrology laboratory."""

import json
import os
import re
import socket
import sqlite3
import struct
import time
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Literal

LABS = {
    "NIST": (
        "time.nist.gov",
        "https://www.nist.gov/pml/time-and-frequency-division/time-distribution/internet-time-service-its",
    ),
    "PTB": (
        "ptbtime1.ptb.de",
        "https://www.ptb.de/cms/fileadmin/internet/fachabteilungen/abteilung_8/8.5_metrologische_informationstechnik/8.51/PTB-8.51-MB09-ZS-EN-V09.pdf",
    ),
}
SECOND = 2**32
MOD = 2**64


def timestamp(ns):
    return ((ns * SECOND // 10**9) + 2208988800 * SECOND) % MOD


def difference(a, b):
    return ((a - b + MOD // 2) % MOD - MOD // 2) / SECOND


def evaluate(raw, sent_ns, received_ns, elapsed_ns, tolerance_ms):
    if type(tolerance_ms) is not int or not 1 <= tolerance_ms <= 60000:
        raise ValueError("Use a tolerance from 1 to 60000 milliseconds")
    if (
        len(raw) != 48
        or raw[0] & 7 != 4
        or raw[0] >> 6 == 3
        or (raw[0] >> 3) & 7 not in (3, 4)
        or not 1 <= raw[1] <= 15
    ):
        raise ValueError("Invalid or unsynchronized NTP response")
    orig, rec, tx = struct.unpack_from("!QQQ", raw, 24)
    if orig != timestamp(sent_ns) or not rec or not tx:
        raise ValueError("Clock reply does not match this request")
    if (
        not 0 < elapsed_ns <= 5_000_000_000
        or abs(received_ns - sent_ns - elapsed_ns) > 2_000_000
    ):
        raise ValueError("Unstable local clock during acquisition")
    t4 = timestamp(received_ns)
    # With nonnegative path delays, the offset lies between these two bounds.
    lo, hi = difference(tx, t4), difference(rec, orig)
    if hi < lo or difference(tx, rec) < 0:
        raise ValueError("Inconsistent clock timestamps")
    root_delay, dispersion = struct.unpack_from("!iI", raw, 4)
    precision = struct.unpack_from("!b", raw, 3)[0]
    margin = (
        max(0, root_delay / 131072)
        + dispersion / 65536
        + 2**precision
        + abs(received_ns - sent_ns - elapsed_ns) / 1e9
    )
    interval = [(lo - margin) * 1000, (hi + margin) * 1000]
    verdict = (
        "within"
        if -tolerance_ms <= interval[0] and interval[1] <= tolerance_ms
        else (
            "outside"
            if interval[1] < -tolerance_ms or interval[0] > tolerance_ms
            else "inconclusive"
        )
    )
    return {
        "offset_ms": (lo + hi) * 500,
        "interval_ms": interval,
        "tolerance_ms": tolerance_ms,
        "verdict": verdict,
        "sign": "reference minus client",
        "stratum": raw[1],
    }


def acquire(host):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(4)
        sock.connect((host, 123))
        peer = sock.getpeername()[0]
        start = time.monotonic_ns()
        sent = time.time_ns()
        sock.send(b"\x23" + bytes(39) + struct.pack("!Q", timestamp(sent)))
        raw = sock.recv(512)
        received = time.time_ns()
        elapsed = time.monotonic_ns() - start
    return {
        "peer": peer,
        "packet_hex": raw.hex(),
        "sent_ns": sent,
        "received_ns": received,
        "elapsed_ns": elapsed,
    }


def verify_clock_receipt(receipt: dict) -> dict:
    """Recompute the time comparison from the original public NTP packet and client timestamps."""
    raw = bytes.fromhex(receipt["packet_hex"])
    if sha256(raw).hexdigest() != receipt["packet_sha256"]:
        raise ValueError("Packet digest mismatch")
    return evaluate(
        raw,
        receipt["sent_ns"],
        receipt["received_ns"],
        receipt["elapsed_ns"],
        receipt["tolerance_ms"],
    )


def measure_reference_clock(
    round_id: str, provider: Literal["NIST", "PTB"] = "NIST", tolerance_ms: int = 100
) -> dict:
    """Measure this computer's clock against a lab's physical time reference. Reuse a round ID to retrieve its receipt."""
    if (
        not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", round_id)
        or provider not in LABS
        or not 1 <= tolerance_ms <= 60000
    ):
        raise ValueError("Invalid round, provider or tolerance")
    folder = Path(
        os.getenv("TOORUS_CLOCK_STATE", Path.home() / ".local/state/toorus/time")
    )
    folder.mkdir(parents=True, exist_ok=True)
    host, source = LABS[provider]
    with closing(sqlite3.connect(folder / "rounds.sqlite", timeout=7)) as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS rounds (id TEXT PRIMARY KEY, lab TEXT, tolerance INTEGER, started REAL, receipt TEXT)"
        )
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT lab,tolerance,receipt FROM rounds WHERE id=?", (round_id,)
        ).fetchone()
        if row:
            if row[:2] != (provider, tolerance_ms):
                raise ValueError("This round already has different terms")
            return (
                json.loads(row[2])
                if row[2]
                else {"status": "attempt_reserved", "round_id": round_id}
            )
        now = time.time()
        if db.execute(
            "SELECT 1 FROM rounds WHERE lab=? AND started>?", (provider, now - 10)
        ).fetchone():
            raise ValueError("Allow ten seconds between requests to the same lab")
        db.execute(
            "INSERT INTO rounds VALUES(?,?,?,?,NULL)",
            (round_id, provider, tolerance_ms, now),
        )
        db.commit()
        receipt = {
            "round_id": round_id,
            "provider": provider,
            "host": host,
            "source": source,
            "tolerance_ms": tolerance_ms,
        }
        try:
            receipt.update(acquire(host))
            raw = bytes.fromhex(receipt["packet_hex"])
            receipt.update(
                packet_sha256=sha256(raw).hexdigest(),
                received_utc=datetime.fromtimestamp(
                    receipt["received_ns"] / 1e9, timezone.utc
                ).isoformat(),
            )
            receipt.update(status="measured", result=verify_clock_receipt(receipt))
        except (OSError, ValueError) as exc:
            receipt.update(status="unavailable", reason=str(exc))
        db.execute(
            "UPDATE rounds SET receipt=? WHERE id=?", (json.dumps(receipt), round_id)
        )
        db.commit()
        return receipt
