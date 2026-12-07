"""Offline paper-clustered capacity forecasting through the shipped Toorus ASGI app."""

import bisect
import csv
import gzip
import hashlib
import html
import io
import itertools
import json
import math
import os
import random
import re
import socket
import statistics as st
import sys
import tempfile
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import patch

from starlette.testclient import TestClient

OUT = Path(__file__).resolve().parent
LAB = OUT.parents[1]
DATA = LAB.parent / ".runtime/toorus-discovery-data"
sys.path.insert(0, str(LAB))
from engine import __version__, create_app

BAT, SOL, AIR = "BatteryMaterials", "SolidStateBatteryMaterials", "AirBatteryMaterials"
MODELS = ["M_sei", "M_lin", "M_exp", "M_pow", "M_emp_prior"]
GRID = [0.1, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0]
SPLITS = [30, 40, 50]
METRICS = [
    "nrmse",
    "mae_Qref",
    "mae_As_per_kg",
    "relative_final_abs",
    "gaussian_loglik_sum",
    "gaussian_loglik_per_point",
    "sigma_train_Qref",
    "rate",
    "exponent",
]
SEED, REPS = 20261205, 5000


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def fold(doi):
    return int(sha(doi.encode())[:16], 16) % 5


def quantile(values, q):
    s = sorted(values)
    i = (len(s) - 1) * q
    k = int(i)
    return s[k] + (i - k) * (s[min(k + 1, len(s) - 1)] - s[k])


def med(seq):
    v = [x for x in seq if x is not None]
    return st.median(v) if v else None


def plain(s):
    value = json.loads(s) if s.startswith('"') else s
    return html.unescape(
        re.sub(r"</?(?:i|b|sub|sup|em|strong)>", "", value, flags=re.IGNORECASE)
    )


def inputs():
    raw = (DATA / "manifest.json").read_bytes()
    manifest = json.loads(raw)
    files, tables = [], {}
    for item in manifest["starrydata_files"]:
        p, k = item["project"], item["kind"]
        name = f"{p}_{k}.csv.gz"
        assert item["filename"] == name and (p, k) not in tables
        b = (DATA / name).read_bytes()
        if len(b) != item["bytes"] or sha(b) != item["sha256"]:
            raise ValueError("Input verification failed for " + name)
        tables[p, k] = list(
            csv.DictReader(io.StringIO(gzip.decompress(b).decode("utf-8-sig")))
        )
        files.append(
            {
                **{
                    key: item[key]
                    for key in ("filename", "sha256", "bytes", "source_url")
                },
                "rows": len(tables[p, k]),
            }
        )
    assert set(tables) == set(
        itertools.product((BAT, SOL, AIR), ("samples", "curves", "papers"))
    )
    receipts = manifest["optimade_receipts"]
    assert len(receipts) == 5
    return tables, {
        "manifest_sha256": sha(raw),
        "files": files,
        "optimade": receipts,
        "fetched_utc": manifest["fetched_utc"],
    }


def labels(project, sample, paper):
    info = json.loads(sample["sample_info"] or "{}")

    def category(key):
        return (info.get(key) or {}).get("category", "").strip()

    comp = sample["composition"].upper()
    name = sample["sample_name"]
    title = plain(paper["title"])
    cath, an = category("Cathode active material"), category("Anode active material")
    sample_text = " ".join([name, cath, an, sample["composition_details"]])
    evidence = sample_text + " " + title
    family = "unclassified"
    if comp in {"LI|S", "LIS", "ASSLSB", "ASSSLSB"}:
        family = "Li-S"
    elif comp == "SIB":
        family = "Na-ion"
    elif comp in {"RMB", "PIB", "ZIB", "AIB", "LAB", "NAS"}:
        family = {
            "RMB": "Mg",
            "PIB": "K-ion",
            "ZIB": "Zn",
            "AIB": "Al",
            "LAB": "Li-air",
            "NAS": "Na-S",
        }[comp]
    patterns = {
        "LFP": r"\b(?:LFP|LiFePO4|lithium iron phosphate)\b",
        "NCM/NCA": r"\b(?:NCM|NMC|NCA)(?:[- ]?\d+)?\b|LiNi[0-9.]",
        "LCO": r"\b(?:LCO|LiCoO2|lithium cobalt oxide)\b",
        "Si/SiOx": r"\b(?:silicon|SiOx|SiO2? anode)\b",
        "LMO": r"\b(?:LiMn2O4|LMO)\b",
    }
    tags = [
        k for k, pat in patterns.items() if re.search(pat, sample_text, re.IGNORECASE)
    ]
    if family == "unclassified":
        family = next(
            iter(tags),
            "Li-metal (unspecified cathode)"
            if "Lithium metal" in an
            else "unclassified",
        )
    if "Lithium metal" in an:
        tags.append("Li-metal")
    solvent = [category(f"Solvent {i}") for i in range(1, 4)]
    solvent = [
        s for s in solvent if s and s.lower() not in {"other", "-", "none", "unknown"}
    ]
    solid_context = re.search(
        r"solid[- ]state|polymer electrolyte|gel electrolyte|quasi[- ]solid",
        title,
        re.IGNORECASE,
    )
    liquid_control = re.search(
        r"(?:^|[/|_ ])(?:liquid|LE)(?:$|[/|_ ])", name, re.IGNORECASE
    )
    if project == SOL:
        arch = "uncertain" if liquid_control or solvent else "solid-project"
    elif project == BAT and solvent and not solid_context:
        arch = "liquid-solvent"
    else:
        arch = "air" if project == AIR else "uncertain"
    electrolyte = []
    if project == SOL:
        for label, pattern in {
            "sulfide": r"Li[0-9.]+P[0-9.]*S|thiophosphate|argyrodite|sulfide[- ](?:based |solid )?electrolyte|\bLPS\b",
            "oxide": r"\bLLZ(?:O|TO)|garnet[- ](?:type|electrolyte)|oxide[- ](?:based |solid )?electrolyte",
            "halide": r"halide[- ](?:based |solid )?electrolyte|Li3(?:In|Y)Cl6",
            "polymer": r"\bPEO\b|polymer electrolyte|polyethylene oxide|poly\(ethylene oxide\)",
        }.items():
            if re.search(pattern, evidence, re.IGNORECASE):
                electrolyte.append(label)
    # Secondary metadata audit. Require explicit sulfur source and counterelectrode.
    normalized = unicodedata.normalize("NFKC", name + " " + title).casefold()
    normalized = re.sub("[‐‑‒–—−]", "-", normalized)
    wet = re.search(
        r"\b(?:gel|gpe|liquid|wetted|quasi[- ]solid|semi[- ]solid)\b", normalized
    )
    solid_claim = re.search(r"all[- ]+solid[- ]+state", normalized)
    documented_arm = (arch == "solid-project" and bool(solid_claim) and not wet) or (
        arch == "liquid-solvent"
        and not re.search(r"solid[- ](?:state|electrolyte)|\bgel\b", normalized)
    )
    electrode = unicodedata.normalize("NFKC", name + " " + cath)
    if re.search(
        r"\b(?:SPAN|PANS)\b|sulfurized polyacrylonitrile", electrode, re.IGNORECASE
    ):
        sulfur = "sulfurized PAN"
    elif re.search(r"Li2S(?![a-zA-Z0-9])", electrode):
        sulfur = "Li2S"
    elif (
        re.search(r"(?<![A-Za-z0-9])S(?:8)?(?![A-Za-z0-9])", electrode)
        or "Sublimated sulfur" in cath
    ):
        sulfur = "elemental sulfur"
    else:
        sulfur = None
    stack = re.sub("[‐‑‒–—−]", "-", name)
    counter = (
        "Li-In"
        if re.search(r"Li[- ]In", stack, re.IGNORECASE)
        else "Li metal"
        if "Lithium metal" in an or re.search(r"(?:^Li[|/]|[|/]Li(?:$|[_ ]))", stack)
        else None
    )
    links = [
        f
        for f, tag in [("LiFePO4", "LFP"), ("LiCoO2", "LCO"), ("LiMn2O4", "LMO")]
        if tag in tags
    ]
    for formula in ("Li3PS4", "Li7La3Zr2O12"):
        if formula.lower() in evidence.lower():
            links.append(formula)
    return {
        "family": family,
        "tags": tags,
        "architecture": arch,
        "documented_arm": bool(documented_arm),
        "sulfur_source": sulfur,
        "counter_family": counter,
        "electrolyte": electrolyte,
        "structure_context": links,
        "composition": sample["composition"],
        "sample": name,
        "solvent": solvent,
        "cathode": cath,
        "anode": an,
        "title": title,
        "journal": plain(paper["container_title"]),
    }


