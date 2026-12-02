"""Refresh the released materials provider index from the official OPTIMADE federation."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.parse import urlsplit, urljoin
from urllib.request import urlopen

INDEX = "https://providers.optimade.org/v1/links"


def get(url):
    with urlopen(url, timeout=12) as response:
        raw = response.read(2000001)
    if len(raw) > 2000000:
        raise ValueError("Oversized registry response")
    return json.loads(raw)


def base(attributes):
    value = attributes.get("base_url")
    if isinstance(value, dict):
        value = value.get("href")
    if not value:
        return None
    addr = urlsplit(value)
    if (
        addr.scheme not in ("http", "https")
        or not addr.hostname
        or addr.username
        or addr.password
        or addr.query
        or addr.fragment
    ):
        return None
    return "https://" + addr.netloc + addr.path.rstrip("/")


def records(url):
    origin = urlsplit(url).netloc
    seen = set()
    while url is not None:
        if (
            url in seen
            or len(seen) >= 100
            or urlsplit(url).scheme != "https"
            or urlsplit(url).netloc != origin
        ):
            raise ValueError("Invalid registry pagination")
        seen.add(url)
        page = get(url)
        yield from page["data"]
        nxt = (page.get("links") or {}).get("next")
        if isinstance(nxt, dict):
            nxt = nxt.get("href")
        if not nxt and page.get("meta", {}).get("more_data_available"):
            raise ValueError("Missing registry page")
        url = urljoin(url, nxt) if nxt else None


def endpoint(row):
    a = row["attributes"]
    root = base(a)
    record = dict(id=row["id"], name=a["name"], index=root, databases=[])
    if row["id"] == "exmpl" or not root:
        return {**record, "status": "example" if row["id"] == "exmpl" else "no_index"}
    try:
        for child in records(root + "/v1/links"):
            attrs = child["attributes"]
            if attrs.get("link_type") != "child" or child["type"] != "links":
                continue
            url = base(attrs)
            if url:
                record["databases"].append(
                    dict(
                        id=child["id"],
                        name=attrs["name"],
                        structures=url + "/v1/structures",
                    )
                )
        record["status"] = "indexed" if record["databases"] else "no_usable_children"
    except (OSError, ValueError, KeyError, TypeError) as exc:
        record["status"] = "index_unavailable"
        record["reason"] = str(exc)[:140]
    return record


def main():
    listed = list(records(INDEX))
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(endpoint, listed))
    if not any(r["databases"] for r in rows):
        raise ValueError("No usable databases returned")
    path = Path(__file__).with_name("optimade.json")
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(
            dict(
                source=INDEX,
                checked_utc=datetime.now(timezone.utc).isoformat(),
                providers=rows,
            ),
            indent=2,
        )
        + "\n"
    )
    tmp.replace(path)


if __name__ == "__main__":
    main()
