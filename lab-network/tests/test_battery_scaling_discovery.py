"""Replay the archived decision path on a new Toorus DB, without refitting the corpus."""

import csv
import gzip
import hashlib
import importlib.util
import io
import itertools
import json
import math
import socket
import statistics
from collections import defaultdict
from pathlib import Path

import pytest
from starlette.testclient import TestClient

LAB = Path(__file__).resolve().parents[1]
OUT = LAB / "evidence/battery-scaling"
spec = importlib.util.spec_from_file_location(
    "battery_discovery", OUT / "run_toorus_discovery.py"
)
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def check_raw_forecast(row):
    # Reconstruct a physical forecast directly from its original published series.
    project, ordinal = row["id"].split(":")
    with gzip.open(
        study.DATA / f"{project}_curves.csv.gz", "rt", encoding="utf-8-sig"
    ) as src:
        raw = next(itertools.islice(csv.DictReader(src), int(ordinal) - 1, None))
    assert raw["DOI"].lower() == row["doi"]
    points = defaultdict(list)
    for n, q in zip(json.loads(raw["x"]), json.loads(raw["y"]), strict=True):
        if n >= 0.5 and q >= 0:
            points[math.floor(n + 0.5)].append(q)
    n = sorted(points)
    y = [statistics.median(points[i]) / row["Qref"] for i in n]
    assert y[0] == 1
    k = sum(i <= n[0] + 0.4 * (n[-1] - n[0]) for i in n)
    z = [math.sqrt(i) - math.sqrt(n[0]) for i in n]
    a = max(
        0.0, sum(u * (1 - v) for u, v in zip(z[:k], y[:k])) / sum(u * u for u in z[:k])
    )
    rmse = math.sqrt(
        statistics.mean((1 - a * u - v) ** 2 for u, v in zip(z[k:], y[k:]))
    )
    scores = row["splits"]["40"]["scores"]
    assert rmse == pytest.approx(scores["M_sei"][0])
    for model, metrics in scores.items():
        perturbed = y[:k] + [0.017] * len(y[k:])
        new = study.fit(n, perturbed, k, model, metrics[-1])
        assert (
            new[6:] == metrics[6:]
        )  # Noise, rate, exponent independent of late capacities.


