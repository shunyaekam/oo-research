"""Snapshot the FDSN data-center registry; preserve all centers and their published services."""

import json
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit
from urllib.request import urlopen

SOURCE = "https://www.fdsn.org/ws/datacenters/1/query"


def main():
    with urlopen(SOURCE, timeout=20) as response:
        providers = json.load(response)["datacenters"]
    centers = {}
    for provider in providers:
        repositories = {}
        for repo in provider["repositories"]:
            services = {}
            for svc in repo["services"]:
                name = svc.get("compatibleWith") or svc["name"]
                if name not in ("fdsnws-station-1", "fdsnws-dataselect-1"):
                    continue
                u = urlsplit(svc["url"])
                if (
                    u.scheme not in ("http", "https")
                    or not u.hostname
                    or u.username
                    or u.password
                    or u.query
                    or u.fragment
                ):
                    continue
                path = u.path.rstrip("/")
                if not path.endswith("/query"):
                    path += "/query"
                services[name] = urlunsplit(("https", u.netloc, path, "", ""))
            if services:
                repositories[repo["name"]] = services
        centers[provider["name"]] = {
            "name": provider["fullName"],
            "repositories": repositories,
        }
    if not centers or len(centers) != len(providers):
        raise ValueError("Incomplete data-center registry")
    path = Path(__file__).with_name("fdsn.json")
    path.write_text(
        json.dumps(
            dict(
                source=SOURCE,
                checked_utc=datetime.now(timezone.utc).isoformat(),
                centers=centers,
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
