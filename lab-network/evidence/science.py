"""Public science metadata and two reproducible physical decision tools."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
SILICA_SOURCE = ("https://raw.githubusercontent.com/polyanskiy/refractiveindex.info-database/"
                 "e6d15e364f70de1cad8a96a20f75689f2fba8b21/database/data/main/SiO2/nk/Malitson.yml")


def read(url):
    request = Request(url, headers={"User-Agent": "oo-research/1.0 (+https://research.shunyaekam.com)"})
    with urlopen(request, timeout=12) as response:
        data = response.read(2_000_001)
    if len(data) > 2_000_000:
        raise ValueError("Response exceeds size limit")
    return data


def records(kind, query, limit):
    if kind in ("paper", "science_journal"):
        endpoint = "https://api.crossref.org/journals/0036-8075/works?" if kind == "science_journal" else "https://api.crossref.org/works?"
        url = endpoint + urlencode({
            "query.bibliographic": query, "filter": "type:journal-article",
            "rows": limit, "select": "DOI,title,published"})
    else:
        url = "https://api.datacite.org/dois?" + urlencode({
            "query": "titles.title:(" + " ".join('"' + w + '"' for w in re.findall(r"\w+", query)) + ")",
            "resource-type-id": "dataset", "page[size]": limit})
    result = {"kind": kind, "source": url, "records": []}
    try:
        doc = json.loads(read(url))
        if kind in ("paper", "science_journal"):
            rows = [(r["DOI"], next(iter(r.get("title", [])), None),
                     r.get("published", {}).get("date-parts", [[None]])[0][0])
                    for r in doc["message"]["items"]]
        else:
            rows = [(a["doi"], a["titles"][0]["title"], a.get("publicationYear"))
                    for a in (r["attributes"] for r in doc["data"])
                    if a["types"]["resourceTypeGeneral"] == "Dataset"]
        result["records"] = [dict(doi=doi, title=title, year=year,
                                  landing_page="https://doi.org/" + quote(doi, safe="/"))
                             for doi, title, year in rows]
        result["status"] = "ok"
    except (OSError, ValueError, IndexError, KeyError, TypeError) as error:
        result.update(status="source_error", detail=str(error))
    return result


def find_evidence(query: str, kind: str = "all", limit: int = 3) -> dict:
    """Search journal article and dataset metadata. Use kind science_journal for Science (AAAS) via Crossref. Limit is per source. DOI links open landing pages."""
    query = query.strip()
    if not re.search(r"\w", query) or not 1 <= len(query) <= 300 or kind not in {"paper", "dataset", "science_journal", "all"} or not 1 <= limit <= 10:
        raise ValueError("Use 1–300 query characters, kind paper/dataset/science_journal/all and limit 1–10")
    kinds = ["paper", "dataset"] if kind == "all" else [kind]
    with ThreadPoolExecutor(max_workers=len(kinds)) as pool:
        sources = list(pool.map(lambda k: records(k, query, limit), kinds))
    return {"query": query, "sources": sources}


def get_dataset_files(doi: str) -> dict:
    """Resolve a public Figshare or Zenodo dataset DOI to versioned files, provider checksums and license."""
    if doi.strip().lower().startswith("10.5281/zenodo."):
        from zenodo_files import manifest
        return manifest(doi)
    match = re.fullmatch(r"10\.6084/m9\.figshare\.([0-9]+)(?:\.v([0-9]+))?", doi.strip().lower())
    if not match:
        raise ValueError("Use a Figshare or Zenodo dataset DOI")
    article, version = match.groups()
    url = f"https://api.figshare.com/v2/articles/{article}"
    if version:
        url += f"/versions/{version}"
    doc = json.loads(read(url))
    version_doi = f"10.6084/m9.figshare.{article}.v{doc['version']}"
    if doc["defined_type_name"] != "dataset" or (version and version != str(doc["version"])):
        raise ValueError("Provider did not return the requested dataset version")
    return {"doi": version_doi, "title": doc["title"], "source": url, "license": doc.get("license"),
            "files": [{k: file.get(k) for k in ("name", "size", "download_url", "computed_md5", "is_link_only")}
                      for file in doc["files"]]}


def check_window_delay(thickness_mm: float = 10, wavelength_nm: float = 1550,
                       budget_ps: float = 10) -> dict:
    """Predict group delay added by a fused-silica window replacing vacuum at 20 °C and normal incidence."""
    if not all(map(math.isfinite, [thickness_mm, wavelength_nm, budget_ps])):
        raise ValueError("Pass finite values")
    if thickness_mm <= 0 or budget_ps < 0 or not 210 <= wavelength_nm <= 3710:
        raise ValueError("Use a positive thickness, nonnegative budget and wavelength in 210–3710 nm")
    raw = (HERE / "Malitson.yml").read_bytes()
    values = [float(v) for v in re.search(rb"coefficients: ([^\n]+)", raw)[1].split()]
    offset, *terms = values
    x = wavelength_nm / 1000
    terms = list(zip(terms[::2], terms[1::2]))
    n = math.sqrt(1 + offset + sum(b*x*x/(x*x-c*c) for b, c in terms))
    group = n + (x*x/n)*sum(b*c*c/(x*x-c*c)**2 for b, c in terms)
    ps_per_mm = (group-1)*1e9/299792458
    delay = thickness_mm * ps_per_mm
    return {"evidence": "model_prediction", "inputs": dict(thickness_mm=thickness_mm,
            wavelength_nm=wavelength_nm, budget_ps=budget_ps), "phase_index": n,
            "group_index": group, "added_delay_ps": delay, "max_thickness_mm": budget_ps/ps_per_mm,
            "decision": "exceeds_budget" if delay > budget_ps else "within_budget",
            "assumptions": "Narrowband pulse, normal incidence, bulk fused silica at 20 °C, equal length of vacuum replaced. Coatings and multiple reflections excluded.",
            "next_measurement": "Compare pulse delay with and without the installed window at fixed path length. Report bandwidth, temperature, calibration and uncertainty.",
            "paper": "https://doi.org/10.1364/JOSA.55.001205", "fit": SILICA_SOURCE,
            "sha256": sha256(raw).hexdigest()}


def check_water_level(station: str, day_utc: str, threshold_m: float,
                      use_snapshot: bool = False) -> dict:
    """Check observed hourly NOAA gauge heights against a threshold in metres above local MLLW for one UTC day."""
    if not re.fullmatch(r"[0-9]{7}", station) or not math.isfinite(threshold_m):
        raise ValueError("Use a seven-digit NOAA station and a finite threshold")
    day = date.fromisoformat(day_utc)
    stamp = day.strftime("%Y%m%d")
    url = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?" + urlencode({
        "product": "hourly_height", "application": "oo_research", "begin_date": stamp,
        "end_date": stamp, "datum": "MLLW", "station": station, "time_zone": "gmt",
        "units": "metric", "format": "json"})
    if use_snapshot:
        if (station, stamp) != ("8443970", "20240112"):
            raise ValueError("The bundled snapshot is Boston on 2024-01-12 UTC")
        raw = (HERE / "boston-20240112.json").read_bytes()
    else:
        raw = read(url)
    doc = json.loads(raw)
    evidence = {"station": station, "day_utc": day.isoformat(), "threshold_m_MLLW": threshold_m,
                "source": url, "sha256": sha256(raw).hexdigest(), "evidence": "observed_hourly_gauge",
                "retrieval": "bundled_snapshot" if use_snapshot else "provider"}
    if "error" in doc:
        return dict(evidence, decision="unavailable", reason=doc["error"]["message"])
    if doc["metadata"]["id"] != station:
        raise ValueError("Provider returned a different station")
    valid_hours = {f"{day.isoformat()} {hour:02}:00" for hour in range(24)}
    seen = set()
    samples = {}
    for row in doc["data"]:
        hour = row["t"]
        if hour not in valid_hours or hour in seen:
            raise ValueError("Unexpected or duplicate timestamp")
        seen.add(hour)
        if row.get("f") != "0,0" or not row.get("v"):
            continue
        value = float(row["v"])
        if math.isfinite(value):
            samples[hour] = value
    peak = max(samples, key=samples.get) if samples else None
    decision = "insufficient_coverage"
    if peak and samples[peak] > threshold_m:
        decision = "observed_above"
    elif len(samples) == 24:
        decision = "no_hourly_sample_above"
    return dict(evidence, name=doc["metadata"]["name"], usable_hours=len(samples),
                peak_hour_utc=peak, highest_sample_m=samples.get(peak), decision=decision)
