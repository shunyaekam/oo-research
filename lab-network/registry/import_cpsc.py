"""Convert the CPSC View all laboratories / Download Data export to a searchable snapshot."""
import argparse
import json
from html.parser import HTMLParser
from pathlib import Path

SOURCE = "https://www.cpsc.gov/cgi-bin/labsearch/"
KEEP = ("Lab ID", "Lab Name", "Location", "Registered Body", "Approved Testing Scope")


class Export(HTMLParser):
    def __init__(self):
        super().__init__()
        self.headers = []
        self.labs = {}
        self.cell = None
        self.row = []

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        elif tag in ("td", "th"):
            self.cell = []
        elif tag == "br" and self.cell is not None:
            self.cell.append(" ")

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr":
            if not self.headers:
                self.headers = self.row
                if not set(KEEP) <= set(self.headers):
                    raise ValueError("Unexpected CPSC export columns")
                return
            if len(self.row) != len(self.headers):
                raise ValueError("Incomplete export row")
            values = dict(zip(self.headers, self.row))
            key, name, location, body, scope = (values[k] for k in KEEP)
            if not key.isdecimal() or not all((name, location, body, scope)):
                raise ValueError("Incomplete CPSC record")
            row = self.labs.setdefault(key, dict(name=name, location=location, body=body, scopes=set()))
            if (row["name"], row["location"], row["body"]) != (name, location, body):
                raise ValueError(f"Conflicting records for CPSC ID {key}")
            row["scopes"].add(scope)


def convert(path, expected_count, observed_on):
    from datetime import date
    date.fromisoformat(observed_on)
    data = Export()
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            data.feed(line)
    data.close()
    if expected_count <= 0 or len(data.labs) != expected_count:
        raise ValueError(f"Found {len(data.labs)} distinct IDs. Check the official all-labs total.")
    scopes = sorted({s for lab in data.labs.values() for s in lab["scopes"]})
    indices = {s: n for n, s in enumerate(scopes)}
    labs = [dict(id="cpsc/"+key, name=r["name"], location=r["location"], body=r["body"],
                 scope_ids=sorted(indices[s] for s in r["scopes"]))
            for key, r in sorted(data.labs.items(), key=lambda item: int(item[0]))]
    return dict(source=SOURCE, reviewed_on=observed_on, source_total=expected_count, scopes=scopes, labs=labs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("--expected-count", type=int, required=True)
    parser.add_argument("--observed-on", required=True)
    args = parser.parse_args()
    doc = convert(args.export, args.expected_count, args.observed_on)
    out = Path(__file__).with_name("cpsc.json")
    temp = out.with_suffix(".json.tmp")
    temp.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":"))+"\n")
    temp.replace(out)
    print(f"{len(doc['labs'])} lab IDs, {len(doc['scopes'])} distinct scopes")
