"""Render the human directory from the same records that agents search."""
import json
from registry import HERE, check


def render(doc):
    lines = ["# Research labs and directories", "", "Choose a facility by the measurement you need. The access link opens the operator’s instructions.", "",
             "| Operator | Measurements | Access routes |", "| --- | --- | --- |"]
    for lab in sorted(doc["labs"], key=lambda row:row["name"].casefold()):
        routes = " · ".join(f'[{r["channel"]}]({r["sources"][0]}) ({r["mode"].replace("_"," ")})' for r in lab["routes"])
        lines.append(f'| {lab["name"]} | {", ".join(lab["capabilities"])} | {routes} |')
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    doc = check(json.loads((HERE / "catalog.json").read_text()))
    (HERE / "LABS.md").write_text(render(doc))
