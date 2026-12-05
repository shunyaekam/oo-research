"""Render the Toorus field audit for people and agents that read plain HTML."""

import html
import json
import urllib.parse
from pathlib import Path
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parent
BASE = "https://research.shunyaekam.com/toorus/routes/"
REPORT = json.loads(
    (ROOT.parent / "lab-network/registry/science-coverage.json").read_text()
)
LABELS = {
    "checked_value": "Value checked",
    "verified_file": "File retrieved",
    "catalog_record": "Record found",
    "unsampled": "No graded example",
}


def esc(value):
    return html.escape(str(value), quote=True)


def link(href, label):
    return f'<a href="{esc(urljoin(BASE, href))}">{esc(label)}</a>'


def specialty(row):
    label = esc(row["label"])
    title = row["state"] == "title_match"
    evidence = (
        link(row["url"], "Dataset title")
        if title
        else {
            "no_title_match": "No matching title in the search",
            "unreviewed_hit": "Unusable catalogue title",
            "source_error": "Search unavailable",
            "unsampled": "No test",
        }[row["state"]]
    )
    if row.get("graded_example"):
        graded = row["graded_example"]
        evidence += " · " + link(graded["evidence"], LABELS[graded["level"]])
    return f"<li><span>{label}</span> <small>{evidence}</small></li>"


def field(row):
    example = esc(row.get("example", "This audit has no graded example in this field."))
    if row.get("evidence"):
        example += " " + link(row["evidence"], "Evidence")
    newer = " ".join(link(i["href"], i["label"]) for i in row["new_observations"])
    if newer:
        example += f"</p><p>New observations · {newer}"
    if row["supplier_leads"]:
        catalog = json.loads(
            (ROOT.parent / "lab-network/registry/catalog.json").read_text()
        )
        names = {r["id"]: r["name"] for r in catalog["labs"]}
        leads = [
            f'<a href="labs.html?q={urllib.parse.quote(names[sid])}">{esc(names[sid])}</a>'
            for sid in row["supplier_leads"]
        ]
        example += "</p><p>Supplier leads · " + " · ".join(leads)
    children = "".join(specialty(s) for s in row["specialties"])
    children = (
        f'<details class="specialties"><summary>Specialty searches ({len(row["specialties"])})</summary><ul>{children}</ul></details>'
        if children
        else ""
    )
    return f'''<details class="field-row" id="field-{esc(row["code"])}" data-level="{row["level"]}"><summary><span>{esc(row["field"])}</span><small>{LABELS[row["level"]]}</small></summary><p>{example}</p>{children}</details>'''


def render():
    groups = list(dict.fromkeys(f["group"] for f in REPORT["fields"]))
    sections = []
    for i, group in enumerate(groups, 1):
        fields = [f for f in REPORT["fields"] if f["group"] == group]
        sections.append(
            f'<section class="coverage-group" id="group-{i}"><h2>{esc(group)}</h2>'
            + "\n".join(field(f) for f in fields)
            + "</section>"
        )
    counts = REPORT["counts"]["by_level"]
    select = "".join(
        f'<option value="{key}">{esc(value)}</option>' for key, value in LABELS.items()
    )
    return f"""<!doctype html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Science coverage · Toorus</title>
<meta name="description" content="What Toorus can retrieve in each science field, with links to the evidence.">
<link rel="icon" href="../site/assets/oo-mark.png?v=torus"><link rel="alternate" type="application/json" href="routes/science-coverage.json">
<link rel="stylesheet" href="../site/discoveries.css?v=white-view"><link rel="stylesheet" href="../site/flowly.css?v=edition3"><link rel="stylesheet" href="../site/navigation.css?v=glass2"><link rel="stylesheet" href="../site/gallery.css?v=gallery3"><link rel="stylesheet" href="storefront.css">
<style>
.field-row>summary small,.specialties li small{{color:#51616a;font-size:.77rem}}
.field-row>summary small{{margin-left:.8em;white-space:nowrap}}
.field-row p,.specialties{{margin-left:1.15rem!important}}.specialties ul{{padding-left:1.25rem}}
.coverage-group .specialties{{border:0;padding:.35rem 0}}.specialties li{{margin:.42rem 0;line-height:1.45}}
#filters{{display:flex;gap:1rem;flex-wrap:wrap;margin:1.3rem 0 .5rem}}#filters label{{display:grid;gap:.3rem;font-size:.86rem;flex:1}}
#filters input,#filters select{{font:inherit;color:var(--ink);background:white;border:1px solid #aeb7b9;border-radius:.25rem;padding:.6rem;min-width:0;width:100%}}
[hidden]{{display:none!important}}
</style><script defer src="../site/navigation.js?v=metrics"></script><script defer src="coverage.js"></script>
</head><body class="storefront"><header class="lab-header"><a class="lab-mark" href="../" aria-label="oo research home"><img width="42" height="42" src="../site/assets/torus.png" alt=""></a><nav aria-label="Toorus"><a href="./">Toorus</a><a href="pricing.html">Pricing</a></nav></header>
<main class="content-page"><h1>Science coverage</h1>
<p>Across 42 fields, Toorus checked a value in {counts["checked_value"]}, retrieved a file in {counts["verified_file"]} more, and found a record in another {counts["catalog_record"]}. {counts["unsampled"]} fields have no graded example.</p>
<p><a href="topics.html?kind=topics">Search 4,516 research topics</a> for datasets, or <a href="topics.html?kind=indicators">browse country statistics</a>.</p>
<p>For a new observation, an agent has run an allocated quantum processor and waited for a tide gauge. Public prepaid specimen orders still require a supplier to accept and deliver the work.</p>
<details><summary>How we tested coverage</summary><p>Each field shows its strongest documented example. “File retrieved” means its bytes matched the repository checksum. “Record found” means the catalogue identified a relevant source. Each specialty has a separate dataset-title search. A title match leaves the data and the scientific claim to be checked.</p><p>{link(REPORT["classification"]["fields_url"], "OECD fields")} · {link(REPORT["classification"]["specialties_url"], "Specialty list")} · <a href="routes/science-coverage.json">Agent-readable audit</a></p></details>
<div id="filters" hidden><label>Field or specialty<input id="find-field" type="search" placeholder="Try astronomy or archaeology"></label><label>Evidence available<select id="level"><option value="">All levels</option>{select}</select></label></div><p id="match-count" role="status"></p>
{"".join(sections)}</main></body></html>"""


if __name__ == "__main__":
    summary = {
        key: REPORT[key] for key in ("tested_utc", "classification", "counts", "method")
    }
    summary["full_audit"] = "../../lab-network/registry/science-coverage.json"
    summary["agent_lookup"] = {
        "action": "science_field_coverage",
        "args": {"query": "astronomy"},
    }
    summary["fields"] = [
        {
            k: v
            for k, v in r.items()
            if k
            in (
                "code",
                "field",
                "group",
                "level",
                "example",
                "evidence",
                "new_observations",
            )
        }
        for r in REPORT["fields"]
    ]
    (ROOT / "routes/science-coverage.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    )
    (ROOT / "coverage.html").write_text(render() + "\n")
