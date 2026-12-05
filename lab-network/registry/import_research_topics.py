"""Take a public snapshot of the OpenAlex taxonomy and its primary-topic dataset counts."""

import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from time import sleep
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = "https://api.openalex.org/"
DEST = Path(__file__).with_name("research-topics.json")


def fetch(entity, **params):
    url = ROOT + entity + "?" + urlencode(params)
    request = Request(
        url,
        headers={"User-Agent": "Toorus/0.2 (https://research.shunyaekam.com/toorus/)"},
    )
    for attempt in range(4):
        try:
            sleep(0.3)
            with urlopen(request, timeout=45) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code != 429 or attempt == 3:
                raise
            wait = exc.headers.get("Retry-After", "")
            delay = int(wait) if wait.isdecimal() else 6 * (attempt + 1)
            if delay > 60:
                raise
            sleep(max(1, delay))


def snapshot():
    topics = {}
    fields = {}
    page = 1
    while True:
        response = fetch(
            "topics",
            page=page,
            per_page=200,
            sort="id:asc",
            select="id,display_name,keywords,domain,field,subfield",
        )
        if not response["results"]:
            break
        for raw in response["results"]:
            key = raw["id"].rsplit("/", 1)[-1]
            subfield = raw["subfield"]["id"].rsplit("/", 1)[-1]
            fields[subfield] = {
                k: raw[k]["display_name"] for k in ("domain", "field", "subfield")
            }
            if key in topics:
                raise ValueError(f"Duplicate topic {key}")
            topics[key] = {
                "id": key,
                "name": raw["display_name"],
                "subfield": subfield,
                "keywords": [
                    k["display_name"] if isinstance(k, dict) else k
                    for k in (raw.get("keywords") or [])[:10]
                ],
            }
        if len(topics) == response["meta"]["count"]:
            break
        page += 1
    if not topics or len(topics) != response["meta"]["count"]:
        raise ValueError("Incomplete topics roster")
    ids = sorted(topics)
    for start in range(0, len(ids), 75):
        batch = ids[start : start + 75]
        result = fetch(
            "works",
            filter="type:dataset,primary_topic.id:" + "|".join(batch),
            group_by="primary_topic.id",
            per_page=100,
        )
        counts = {g["key"].rsplit("/", 1)[-1]: g["count"] for g in result["group_by"]}
        if set(counts) - set(batch) or sum(counts.values()) != result["meta"]["count"]:
            raise ValueError(f"Incomplete primary-topic dataset counts at {batch[0]}")
        for key in batch:
            topics[key]["datasets"] = counts.get(key, 0)
    return {
        "as_of": datetime.now(timezone.utc).isoformat(),
        "source": ROOT + "topics",
        "count_definition": "Indexed works with type dataset and this primary topic. Counts include versions and may overlap other catalogues.",
        "subfields": fields,
        "topics": [topics[k] for k in ids],
    }


if __name__ == "__main__":
    data = snapshot()
    tmp = DEST.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
    tmp.replace(DEST)
    print(
        len(data["topics"]),
        sum(r["datasets"] > 0 for r in data["topics"]),
        sum(r["datasets"] for r in data["topics"]),
    )
