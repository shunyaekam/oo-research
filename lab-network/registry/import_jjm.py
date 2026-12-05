# /// script
# requires-python = ">=3.11"
# dependencies = ["cryptography>=44"]
# ///
"""Read India's public government drinking water lab directory, one state at a time."""

import argparse
from base64 import b64encode
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
import hashlib
import http.cookiejar
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep
from urllib.parse import urlencode, urljoin
from urllib.request import HTTPCookieProcessor, Request, build_opener, urlopen

ROOT = Path(__file__).resolve().parent
PUBLIC = "https://ejalshakti.gov.in/WQMIS/Main/location_lab"
DETAIL = "/WQMIS/Main/labpara_sample_list?"


class LaboratoryTable(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.row = []
        self.cell = None
        self.link = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "tr":
            self.row = []
            self.link = None
        elif tag == "td":
            self.cell = []
        elif tag == "a" and attrs.get("href", "").startswith(DETAIL):
            self.link = attrs["href"]

    def handle_data(self, value):
        if self.cell is not None:
            self.cell.append(value)

    def handle_endtag(self, tag):
        if tag == "td" and self.cell is not None:
            self.row.append(" ".join(" ".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and len(self.row) == 5 and self.row[0].isdigit():
            self.rows.append((self.row, self.link))


def fetch_page(state=None):
    session = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
    with session.open(PUBLIC, timeout=25) as response:
        landing = response.read().decode("utf-8-sig")
    if state is None:
        return landing
    token = re.search(
        'name="__RequestVerificationToken" type="hidden" value="([^"]+)"', landing
    )[1]
    fields = {
        "lab_state": state,
        "lab_district": " ",
        "__RequestVerificationToken": token,
    }
    req = Request(PUBLIC, data=urlencode(fields).encode(), headers={"Referer": PUBLIC})
    with session.open(req, timeout=40) as response:
        return response.read().decode("utf-8-sig")


def build(cache):
    first = fetch_page()
    select = re.search(r'<select[^>]*name="lab_state".*?</select>', first, re.S | re.I)[
        0
    ]
    states = {
        code: unescape(name.strip())
        for code, name in re.findall(r'<option value="(\d+)">([^<]+)</option>', select)
    }
    if not states:
        raise ValueError("No state options were returned")
    district_cache = cache / "districts"
    district_cache.mkdir(exist_ok=True)

    def resolve_district(job):
        opaque, (url, state_code, labels) = job
        key = hashlib.sha256(opaque.encode()).hexdigest()[:24]
        file = district_cache / (key + ".html")
        if not file.exists():
            for attempt in range(3):
                try:
                    with urlopen(url, timeout=25) as reply:
                        page = reply.read().decode("utf-8-sig")
                    file.write_text(page)
                    break
                except OSError:
                    if attempt == 2:
                        raise
                    sleep(2)
        doc = file.read_text()
        # Public detail Back link names the official state and district IDs.
        link = re.search(
            r"""onclick="lab_parameterlist\('(\d+)','(\d+)','\d+'\)" """.strip(), doc
        )
        if not link or link[1] != state_code or link[2] not in labels:
            return opaque, None
        return opaque, labels[link[2]]

    # Reproduce the public page's link formatter only for the public numeric
    # district options it lists. No URLs are synthesized or fetched this way.
    # Compare actual detail-page breadcrumbs separately before publication.
    def format_ids(page, pairs):
        params = {}
        for label in ("key", "iv"):
            match = re.search(
                r"var " + label + r" = CryptoJS.enc.Utf8.parse\('([0-9]{16})'\)", page
            )
            if not match:
                raise ValueError("Public district link format changed")
            params[label] = match[1].encode()
        cipher = Cipher(algorithms.AES(params["key"]), modes.CBC(params["iv"]))
        labels = {}
        for numeric, name in pairs.items():
            code = numeric.encode()
            pad = 16 - len(code) % 16
            enc = cipher.encryptor()
            token = b64encode(
                enc.update(code + bytes([pad]) * pad) + enc.finalize()
            ).decode()
            labels[token] = name
        return labels

    def state_search(item):
        code, name = item
        cachefile = cache / (code + ".html")
        if not cachefile.exists():
            for attempt in range(3):
                try:
                    page = fetch_page(code)
                    break
                except OSError:
                    if attempt == 2:
                        raise
                    sleep(3)
            cachefile.write_text(page)
        doc = cachefile.read_text()
        if not re.search(
            r'<option[^>]*selected[^>]*value="'
            + re.escape(code)
            + r'"|<option[^>]*value="'
            + re.escape(code)
            + r'"[^>]*selected',
            doc,
        ):
            raise ValueError("State selection not echoed: " + code)
        select = re.search(
            r'<select[^>]*name="lab_district".*?</select>', doc, re.S | re.I
        )[0]
        districts = {
            code: unescape(label.strip())
            for code, label in re.findall(
                r'<option[^>]* value="(\d+)">([^<]+)</option>', select
            )
        }
        formatted = format_ids(doc, districts)
        jobs = {}
        parser = LaboratoryTable()
        parser.feed(doc)
        labs = []
        omitted = 0
        for row, link in parser.rows:
            _, labname, n, operator, address = row
            if not (labname and link and n.isdecimal()):
                omitted += 1
                continue
            identity = re.search(r"(?:[?&])lb_id=([^&]+)", link)
            if not identity:
                raise ValueError("No lab identifier in detail link")
            # The directory publishes opaque lab IDs. A URL-safe digest keeps IDs stable across address changes.
            key = hashlib.sha256(identity[1].encode()).hexdigest()[:24]
            opaque = re.search(r"(?:[?&])dt_id=([^&]+)", link)[1]
            if not jobs and opaque in formatted:
                jobs[opaque] = (urljoin(PUBLIC, link), code, districts)
            labs.append(
                {
                    "id": "jjm/" + key,
                    "name": labname,
                    "state": name,
                    "district": formatted.get(opaque),
                    "lab_type": operator or None,
                    "listed_parameters": int(n),
                    "source": urljoin(PUBLIC, link),
                }
            )
        return (
            {
                "state": name,
                "source_rows": len(parser.rows),
                "without_identity_or_count": omitted,
            },
            labs,
            jobs,
        )

    labs = {}
    audit = []
    repeat = 0
    district_jobs = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for state, rows, jobs in pool.map(state_search, states.items()):
            district_jobs.update(jobs)
            audit.append(state)
            for lab in rows:
                prev = labs.get(lab["id"])
                if prev is not None:
                    if prev != lab:
                        raise ValueError("Inconsistent lab ID " + lab["id"])
                    repeat += 1
                labs[lab["id"]] = lab
    with ThreadPoolExecutor(max_workers=5) as pool:
        district_names = dict(pool.map(resolve_district, district_jobs.items()))
    for opaque, district in district_names.items():
        url = district_jobs[opaque][0]
        example = next(lab for lab in labs.values() if lab["source"] == url)
        if not district or example["district"] != district:
            raise ValueError("Public lab detail and district dropdown disagree")
    for lab in labs.values():
        lab["location"] = ", ".join(
            filter(None, [lab["district"], lab["state"], "India"])
        )
    return {
        "source": PUBLIC,
        "publisher": "Department of Drinking Water and Sanitation, Ministry of Jal Shakti, Government of India",
        "reviewed_on": datetime.now(timezone.utc).date().isoformat(),
        "method": "Public state searches with the district left blank. Include named rows with a facility-specific parameter page and a numeric parameter count. Deduplicate by the directory's lab identifier. The reported parameter count does not specify which tests a lab can sell.",
        "booking": "discovery_only",
        "state_queries": audit,
        "duplicate_rows": repeat,
        "independent_district_checks": len(district_names),
        "labs": sorted(labs.values(), key=lambda r: (r["state"], r["name"], r["id"])),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path)
    p.add_argument("--output", type=Path, default=ROOT / "jjm.json")
    args = p.parse_args()
    with TemporaryDirectory() as tmp:
        cache = args.cache or Path(tmp)
        cache.mkdir(exist_ok=True, parents=True)
        data = build(cache)
        temp = args.output.with_suffix(".tmp")
        temp.write_text(
            json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n"
        )
        temp.replace(args.output)
        print("States:", len(data["state_queries"]), "labs:", len(data["labs"]))