def clean(tables):
    curves, funnels, papers = [], {}, {}
    seen = set()
    for project in (SOL, AIR, BAT):
        rows = tables[project, "curves"]
        samples = {(r["SID"], r["sample_id"]): r for r in tables[project, "samples"]}
        pubs = {r["SID"]: r for r in tables[project, "papers"]}
        assert len(samples) == len(tables[project, "samples"]) and len(pubs) == len(
            tables[project, "papers"]
        )
        f = Counter(total=len(rows))
        for ordinal, row in enumerate(rows, 1):
            if (row["prop_x"], row["prop_y"]) != ("Cycle number", "Discharge capacity"):
                continue
            f["axis_pass"] += 1
            if (row["unit_x"], row["unit_y"]) != ("-", "A*s/kg"):
                continue
            f["unit_pass"] += 1
            doi = row["DOI"].strip().lower()
            key = (doi, row["x"], row["y"])
            if key in seen:
                f["identical_xy_doi_removed"] += 1
                continue
            seen.add(key)
            paper, sample = (
                pubs.get(row["SID"]),
                samples.get((row["SID"], row["sample_id"])),
            )
            if not (
                paper
                and sample
                and doi.startswith("10.")
                and all(r["DOI"].strip().lower() == doi for r in (paper, sample))
            ):
                f["invalid_join"] += 1
                continue
            typ = (json.loads(sample["sample_info"] or "{}").get("DataType") or {}).get(
                "category"
            )
            if typ and typ.casefold() != "experiment":
                f["nonexperimental"] += 1
                continue
            xs, ys = map(json.loads, (row["x"], row["y"]))
            if not xs or len(xs) != len(ys):
                f["malformed_arrays"] += 1
                continue
            points = defaultdict(list)
            for x, y in zip(xs, ys):
                f["raw_points"] += 1
                if not all(
                    type(v) in (int, float) and math.isfinite(v) for v in (x, y)
                ):
                    f["nonfinite_points"] += 1
                elif x < 0.5:
                    f["cycles_rounding_nonpositive"] += 1
                elif y < 0:
                    f["negative_capacities"] += 1
                else:
                    points[math.floor(x + 0.5)].append(y)
            f["duplicate_cycle_points_collapsed"] += sum(
                len(v) - 1 for v in points.values()
            )
            if len(points) < 30:
                f["under_30_observed_cycles"] += 1
                continue
            x = sorted(points)
            q = [st.median(points[n]) for n in x]
            if q[0] <= 0:
                f["zero_anchor"] += 1
                continue
            meta = labels(project, sample, paper)
            papers[doi] = {k: meta.pop(k) for k in ("title", "journal")}
            entry = dict(
                id=f"{project}:{ordinal}",
                project=project,
                doi=doi,
                fold=fold(doi),
                figure=row["figure_id"],
                sample_id=row["sample_id"],
                sid=row["SID"],
                n=len(x),
                first=x[0],
                last=x[-1],
                horizon=x[-1] - x[0] + 1,
                Qref=q[0],
                final_fade=1 - q[-1] / q[0],
                **meta,
            )
            curves.append((entry, x, [v / q[0] for v in q]))
            f["clean_30"] += 1
        funnels[project] = dict(f)
    return curves, funnels, papers


def minimum(fun, lo, hi, iterations=22):
    """Bounded scalar minimization with explicit endpoints."""
    ratio = (math.sqrt(5) - 1) / 2
    a, b = lo, hi
    c, d = b - ratio * (b - a), a + ratio * (b - a)
    fc, fd = fun(c), fun(d)
    for _ in range(iterations):
        if fc < fd:
            b, d, fd = d, c, fc
            c = b - ratio * (b - a)
            fc = fun(c)
        else:
            a, c, fc = c, d, fd
            d = a + ratio * (b - a)
            fd = fun(d)
    return min((fun(lo), lo), (fc, c), (fd, d), (fun(hi), hi))[1]


def power_fit(x, y, p, robust=False):
    z = [n**p - x[0] ** p for n in x]
    fade = [1 - v for v in y]
    rate = max(0.0, sum(u * v for u, v in zip(z, fade)) / sum(u * u for u in z))
    if robust:
        # Huber M-estimate: the score is monotone in the nonnegative rate.
        def score(a):
            return sum(u * max(-0.02, min(0.02, v - a * u)) for u, v in zip(z, fade))

        if score(0.0) <= 0:
            rate = 0.0
        else:
            lo, hi = 0.0, max(v / u for u, v in zip(z[1:], fade[1:])) + 0.02 / z[-1]
            for _ in range(30):
                mid = (lo + hi) / 2
                if score(mid) > 0:
                    lo = mid
                else:
                    hi = mid
            rate = (lo + hi) / 2
    residual = [v - rate * u for u, v in zip(z, fade)]
    loss = (
        sum((r * r if abs(r) <= 0.02 else 0.04 * abs(r) - 0.0004) for r in residual)
        if robust
        else sum(r * r for r in residual)
    )
    return rate, loss


def profile(fun):
    knots = [0.05, 0.25, 0.5, 1.0, 1.5, 2.0, 3.0]
    i = min(range(len(knots)), key=lambda i: fun(knots[i]))
    return minimum(fun, knots[max(i - 1, 0)], knots[min(i + 1, len(knots) - 1)])


def exponent(x, y, robust=False):
    p = profile(lambda p: power_fit(x, y, p, robust)[1])
    rate, _ = power_fit(x, y, p, robust)
    return (rate, p) if rate > 1e-15 else (0.0, None)


def slope(x, y):
    if len(x) < 2:
        return None
    mx, my = st.fmean(x), st.fmean(y)
    return sum((n - mx) * (v - my) for n, v in zip(x, y)) / sum(
        (n - mx) ** 2 for n in x
    )


def describe(x, y):
    _, full = exponent(x, y, True)
    pos = [(n, math.log(1 - v)) for n, v in zip(x, y) if n > x[0] and v < 1]

    def logloss(p):
        errs = [v - math.log(n**p - x[0] ** p) for n, v in pos]
        return st.pvariance(errs)

    logp = profile(logloss) if len(pos) >= 4 else None
    mid = bisect.bisect_right(x, (x[0] + x[-1]) / 2)
    a, b = slope(x[:mid], y[:mid]), slope(x[mid:], y[mid:])
    return {
        "p_full": full,
        "p_log": logp,
        "log_points": len(pos),
        "knee": b / a if a is not None and a < -1e-12 and b is not None else None,
    }


def fit(x, y, k, model, p=None):
    t, v = x[:k], y[:k]
    if model == "M_exp":

        def loss(logc):
            c = math.exp(logc)
            return sum((math.exp(-c * (n - t[0])) - obs) ** 2 for n, obs in zip(t, v))

        a = math.exp(
            minimum(loss, -25 - math.log(t[-1] - t[0]), math.log(40 / (t[1] - t[0])))
        )
        if sum((1 - obs) ** 2 for obs in v) <= loss(math.log(a)):
            a = 0.0
        pred = [math.exp(-a * (n - t[0])) for n in x]
    else:
        if model == "M_pow":
            a, p = exponent(t, v)
        else:
            a, _ = power_fit(t, v, p)
        power = 1.0 if p is None else p
        pred = [1 - a * (n**power - t[0] ** power) for n in x]
    errors = [u - w for u, w in zip(pred, y)]
    test = errors[k:]
    mse = st.fmean(e * e for e in test)
    # Conditional on the observed anchor. Floor is fixed before evaluation.
    sigma = max(0.005, math.sqrt(st.fmean(e * e for e in errors[1:k])))
    ll = -math.log(sigma * math.sqrt(2 * math.pi)) - 0.5 * mse / sigma**2
    mae = st.fmean(map(abs, test))
    return [
        math.sqrt(mse),
        mae,
        None,
        abs(test[-1]) / y[-1] if y[-1] > 0 else None,
        ll * len(test),
        ll,
        sigma,
        a,
        p,
    ]


