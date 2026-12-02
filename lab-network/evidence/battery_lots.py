"""Recheck published cell lifetimes and prepare a lot-transfer test."""

import csv
from hashlib import sha256
import io
import json
from math import ceil, sqrt
from pathlib import Path
from statistics import NormalDist, mean, variance

import httpx
from decision_test import Decision, choose_measurement

SOURCE = (
    "https://raw.githubusercontent.com/chueh-ermon/battery-fast-charging-optimization/"
    "0068fd0136bcd65884f5cd94b2b967c1ba73a668/figures/SI/validation_plots/final_results.csv"
)
DIGEST = "4656ab11497c2bef9cfe9d35fc9824df645738cda02e95c054293e5eafc87ad5"


async def battery_lot_test() -> dict:
    """Replay archived lifetimes for two ten-minute fast-charge schedules. Identify evidence needed for a new manufacturing lot and prepare an unsent lab request. No input or account needed."""
    data = json.loads(Path(__file__).with_name("battery-decision.json").read_bytes())
    decision = Decision.model_validate(data["decision"])
    plan = choose_measurement(decision)
    quote = {
        "status": "draft",
        "sources": [
            opt.source for opt in decision.options if opt.kind == "new_lab_test"
        ],
        "request": "Can you source cells with documented manufacturing lot and production date, "
        "and run the two named schedules on randomized cells from the same new lot? "
        "Confirm cell equivalence, test settings and end-of-life definition against the source paper. "
        "Quote per-cell and setup costs, earliest start and time to completion. "
        "Include temperature, capacity traces, calibration, lot ID, schedule and failed or censored runs per cell.",
        "paper": "https://doi.org/10.1038/s41586-020-1994-5",
        "schedules_C1_C2_C3": [[5.2, 5.2, 4.8], [4.8, 5.2, 5.2]],
        "before_booking": "Verify manufacturer limits, choose sample size from variance and the target effect, "
        "freeze the analysis and agree an all-in quote.",
    }
    replay = {"source": SOURCE, "expected_sha256": DIGEST}
    try:
        async with httpx.AsyncClient(timeout=12, follow_redirects=True) as client:
            response = await client.get(SOURCE)
            response.raise_for_status()
    except httpx.HTTPError as exc:
        replay.update(state="unavailable", reason=type(exc).__name__)
    else:
        digest = sha256(response.content).hexdigest()
        if digest != DIGEST:
            replay.update(state="source_changed", received_sha256=digest)
        else:
            rows = list(
                csv.DictReader(io.StringIO(response.content.decode("utf-8-sig")))
            )
            cells = {
                tuple(float(r[key]) for key in ("C1", "C2", "C3")): [
                    int(r[key]) for key in ("P3", "P4", "P5")
                ]
                for r in rows
            }
            first, second = (cells[tuple(k)] for k in quote["schedules_C1_C2_C3"])
            pooled_variance = (variance(first) + variance(second)) / 2
            target_cycles = 0.10 * mean(second)
            gaussian = NormalDist()
            z_sum = gaussian.inv_cdf(0.975) + gaussian.inv_cdf(0.80)
            per_arm = ceil(2 * pooled_variance * z_sum**2 / target_cycles**2)
            quote["indicative_design"] = {
                "cells_per_schedule": per_arm,
                "schedules": 2,
                "target_difference_cycles": target_cycles,
                "pooled_sd_cycles": sqrt(pooled_variance),
                "two_sided_alpha": 0.05,
                "power": 0.80,
                "assumptions": "Normal approximation for a two-arm mean difference within one new lot. "
                "Variance estimated from six cells. Assumes independent, fully observed cells, equal variance "
                "and no dropout. This sizes a test of zero difference at a true 10% effect. "
                "Generalizing across manufacturing lots requires separate lots.",
            }
            replay.update(
                state="replayed",
                sha256=digest,
                columns=["P3", "P4", "P5"],
                cycles=[first, second],
                means=[mean(first), mean(second)],
                percent_difference=100 * (mean(first) / mean(second) - 1),
                scope="Descriptive comparison of the six archived cells. Manufacturing lots are unidentified.",
            )
    return {
        "archive": replay,
        "plan": plan,
        "quote_request": quote,
        "scope": "The two prediction ranges are illustrative decision scenarios. Their coverage on future lots has not been calibrated.",
        "decision": decision.model_dump(),
    }
