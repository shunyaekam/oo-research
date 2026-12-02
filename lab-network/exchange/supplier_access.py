"""Read live commercial materials catalogues using operator access where required."""

from datetime import datetime, timezone
from html.parser import HTMLParser
import json
import os
from pathlib import Path
from typing import Annotated, Literal

import httpx
from pydantic import Field
from upstream import MaterialMethod

SCIENTIST = "https://app.scientist.com/api/v2/providers.json"
DOCS = "https://scientist-hq.github.io/scientist_api_docs/"
REGISTRY = Path(__file__).resolve().parents[1] / "registry"


async def scientist_material_suppliers(
    method: MaterialMethod,
    page: Annotated[int, Field(ge=1, le=1000)] = 1,
    limit: Annotated[int, Field(ge=1, le=20)] = 5,
) -> dict:
    """Search eligible materials suppliers in the operator's Scientist.com marketplace. Requires SCIENTIST_API_TOKEN on the operator."""
    token = os.getenv("SCIENTIST_API_TOKEN")
    base = dict(
        provider="Scientist.com", source=SCIENTIST, documentation=DOCS, page=page
    )
    if not token:
        return {**base, "status": "operator_access_required"}
    try:
        async with httpx.AsyncClient(timeout=10, follow_redirects=False) as client:
            response = await client.get(
                SCIENTIST,
                headers={"Authorization": "Bearer " + token},
                params={"q": method, "page": page, "per_page": limit},
            )
            if response.status_code in (401, 403):
                return {**base, "status": "operator_access_denied"}
            response.raise_for_status()
            records = response.json()["provider_refs"]
            if not isinstance(records, list):
                raise ValueError("Unexpected provider list")
            suppliers = [
                {k: r[k] for k in ("name", "id", "slug") if k in r}
                for r in records[:limit]
            ]
            if any(not r for r in suppliers):
                raise ValueError("Unexpected provider fields")
            return {
                **base,
                "status": "ok",
                "suppliers": suppliers,
                "operation": "supplier discovery",
            }
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return {**base, "status": "unavailable"}


class ProductData(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.products = []

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.active = dict(attrs).get("type") == "application/ld+json"

    def handle_endtag(self, tag):
        if tag == "script":
            self.active = False

    def handle_data(self, value):
        if self.active:
            doc = json.loads(value)
            if isinstance(doc, dict) and doc.get("@type") == "Product":
                self.products.append(doc)


async def live_material_offer(service_id: str) -> dict:
    """Refresh a registered Measurlabs service's public estimate in the supplier's currencies. Use a service ID from search_measurements."""
    catalogue = json.loads((REGISTRY / "measurements.json").read_bytes())
    record = next(
        (
            r
            for r in catalogue["measurements"]
            if r["id"] == service_id and r["provider"] == "measurlabs"
        ),
        None,
    )
    if not record:
        raise ValueError(
            "Choose a registered Measurlabs service ID from search_measurements"
        )
    url = record["source"]
    base = dict(
        service_id=service_id,
        source=url,
        checked_utc=datetime.now(timezone.utc).isoformat(),
    )
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(url)
            response.raise_for_status()
        parser = ProductData()
        parser.feed(response.text)
        product = next(
            (
                p
                for p in parser.products
                if p.get("url", "").rstrip("/") == url.rstrip("/")
            ),
            None,
        )
        if not product:
            raise ValueError("Product absent")
        rows = product.get("offers", [])
        if isinstance(rows, dict):
            rows = [rows]
        prices = [
            {
                "currency": r["priceCurrency"],
                "price": r["price"],
                "basis": r.get("name", "listed offer"),
            }
            for r in rows
            if r.get("@type") == "Offer" and r.get("price") is not None
        ]
        return {
            **base,
            "status": "ok",
            "name": product["name"],
            "listed_estimates": prices,
            "booking": "requires supplier quote",
            "fee_context": {
                "catalogue_reviewed": catalogue["reviewed_on"],
                "catalogue_terms": record["price"],
            },
            "interpretation": "Live estimates can exclude order fees, tax and shipping. Confirm delivered total.",
        }
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return {**base, "status": "unavailable"}
