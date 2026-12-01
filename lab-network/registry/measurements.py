"""Search dated provider service descriptions and beamline capabilities offline."""
import json
from functools import lru_cache
from pathlib import Path
from typing import Literal


@lru_cache(maxsize=1)
def _directory():
    return json.loads(Path(__file__).with_name("measurements.json").read_text())


def _subtotal(price):
    if price is None:
        return None
    extra = price["additional_mandatory_fee"]
    return round(price["low"] + (extra["amount"] if extra else 0), 2)


@lru_cache(maxsize=1)
def _search_index():
    doc = _directory()
    index = []
    for item in doc["measurements"]:
        terms = [item["id"], item["name"], doc["providers"][item["provider"]]["name"],
                 *item["fields"], *item.get("access", [])]
        index.append((" ".join(terms).casefold(), item))
    return index


def search_measurements(query: str = "", currency: str = "", unit: str = "",
                        cheapest_first: bool = False, offset: int = 0, limit: int = 15,
                        view: Literal["full", "prices"] = "full") -> dict:
    """Search physical services. For a compact indicative price table use view=prices, currency and unit. One unit per order."""
    if offset < 0 or not 1 <= limit <= 100:
        raise ValueError("Use offset >= 0 and a limit from 1 to 100")
    currency, unit = currency.strip().upper(), unit.strip().lower()
    if view not in {"full", "prices"}:
        raise ValueError("Unknown measurement view")
    if (cheapest_first or view == "prices") and not (currency and unit):
        raise ValueError("Price comparison requires a currency and billing unit")
    doc = _directory()
    matches = []
    words = query.casefold().split()
    for corpus, item in _search_index():
        price = item["price"]
        if currency and (price is None or price["currency"] != currency):
            continue
        if unit and (price is None or price["unit"] != unit):
            continue
        if not all(word in corpus for word in words):
            continue
        matches.append(dict(item, listed_low_with_disclosed_fees=_subtotal(price)))
    if cheapest_first:
        matches.sort(key=lambda item: (item["listed_low_with_disclosed_fees"], item["id"]))
    page = matches[offset:offset + limit]
    if view == "prices":
        return dict(reviewed_on=doc["reviewed_on"], booking=doc["booking"], count=len(matches),
                    offset=offset, currency=currency, unit=unit,
                    basis="One unit, disclosed mandatory fees included. Check freight, eligibility and scope.",
                    columns=["service_id", "indicative_low", "tax"],
                    rows=[[r["id"], r["listed_low_with_disclosed_fees"], r["price"]["tax"]] for r in page])
    return dict(reviewed_on=doc["reviewed_on"], booking=doc["booking"], count=len(matches),
                offset=offset, measurements=page,
                providers={row["provider"]: doc["providers"][row["provider"]] for row in page},
                pricing_basis="One billed unit in one order, including disclosed mandatory fees. "
                              "Check eligibility, tax, freight, preparation and scope with the provider. "
                              "A missing fee is unknown. Prices are indicative and availability is unverified.")
