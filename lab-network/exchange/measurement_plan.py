"""Evidence and acquisition planning for a single physical specimen."""

import asyncio
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from functools import lru_cache, reduce
from hashlib import sha256
import json
from math import gcd
from pathlib import Path
import re
from typing import Annotated, Literal
from urllib.parse import quote

import httpx
from pydantic import Field
from measurements import search_measurements
from upstream import upstream_material_labs
from supplier_access import scientist_material_suppliers

DATABASES = {
    "Materials Project": (
        "https://optimade.materialsproject.org/v1/structures",
        "calculated structure",
    ),
    "Alexandria PBEsol": (
        "https://alexandria.icams.rub.de/pbesol/v1/structures",
        "calculated structure",
    ),
    "NIST JARVIS-DFT": (
        "https://jarvis.nist.gov/optimade/jarvisdft/v1/structures",
        "calculated structure",
    ),
    "NOMAD": (
        "https://nomad-lab.eu/prod/v1/optimade/v1/structures",
        "repository record; check original entry for method",
    ),
}
ELEMENTS = set(
    (
        "H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr "
        "Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm "
        "Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr "
        "Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og"
    ).split()
)
METHODS = {
    "powder XRD": ("qualitative powder XRD", "X-ray diffraction"),
    "thin-film GIXRD": ("GIXRD", "X-ray diffraction"),
    "XRF": ("XRF", "X-ray fluorescence"),
    "electron microscopy": ("electron microscopy", "electron microscopy"),
    "infrared spectroscopy": ("infrared", "infrared spectroscopy"),
    "thermal analysis": ("thermal", "thermal analysis"),
    "mechanical testing": ("mechanical", "mechanical testing"),
}
Method = Literal[
    "powder XRD",
    "thin-film GIXRD",
    "XRF",
    "electron microscopy",
    "infrared spectroscopy",
    "thermal analysis",
    "mechanical testing",
]


