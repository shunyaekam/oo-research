"""Evaluate supplier-provided terms for a specific fresh-specimen request."""

from datetime import datetime, timezone
from typing import Annotated

from field_checks import check
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, HttpUrl


class SupplierQuote(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    supplier: Annotated[str, Field(min_length=1, max_length=200)]
    source: HttpUrl
    request_id: str
    currency: str | None = None
    total_delivered_minor: Annotated[int, Field(ge=0, strict=True)] | None = None
    binding_total: bool = False
    supplier_sources_specimen: bool = False
    confirms_request_requirements: bool = False
    deliverables: list[str] = Field(default_factory=list, max_length=100)
    valid_until: AwareDatetime | None = None
    delivery_by: AwareDatetime | None = None


def compare_specimen_quotes(question: dict, quotes: list[SupplierQuote]) -> dict:
    """Rank supplied written lab offers against the original budget, specimen and data requirements. All amounts use currency minor units. This evaluates supplied terms and places no order."""
    if not 1 <= len(quotes) <= 100:
        raise ValueError("Use 1 to 100 supplier offers")
    result = check(question)
    packet = result.get("quote_request", {})
    budget = packet.get("budget")
    if not budget:
        raise ValueError("Supply a supported new_experiment question with a budget")
    now = datetime.now(timezone.utc)
    deadline = packet.get("delivery_deadline")
    rows = []
    for index, offer in enumerate(quotes):
        reasons = []
        if offer.request_id != packet["request_id"]:
            reasons.append("request differs")
        if offer.currency != budget["currency"]:
            reasons.append("currency differs or is unknown")
        if not offer.binding_total or offer.total_delivered_minor is None:
            reasons.append("firm delivered price missing")
        elif offer.total_delivered_minor > budget["maximum_minor"]:
            reasons.append("over budget")
        if not offer.supplier_sources_specimen:
            reasons.append("supplier specimen sourcing unconfirmed")
        if not offer.confirms_request_requirements:
            reasons.append("measurement requirements unconfirmed")
        if offer.valid_until is None or offer.valid_until <= now:
            reasons.append("quote expiry missing or passed")
        if offer.delivery_by is None or offer.delivery_by <= now:
            reasons.append("future delivery date missing")
        elif deadline and offer.delivery_by > datetime.fromisoformat(deadline):
            reasons.append("delivery too late")
        missing = sorted(set(packet["deliverables"]) - set(offer.deliverables))
        if missing:
            reasons.append("missing deliverables")
        rows.append(
            {
                "input_index": index,
                "supplier": offer.supplier,
                "source": str(offer.source),
                "total_delivered_minor": offer.total_delivered_minor,
                "eligible": not reasons,
                "reasons": reasons,
                "missing_deliverables": missing,
            }
        )
    eligible = sorted(
        (r for r in rows if r["eligible"]),
        key=lambda r: (r["total_delivered_minor"], r["input_index"]),
    )
    return {
        "request_id": packet["request_id"],
        "budget": budget,
        "evaluated_at": now.isoformat(),
        "state": "eligible_quote" if eligible else "awaiting_eligible_quote",
        "selected": eligible[0] if eligible else None,
        "offers": rows,
        "basis": "Supplier terms supplied by caller. Authenticity requires the original correspondence.",
        "spent_minor": 0,
    }


class QuoteGroup(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: dict
    quotes: list[SupplierQuote] = Field(default_factory=list, max_length=100)


def allocate_lab_budget(
    currency: Annotated[str, Field(pattern="^[A-Z]{3}$")],
    maximum_minor: Annotated[int, Field(ge=0, strict=True)],
    requests: list[QuoteGroup],
) -> dict:
    """Fit the largest number of distinct, equally weighted specimen tests within one shared cap. Supply independent written offers with no package discounts or shared capacity constraints. Returns a plan and places no orders."""
    if not 1 <= len(requests) <= 100:
        raise ValueError("Use 1 to 100 requests")
    chosen = []
    waiting = []
    seen = set()
    for index, group in enumerate(requests):
        packet = check(group.question).get("quote_request", {})
        if not packet.get("budget"):
            waiting.append(
                {"input_index": index, "reason": "missing budgeted specimen request"}
            )
            continue
        request_id = packet["request_id"]
        if request_id in seen:
            raise ValueError("Group all offers for the same request together")
        seen.add(request_id)
        base = {"input_index": index, "request_id": request_id}
        if packet["budget"]["currency"] != currency:
            waiting.append({**base, "reason": "currency differs"})
            continue
        offer = (
            compare_specimen_quotes(group.question, group.quotes)["selected"]
            if group.quotes
            else None
        )
        if offer is None:
            waiting.append({**base, "reason": "no eligible written quote"})
        else:
            chosen.append({**base, "offer": offer})
    remaining = maximum_minor
    selected = []
    for row in sorted(
        chosen, key=lambda r: (r["offer"]["total_delivered_minor"], r["request_id"])
    ):
        cost = row["offer"]["total_delivered_minor"]
        if cost <= remaining:
            remaining -= cost
            selected.append(row)
        else:
            waiting.append({**row, "reason": "shared budget exhausted"})
    return {
        "currency": currency,
        "maximum_minor": maximum_minor,
        "planned_minor": maximum_minor - remaining,
        "unallocated_minor": remaining,
        "spent_minor": 0,
        "selected": selected,
        "waiting": waiting,
        "objective": "Most distinct equally weighted requests under independent offers and one shared cap.",
    }
