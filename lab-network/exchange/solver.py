"""Small public solver interface. Domain operations keep their existing input validation."""

from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import os
from pathlib import Path
from typing import Literal
import re
from urllib.parse import urlencode

import httpx
from mcp.server.fastmcp import FastMCP
from agent import server as operations
from supplier_access import live_material_offer, scientist_material_suppliers
from seismic import seismic_observation, seismic_registry


BASE = "https://research.shunyaekam.com/toorus/"
START = {
    "toorus": BASE,
    "default": BASE + "routes/observations.json",
    "purpose": "Return the requested observation to the calling agent. A problem ID is optional.",
    "providers": "provider_coverage",
    "data_search": {"action": "search_data_networks", "args": {"query": "temperature"}},
    "topics": "search_research_topics",
    "weather_stations": {"action": "list_data_sources", "args": {"network": "ghcn", "query": "New York"}},
    "dataset_repositories": {"action": "list_data_sources", "args": {"network": "datacite"}},
    "country_statistics": "search_indicators",
    "field_coverage": "science_field_coverage",
    "pricing": BASE + "routes/payment.json",
    "research_services": "list_research_services",
    "public_station_read": "read_free_research",
    "source_list": "list_data_sources",
    "compare_lab_quotes": "compare_specimen_quotes",
    "shared_lab_budget": "allocate_lab_budget",
    "find_problem": {"action": "measurement_problem", "args": {"operation": "list"}},
    "active_experiment": BASE + "routes/quantum-check.json",
    "start_test": {
        "action": "physical_check",
        "args": {"round_id": "choose-a-stable-ID-for-this-round", "step": "start"},
    },
    "question_list": {"action": "check_questions", "example": BASE + "experiments/cross-field/questions.json"},
    "live_instrument": "latest_water_level",
    "tasks": {
        "public telescope frames": "lco_public_frames",
        "supplier read schemas and calls": "upstream_read",
        "existing evidence": "find_evidence",
        "test fast charging on a new lot": "battery_lot_test",
        "choose a test between two predictions": "choose_measurement",
        "interpret a returned measurement": "interpret_measurement",
        "test a chart question against paper data": "check_paper_measurement",
        "read a published materials curve": "starrydata_curves",
        "read a thin-film instrument measurement": "htem_sample",
        "materials reference": "search_reference_structures",
        "fresh specimen": "plan_material_measurement",
        "image operator-held material": "list_stocked_optics",
        "find physical material": "search_specimens",
        "compare this clock with a lab": "measure_reference_clock",
        "lab prices": "search_measurements",
        "prior quantum run": "replay_reference_quantum",
    },
    "discover": "Use list for operation names; describe with {name} for one input schema.",
}
compact = FastMCP("toorus", website_url=BASE)


operations.tool()(seismic_observation)
operations.tool()(live_material_offer)
operations.tool()(scientist_material_suppliers)


@operations.tool()
def provider_coverage() -> dict:
    """List supplier access routes and every materials federation provider, including current blockers."""
    from measurement_plan import optimade_registry

    coverage = json.loads(
        (
            Path(__file__).resolve().parents[1] / "registry" / "provider-access.json"
        ).read_bytes()
    )
    from data_networks import list_data_sources
    from research_index import indicators, topics

    network_counts = list_data_sources(limit=1)
    topics_data, topic_rows = topics()
    bank_data, series = indicators()
    return {
        **coverage,
        "public_data_sources": {
            "as_of": network_counts["roster_as_of"],
            "audit_by_network": network_counts["audit_by_network"],
            "by_network": network_counts["by_network"],
            "units": {"cmr": "provider namespaces", "dataone": "member nodes",
                      "dataverse": "installations", "gbif": "publisher IDs",
                      "ghcn": "weather stations", "datacite": "repository accounts"},
            "search": "search_data_networks", "list": "list_data_sources",
        },
        "research_topics": {
            "as_of": topics_data["as_of"], "topics": len(topic_rows),
            "with_dataset_records": sum(r["datasets"] > 0 for r in topic_rows.values()),
            "primary_topic_dataset_records": sum(r["datasets"] for r in topic_rows.values()),
            "search": "search_research_topics",
        },
        "country_statistics": {
            "as_of": bank_data["as_of"], "series": len(series),
            "economies_with_values": bank_data["economies_with_values"],
            "reported_values": sum(r["values"] for r in series.values()),
            "search": "search_indicators",
        },
        "seismic_data_centers": {
            k: list(v["repositories"]) for k, v in seismic_registry()["centers"].items()
        },
        "materials_federation": [
            {"id": p["id"], "status": p["status"], "databases": len(p["databases"])}
            for p in optimade_registry()["providers"]
        ],
    }


