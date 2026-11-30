"""One physical measurement per lot. All amounts are integer paper USD cents."""
import hashlib
import json
import math
import re
import sqlite3
import time
from contextlib import contextmanager
from statistics import mean

DDL = """
CREATE TABLE IF NOT EXISTS wallets(owner TEXT PRIMARY KEY, available INTEGER NOT NULL CHECK(available>=0));
CREATE TABLE IF NOT EXISTS lots(
 id TEXT PRIMARY KEY, lab TEXT NOT NULL, instrument TEXT NOT NULL,
 samples TEXT NOT NULL, blank TEXT NOT NULL, wavelength_nm INTEGER NOT NULL,
 method TEXT NOT NULL, max_u95 REAL NOT NULL, closes INTEGER NOT NULL,
 starts INTEGER NOT NULL, finishes INTEGER NOT NULL, reserve INTEGER NOT NULL,
 state TEXT NOT NULL DEFAULT 'open', selected_sample TEXT, price INTEGER, receipt TEXT);
CREATE TABLE IF NOT EXISTS bids(
 seq INTEGER PRIMARY KEY, lot TEXT REFERENCES lots(id), buyer TEXT NOT NULL,
 sample TEXT NOT NULL, cap INTEGER NOT NULL, threshold REAL NOT NULL, share INTEGER, held INTEGER NOT NULL DEFAULT 0, UNIQUE(lot,buyer));
"""