def test_battery_scaling_offline_replay(tmp_path, monkeypatch):
    def offline(*args, **kwargs):
        pytest.fail("Offline replay attempted external IO")

    monkeypatch.setattr(socket, "getaddrinfo", offline)
    monkeypatch.setattr(socket.socket, "connect", offline)
    monkeypatch.setenv("TOORUS_DATA_DIR", str(tmp_path))
    data = json.loads((OUT / "results.json").read_text())
    assert data["runner_sha256"] == study.sha(Path(spec.origin).read_bytes())
    assert all(
        study.sha((LAB / path).read_bytes()) == digest
        for path, digest in data["engine_source_sha256"].items()
    )
    assert data["resamples"] >= 5000
    assert data["inputs"]["manifest_sha256"] == study.sha(
        (study.DATA / "manifest.json").read_bytes()
    )
    for item in data["inputs"]["files"]:
        assert (
            hashlib.sha256((study.DATA / item["filename"]).read_bytes()).hexdigest()
            == item["sha256"]
        )
    assert len(data["inputs"]["files"]) == 9 and len(data["inputs"]["optimade"]) == 5
    assert (OUT / "REPORT.md").read_text() == study.report(data)
    primary = study.select(data["curves"])
    main = [r for r in primary if r["project"] != study.AIR]
    for project in (study.BAT, study.SOL, study.AIR):
        check_raw_forecast(next(r for r in primary if r["project"] == project))
    projects = data["primary"]
    for name, stats in projects.items():
        cohort = (
            main if name == "combined" else [r for r in primary if r["project"] == name]
        )
        assert len(cohort) == stats["curves"]
        clusters = study.by_doi(cohort)
        assert len(clusters) == stats["dois"]
        paper_scores = [
            statistics.median(r["splits"]["40"]["scores"]["M_sei"][0] for r in v)
            for v in clusters.values()
        ]
        assert (
            statistics.median(paper_scores)
            == stats["metrics"]["M_sei.nrmse"]["estimate"]
        )
    by_id = {r["id"]: r for r in data["curves"]}
    training = {k: set(v["training_dois"]) for k, v in data["doi_cv"].items()}
    for row in by_id.values():
        for pct, split in row["splits"].items():
            key = f"{'air' if row['project'] == study.AIR else 'main'}/{pct}/{row['fold']}"
            assert row["doi"] not in training[key]
            assert (
                split["last_train"]
                <= row["first"] + (row["last"] - row["first"]) * int(pct) / 100
                < split["first_test"]
            )
            if "M_emp_prior" in split["scores"]:
                assert split["scores"]["M_emp_prior"][-1] == data["doi_cv"][key]["p"]
    for match in data["controls"]["matched"].values():
        dois = [by_id[i]["doi"] for pair in match["pairs"] for i in pair]
        assert len(set(dois)) == len(dois)
    for left, right in data["controls"]["matched"]["tight"]["pairs"]:
        a, b = by_id[left], by_id[right]
        assert a["family"] == b["family"] and study.horizon(a) == study.horizon(b)
        assert study.depth_bin(a) == study.depth_bin(b)
        assert max(a["horizon"], b["horizon"]) <= 1.2 * min(a["horizon"], b["horizon"])
        assert abs(a["final_fade"] - b["final_fade"]) <= 0.05
    api = data["toorus"]
    assert api["rfq"]["rfq_id"] in api["supplier_inbox_ids"]
    log = api["campaign"]
    assert log["strict_campaign"]["config"]["require_fresh_replicate"]
    assert log["strict_advance_rejection"]["error"] == "fresh_replicate_required"
    assert len(log["history"]) >= 2
    for rc in [api["summary_check"], *[s["receipt"] for s in log["history"]]]:
        assert rc["sha256"] == study.sha(rc["csv"].encode())
        assert all(
            r["sha256"] == rc["sha256"] and r["comparison_holds"]
            for r in rc["call"]["result"]["receipts"]
        )
        assert (
            study.sha(study.canonical(rc["call"]["result"]).encode())
            == rc["call"]["artifact_sha256"]
        )
    used = set()
    with TestClient(study.create_app()) as client:
        token, _ = study.identity(client)
        state = study.post(
            client,
            "/campaigns",
            {**log["config"], "require_fresh_replicate": False},
            token,
        ).json()
        strict = study.post(
            client,
            "/campaigns",
            {**log["config"], "require_fresh_replicate": True},
            token,
        ).json()
        cid = state["campaign_id"]
        remaining = {m["id"]: m for m in log["config"]["measurements"]}
        for saved in log["history"]:
            plan = study.post(
                client,
                "/plan",
                {
                    "hypotheses": state["hypotheses"],
                    "measurements": list(remaining.values()),
                },
                token,
            ).json()
            assert (
                plan["next_measurement"] == saved["selected"]
                and plan["ranked"] == saved["plan"]["ranked"]
            )
            del remaining[saved["selected"]]
            tab = list(csv.reader(io.StringIO(saved["receipt"]["csv"])))
            cols = tab[0][1:]
            rows = tab[1:]
            dois = {r[0] for r in rows}
            assert len(dois) == len(rows) == 8 and used.isdisjoint(dois)
            assert dois == {by_id[i]["doi"] for i in saved["curve_ids"]}
            used.update(dois)
            medians = [
                statistics.median(float(r[i]) for r in rows)
                for i in range(1, len(cols) + 1)
            ]
            winner = cols[medians.index(min(medians))]
            assert winner == saved["observation"]["observation"]
            rc = study.field_check(
                client,
                token,
                tab[0],
                rows,
                winner,
                "fraction of reference capacity",
                "https://github.com/starrydata/starrydata_datasets",
                {"X-Toorus-Campaign": cid},
            )
            obs = {**saved["observation"], "acquisition_id": rc["call"]["call_id"]}
            if not state["steps"]:
                rejected = study.post(
                    client,
                    "/campaigns/" + strict["campaign_id"] + "/advance",
                    {"receipt_or_observation": obs},
                    token,
                    expected=409,
                )
                assert rejected.json() == log["strict_advance_rejection"]
            state = study.post(
                client,
                "/campaigns/" + cid + "/advance",
                {"receipt_or_observation": obs},
                token,
            ).json()
            assert state["hypotheses"] == pytest.approx(saved["posterior"], abs=1e-14)
            assert state["state"] == saved["state"]
        assert state["state"] == log["final"]["state"]
