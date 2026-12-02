"""Select a measurement that can separate two declared predictions."""

from hashlib import sha256
import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


Text = Annotated[str, Field(min_length=1, max_length=600)]
Number = Annotated[float, Field(allow_inf_nan=False)]
Amount = Annotated[int, Field(ge=0, le=10**12, strict=True)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Interval(Record):
    low: Number
    high: Number

    @model_validator(mode="after")
    def ordered(self):
        if self.low > self.high:
            raise ValueError("A lower bound cannot exceed an upper bound")
        return self


class TestOption(Record):
    name: Text
    source: Text
    kind: Literal["archive", "live_instrument", "new_lab_test"]
    measurement: Text
    unit: Text
    # Ranges for the reported measurement, including anticipated noise.
    under_a: Interval
    under_b: Interval
    confirmed_requirements: list[Text]
    access: Literal["available", "needs_confirmation"]
    price_minor: Amount | None
    days: Amount | None


class Decision(Record):
    question: Text
    hypothesis_a: Text
    hypothesis_b: Text
    action_if_a: Text
    action_if_b: Text
    requirements: Annotated[list[Text], Field(min_length=1, max_length=60)]
    currency: Annotated[str, Field(pattern="^[A-Z]{3}$")]
    budget_minor: Amount
    deadline_days: Amount
    options: Annotated[list[TestOption], Field(min_length=1, max_length=100)]

    @model_validator(mode="after")
    def distinct(self):
        if (
            self.hypothesis_a == self.hypothesis_b
            or self.action_if_a == self.action_if_b
        ):
            raise ValueError("Supply distinct hypotheses and distinct decisions")
        if len({opt.name for opt in self.options}) != len(self.options):
            raise ValueError("Each option needs a distinct name")
        return self


def plan_id(decision):
    encoded = json.dumps(
        decision.model_dump(), sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    return sha256(encoded.encode()).hexdigest()


def choose_measurement(decision: Decision) -> dict:
    """Find the lowest quoted total price, then shortest time, among supplied tests whose predicted ranges do not touch. Include sampling and instrument uncertainty in the ranges. Use null for unknown all-in prices or times. All prices use the given currency's minor unit. This plan makes no purchase."""
    rows = []
    for option in decision.options:
        separates = (
            option.under_a.high < option.under_b.low
            or option.under_b.high < option.under_a.low
        )
        missing = sorted(
            set(decision.requirements) - set(option.confirmed_requirements)
        )
        reasons = []
        if not separates:
            reasons.append("prediction_ranges_overlap")
        if missing:
            reasons.append("missing_evidence_requirements")
        if option.access != "available":
            reasons.append("access_unconfirmed")
        if option.price_minor is None:
            reasons.append("all_in_price_unknown")
        elif option.price_minor > decision.budget_minor:
            reasons.append("over_budget")
        if option.days is None:
            reasons.append("turnaround_unknown")
        elif option.days > decision.deadline_days:
            reasons.append("past_deadline")
        rows.append(
            dict(
                name=option.name,
                reasons=reasons,
                missing=missing,
                price_minor=option.price_minor,
                days=option.days,
                source=option.source,
            )
        )
    feasible = [row for row in rows if not row["reasons"]]
    best = (
        min(feasible, key=lambda row: (row["price_minor"], row["days"], row["name"]))
        if feasible
        else None
    )
    return {
        "state": "test_selected" if best else "no_qualifying_test",
        "plan_id": plan_id(decision),
        "selected": best["name"] if best else None,
        "currency": decision.currency,
        "options": rows,
        "spent_minor": 0,
    }


def interpret_measurement(
    decision: Decision,
    expected_plan_id: str,
    option_name: str,
    observed: Interval,
    unit: str,
    evidence: Text,
    observed_requirements: list[Text],
) -> dict:
    """Compare an observation interval to the original two predictions. Supply its evidence reference and documented conditions. This checks consistency with declared ranges, not authenticity or statistical confidence."""
    if plan_id(decision) != expected_plan_id:
        raise ValueError("The supplied decision differs from the saved plan")
    option = next((o for o in decision.options if o.name == option_name), None)
    if option is None:
        raise ValueError("Unknown measurement option")
    if unit != option.unit:
        raise ValueError("Observation unit differs from the planned unit")
    missing = sorted(set(decision.requirements) - set(observed_requirements))

    def matches(predicted):
        return observed.low <= predicted.high and observed.high >= predicted.low

    compatible = [
        label
        for label, interval in (("a", option.under_a), ("b", option.under_b))
        if matches(interval)
    ]
    state = (
        "missing_evidence_requirements"
        if missing
        else {
            (): "outside_both_predictions",
            ("a",): "consistent_only_with_a",
            ("b",): "consistent_only_with_b",
            ("a", "b"): "inconclusive",
        }[tuple(compatible)]
    )
    # A sole overlap can extend outside both hypotheses. Acting requires the
    # entire reported interval to lie within the one compatible prediction.
    if state in ("consistent_only_with_a", "consistent_only_with_b"):
        prediction = (
            option.under_a if state == "consistent_only_with_a" else option.under_b
        )
        if observed.low < prediction.low or observed.high > prediction.high:
            state = "inconclusive"
    return {
        "state": state,
        "plan_id": expected_plan_id,
        "option": option_name,
        "observed": observed.model_dump(),
        "unit": unit,
        "missing": missing,
        "evidence": evidence,
        "next_action": {
            "consistent_only_with_a": decision.action_if_a,
            "consistent_only_with_b": decision.action_if_b,
        }.get(state),
    }