def word(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 240:
        raise ValueError("Expected a nonempty string of at most 240 characters")
    return value


def integer(value, minimum=0):
    if type(value) is not int or not minimum <= value < 2**63:
        raise ValueError("Invalid integer")
    return value


def number(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Expected a finite number")
    return float(value)


class Market:
    def __init__(self, path, clock=time.time):
        self.path = path
        self.clock = clock
        with self.transaction() as db:
            db.executescript(DDL)

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def lot(db, lot):
        row = db.execute("SELECT * FROM lots WHERE id=?", (lot,)).fetchone()
        if row is None:
            raise ValueError("Unknown lot")
        return row

    def grant(self, buyer, cents):
        """Open a test wallet once. The clearinghouse alone issues paper funds."""
        with self.transaction() as db:
            db.execute("INSERT INTO wallets VALUES(?,?)", ("buyer:" + word(buyer), integer(cents)))
        return self.wallet(buyer)

    def wallet(self, buyer):
        with self.transaction() as db:
            row = db.execute("SELECT available FROM wallets WHERE owner=?", ("buyer:" + buyer,)).fetchone()
            if row is None:
                raise ValueError("No paper wallet provisioned for this buyer")
            held = db.execute("SELECT COALESCE(SUM(held),0) FROM bids WHERE buyer=?", (buyer,)).fetchone()[0]
            return {"available_paper_cents": row[0], "held_paper_cents": held}

    @staticmethod
    def release(db, lot, keep_shares):
        for bid in db.execute("SELECT seq,buyer,held,share FROM bids WHERE lot=?", (lot,)).fetchall():
            keep = (bid["share"] or 0) if keep_shares else 0
            db.execute("UPDATE wallets SET available=available+? WHERE owner=?",
                       (bid["held"] - keep, "buyer:" + bid["buyer"]))
            db.execute("UPDATE bids SET held=? WHERE seq=?", (keep, bid["seq"]))

    def offer(self, *, lot, lab, instrument, samples, blank, wavelength_nm, method,
              max_u95, closes, starts, finishes, reserve_cents):
        if not isinstance(samples, list) or not samples or len(samples) > 64:
            raise ValueError("List between one and 64 samples already at the lab")
        approved = sorted({word(sample) for sample in samples})
        fields = [word(s) for s in (lot, lab, instrument)] + [json.dumps(approved), word(blank), word(method)]
        for timestamp in (closes, starts, finishes):
            integer(timestamp)
        if not self.clock() < closes <= starts < finishes:
            raise ValueError("Expected a future close followed by the run window")
        if not 400 <= integer(wavelength_nm) <= 700 or number(max_u95) <= 0 or blank in approved:
            raise ValueError("Offer needs visible wavelength, positive uncertainty and distinct blank")
        with self.transaction() as db:
            if db.execute("""SELECT 1 FROM lots WHERE lab=? AND instrument=? AND
                starts<? AND finishes>? AND state!='unsold'""", (lab, instrument, finishes, starts)).fetchone():
                raise ValueError("Instrument already offered for this time")
            db.execute("""INSERT INTO lots(id,lab,instrument,samples,blank,method,wavelength_nm,
                 max_u95,closes,starts,finishes,reserve) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                       (*fields, wavelength_nm, max_u95, closes, starts, finishes, integer(reserve_cents)))
        return {"lot": lot}

    def offers(self):
        with self.transaction() as db:
            rows = db.execute("""SELECT id,lab,instrument,samples,blank,
                wavelength_nm,method,max_u95,closes,starts,finishes,reserve AS reserve_cents
                FROM lots WHERE state='open' AND closes>? ORDER BY closes,id""", (self.clock(),))
            return [dict(r, samples=json.loads(r["samples"])) for r in rows]

    def bid(self, lot, buyer, sample, cap_cents, threshold_au):
        word(buyer)
        cap, threshold = integer(cap_cents), number(threshold_au)
        with self.transaction() as db:
            row = self.lot(db, lot)
            previous = db.execute("SELECT sample,cap,threshold FROM bids WHERE lot=? AND buyer=?",
                                  (lot, buyer)).fetchone()
            if previous:
                if tuple(previous) != (sample, cap, threshold):
                    raise ValueError("Existing sealed bid has different terms")
            else:
                if row["state"] != "open" or self.clock() >= row["closes"]:
                    raise ValueError("Bidding closed")
                if cap == 0 or sample not in json.loads(row["samples"]):
                    raise ValueError("Choose a stocked sample and a positive pledge")
                pooled = db.execute("SELECT COALESCE(SUM(cap),0) FROM bids WHERE lot=? AND sample=?",
                                    (lot, sample)).fetchone()[0]
                integer(pooled + cap)
                debit = db.execute("UPDATE wallets SET available=available-? WHERE owner=? AND available>=?",
                                   (cap, "buyer:" + buyer, cap))
                if debit.rowcount != 1:
                    raise ValueError("Insufficient available paper funds")
                db.execute("INSERT INTO bids(lot,buyer,sample,cap,threshold,held) VALUES(?,?,?,?,?,?)",
                           (lot, buyer, sample, cap, threshold, cap))
        return {"lot": lot, "status": "bid recorded", "currency": "paper USD cents"}

    def clear(self, lot):
        with self.transaction() as db:
            row = self.lot(db, lot)
            if self.clock() < row["closes"]:
                raise ValueError("Bidding still open")
            if row["state"] == "open":
                groups = {}
                for bid in db.execute("SELECT * FROM bids WHERE lot=? ORDER BY seq", (lot,)):
                    groups.setdefault(bid["sample"], []).append(bid)
                # Stable sort makes the earliest pledge break equal group totals.
                totals = {s: sum(b["cap"] for b in bids) for s, bids in groups.items()}
                ranked = sorted(groups, key=totals.get, reverse=True)
                if ranked and totals[ranked[0]] >= row["reserve"] and self.clock() <= row["starts"]:
                    sample = ranked[0]
                    price = max(row["reserve"], totals[ranked[1]] if len(ranked) > 1 else 0)
                    bids = groups[sample]
                    parts = [divmod(price * b["cap"], totals[sample]) for b in bids]
                    shares = [quotient for quotient, remainder in parts]
                    by_remainder = sorted(range(len(bids)), key=lambda i: -parts[i][1])
                    for i in by_remainder[:price-sum(shares)]:
                        shares[i] += 1
                    for bid, share in zip(bids, shares):
                        db.execute("UPDATE bids SET share=? WHERE seq=?", (share, bid["seq"]))
                    db.execute("UPDATE lots SET state='awarded',selected_sample=?,price=? WHERE id=?",
                               (sample, price, lot))
                else:
                    db.execute("UPDATE lots SET state='unsold' WHERE id=?", (lot,))
                self.release(db, lot, keep_shares=True)
            row = self.lot(db, lot)
            return {"lot": lot, "state": row["state"], "price_cents": row["price"],
                    "settlement": "paper only"}

    def expire(self, lot):
        """Release holds if the supplier misses the reporting deadline (24h after the slot)."""
        with self.transaction() as db:
            row = self.lot(db, lot)
            if self.clock() <= row["finishes"] + 86400:
                raise ValueError("Reporting deadline has not passed")
            if row["state"] in ("open", "awarded"):
                self.release(db, lot, keep_shares=False)
                db.execute("UPDATE lots SET state='expired' WHERE id=?", (lot,))
            return {"state": self.lot(db, lot)["state"]}

    def order(self, lot, buyer):
        with self.transaction() as db:
            row = self.lot(db, lot)
            bid = db.execute("SELECT sample,share,threshold FROM bids WHERE lot=? AND buyer=?", (lot, buyer)).fetchone()
            if not bid:
                raise ValueError("No bid for this identity")
            state = row["state"] if row["state"] == "open" or bid["share"] is not None else "unfilled"
            receipt = json.loads(row["receipt"]) if bid["share"] is not None and row["receipt"] else None
            decision = None
            if receipt:
                lower = receipt["mean_au"] - receipt["u95_au"]
                upper = receipt["mean_au"] + receipt["u95_au"]
                decision = "inconclusive"
                if receipt["u95_au"] <= row["max_u95"]:
                    if lower > bid["threshold"]:
                        decision = "supported"
                    elif upper <= bid["threshold"]:
                        decision = "contradicted"
            return {"lot": lot, "state": state, "threshold_au": bid["threshold"], "decision": decision,
                    "allocated_paper_cents": bid["share"],
                    "settled_paper_cents": (bid["share"] if receipt and receipt["quality_met"] else 0),
                    "receipt": receipt}

    def report(self, lot, *, run_id, calibration, readings_au, u95_au, provenance, acquisition=None):
        word(run_id)
        word(calibration)
        if provenance not in ("fixture", "instrument"):
            raise ValueError("Set provenance to fixture or instrument")
        if not isinstance(readings_au, list) or len(readings_au) != 3:
            raise ValueError("Expected three independently recorded blank-corrected absorbances")
        readings = [number(x) for x in readings_au]
        u = number(u95_au)
        if u <= 0:
            raise ValueError("Supply positive expanded uncertainty for the mean")
        with self.transaction() as db:
            row = self.lot(db, lot)
            if row["state"] not in ("awarded", "reported"):
                raise ValueError("No awarded order")
            if self.clock() < row["starts"]:
                raise ValueError("Run window has not started")
            if provenance == "instrument":
                if not isinstance(acquisition, dict):
                    raise ValueError("A physical report requires supplier acquisition metadata")
                for key in ("instrument", "blank", "method", "wavelength_nm"):
                    if acquisition.get(key) != row[key]:
                        raise ValueError(f"Acquisition mismatch: {key}")
                if acquisition.get("sample") != row["selected_sample"]:
                    raise ValueError("Acquisition has a different sample")
                if not re.fullmatch(r"[0-9a-f]{64}", str(acquisition.get("raw_sha256"))) or not (
                        isinstance(acquisition.get("raw_uri"), str) and acquisition["raw_uri"].startswith("https://")):
                    raise ValueError("Supply the HTTPS raw artifact URI and SHA-256")
                if not row["starts"] <= integer(acquisition.get("measured_at")) <= min(row["finishes"], self.clock()):
                    raise ValueError("Acquisition time outside the run window")
            if not row["receipt"] and self.clock() > row["finishes"] + 86400:
                raise ValueError("Reporting deadline passed; expire the order to refund holds")
            value = mean(readings)
            record = {"lot": lot, "lab": row["lab"], "instrument": row["instrument"],
                      "method": row["method"], "sample": row["selected_sample"], "blank": row["blank"],
                      "wavelength_nm": row["wavelength_nm"], "max_u95_au": row["max_u95"],
                      "run_id": run_id, "calibration": calibration, "readings_au": readings,
                      "mean_au": value, "quality_met": u <= row["max_u95"], "u95_au": u, "provenance": provenance, "acquisition": acquisition}
            payload = json.dumps(record, sort_keys=True, allow_nan=False).encode()
            record["sha256"] = hashlib.sha256(payload).hexdigest()
            if row["receipt"] and json.loads(row["receipt"]) != record:
                raise ValueError("An immutable receipt already exists")
            if not row["receipt"]:
                if record["quality_met"]:
                    db.execute("INSERT INTO wallets VALUES(?,?) ON CONFLICT(owner) DO UPDATE SET available=available+excluded.available",
                               ("lab:" + row["lab"], row["price"]))
                    db.execute("UPDATE bids SET held=0 WHERE lot=?", (lot,))
                else:
                    self.release(db, lot, keep_shares=False)
            db.execute("UPDATE lots SET state='reported',receipt=? WHERE id=?", (json.dumps(record), lot))
            return record
