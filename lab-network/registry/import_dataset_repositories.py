"""Build a public dataset repository roster witnessed by one owned Dataset DOI per account."""

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE = "https://api.datacite.org"
REGISTRY = Path(__file__).resolve().parent


def cached(cache, filename, endpoint, params):
    path = cache / filename
    if not path.exists():
        req = Request(
            BASE + endpoint + "?" + urlencode(params),
            headers={
                "User-Agent": "Toorus scientific source catalog (https://research.shunyaekam.com/toorus/)"
            },
        )
        for attempt in range(4):
            try:
                with urlopen(req, timeout=70) as response:
                    raw = response.read()
                json.loads(raw)
                path.write_bytes(raw)
                break
            except (OSError, HTTPError) as e:
                if attempt == 3 or getattr(e, "code", 500) not in (
                    429,
                    500,
                    502,
                    503,
                    504,
                ):
                    raise
                sleep(3 * (attempt + 1))
    return json.loads(path.read_bytes())


def build(cache):
    def page(number):
        return cached(
            cache,
            f"clients-{number}.json",
            "/clients",
            {"page[size]": 1000, "page[number]": number},
        )

    first = page(1)
    accounts = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for batch in [
            first,
            *pool.map(page, range(2, 1 + first["meta"]["totalPages"])),
        ]:
            for item in batch["data"]:
                a = item["attributes"]
                if a["isActive"] and a["clientType"] == "repository":
                    accounts[item["id"].lower()] = a["name"]
    ids = sorted(accounts)
    # The sample-group query emits one real Dataset DOI in each returned client bucket.
    # Small batches avoid truncation by the upstream terms aggregation.
    groups = [ids[i : i + 10] for i in range(0, len(ids), 10)]

    def witness(group):
        client_ids = ",".join(group)
        key = hashlib.sha256(client_ids.encode()).hexdigest()[:24]
        result = cached(
            cache,
            "group-" + key + ".json",
            "/dois",
            {
                "resource-type-id": "dataset",
                "sample-group": "client",
                "sample": 1,
                "client-id": client_ids,
                "fields[dois]": "doi,types,client",
            },
        )
        found = {}
        for item in result["data"]:
            client = item["relationships"]["client"]["data"]["id"].lower()
            doi = item["id"]
            if (
                client not in group
                or item["attributes"]["types"]["resourceTypeGeneral"] != "Dataset"
                or not doi.startswith("10.")
            ):
                raise ValueError(f"Unexpected DataCite sample in {client_ids}")
            if client in found:
                raise ValueError(f"Repeated group sample for {client}")
            found[client] = doi
        return found

    witnesses = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for found in pool.map(witness, groups):
            witnesses.update(found)
    return {
        "schema_version": 1,
        "checked_utc": datetime.now(timezone.utc).isoformat(),
        "roster_url": BASE + "/clients",
        "dataset_url": BASE + "/dois",
        "method": "Read active repository accounts from the public DataCite clients roster. Request one findable Dataset DOI per client using sample-group=client, sample=1 and groups of 10 accounts. Require the DOI's returned resource type and owning repository to match. Only positively witnessed repositories are listed.",
        "total_client_records_reported": first["meta"]["total"],
        "active_repository_accounts": len(accounts),
        "repository_count": len(witnesses),
        "accounts_without_sample": len(accounts) - len(witnesses),
        "repositories": [
            {"client_id": i, "name": accounts[i], "sample_doi": witnesses[i]}
            for i in sorted(witnesses)
        ],
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path)
    p.add_argument(
        "--output", type=Path, default=REGISTRY / "dataset-repositories.json"
    )
    args = p.parse_args()
    with TemporaryDirectory() as tmp:
        cache = args.cache or Path(tmp)
        cache.mkdir(parents=True, exist_ok=True)
        data = build(cache)
        temp = args.output.with_suffix(".tmp")
        temp.write_text(
            json.dumps(data, separators=(",", ":"), ensure_ascii=False) + "\n"
        )
        temp.replace(args.output)
        print({k: v for k, v in data.items() if k != "repositories"})
