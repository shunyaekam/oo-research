"""One-slot sealed-bid auction with consented pooling and exact micro-USD allocation."""

from .config import EngineError, canonical, digest, integer, string
from .db import now, one, uid, unpack
from .ledger import Ledger
from .orders import _deliverables, _event
from .safety import SafetyGate


def split_price(price, caps):
    """Return shares in committed arrival order, including the tie break on remainders."""
    if not caps:
        raise EngineError(422, "invalid_split")
    total = sum(integer(x, "cap", 1) for x in caps)
    integer(price, "price", 0, total)
    parts = [divmod(price * x, total) for x in caps]
    charges = [q for q, _ in parts]
    for i in sorted(range(len(parts)), key=lambda i: -parts[i][1])[
        : price - sum(charges)
    ]:
        charges[i] += 1
    return charges


class Market:
    def __init__(self, db):
        self.db = db
        self.ledger = Ledger(db)

    def create_slot(
        self,
        supplier_id,
        reserve_micro,
        closes_at,
        method,
        allow_pooling=False,
        sample_constraints=None,
        rights=None,
        start_at=None,
        end_at=None,
        sample_policy="digital",
        deliverables=None,
    ):
        integer(reserve_micro, "reserve_micro")
        integer(closes_at, "closes_at", now() + 1)
        if start_at is not None or end_at is not None:
            integer(start_at, "start_at", closes_at)
            integer(end_at, "end_at", start_at + 1)
        if type(allow_pooling) is not bool or sample_policy not in {
            "digital",
            "stocked",
            "buyer_supplied",
            "supplier_sourced",
        }:
            raise EngineError(422, "invalid_slot")
        deliverables = deliverables or {"format": "json"}
        _deliverables(deliverables)
        terms = {
            "method": string(method, "method"),
            "allow_pooling": allow_pooling,
            "sample_constraints": sample_constraints or {},
            "rights": rights or {},
            "start_at": start_at,
            "end_at": end_at,
            "sample_policy": sample_policy,
            "deliverables": deliverables,
        }
        with self.db.transaction() as c:
            sid = uid("slot")
            c.execute(
                "INSERT INTO slots VALUES(?,?,?,?,?,NULL)",
                (sid, supplier_id, reserve_micro, closes_at, canonical(terms)),
            )
            return unpack(one(c, "SELECT * FROM slots WHERE slot_id=?", (sid,)))

    def list_slots(self):
        with self.db.read() as c:
            return [
                unpack(r)
                for r in c.execute(
                    "SELECT slot_id,supplier_id,reserve_micro,closes_at,terms_json FROM slots WHERE receipt_json IS NULL AND closes_at>? ORDER BY closes_at,slot_id",
                    (now(),),
                )
            ]

    def place_bid(
        self,
        org_id,
        slot_id,
        cap_micro,
        pool_key=None,
        allow_sharing=False,
        requirements=None,
        token_id=None,
    ):
        integer(cap_micro, "cap_micro", 1)
        if type(allow_sharing) is not bool or (
            requirements is not None and not isinstance(requirements, dict)
        ):
            raise EngineError(422, "invalid_bid")
        with self.db.read() as c:
            slot = unpack(one(c, "SELECT * FROM slots WHERE slot_id=?", (slot_id,)))
        SafetyGate(self.db).require(
            org_id, {"slot": slot["terms"], "requirements": requirements}
        )
        terms = slot["terms"]
        requirements = requirements or {}
        for k in (
            "method",
            "rights",
            "sample_constraints",
            "start_at",
            "end_at",
            "deliverables",
            "sample_policy",
        ):
            if k in requirements and requirements[k] != terms[k]:
                raise EngineError(422, "incompatible_slot", field=k)
        bid = uid("bid")
        group = bid
        if pool_key is not None:
            if terms["sample_policy"] == "buyer_supplied" and not requirements.get(
                "specimen_id"
            ):
                raise EngineError(422, "pooled_specimen_id_required")
            if not allow_sharing or not terms["allow_pooling"]:
                raise EngineError(422, "pooling_consent_required")
            group = digest([string(pool_key, "pool_key", 200), requirements, terms])
        with self.db.transaction() as c:
            state = one(
                c,
                "SELECT receipt_json,closes_at FROM slots WHERE slot_id=?",
                (slot_id,),
            )
            if state["receipt_json"] or state["closes_at"] <= now():
                raise EngineError(409, "slot_closed")
            if c.execute(
                "SELECT 1 FROM slot_bids WHERE org_id=? AND slot_id=?",
                (org_id, slot_id),
            ).fetchone():
                raise EngineError(409, "bid_already_committed")
            self.ledger.reserve_hold(org_id, cap_micro, bid, token_id, "place_bid")
            c.execute(
                "INSERT INTO slot_bids VALUES(?,?,?,?,?)",
                (bid, slot_id, org_id, cap_micro, group),
            )
            return {"bid_id": bid, "slot_id": slot_id, "held_micro": cap_micro}

    def clear_slot(self, supplier_id, slot_id):
        with self.db.transaction() as c:
            slot = unpack(
                one(
                    c,
                    "SELECT * FROM slots WHERE slot_id=? AND supplier_id=?",
                    (slot_id, supplier_id),
                )
            )
            if slot["receipt"] is not None:
                return slot["receipt"]
            if now() < slot["closes_at"]:
                raise EngineError(409, "bidding_still_open")
            bids = list(
                c.execute(
                    "SELECT * FROM slot_bids WHERE slot_id=? ORDER BY rowid", (slot_id,)
                )
            )
            groups = {}
            for bid in bids:
                groups.setdefault(bid["group_key"], []).append(bid)
            ranked = sorted(
                groups.values(), key=lambda group: -sum(b["cap_micro"] for b in group)
            )
            winners = []
            price = 0
            runner = sum(b["cap_micro"] for b in ranked[1]) if len(ranked) > 1 else 0
            expired = (
                slot["terms"]["end_at"] is not None and now() >= slot["terms"]["end_at"]
            )
            if (
                not expired
                and ranked
                and sum(b["cap_micro"] for b in ranked[0]) >= slot["reserve_micro"]
            ):
                winners = ranked[0]
                price = max(slot["reserve_micro"], runner)
            shares = (
                split_price(price, [b["cap_micro"] for b in winners]) if winners else []
            )
            charges = dict(zip((b["bid_id"] for b in winners), shares))
            receipt = {
                "slot_id": slot_id,
                "state": "expired"
                if expired
                else ("allocated" if winners else "unfilled"),
                "clearing_micro": price,
                "runner_up_group_bid_micro": runner,
                "allocations": [],
            }
            for b in bids:
                bid, org = b["bid_id"], b["org_id"]
                if bid not in charges:
                    self.ledger.release_hold(org, bid)
                    continue
                charge = charges[bid]
                self.ledger.settle_hold(org, bid, charge)
                oid = uid("ord")
                c.execute(
                    "INSERT INTO orders VALUES(?,?,?,NULL,NULL,?,?,?,?,?,'dispatching',NULL,?)",
                    (
                        oid,
                        org,
                        supplier_id,
                        slot_id,
                        bid,
                        charge,
                        charge,
                        canonical(slot["terms"]),
                        now(),
                    ),
                )
                _event(
                    c,
                    oid,
                    "dispatching",
                    {"slot_id": slot_id, "bid_id": bid, "clearing_micro": charge},
                )
                receipt["allocations"].append(
                    {"bid_id": bid, "order_id": oid, "charged_micro": charge}
                )
            c.execute(
                "UPDATE slots SET receipt_json=? WHERE slot_id=?",
                (canonical(receipt), slot_id),
            )
            return receipt