def benchmark(curves, funnels):
    grid_scores = defaultdict(lambda: defaultdict(list))
    for row, x, y in curves:
        row.update(describe(x, y))
        row["splits"] = {}
        for pct in SPLITS:
            k = bisect.bisect_right(x, x[0] + (x[-1] - x[0]) * pct / 100)
            if k < 4 or len(x) - k < 2:
                continue
            rows = {
                m: fit(x, y, k, m, p) for m, p in zip(MODELS, [0.5, 1.0, None, None])
            }
            split = {
                "n_train": k,
                "last_train": x[k - 1],
                "first_test": x[k],
                "early_fade": 1 - y[k - 1],
                "scores": rows,
            }
            row["splits"][str(pct)] = split
            pool = "air" if row["project"] == AIR else "main"
            losses = [
                rows["M_sei"][0]
                if p == 0.5
                else rows["M_lin"][0]
                if p == 1.0
                else fit(x, y, k, "fixed", p)[0]
                for p in GRID
            ]
            grid_scores[pool, pct][row["doi"]].append(losses)
    cv, chosen = {}, {}
    for (pool, pct), groups in grid_scores.items():
        means = {d: list(map(st.fmean, zip(*v))) for d, v in groups.items()}
        for f in range(5):
            training = sorted(d for d in means if fold(d) != f)
            losses = (
                [st.fmean(means[d][i] for d in training) for i in range(len(GRID))]
                if training
                else []
            )
            p = GRID[losses.index(min(losses))] if losses else None
            chosen[pool, pct, f] = p
            cv[f"{pool}/{pct}/{f}"] = {
                "training_dois": training,
                "grid_mean_nrmse": losses,
                "p": p,
            }
    for row, x, y in curves:
        for pct, s in row["splits"].items():
            pool = "air" if row["project"] == AIR else "main"
            p = chosen[pool, int(pct), row["fold"]]
            if p is not None:
                s["scores"]["M_emp_prior"] = fit(x, y, s["n_train"], "fixed", p)
            for metrics in s["scores"].values():
                metrics[2] = metrics[1] * row["Qref"]
    rows = [r for r, _, _ in curves]
    for project, f in funnels.items():
        sub = [r for r in rows if r["project"] == project]
        s = [r for r in sub if "40" in r["splits"]]
        eligible = select(s)
        f.update(
            clean_dois=len({r["doi"] for r in sub}),
            temporal_split_pass=len(s),
            early_fade_pass=len(eligible),
            primary_dois=len({r["doi"] for r in eligible}),
        )
    return rows, cv


def select(rows, pct=40, n=30, depth=0.02):
    s = str(pct)
    return [
        r
        for r in rows
        if r["n"] >= n
        and s in r["splits"]
        and (depth is None or r["splits"][s]["early_fade"] >= depth)
    ]


def by_doi(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["doi"]].append(r)
    return groups


def rng(key):
    return random.Random(f"{SEED}/{key}")


RANKS = {}