@operations.tool()
def measurement_problem(
    operation: Literal["list", "describe", "solve", "verify"] = "list",
    problem: str = "",
    submission: dict | None = None,
) -> dict:
    """Find measurement-required science problems, produce a witness or independently verify one against instrument data."""
    from toorus.measured_problem import handle

    return handle(operation, problem, submission)


@operations.tool()
def physical_check(
    round_id: str,
    step: Literal["start", "plan", "score", "receipt"] = "start",
    station: str | None = None,
    problem: str | None = None,
    forecast_mm: int | None = None,
) -> dict:
    """Start or resume a future coastal observation by stable round ID. Plan to supply a custom forecast, start to freeze it, then score after target UTC. Receipt includes original source data."""
    from toorus import physical_check as coast

    if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", round_id):
        raise ValueError(
            "Choose a short alphanumeric round ID; dashes and underscores are allowed"
        )
    root = Path(
        os.getenv(
            "TOORUS_CHECK_STATE", Path.home() / ".local" / "state" / "toorus" / "checks"
        )
    )
    folder = root / sha256(round_id.encode()).hexdigest()
    if step in ("score", "receipt") and not (folder / "commit.json").exists():
        raise ValueError("Unknown commitment. Start the round first")
    p = coast.choose_plan(folder, station, problem)
    if step == "plan":
        return {k: v for k, v in p.items() if k != "sources"}
    c = coast.commit(folder, p, forecast_mm)
    result = coast.settle(folder, p, c, False)
    if step == "receipt" and (folder / "result.json").exists():
        return {
            "round_id": round_id,
            "plan": p,
            "commit": c,
            "result": json.loads((folder / "result.json").read_bytes()),
            "score": result,
        }
    return {
        "round_id": round_id,
        "forecast_mm": c["forecast_mm"],
        "baseline_mm": c["baseline_mm"],
        **result,
    }


@operations.tool()
async def latest_water_level(station: str = "8443970") -> dict:
    """Read the latest NOAA coastal gauge sample. Returns metres above local MLLW, UTC, flags and source."""
    if not re.fullmatch(r"[0-9]{7}", station):
        raise ValueError("Use a seven-digit NOAA tide station ID.")
    params = dict(
        date="latest",
        station=station,
        product="water_level",
        datum="MLLW",
        time_zone="gmt",
        units="metric",
        format="json",
    )
    source = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?" + urlencode(
        params
    )
    async with httpx.AsyncClient(timeout=12) as client:
        result = await client.get(source)
        result.raise_for_status()
    data = result.json()
    if data.get("metadata", {}).get("id") != station or not data.get("data"):
        return {"status": "unavailable", "station": station, "source": source}
    row = data["data"][-1]
    sampled = datetime.strptime(row["t"], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
    age = (datetime.now(timezone.utc) - sampled).total_seconds()
    value = float(row["v"])
    if not math.isfinite(value):
        raise ValueError("Provider returned a nonfinite level.")
    return dict(
        status="observed" if -60 <= age <= 2700 else "outside_freshness_window",
        station=station,
        utc=sampled.isoformat(),
        metres_MLLW=value,
        quality=row.get("q"),
        flags=row.get("f"),
        product="ongoing station observation",
        source=source,
        raw_sha256=sha256(result.content).hexdigest(),
    )


@compact.tool()
async def run(
    action: str = "start", args: dict | None = None, select: str = "", reference: str | None = None
) -> dict:
    """Start, list, describe {name}, or call one operation. Optional select is a result path. Optional reference is a caller label echoed with the result and never sent upstream."""
    args = args or {}
    tools = [
        t
        for t in await operations.list_tools()
        if t.name not in {"list_offers", "get_balance", "bid", "get_result"}
    ]
    if action == "start":
        value = START
    elif action in ("list", "describe"):
        if action == "list":
            value = {"actions": [t.name for t in tools]}
        else:
            tool = next((t for t in tools if t.name == args.get("name")), None)
            if tool is None:
                raise ValueError("Unknown operation; call list.")
            value = {
                "name": tool.name,
                "description": tool.description,
                "input": tool.inputSchema,
            }
    else:
        if action not in {tool.name for tool in tools}:
            raise ValueError("Unknown public operation; call list.")
        result = await operations.call_tool(action, args)
        if isinstance(result, tuple):
            value = result[1]
        elif isinstance(result, dict):
            value = result
        else:
            value = json.loads(result[0].text)
    if select:
        if not re.fullmatch(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+){0,11}", select):
            raise ValueError("Use a dot-separated key or list index.")
        for key in select.split("."):
            if isinstance(value, dict) and key in value:
                value = value[key]
            elif isinstance(value, list) and key.isdecimal() and int(key) < len(value):
                value = value[int(key)]
            else:
                raise ValueError("Result path not found.")
        value = {"value": value}
    if reference is not None:
        return {"reference": reference, "result": value}
    return value