def reduced_formula(value):
    terms = re.findall(r"([A-Z][a-z]?)([1-9][0-9]*)?", value)
    if (
        not 1 <= len(value) <= 64
        or not terms
        or "".join(e + n for e, n in terms) != value
    ):
        raise ValueError(
            "Supply a plain chemical formula with integer counts, e.g. SiO2."
        )
    counts = Counter()
    for element, number in terms:
        if element not in ELEMENTS:
            raise ValueError("Unrecognized element in formula.")
        counts[element] += int(number or 1)
    factor = reduce(gcd, counts.values())
    return "".join(
        e + (str(n // factor) if n // factor > 1 else "")
        for e, n in sorted(counts.items())
    )


@lru_cache(maxsize=1)
def optimade_registry():
    return json.loads(
        (
            Path(__file__).resolve().parents[1] / "registry" / "optimade.json"
        ).read_bytes()
    )


async def search_reference_structures(
    formula: str,
    limit: Annotated[int, Field(ge=1, le=5)] = 2,
    scope: str = "auto",
) -> dict:
    """Look up an exact reduced formula. auto tries four core sources, then the federation on a miss. all searches every routable database; a registry provider ID scopes the search."""
    normalized = reduced_formula(formula)
    providers = optimade_registry()["providers"]
    if scope not in ("core", "auto", "all") and scope not in {
        p["id"] for p in providers
    }:
        raise ValueError(
            "Unknown scope. Use core, auto, all, or a provider ID from provider_coverage."
        )
    by_url = {url: (name, kind) for name, (url, kind) in DATABASES.items()}
    extra = {}
    for provider in providers:
        if scope not in ("auto", "all") and scope != provider["id"]:
            continue
        for db in provider["databases"]:
            url = db["structures"]
            extra[url] = by_url.get(
                url,
                (
                    provider["id"] + "/" + db["id"],
                    "reference record; check original method and provenance",
                ),
            )
    semaphore = asyncio.Semaphore(8)
    async with httpx.AsyncClient(timeout=8, follow_redirects=True) as client:

        async def fetch(name, url, kind):
            try:
                params = {
                    "filter": f'chemical_formula_reduced="{normalized}"',
                    "page_limit": limit,
                    "response_fields": "chemical_formula_reduced,chemical_formula_descriptive,nsites",
                }
                async with (
                    asyncio.timeout(12),
                    client.stream("GET", url, params=params) as response,
                ):
                    response.raise_for_status()
                    payload = bytearray()
                    async for chunk in response.aiter_bytes():
                        payload.extend(chunk)
                        if len(payload) > 4_000_000:
                            raise ValueError("Response too large")
                records = []
                document = json.loads(payload)
                if not isinstance(document["data"], list) or not document.get(
                    "meta", {}
                ).get("api_version"):
                    raise ValueError("Expected an OPTIMADE structures response")
                for item in document["data"][:limit]:
                    attrs = item["attributes"]
                    if (
                        item["type"] != "structures"
                        or attrs["chemical_formula_reduced"] != normalized
                    ):
                        raise ValueError("Unexpected record for query")
                    records.append(
                        dict(
                            id=item["id"],
                            formula=attrs["chemical_formula_reduced"],
                            sites=attrs.get("nsites"),
                            raw_url=url + "/" + quote(str(item["id"]), safe=""),
                        )
                    )
                return dict(provider=name, status="ok", evidence=kind, records=records)
            except (
                httpx.HTTPError,
                AttributeError,
                TimeoutError,
                ValueError,
                KeyError,
                TypeError,
            ) as exc:
                return dict(
                    provider=name,
                    status="unavailable",
                    detail=type(exc).__name__,
                    records=[],
                )

        async def read(url, label):
            async with semaphore:
                result = await fetch(label[0], url, label[1])
                return {**result, "endpoint": url}

        sources = []
        if scope in ("auto", "core"):
            sources = list(
                await asyncio.gather(*(read(u, l) for u, l in by_url.items()))
            )
        if (
            scope == "all"
            or scope not in ("auto", "core")
            or (scope == "auto" and not any(s["records"] for s in sources))
        ):
            done = {s["endpoint"] for s in sources}
            sources.extend(
                await asyncio.gather(
                    *(read(u, l) for u, l in extra.items() if u not in done)
                )
            )
    return dict(
        formula=normalized,
        scope=scope,
        sources=sources,
        checked_at=datetime.now(timezone.utc).isoformat(),
    )


async def plan_material_measurement(
    decision: Annotated[str, Field(min_length=1, max_length=300)],
    method: Method,
    currency: Annotated[str, Field(pattern="^[A-Z]{3}$")] = "EUR",
    budget: Annotated[float, Field(ge=0, allow_inf_nan=False)] = 250,
    evidence_policy: Literal["fresh_specimen", "references_allowed"] = "fresh_specimen",
    formula: str = "",
    material: Annotated[str, Field(max_length=200)] = "",
    sample_origin: Literal[
        "source_for_agent", "already_available"
    ] = "source_for_agent",
) -> dict:
    """For one specimen, compare sourced per-sample prices with budget, find more suppliers, and optionally check reference structures. Budget is in major currency units."""
    if not decision.strip():
        raise ValueError("State the decision this measurement will inform.")
    query, upstream_method = METHODS[method]

    async def candidates():
        try:
            result = await asyncio.wait_for(
                upstream_material_labs(upstream_method, 3), timeout=12
            )
            return dict(
                status="ok",
                source="Physical Validation",
                matches=result["total_matches"],
                examples=result["companies"],
            )
        except (TimeoutError, ValueError):
            return dict(status="unavailable", source="Physical Validation")

    async def held_specimens():
        from specimens import search_specimens

        try:
            return await asyncio.to_thread(search_specimens, material, 3)
        except (OSError, ValueError) as exc:
            return dict(
                status="specimen_index_unavailable",
                reason=type(exc).__name__,
                results=[],
            )

    want_refs = evidence_policy == "references_allowed" and bool(formula)
    jobs = [candidates(), scientist_material_suppliers(upstream_method)]
    if want_refs:
        jobs.append(search_reference_structures(formula, 1))
    sourcing = dict(
        mode=sample_origin,
        owner_sample_required=False,
        status="supplier_stock_or_procurement_unconfirmed",
    )
    if sample_origin == "source_for_agent":
        if method == "powder XRD" and (
            material.strip().casefold() in {"silicon", "silicon powder", "srm 640g"}
            or formula == "Si"
        ):
            sourcing["commercial_reference_candidate"] = dict(
                supplier="NIST",
                product="SRM 640g silicon powder",
                intended_use="powder diffraction calibration",
                source="https://www.nist.gov/publications/certification-standard-reference-materialr-640g-line-position-and-line-shape-standard",
                order_channel="https://shop.nist.gov/",
                stock="unconfirmed",
                purchasing_access="not_connected",
                condition="Use only when a calibration standard satisfies the original material requirement.",
            )
        if material and method == "electron microscopy":
            sourcing["optical_preview_note"] = (
                "An optical preview cannot satisfy an electron microscopy requirement."
            )
        sourcing.update(
            material=material or formula or None,
            delivery="supplier stock or direct delivery from vendor to testing lab",
            requirements=[
                "material identity and lot",
                "stock or procurement authority",
                "quantity",
                "testing and shipping rights",
                "delivered cost within cap",
            ],
        )
        if material:
            jobs.append(held_specimens())
    else:
        sourcing["status"] = "caller_declared_sample_available"
    results = await asyncio.gather(*jobs)
    if sample_origin == "source_for_agent" and material:
        sourcing["collection_candidates"] = results[-1]
    suppliers, scientist = results[:2]
    refs = results[2] if want_refs else None
    listing = search_measurements(query, currency, "sample", True, limit=5)
    choices = []
    for r in listing["measurements"]:
        p = r["price"]
        base = Decimal(str(r["listed_low_with_disclosed_fees"]))
        extra = Decimal(str((p["additional_mandatory_fee"] or {}).get("amount", 0)))
        high = (
            float(Decimal(str(p["high"])) + extra)
            if p.get("high") is not None
            else None
        )
        choices.append(
            dict(
                supplier=listing["providers"][r["provider"]]["name"],
                service=r["name"],
                low=float(base),
                high=high,
                tax=p["tax"],
                turnaround=r["turnaround"],
                source=r["source"],
                intake=listing["providers"][r["provider"]]["access"],
                budget_check="listed minimum exceeds cap"
                if base > Decimal(str(budget))
                else "requires all-in quote",
            )
        )
    has_refs = bool(refs and any(s["records"] for s in refs["sources"]))
    if has_refs:
        next_step = "Inspect the reference records for the competing phases. If they cannot settle the decision, request a specimen-specific quote."
    elif any(x["budget_check"] == "requires all-in quote" for x in choices):
        next_step = "Get a binding delivered quote and confirm method, specimen handling, raw files and turnaround with the shortlisted lab."
    elif choices:
        next_step = "The listed minima exceed the cap. Seek another quote or revisit the budget before booking."
    else:
        next_step = "Obtain a per-sample quote from a compatible supplier. No comparable published price was found for this method and currency."
    return dict(
        decision=decision,
        method=method,
        evidence_policy=evidence_policy,
        sample_sourcing=sourcing,
        reference_structures=refs,
        currency=currency,
        budget=budget,
        indicative_prices=choices,
        price_basis=listing["pricing_basis"],
        additional_supplier_search=suppliers,
        scientist_marketplace=scientist,
        next_step=next_step,
        spent=0,
        quote_request=dict(
            status="draft",
            sample_count=1,
            sample_sourcing=sourcing["mode"],
            material=material or formula or None,
            decision=decision,
            method=method,
            maximum_delivered_price=dict(amount=budget, currency=currency),
            supplier_to_confirm=[
                "specimen identity, custody and handling requirements",
                "supply the material or accept direct shipment from an approved vendor when sourcing for the agent",
                "fitness for the decision",
                "raw data, units, calibration and detection limits",
                "all-in price including preparation, tax and freight",
                "turnaround from sample receipt",
            ],
            candidate_services=[r["source"] for r in choices],
        ),
    )


def replay_reference_quantum(include_shots: bool = False) -> dict:
    """Return the beta's recorded IBM hardware receipt and verify the ordered data before reporting it."""
    path = (
        Path(__file__).resolve().parents[1] / "evidence/quantum/kingston-bell-256.json"
    )
    data = json.loads(path.read_text())
    shots = data["raw_shots"]
    if (
        len(shots) != data["request"]["shots"]
        or dict(Counter(shots)) != data["counts"]
        or sha256(("\n".join(shots) + "\n").encode()).hexdigest() != data["raw_sha256"]
    ):
        raise ValueError("Hardware receipt verification failed.")
    if not include_shots:
        del data["raw_shots"]
    return dict(
        evidence_type="previous physical acquisition", verified=True, receipt=data
    )


BETA_TOOLS = (
    plan_material_measurement,
    search_reference_structures,
    replay_reference_quantum,
)