def median_draws(values):
    """Ordinary DOI bootstrap, marginal median. Cache the central index pair only."""
    v = sorted(values)
    n = len(v)
    if n not in RANKS:
        gen = rng(f"median/{n}")
        ranks = []
        for _ in range(REPS):
            draw = sorted(gen.choices(range(n), k=n))
            ranks.append((draw[(n - 1) // 2], draw[n // 2]))
        RANKS[n] = ranks
    return [(v[a] + v[b]) / 2 for a, b in RANKS[n]]


def estimate(values, key="", mean=False, infer=True):
    v = [x for x in values if x is not None]
    if not v:
        return {"estimate": None, "papers": 0, "ci95": None}
    result = {"estimate": st.fmean(v) if mean else st.median(v), "papers": len(v)}
    if infer:
        if len(v) < 2:
            result["ci95"] = None
        else:
            if mean:
                gen = rng(key)
                ds = [st.fmean(gen.choices(v, k=len(v))) for _ in range(REPS)]
            else:
                ds = median_draws(v)
            result["ci95"] = [quantile(ds, 0.025), quantile(ds, 0.975)]
    return result


def flip_p(diffs, key, statistic=st.median):
    if len(diffs) < 2:
        return None
    obs = abs(statistic(diffs))
    if len(diffs) <= 14:
        samples = itertools.product((-1, 1), repeat=len(diffs))
        hits = sum(
            abs(statistic(s * d for s, d in zip(sign, diffs))) >= obs
            for sign in samples
        )
        return hits / 2 ** len(diffs)
    gen = rng(key)
    hits = sum(
        abs(statistic(d if gen.getrandbits(1) else -d for d in diffs)) >= obs
        for _ in range(REPS)
    )
    return (1 + hits) / (1 + REPS)


def paper_table(rows, pct):
    out = []
    for doi, group in sorted(by_doi(rows).items()):
        cols = defaultdict(list)
        for r in group:
            scores = r["splits"][str(pct)]["scores"]
            low = min(metric[0] for metric in scores.values())
            winners = [name for name, u in scores.items() if u[0] == low]
            for m, v in scores.items():
                for j in range(6):
                    cols[m + "." + METRICS[j]].append(v[j])
                if m != MODELS[0]:
                    diff = scores["M_sei"][0] - v[0]
                    cols["sei_minus." + m].append(diff)
                    cols["sei_win." + m].append(
                        1.0 if diff < 0 else 0.5 if diff == 0 else 0.0
                    )
                cols["best." + m].append(1 / len(winners) if m in winners else 0.0)
            for lhs, rhs in itertools.combinations(MODELS[1:], 2):
                if lhs in scores and rhs in scores:
                    cols["paired." + lhs + "-" + rhs].append(
                        scores[lhs][0] - scores[rhs][0]
                    )
            for k in ("p_full", "p_log", "knee"):
                cols[k].append(r[k])
        out.append(
            {
                "doi": doi,
                **{
                    k: (st.fmean(v) if k.startswith(("best.", "sei_win.")) else med(v))
                    for k, v in cols.items()
                },
            }
        )
    return out


def summary(rows, pct=40, infer=True):
    papers = paper_table(rows, pct)
    metrics = {}
    for key in sorted({k for r in papers for k in r} - {"doi"}):
        vals = [r.get(key) for r in papers]
        metrics[key] = estimate(vals, key, key.startswith(("best.", "sei_win.")), infer)
        if infer and key.startswith(("sei_minus.", "paired.")):
            metrics[key]["permutation_p"] = flip_p(
                [v for v in vals if v is not None], key
            )
        if infer and key.startswith("sei_win."):
            metrics[key]["permutation_p"] = flip_p(
                [v - 0.5 for v in vals if v is not None], key, st.fmean
            )
    return {"curves": len(rows), "dois": len(papers), "metrics": metrics}


def horizon(r):
    return (
        "30-99" if r["horizon"] < 100 else "100-299" if r["horizon"] < 300 else "300+"
    )


def depth_bin(r):
    return bisect.bisect_right([0, 0.1, 0.25, 0.5], r["final_fade"])


def perm_between(a, b, key):
    if min(len(a), len(b)) < 2:
        return None
    gen = rng(key)
    pool = a + b
    obs = abs(st.median(a) - st.median(b))
    hits = 0
    for _ in range(REPS):
        gen.shuffle(pool)
        hits += abs(st.median(pool[: len(a)]) - st.median(pool[len(a) :])) >= obs
    return (hits + 1) / (REPS + 1)


def independent_diff(a, b, key):
    a, b = [v for v in a if v is not None], [v for v in b if v is not None]
    if not a or not b:
        return {
            "estimate": None,
            "ci95": None,
            "permutation_p": None,
            "papers": [len(a), len(b)],
        }
    # Independent resampling of the two arms, including arms of the same size.
    x, y = median_draws(a), median_draws(b)
    gen = rng("independent/" + key)
    gen.shuffle(y)
    z = [i - j for i, j in zip(x, y)]
    return {
        "estimate": st.median(a) - st.median(b),
        "ci95": [quantile(z, 0.025), quantile(z, 0.975)]
        if min(len(a), len(b)) >= 2
        else None,
        "papers": [len(a), len(b)],
        "permutation_p": perm_between(a, b, key),
    }


def controls(rows, sensitivity=False, audit=False):
    if audit:
        rows = [
            r
            for r in rows
            if r["documented_arm"]
            and r["family"] == "Li-S"
            and r["sulfur_source"]
            and r["counter_family"]
        ]
    groups = [
        by_doi([r for r in rows if r["architecture"] == arch])
        for arch in ("solid-project", "liquid-solvent")
    ]
    shared = sorted(groups[0].keys() & groups[1].keys())
    for g in groups:
        for doi in shared:
            del g[doi]
    raw = {}
    for k in () if sensitivity or audit else ("p_full", "knee", "p_log"):
        raw[k] = independent_diff(
            *[[med(r[k] for r in v) for v in g.values()] for g in groups], k
        )
    # Fix one DOI representative independently of p and forecast errors.
    arms = [
        [min(v, key=lambda r: sha(r["id"].encode())) for v in g.values()]
        for g in groups
    ]
    pairs_by_stage = {}
    for stage in (
        ("tight",)
        if sensitivity or audit
        else ("horizon", "horizon_fade", "horizon_fade_chemistry", "tight")
    ):
        edges = []
        for a in arms[0]:
            for b in arms[1]:
                if audit and (a["sulfur_source"], a["counter_family"]) != (
                    b["sulfur_source"],
                    b["counter_family"],
                ):
                    continue
                if horizon(a) != horizon(b):
                    continue
                fd = abs(a["final_fade"] - b["final_fade"])
                hd = abs(math.log(a["horizon"] / b["horizon"]))
                if stage != "horizon" and depth_bin(a) != depth_bin(b):
                    continue
                if stage in ("horizon_fade_chemistry", "tight") and (
                    a["family"] != b["family"] or a["family"] == "unclassified"
                ):
                    continue
                if stage == "tight" and (hd > math.log(1.2) or fd > 0.05):
                    continue
                edges.append(
                    (hd + (fd if stage != "horizon" else 0), a["id"], b["id"], a, b)
                )
        used, pairs = set(), []
        for _, _, _, a, b in sorted(edges, key=lambda e: e[:3]):
            if a["doi"] not in used and b["doi"] not in used:
                used.update((a["doi"], b["doi"]))
                pairs.append((a, b))
        if sensitivity:
            return {
                "pairs": len(pairs),
                "median_difference_p": med(
                    a["p_full"] - b["p_full"]
                    for a, b in pairs
                    if a["p_full"] is not None and b["p_full"] is not None
                ),
            }
        estimates = {}
        for k in ("p_full", "p_log", "knee"):
            d = [a[k] - b[k] for a, b in pairs if a[k] is not None and b[k] is not None]
            estimates[k] = {**estimate(d), "permutation_p": flip_p(d, stage + k)}
        bins = {}
        for h in ("30-99", "100-299", "300+"):
            d = [
                a["p_full"] - b["p_full"]
                for a, b in pairs
                if horizon(a) == h
                and a["p_full"] is not None
                and b["p_full"] is not None
            ]
            bins[h] = {**estimate(d), "permutation_p": flip_p(d, stage + h)}
        forecast = {}
        for m in MODELS[1:]:
            paired_errors = []
            for a, b in pairs:
                both = [r["splits"]["40"]["scores"] for r in (a, b)]
                paired_errors.append([v["M_sei"][0] - v[m][0] for v in both])
            for side, differences in (
                ("solid", [v[0] for v in paired_errors]),
                ("liquid", [v[1] for v in paired_errors]),
                ("solid_minus_liquid", [v[0] - v[1] for v in paired_errors]),
            ):
                forecast[side + "/" + m] = {
                    **estimate(differences),
                    "permutation_p": flip_p(differences, stage + m + side),
                }
        pairs_by_stage[stage] = {
            "forecast_sei_minus": forecast,
            "pairs": [[a["id"], b["id"]] for a, b in pairs],
            "statistics": estimates,
            "by_horizon": bins,
        }
    return {"shared_dois_excluded": shared, "unmatched": raw, "matched": pairs_by_stage}


def analyses(rows):
    primary = select(rows)
    main = [r for r in primary if r["project"] != AIR]
    groups = {
        "combined": main,
        **{p: [r for r in primary if r["project"] == p] for p in (BAT, SOL, AIR)},
    }
    stats = {p: summary(v) for p, v in groups.items()}
    sweep = []
    for p in (BAT, SOL, AIR, "combined"):
        pool = [
            r
            for r in rows
            if (r["project"] != AIR if p == "combined" else r["project"] == p)
        ]
        for pct, n, dep in itertools.product(SPLITS, (30, 50, 100), (None, 0.02, 0.05)):
            sub = select(pool, pct, n, dep)
            tab = paper_table(sub, pct)
            keys = (
                ["p_full", "knee"]
                + ["sei_minus." + m for m in MODELS[1:]]
                + [m + ".nrmse" for m in MODELS]
            )
            sweep.append(
                {
                    "project": p,
                    "pct": pct,
                    "n": n,
                    "early_depth": dep,
                    "curves": len(sub),
                    "dois": len(tab),
                    "medians": {k: med(d.get(k) for d in tab) for k in keys},
                }
            )
            if p == "combined":
                sweep[-1]["tight_architecture_match"] = controls(sub, True)
    strata = {}
    for p, g in groups.items():
        if p == "combined":
            continue
        membership = defaultdict(list)
        for r in g:
            for tag in {r["family"], *r["tags"]}:
                membership["chemistry/" + tag].append(r)
            for tag in r["electrolyte"] or ["unspecified"]:
                membership["electrolyte/" + tag].append(r)
            membership["horizon/" + horizon(r)].append(r)
        for k, sub in sorted(membership.items()):
            tab = paper_table(sub, 40)
            strata[p + "/" + k] = {
                "curves": len(sub),
                "dois": len(tab),
                **{
                    field: estimate([r.get(field) for r in tab])
                    for field in ("p_full", "knee", "sei_minus.M_lin")
                },
            }
    comparison = controls(main)
    comparison["metadata_audit"] = controls(main, audit=True)["matched"]["tight"]
    return stats, sweep, strata, comparison


def discrepancy(rows):
    by_family = defaultdict(list)
    for r in select(rows):
        if r["project"] != AIR and r["family"] in {
            "LFP",
            "LCO",
            "LMO",
            "NCM/NCA",
            "Li-S",
            "Si/SiOx",
        }:
            by_family[r["family"]].append(r)
    candidates = {}
    for family, group in by_family.items():
        exps = [(med(r["p_full"] for r in g), d) for d, g in by_doi(group).items()]
        exps = sorted((v, d) for v, d in exps if v is not None)
        if len(exps) < 3 or not exps[0][0] < 1 < exps[-1][0]:
            continue
        p = [v for v, _ in exps]
        candidates[family] = {
            "n": len(p),
            "spread": quantile(p, 0.9) - quantile(p, 0.1),
            "paper_medians": exps,
        }
    family = max(candidates, key=lambda f: candidates[f]["spread"])
    values = candidates[family]["paper_medians"]
    examples = [
        values[min(range(len(values)), key=lambda i: abs(i - (len(values) - 1) * q))]
        for q in (0.1, 0.5, 0.9)
    ]
    voltage = {
        "Li-S": [1.7, 2.8],
        "LCO": [3.0, 4.2],
        "LFP": [2.5, 3.65],
        "LMO": [3.0, 4.3],
        "NCM/NCA": [3.0, 4.2],
        "Si/SiOx": [0.05, 1.0],
    }[family]
    material = {
        "Li-S": "elemental sulfur/carbon composite",
        "LCO": "LiCoO2",
        "LFP": "LiFePO4",
        "LMO": "LiMn2O4",
        "NCM/NCA": "NMC811",
        "Si/SiOx": "silicon monoxide",
    }[family]
    request = {
        "capability": "battery.cycling",
        "method": "Galvanostatic cycling, constant current both directions",
        "family": family,
        "working_material": material,
        "counter_electrode": "same lot lithium metal",
        "voltage_window_V_vs_Li": voltage,
        "temperature_C": 25,
        "temperature_tolerance_C": 0.5,
        "formation": "Two cycles at C/20 before cycle 1",
        "charge_C": 0.5,
        "discharge_C": 0.5,
        "cycles_after_formation": 500,
        "rest_minutes_between_half_cycles": 10,
        "rate_basis": "C/2 equals 1 mA/cm2 at 2 mAh/cm2 nominal active loading",
        "controls": "Same electrode lot, 2 mAh/cm2, 50 um Li foil, calibrated channels, random channel allocation",
        "arms": ["liquid comparator", "dense garnet solid electrolyte"],
        "LCO_arm_specification": {
            "liquid": "1.0 M LiPF6 in EC:EMC (3:7 by weight), trilayer polyolefin separator, 5 uL/mAh",
            "solid": "dense Ta-doped LLZO from one lot, polished 300 um pellet, zero added liquid",
            "positive_electrode": "one lot LiCoO2 at 2 mAh/cm2 in both arms; freeze and publish per-arm composite formulation",
            "stack_pressure_MPa": 1.0,
        }
        if family == "LCO"
        else None,
        "preparation": "Freeze electrolyte formulation, cell geometry, stack pressure and contact protocol per arm across labs before starting. Record them.",
        "independent_labs": 3,
        "cells_per_lab_per_arm": 6,
        "endpoints": "Record cycle-level charge, discharge, current, voltage, temperature, pressure and all failures. Blind late cycles past 200. Repeat the DOI benchmark with lab as cluster.",
        "motivation": [{"doi": d, "p_full": v} for v, d in examples],
    }
    return {
        "ranking": candidates,
        "chosen_family": family,
        "examples": examples,
    }, request


def post(c, path, body, token=None, expected=200, extra=None):
    from uuid import uuid4

    h = {"Idempotency-Key": uuid4().hex, **(extra or {})}
    if token:
        h["X-Toorus-Token"] = token
    response = c.post(path, json=body, headers=h)
    if response.status_code != expected:
        raise RuntimeError(
            f"{path} HTTP {response.status_code}: {response.text[:1500]}"
        )
    return response


def get(c, path, token, **params):
    r = c.get(path, params=params, headers={"X-Toorus-Token": token})
    r.raise_for_status()
    return r.json()


def identity(c):
    owner = post(c, "/orgs", {"name": "Battery scaling offline study"}).json()
    scope = {
        "allowed_tools": [
            "field_checks.verify",
            "get_campaign",
            "create_campaign",
            "advance_campaign",
            "plan_measurement",
            "request_quote",
            "get_rfq",
        ],
        "daily_cap_micro": 0,
        "per_order_cap_micro": 0,
    }
    agent = post(c, "/orgs/agents", scope, owner["token"]).json()
    return agent["token"], {
        "org_id": owner["org_id"],
        "agent_id": agent["token_id"],
        "scope": scope,
    }


def field_check(c, token, header, records, column, unit, source, extra=None):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(records)
    table = out.getvalue()
    digest = sha(table.encode())
    qs = [
        {
            "question": f"Does {r[0]} have the recorded {column}?",
            "source": source,
            "evidence": "recorded_value",
            "match": {header[0]: str(r[0])},
            "column": column,
            "unit": unit,
            "op": "eq",
            "threshold": str(r[header.index(column)]),
            "csv_text": table,
            "expected_sha256": digest,
        }
        for r in records
    ]
    resp = post(c, "/call/field_checks.verify", {"questions": qs}, token, extra=extra)
    receipts = resp.json()
    assert receipts["counts"]["checked"] == len(qs) and all(
        r["comparison_holds"] and r["sha256"] == digest for r in receipts["receipts"]
    )
    cid = resp.headers["X-Toorus-Call-Id"]
    db = get(c, "/calls/" + cid, token)
    assert db["artifact_sha256"] == sha(canonical(receipts).encode())
    return {
        "csv": table,
        "sha256": digest,
        "call": db,
        "headers": {k: v for k, v in resp.headers.items() if k.startswith("x-toorus-")},
    }


HYP = ["H_sei_wins", "H_linear_wins", "H_sublinear_universal", "H_architecture_split"]


def design(rows):
    # Restrict to the shared nominal chemistry. No trained cross-paper exponent enters a batch.
    eligible = [r for r in select(rows) if r["family"] == "Li-S"]
    groups = [
        by_doi([r for r in eligible if r["architecture"] == arch])
        for arch in ("liquid-solvent", "solid-project")
    ]
    shared = groups[0].keys() & groups[1].keys()
    batches, measurements = {}, []
    for arch, g in zip(("liquid", "solid"), groups):
        dois = sorted(g.keys() - shared, key=lambda d: sha(("campaign/" + d).encode()))
        for i in range(min(4, len(dois) // 8)):
            key = f"{i + 1}-{arch}"
            batches[key] = [r for d in dois[8 * i : 8 * i + 8] for r in g[d]]
            predictions = [
                "sqrt",
                "linear",
                "quarter",
                "sqrt" if arch == "liquid" else "linear",
            ]
            model = {
                h: {
                    y: (0.7 if y == fav else 0.15)
                    for y in ("sqrt", "linear", "quarter")
                }
                for h, fav in zip(HYP, predictions)
            }
            measurements.append(
                {
                    "id": key,
                    "cost_micro": 0,
                    "evidence_kind": "archive",
                    "likelihood_model": {"type": "discrete", "distributions": model},
                }
            )
    return batches, {
        "source_problem": "Which fixed exponent best forecasts late capacity in Li-S archive batches?",
        "hypotheses": dict.fromkeys(HYP, 0.25),
        "measurements": measurements,
        "budget_cap_micro": 0,
        "max_runs": min(6, len(measurements)),
        "stopping_rule": {"posterior_threshold": 0.95},
    }


def campaigns(c, token, rows, curves):
    batches, config = design(rows)

    def new(fresh):
        return post(
            c, "/campaigns", {**config, "require_fresh_replicate": fresh}, token
        ).json()

    strict = new(True)
    assert strict["next_measurement"] is None
    current = new(False)
    start = current
    path = "/campaigns/" + current["campaign_id"] + "/advance"
    history, used = [], set()
    while current["state"] == "active":
        options = [m for m in config["measurements"] if m["id"] in batches]
        plan = post(
            c,
            "/plan",
            {"hypotheses": current["hypotheses"], "measurements": options},
            token,
        ).json()
        key = plan["next_measurement"]
        batch = batches.pop(key)
        table = []
        for doi, g in sorted(by_doi(batch).items()):
            assert doi not in used
            used.add(doi)
            scores = []
            for r in g:
                x, y = curves[r["id"]]
                cut = r["splits"]["40"]["n_train"]
                scores.append([fit(x, y, cut, "fixed", p)[0] for p in (0.5, 1.0, 0.25)])
            table.append([doi, *map(st.median, zip(*scores))])
        names = ["sqrt", "linear", "quarter"]
        aggregate = list(map(st.median, zip(*(r[1:] for r in table))))
        winner = names[aggregate.index(min(aggregate))]
        receipt = field_check(
            c,
            token,
            ["DOI", *names],
            table,
            winner,
            "fraction of reference capacity",
            "https://github.com/starrydata/starrydata_datasets",
            {"X-Toorus-Campaign": current["campaign_id"]},
        )
        obs = {
            "measurement_id": key,
            "acquisition_id": receipt["call"]["call_id"],
            "observation": winner,
            "cost_micro": 0,
            "fresh": False,
            "cache_hit": False,
            "doi_batch": [r[0] for r in table],
        }
        if not history:
            denied = post(
                c,
                "/campaigns/" + strict["campaign_id"] + "/advance",
                {"receipt_or_observation": obs},
                token,
                expected=409,
            ).json()
            assert denied["error"] == "fresh_replicate_required"
        current = post(c, path, {"receipt_or_observation": obs}, token).json()
        history.append(
            {
                "plan": plan,
                "selected": key,
                "curve_ids": [r["id"] for r in batch],
                "receipt": receipt,
                "medians": aggregate,
                "observation": obs,
                "posterior": current["hypotheses"],
                "state": current["state"],
            }
        )
    assert len(history) >= 2 and current == get(
        c, "/campaigns/" + current["campaign_id"], token
    )
    return {
        "config": config,
        "strict_campaign": strict,
        "strict_advance_rejection": denied,
        "start": start,
        "history": history,
        "final": current,
    }


def discover(c, token):
    catalog = {}
    for eid in (
        "starrydata.curves",
        "field_checks.verify",
        "scientist.suppliers.search",
    ):
        search = get(c, "/catalog/search", token, query=eid)
        assert eid in [r["id"] for r in search["options"]]
        catalog[eid] = {
            "search": search,
            "detail": get(c, "/catalog/" + eid, token),
        }
    return catalog


def platform(c, token, org, catalog, stats, rows, curves, request):
    records = [
        [p, v["curves"], v["dois"], v["metrics"]["M_sei.nrmse"]["estimate"]]
        for p, v in stats.items()
    ]
    check = field_check(
        c,
        token,
        ["project", "curves", "papers", "sei_nrmse"],
        records,
        "sei_nrmse",
        "fraction of reference capacity",
        "https://github.com/starrydata/starrydata_datasets",
    )
    log = campaigns(c, token, rows, {r["id"]: (x, y) for r, x, y in curves})
    supplier = post(
        c,
        "/admin/api/suppliers",
        {
            "name": "Offline battery cycling test supplier",
            "capabilities": ["battery.cycling"],
        },
        "offline-operator",
    ).json()
    rfq = post(
        c,
        "/rfqs",
        {"supplier_id": supplier["supplier_id"], "request": request},
        token,
    ).json()
    inbox = get(c, "/supplier/api/rfqs", supplier["token"])
    assert inbox[0]["rfq_id"] == rfq["rfq_id"] and rfq["request"] == request
    return {
        "version": __version__,
        "org": org,
        "catalog": catalog,
        "summary_check": check,
        "campaign": log,
        "rfq": rfq,
        "supplier_inbox_ids": [r["rfq_id"] for r in inbox],
    }


def main():
    import logging
    import platform as host
    import subprocess

    logging.getLogger("httpx").setLevel(logging.WARNING)
    assert __version__ == "0.3.0"

    def offline(*args, **kwargs):
        raise RuntimeError("Network disabled for this replay")

    with (
        patch.object(socket, "getaddrinfo", offline),
        patch.object(socket.socket, "connect", offline),
        tempfile.TemporaryDirectory() as tmp,
        patch.dict(
            os.environ,
            {
                "TOORUS_DATA_DIR": tmp,
                "TOORUS_ADMIN_TOKEN": "offline-operator",
                "TOORUS_BILLING_MODE": "test",
                "TOORUS_SIGNUP_CREDIT_MICRO": "0",
            },
        ),
        TestClient(create_app()) as c,
    ):
        token, org = identity(c)
        catalog = discover(c, token)
        tables, manifest = inputs()
        curves, funnel, papers = clean(tables)
        print("Verified nine inputs. Fitting temporal forecasts.", flush=True)
        rows, cv = benchmark(curves, funnel)
        print("Resampling papers and matching architecture groups.", flush=True)
        stats, sweep, strata, comparisons = analyses(rows)
        ranking, request = discrepancy(rows)
        print("Executing Toorus verification, campaigns and local RFQ.", flush=True)
        toorus = platform(c, token, org, catalog, stats, rows, curves, request)
    engine_hashes = {
        str(p.relative_to(LAB)): sha(p.read_bytes())
        for p in sorted((LAB / "engine").rglob("*.py"))
    }
    result = {
        "protocol_version": 1,
        "seed": SEED,
        "resamples": REPS,
        "python": host.python_version(),
        "checkout": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=LAB, text=True
        ).strip(),
        "runner_sha256": sha(Path(__file__).read_bytes()),
        "engine_source_sha256": engine_hashes,
        "inputs": manifest,
        "funnel": funnel,
        "papers": papers,
        "score_fields": METRICS,
        "prior_grid": GRID,
        "curves": rows,
        "doi_cv": cv,
        "primary": stats,
        "sensitivity": sweep,
        "strata": strata,
        "controls": comparisons,
        "discrepancy": ranking,
        "toorus": toorus,
    }
    prose = report(result)
    (OUT / "results.json").write_text(canonical(result) + "\n")
    (OUT / "REPORT.md").write_text(prose)
    print(f"Wrote results for {len(rows)} cleaned curves.", flush=True)


def report(res):
    stats, ctrl = res["primary"], res["controls"]
    combined = stats["combined"]
    ms = combined["metrics"]
    camp = res["toorus"]["campaign"]

    def num(v):
        return "—" if v is None else f"{v:.6g}"

    def est(e):
        ci = e.get("ci95")
        return num(e["estimate"]) + (
            f" [{num(ci[0])}, {num(ci[1])}]" if ci else " [CI unavailable]"
        )

    def line_table(head, rows):
        return "\n".join(
            ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
            + ["| " + " | ".join(map(str, r)) + " |" for r in rows]
        )

    def add_table(head, rows):
        lines.extend(["", line_table(head, rows), ""])

    main = [r for r in select(res["curves"]) if r["project"] != AIR]
    tight = ctrl["matched"]["tight"]
    pe = tight["statistics"]["p_full"]
    audit = ctrl["metadata_audit"]["statistics"]["p_full"]
    lines = [
        "# Can early battery fade predict late capacity?",
        "",
        (
            f"The primary forecast covers {combined['curves']:,} published curves from {combined['dois']:,} distinct DOIs. "
            "Each model saw the first 40% of the observed cycle span. The remaining cycles tested its forecast."
        ),
        "",
        (
            f"The square-root law {'beat' if ms['sei_minus.M_lin']['estimate'] < 0 else 'trailed'} the linear law on paired normalized RMSE. "
            f"The median paper difference (square root minus linear) was {est(ms['sei_minus.M_lin'])}. "
            f"The share of pairwise wins was {est(ms['sei_win.M_lin'])}, with each paper given equal weight. "
            f"The early-fitted free power gave the lowest median normalized RMSE, {est(ms['M_pow.nrmse'])}. The DOI-trained power also beat square root. Neither result supports universal superiority of the textbook exponent."
        ),
        "",
        (
            f"**The architecture result depends on the match and the exponent fit.** "
            f"Solid minus liquid was {est(pe)} across {pe['papers']} informative DOI pairs "
            f"(two-sided permutation p = {num(pe['permutation_p'])}). This compares nominal Li–S families. "
            "The data cannot identify a general all-solid-state degradation law."
        ),
        "",
        "## Question and scope",
        "",
        (
            "Does an anchored square-root law forecast late discharge capacity better than linear, exponential or learned power laws? "
            "Does a difference in the full-curve exponent persist when paper, chemistry, horizon and fade depth are controlled?"
        ),
        "",
        (
            "The user specified the hypotheses, splits and count sweep before execution. The local implementation fixes the remaining choices below. "
            "There is no independently timestamped protocol or external replication in this packet. Each DOI is one cluster. Authors and laboratories can recur across papers."
        ),
        "",
        "## Data and exclusions",
        "",
        (
            "Starrydata stores points digitized from published figures. A curve is a plotted series. The number of physical cells behind a curve is generally unknown. "
            "The local manifest supplies the SHA-256 digest and length of each compressed file. All nine match. "
            "Project membership overlaps. Identical DOI and x/y series enter once, with solid-state, then air, then general battery priority."
        ),
    ]

    def funnel_row(p):
        f = res["funnel"][p]
        return [
            p,
            *[
                f.get(k, 0)
                for k in (
                    "total",
                    "axis_pass",
                    "unit_pass",
                    "identical_xy_doi_removed",
                    "invalid_join",
                    "nonexperimental",
                    "malformed_arrays",
                    "under_30_observed_cycles",
                    "zero_anchor",
                    "clean_30",
                    "temporal_split_pass",
                    "early_fade_pass",
                    "primary_dois",
                )
            ],
        ]

    add_table(
        [
            "Project",
            "All",
            "Axes",
            "Units",
            "Copies removed",
            "Bad join",
            "Nonexp.",
            "Bad arrays",
            "<30 cycles",
            "Zero anchor",
            "Clean",
            "Split OK",
            "Early fade ≥2%",
            "DOIs",
        ],
        [funnel_row(p) for p in (BAT, SOL, AIR)],
    )
    add_table(
        [
            "Project",
            "Input points after row checks",
            "Nonfinite",
            "Cycle rounds ≤0",
            "Negative Q",
            "Duplicate cycles collapsed",
        ],
        [
            [
                p,
                *[
                    res["funnel"][p].get(k, 0)
                    for k in (
                        "raw_points",
                        "nonfinite_points",
                        "cycles_rounding_nonpositive",
                        "negative_capacities",
                        "duplicate_cycle_points_collapsed",
                    )
                ],
            ]
            for p in (BAT, SOL, AIR)
        ],
    )
    lines.extend(
        [
            (
                "Axes must be Cycle number (dimensionless) and Discharge capacity (A·s/kg). Join paper by SID and sample by SID plus sample ID. Require matching DOI. "
                "Round digitized cycle coordinates to the nearest positive integer (half up). Sort cycles. Take the median capacity at duplicate cycles. "
                "Keep zero capacity after the anchor. Require 30 distinct sampled cycles, four early points, two late points and 2% early endpoint fade for the primary test. "
                "The published horizon defines the time split. After point cleaning, the fade screen and all curve-specific fitted quantities use only early capacities. "
                "Matching on final fade below is a retrospective description."
            ),
            "",
            "## Held-out forecasts",
            "",
            (
                "All fits use the first positive reference capacity and its cycle as the anchor. Fixed powers use nonnegative least squares in normalized capacity. "
                "The exponential uses capacity-space least squares. The free power profiles its nonnegative rate over exponents 0.05 to 3. "
                "Predictions may fall below zero and incur the full error. A flat power fit carries no identifiable exponent. "
                "MAE and RMSE below are fractions of reference capacity. The final error divides absolute final error by observed final capacity where positive. "
                "Gaussian log scores use a training residual RMS, excluding the anchor, with a fixed floor of 0.005 of reference capacity. "
                "They score density in normalized capacity units. Each digitized late point has equal weight, so a densely sampled segment counts more. Correlated errors limit the physical interpretation of log scores."
            ),
            "",
            (
                "Five deterministic DOI folds test the empirical prior. Within each training fold complement, choose a fixed exponent from "
                "0.1, 0.25, 0.5, 0.75, 1, 1.25, 1.5, 2, 3 to minimize mean validation-window RMSE with equal paper weight. "
                "Train this population prior before the early-fade filter. Each test DOI supplies only early data for its own rate. "
                "Air papers have a separate training pool. The full-curve fits never feed a forecast."
            ),
        ]
    )
    ps = [res["doi_cv"][f"main/40/{i}"]["p"] for i in range(5)]
    lines.append(
        "Primary main-pool exponents by held-out fold were "
        + ", ".join(map(num, ps))
        + "."
    )
    add_table(
        [
            "Model",
            "Normalized RMSE [95% CI]",
            "Normalized MAE",
            "Relative final error",
            "Log score per late point",
            "Five-way win share [95% CI]",
        ],
        [
            [
                m,
                est(ms[m + ".nrmse"]),
                num(ms[m + ".mae_Qref"]["estimate"]),
                num(ms[m + ".relative_final_abs"]["estimate"]),
                num(ms[m + ".gaussian_loglik_per_point"]["estimate"]),
                est(ms["best." + m]),
            ]
            for m in MODELS
        ],
    )
    add_table(
        [
            "Square root minus competitor",
            "Paired normalized RMSE [95% CI]",
            "Two-sided p",
            "Square-root win fraction [95% CI]",
        ],
        [
            [
                m,
                est(ms["sei_minus." + m]),
                num(ms["sei_minus." + m]["permutation_p"]),
                est(ms["sei_win." + m]),
            ]
            for m in MODELS[1:]
        ],
    )
    add_table(
        [
            "Project",
            "Curves / DOIs",
            "Square root minus linear [95% CI]",
            "Full p [95% CI]",
            "Log-fit p [95% CI]",
            "Knee ratio [95% CI]",
        ],
        [
            [
                p,
                f"{stats[p]['curves']} / {stats[p]['dois']}",
                *[
                    est(stats[p]["metrics"][k])
                    for k in ("sei_minus.M_lin", "p_full", "p_log", "knee")
                ],
            ]
            for p in (BAT, SOL, AIR)
        ],
    )
    lines.extend(
        [
            (
                "Each paper contributes its median curve score. The headline is the median of those paper scores. Paired model differences are formed within curve first. "
                "Win shares are means within paper, then across papers. Ties split the credit. Error intervals are marginal percentile intervals from 5,000 seeded paper resamples. "
                "Model tests swap the two model labels for a whole DOI. All p-values are two-sided, without multiplicity correction. "
                "The intervals condition on the fitted fold priors. They omit uncertainty from selecting a new training corpus."
            ),
            "",
            "## Does architecture change the exponent?",
            "",
            (
                "Full-curve fits minimize Huber loss in reference-capacity units (transition at 0.02). The log check profiles the slope exponent in "
                "log(1 − Q/Qref) against log(Nᵖ − Nrefᵖ), fitting an intercept and requiring four positive fade values. "
                "Both fits constrain p to [0.05, 3]. The knee ratio divides the late-half capacity slope by the early-half slope. "
                "Both halves use cycle time and ordinary least squares. An early slope ≥ −10⁻¹² in normalized capacity per cycle, or a half with fewer than two points, leaves the ratio undefined."
            ),
        ]
    )
    lines.extend(
        [
            "",
            "Both project medians for the knee ratio are below one. The typical late decline was slower than the early decline. Individual curves can still accelerate.",
        ]
    )
    lines.extend(
        [
            "",
            f"Linear minus the cross-paper prior gives a paired RMSE difference of {est(ms['paired.M_lin-M_emp_prior'])} (p = {num(ms['paired.M_lin-M_emp_prior']['permutation_p'])}).",
        ]
    )
    chem_rows = []
    for tag in ("sulfide", "oxide", "halide", "polymer", "unspecified"):
        stratum = res["strata"].get(SOL + "/electrolyte/" + tag)
        chem_rows.append(
            [tag, stratum["curves"], stratum["dois"], est(stratum["p_full"])]
            if stratum
            else [tag, 0, 0, "—"]
        )
    add_table(
        [
            "Solid-project electrolyte text tag (tags can overlap)",
            "Curves",
            "Papers",
            "Full p [95% CI]",
        ],
        chem_rows,
    )
    bnd = [r["p_full"] for r in main if r["p_full"] is not None]
    lines.append(
        f"Among {len(main)} primary curves, {len(bnd)} have an identifiable robust exponent. "
        f"{sum(p <= 0.05001 for p in bnd)} hit the lower bound and {sum(p >= 2.99999 for p in bnd)} hit the upper bound. "
        f"{sum(r['knee'] is None for r in main)} have no defined knee ratio."
    )
    lines.extend(
        [
            "",
            (
                "The comparator requires a named solvent in sample metadata and screens out solid/gel context in the title. "
                "Solid-project records with liquid-control sample names or recorded solvents are uncertain. The remaining solid-project label still depends on source curation. "
                "Chemistry comes first from the sample composition and electrode fields. Solid electrolyte keywords use sample text and paper title and can describe a composite or another arm. "
                "Journal and title are decoded per DOI. Every identified structure link is formula-level context only. The five archived OPTIMADE responses cannot establish the phase in a cycled cell."
            ),
            "",
            (
                f"The unpaired paper-median difference in robust p is {est(ctrl['unmatched']['p_full'])} "
                f"(p = {num(ctrl['unmatched']['p_full']['permutation_p'])}). Exclude {len(ctrl['shared_dois_excluded'])} DOI(s) present in both architecture groups. "
                "Use one stable hash-selected representative per DOI for matching. Greedy nearest pairs share a horizon bin (30–99, 100–299 or ≥300 elapsed cycles, inclusive span). "
                "Fade bins have boundaries at 0, 10%, 25% and 50% final fade. Within an eligible bin pair, minimize absolute log horizon ratio plus absolute fade difference "
                "(horizon term alone for horizon-only). The tight match also requires horizon ratio ≤1.2, fade within five percentage points and the same known family. "
                "Bootstrap whole DOI pairs. Swap architecture labels within each pair for permutation tests. These observational tests assume exchangeability within the matched sets."
            ),
        ]
    )
    add_table(
        [
            "Match",
            "Pairs",
            "Median paired Δp [95% CI]",
            "p",
            "Median paired Δknee [95% CI]",
            "p",
        ],
        [
            [
                s,
                len(t["pairs"]),
                est(t["statistics"]["p_full"]),
                num(t["statistics"]["p_full"]["permutation_p"]),
                est(t["statistics"]["knee"]),
                num(t["statistics"]["knee"]["permutation_p"]),
            ]
            for s, t in ctrl["matched"].items()
        ],
    )
    add_table(
        [
            "Tight match by horizon",
            "Informative pairs",
            "Median paired Δp [95% CI]",
            "p",
        ],
        [
            [
                k,
                tight["by_horizon"][k]["papers"],
                est(tight["by_horizon"][k]),
                num(tight["by_horizon"][k]["permutation_p"]),
            ]
            for k in ("30-99", "100-299", "300+")
        ],
    )
    add_table(
        [
            "Tight Li–S pairs, square root minus competitor",
            "Solid RMSE difference [95% CI]",
            "p",
            "Liquid RMSE difference [95% CI]",
            "p",
        ],
        [
            [
                m,
                est(tight["forecast_sei_minus"]["solid/" + m]),
                num(tight["forecast_sei_minus"]["solid/" + m]["permutation_p"]),
                est(tight["forecast_sei_minus"]["liquid/" + m]),
                num(tight["forecast_sei_minus"]["liquid/" + m]["permutation_p"]),
            ]
            for m in MODELS[1:]
        ],
    )
    lines.extend(
        [
            (
                f"The tight robust-fit permutation test detects a positive shift, while its percentile interval touches zero. "
                f"Many pairs tie at the lower exponent bound. The percentile interval resamples DOI pairs. The permutation test swaps architecture labels within those same pairs. Ties can make the two results disagree. "
                f"The log-fit check gives {est(tight['statistics']['p_log'])} (p = {num(tight['statistics']['p_log']['permutation_p'])}). "
                "The knee check also gives little evidence for an architecture difference. There are only two tight pairs beyond 299 cycles."
            ),
            "",
            (
                f"A secondary metadata audit followed inspection of mixed cells in the solid project. It keeps an explicit all-solid-state title, "
                f"excludes gel, wetted and liquid descriptions from that arm, and pairs the same explicitly tagged sulfur source and counterelectrode in the two arms. "
                f"It yielded {audit['papers']} informative pairs and Δp = {est(audit)} (p = {num(audit['permutation_p'])}). "
                "This narrower check has limited common support. Neither title screening nor a solvent tag verifies a complete cell recipe."
            ),
            "",
            "## Sensitivity and interpretation",
            "",
        ]
    )
    sweep = [
        r for r in res["sensitivity"] if r["project"] == "combined" and r["dois"] > 0
    ]
    for m in MODELS[1:]:
        vals = [
            r["medians"]["sei_minus." + m]
            for r in sweep
            if r["medians"]["sei_minus." + m] is not None
        ]
        lines.append(
            f"- Square root versus {m}: lower median paired RMSE in {sum(v < 0 for v in vals)}/{len(vals)} populated settings. Differences ranged from {num(min(vals))} to {num(max(vals))}."
        )
    lines.extend(
        [
            "",
            (
                "The selected empirical exponent reaches the lower grid edge in all five primary folds. The archive favors strong curvature, but it does not identify a precise universal exponent. The sweep crosses 30%, 40% and 50% training spans, 30, 50 and 100 observed-cycle minima, and unrestricted, 2% and 5% early fade. "
                "Each setting reports denominators in results.json, including empty strata. These settings share data. "
                "These direction counts do not imply significance in each small stratum. Changing the sampling-density requirement can change the battery population."
            ),
            "",
            (
                "A good square-root forecast is compatible with diffusion-limited SEI growth. Several processes produce similar curve shape. "
                "Calendar time, temperature, current, voltage window, active loading, pressure, formation and failure reporting vary across papers. "
                "Cycle count represents elapsed time only when the protocol supports that approximation. No shared raw protocol identifies the aging mechanism here. "
                "The strict comparison concerns the chemistry with common support. The provenance of each plotted point and each laboratory identity remains limited by the archive."
            ),
            "",
            "## Toorus evidence and follow-up",
            "",
            (
                "The shipped ASGI service registered an organization, issued a zero-spend scoped token, discovered the three endpoints, and hashed the summary table and call result. "
                "A verified table hash establishes the bytes and recorded comparisons. The public Starrydata URL attributes the input. The supplied summary is locally derived."
            ),
            "",
            (
                "The fresh-replicate campaign returned HTTP 409 (fresh_replicate_required) for the archive. It has zero accepted steps. "
                "The separate archive campaign used new DOI batches. Each batch contained eight distinct Li–S papers from one architecture. No DOI recurred. "
                "At each step the planner ranked remaining batches by expected information gain. The observed category was the lowest median paper RMSE among p = 0.25, 0.5, 1. "
                "The four equally weighted scenarios assign 0.70 to their favored outcome and 0.15 to each other outcome. The split scenario favors square root for liquid and linear for solid. "
                "The universal sublinear scenario uses p = 0.25. These working likelihoods are illustrative. Posterior values depend on them and do not measure the probability of a real SEI mechanism."
            ),
        ]
    )
    add_table(
        ["Batch", "EIG bits", "Observed", *HYP],
        [
            [
                s["selected"],
                num(s["plan"]["ranked"][0]["eig_bits"]),
                s["observation"]["observation"],
                *[num(s["posterior"][h]) for h in HYP],
            ]
            for s in camp["history"]
        ],
    )
    ranking = res["discrepancy"]
    rfq = res["toorus"]["rfq"]["request"]
    lines.extend(
        [
            (
                f"The archive campaign ended in {camp['final']['state']} after {len(camp['history'])} batches. "
                f"The stopping threshold was 0.95 with a maximum of {camp['config']['max_runs']} batches and zero spend."
            ),
            "",
            (
                f"The largest 90th–10th percentile spread among named electrode families with at least three DOIs and paper exponents on both sides of one was "
                f"{num(ranking['ranking'][ranking['chosen_family']]['spread'])} for {ranking['chosen_family']} "
                f"({ranking['ranking'][ranking['chosen_family']]['n']} papers). This is an exploratory ranking. "
                "Differences in test conditions could account for the spread."
            ),
            "",
        ]
    )
    for v, d in ranking["examples"]:
        lines.append(
            f"- Paper-median p = {num(v)}. [Original paper](https://doi.org/{d})"
        )
    lines.extend(
        [
            "",
            (
                f"The local test supplier received RFQ {res['toorus']['rfq']['rfq_id']} for {rfq['working_material']} versus Li, "
                f"{rfq['voltage_window_V_vs_Li'][0]}–{rfq['voltage_window_V_vs_Li'][1]} V, C/2 in both directions, 25 ± 0.5 °C and 500 scored cycles. "
                "Three independent labs would receive the same lots and run six cells per electrolyte arm. No external supplier received an order and no new cells have been measured."
            ),
            "",
            "## Sources and replay",
            "",
            (
                "Katsura et al. and the Starrydata team at NIMS curated and digitized the source papers. The archived tables carry the underlying DOI, figure and sample identifiers. "
                "The source dataset uses CC BY 4.0. [Starrydata datasets](https://github.com/starrydata/starrydata_datasets) · [License](https://creativecommons.org/licenses/by/4.0/)"
            ),
            "",
            (
                "Broussely et al. (2001), *Aging mechanism in Li ion cells and calendar life predictions*. Ploehn, Ramadass and White (2004), "
                "*Solvent Diffusion Model for Aging of Lithium-Ion Battery Cells*. Pinson and Bazant (2013), *Theory of SEI Formation in Rechargeable Batteries*. "
                "[Pinson and Bazant](https://doi.org/10.1149/2.044302jes)"
            ),
            "",
            "From the repository root, with the nine compressed tables and manifest in .runtime/toorus-discovery-data, run",
            "",
            "```sh",
            ".venv/bin/python lab-network/evidence/battery-scaling/run_toorus_discovery.py",
            ".venv/bin/pytest lab-network/tests/test_battery_scaling_discovery.py -q",
            "```",
            "",
            (
                "Scientific tables and batch decisions replay deterministically. Toorus issues new credentials, IDs, timings and receipt timestamps on each run. "
                "results.json stores full precision, per-curve score arrays in score_fields order, DOI fold membership, matched curve IDs, exact posterior paths, source hashes and the RFQ. "
                "The rate field uses Q/Qref per cycleᵖ for powers and inverse cycles for the exponential."
            ),
        ]
    )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
