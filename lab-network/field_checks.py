"""Check named numeric observations from public CSV tables, with one receipt per question."""

import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from http.client import HTTPException
import io
import json
from operator import eq, ge, gt, le, lt
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

# MCP serves the same reads as the CLI. Limit network access to these public data APIs.
PUBLIC = {
    "earthquake.usgs.gov": "/fdsnws/event/1/query",
    "api.tidesandcurrents.noaa.gov": "/api/prod/datagetter",
    "exoplanetarchive.ipac.caltech.edu": "/TAP/sync",
    "raw.githubusercontent.com": "/allisonhorst/palmerpenguins/main/inst/extdata/penguins_raw.csv",
}
COMPARE = {"gt": gt, "ge": ge, "lt": lt, "le": le, "eq": eq}
MAX_BYTES = 1_000_000
# Each link documents a relevant service. Sample sourcing and orderability need confirmation.
SPECIMEN_ROUTES = {
    "soil_acidity": ["https://cropnuts.com/soil-testing/"],
    "water_chemistry": ["https://ncess.gov.in/hydrochemical-analytical-laboratory.php"],
    "powder_diffraction": ["https://measurlabs.com/products/powder-xrd-measurement-qualitative-analysis/",
                           "https://mineralanalytik.de/en/xrd-powder-diffraction"],
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def number(value):
    value = Decimal(str(value))
    if not value.is_finite():
        raise ValueError("Expected a finite reading or threshold")
    return value


def get_table(question):
    url = question["source"]
    if not isinstance(url, str) or urlsplit(url).scheme != "https" or not urlsplit(url).hostname:
        raise ValueError("Specify the HTTPS record or table source")
    if "csv_text" in question:
        data = question["csv_text"].encode("utf-8")
        origin = "caller_supplied_table"
    else:
        parts = urlsplit(url)
        if parts.netloc not in PUBLIC or PUBLIC[parts.netloc] != parts.path or parts.fragment:
            raise ValueError("For another source, retrieve its CSV and supply csv_text and its source URL")
        with build_opener(NoRedirect).open(url, timeout=15) as response:
            data = response.read(MAX_BYTES + 1)
        origin = "public_source"
    if len(data) > MAX_BYTES:
        raise ValueError("Use a table smaller than one megabyte or narrow the source query")
    return data, origin


def check(question):
    if not isinstance(question, dict):
        return {"status": "unresolved", "reason": "Expected a question object"}
    receipt = {"question": question.get("question"), "source": question.get("source")}
    try:
        if not isinstance(receipt["question"], str) or not receipt["question"].strip():
            raise ValueError("Supply the original question")
        if question.get("evidence") == "new_experiment":
            method = question.get("service")
            pending = {**receipt, "status": "requires_acquisition",
                       "next": "https://research.shunyaekam.com/toorus/routes/experiment-verification.json"}
            if method in SPECIMEN_ROUTES:
                pending.update(candidate_services=SPECIMEN_ROUTES[method], quote_request={
                    "state": "draft", "question": receipt["question"], "service": method,
                    "requirements": question.get("requirements", {}),
                    "specimen": "Supplier to confirm sourcing, identity and preparation.",
                    "deliverables": ["specimen ID", "measurement conditions", "units and uncertainty",
                                     "original instrument file and a machine-readable table"],
                    "terms_requested": ["total delivered price and currency", "lead time", "data reuse rights"],
                })
            return pending
        if question.get("evidence") != "recorded_value":
            raise ValueError("Choose recorded_value or new_experiment")
        fields = {"question", "source", "evidence", "match", "column", "unit", "op",
                  "threshold", "csv_text", "expected_sha256"}
        if set(question) - fields:
            raise ValueError("Unsupported constraints: " + ", ".join(sorted(set(question) - fields)))
        match = question["match"]
        column, unit, op = (question[key] for key in ("column", "unit", "op"))
        if not isinstance(match, dict) or not match or not all(isinstance(v, str) for v in match.values()):
            raise ValueError("Supply exact text selectors for one row")
        if not isinstance(column, str) or not isinstance(unit, str) or not unit.strip() or op not in COMPARE:
            raise ValueError("Specify a column, its documented unit and a supported comparison")
        threshold = number(question["threshold"])
        data, origin = get_table(question)
        digest = sha256(data).hexdigest()
        receipt.update(origin=origin, sha256=digest, bytes=len(data), match=match, column=column,
                       unit=unit, op=op, threshold=str(threshold))
        if "expected_sha256" in question and digest != question["expected_sha256"]:
            raise ValueError("Source bytes changed from the expected hash")
        table = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
        headers = [h.strip() for h in table.fieldnames or []]
        if len(set(headers)) != len(headers) or not ({column} | set(match)) <= set(headers):
            raise ValueError("A required column is missing or the headers are ambiguous")
        table.fieldnames = headers
        found = None
        for row in table:
            if None in row or None in row.values():
                raise ValueError("Malformed CSV row")
            if all(row[k].strip() == v for k, v in match.items()):
                if found is not None:
                    raise ValueError("Multiple matching rows")
                found = row[column].strip()
        if found is None:
            raise ValueError("No matching row")
        value = number(found)
        return {**receipt, "status": "checked", "recorded_value": str(value),
                "comparison_holds": COMPARE[op](value, threshold)}
    except (ValueError, KeyError, TypeError, AttributeError, InvalidOperation, csv.Error, OSError, HTTPException) as exc:
        return {**receipt, "status": "unresolved", "reason": str(exc) or type(exc).__name__}


def check_questions(questions: list[dict]) -> dict:
    """Compare reported numeric values in CSV records. Each question gets an isolated receipt. Use describe for input and start for examples."""
    if not 1 <= len(questions) <= 100:
        raise ValueError("Submit between 1 and 100 questions")
    with ThreadPoolExecutor(max_workers=4) as pool:
        receipts = list(pool.map(check, questions))
    counts = {s: sum(r["status"] == s for r in receipts)
              for s in ("checked", "unresolved", "requires_acquisition")}
    return {"checked_utc": datetime.now(timezone.utc).isoformat(), "counts": counts,
            "scope": "Comparison of the reported number using the caller's unit and selection. Scientific significance and measurement uncertainty need a separate test.",
            "receipts": receipts}


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    print(json.dumps(check_questions(**json.loads(args.manifest.read_text())), indent=2))
