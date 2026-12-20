"""Tests for drop-in micro-USD budget proxy (Zaoqu-Liu/ScienceClaw#4)."""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.budget_proxy import (
    EXIT_BUDGET_EXCEEDED,
    BudgetExceededError,
    BudgetGuard,
    guarded_call,
    main,
    usd_to_micro,
)
from engine.verify_receipt import verify_receipt


def test_usd_to_micro_exact_sub_cent():
    assert usd_to_micro("0.0001") == 100
    assert usd_to_micro("0.005") == 5_000
    assert usd_to_micro(0.000001) == 1
    assert usd_to_micro(0.1 + 0.2) == 300_000


@pytest.mark.parametrize("ext", [".sqlite", ".jsonl"])
def test_budget_guard_per_call_and_session_caps(tmp_path: Path, ext: str):
    ledger_path = tmp_path / f"ledger{ext}"
    guard = BudgetGuard(
        max_call_usd="0.005",
        max_session_usd="0.01",
        session_id="agent-alpha",
        ledger_path=ledger_path,
    )

    calls: list[int] = []

    def work(x: int) -> dict[str, int]:
        calls.append(x)
        return {"squared": x * x}

    # 1. Sub-cent call ($0.004) succeeds.
    r1 = guard.call("math.square", work, 7, estimated_cost_usd="0.004")
    assert r1["ok"] is True
    assert r1["result"] == {"squared": 49}
    assert r1["cost_micro"] == 4_000
    assert r1["session_spent_micro"] == 4_000
    assert r1["session_remaining_micro"] == 6_000
    assert verify_receipt(r1["receipt"])["verified"] is True

    # 2. Second sub-cent call ($0.004) succeeds; session spend = $0.008.
    r2 = guard.call("math.square", work, 8, estimated_cost_usd="0.004")
    assert r2["session_spent_micro"] == 8_000
    assert r2["session_remaining_micro"] == 2_000

    # 3. Call exceeding per-call cap ($0.006 > $0.005) HALTS BEFORE invocation.
    with pytest.raises(BudgetExceededError) as call_err:
        guard.call("math.square", work, 999, estimated_cost_usd="0.006")
    assert call_err.value.code == "per_call_cap_exceeded"
    assert calls == [7, 8]  # Never invoked!
    assert verify_receipt(call_err.value.receipt)["verified"] is True

    # 4. Call within per-call cap ($0.003 <= $0.005) but exceeding session cap ($0.008 + $0.003 > $0.01) HALTS.
    with pytest.raises(BudgetExceededError) as sess_err:
        guard.call("math.square", work, 1000, estimated_cost_usd="0.003")
    assert sess_err.value.code == "session_cap_exceeded"
    assert calls == [7, 8]  # Still never invoked!
    assert sess_err.value.to_payload()["charged_micro"] == 0
    assert sess_err.value.to_payload()["exit_code"] == EXIT_BUDGET_EXCEEDED

    # 5. Tampering with a receipt is rejected.
    tampered = copy.deepcopy(r1["receipt"])
    tampered["outputs"]["actual_cost_micro"] = 0
    assert verify_receipt(tampered)["verified"] is False

    # 6. Persistence check across a fresh BudgetGuard instance.
    reopened = BudgetGuard(max_session_usd="0.01", session_id="agent-alpha", ledger_path=ledger_path)
    summary = reopened.ledger.summary("agent-alpha")
    assert summary["completed_calls"] == 2
    assert summary["blocked_calls"] == 2
    assert summary["session_spent_micro"] == 8_000


def test_guarded_call_helper_and_cost_extractor(tmp_path: Path):
    ledger_path = tmp_path / "helper.sqlite"
    out = guarded_call(
        "metered.lookup",
        lambda q: {"query": q, "billed_micro": 750},
        "TP53",
        max_call_usd="0.002",
        max_session_usd="0.005",
        estimated_cost_usd="0.001",
        cost_extractor=lambda res: res["billed_micro"],
        ledger_path=ledger_path,
    )
    assert out["cost_micro"] == 750
    assert out["session_spent_micro"] == 750
    assert verify_receipt(out["receipt"])["verified"] is True


def test_publish_url_posts_receipt(tmp_path: Path):
    received: list[dict] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            received.append(body)
            resp = json.dumps({"url": f"http://127.0.0.1/r/{body['receipt_sha256']}"}).encode()
            self.send_response(201)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(resp)))
            self.end_headers()
            self.wfile.write(resp)

        def log_message(self, _fmt, *_args):
            return

    server = HTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        guard = BudgetGuard(
            max_call_usd="0.01",
            max_session_usd="0.05",
            ledger_path=tmp_path / "pub.sqlite",
            publish_url=f"http://127.0.0.1:{port}/receipts",
        )
        res = guard.call("pub.test", lambda: {"ok": True}, estimated_cost_usd="0.002")
        assert res["published"]["ok"] is True
        assert res["published"]["url"].endswith(f"/r/{res['receipt_sha256']}")
        assert len(received) == 1
        assert received[0]["receipt_sha256"] == res["receipt_sha256"]
    finally:
        server.shutdown()
        server.server_close()


def test_cli_exit_code_4_and_status(tmp_path: Path, capsys):
    ledger_path = tmp_path / "cli.sqlite"
    marker = tmp_path / "should_not_exist.txt"

    # 1. Allowed CLI call succeeds (exit 0).
    rc_ok = main(
        [
            "--max-call-usd", "0.005",
            "--max-session-usd", "0.008",
            "--cost-usd", "0.004",
            "--session", "cli-demo",
            "--ledger", str(ledger_path),
            "--tool", "echo_tool",
            "--",
            sys.executable, "-c", "print('hello-budget')",
        ]
    )
    assert rc_ok == 0
    ok_json = json.loads(capsys.readouterr().out)
    assert ok_json["ok"] is True
    assert "hello-budget" in ok_json["stdout"]
    assert ok_json["cost_micro"] == 4_000
    assert verify_receipt(ok_json["receipt"])["verified"] is True

    # 2. Second CLI call exceeding session cap ($0.004 + $0.005 > $0.008) exits 4 WITHOUT running command.
    proc = subprocess.run(
        [
            sys.executable,
            "-m", "engine.budget_proxy",
            "--max-call-usd", "0.005",
            "--max-session-usd", "0.008",
            "--cost-usd", "0.005",
            "--session", "cli-demo",
            "--ledger", str(ledger_path),
            "--",
            sys.executable, "-c", f"open({str(marker)!r}, 'w').write('BAD')",
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == EXIT_BUDGET_EXCEEDED
    assert not marker.exists()
    blocked_json = json.loads(proc.stdout)
    assert blocked_json["error"] == "budget_exceeded"
    assert blocked_json["code"] == "session_cap_exceeded"
    assert blocked_json["halted_before_execution"] is True
    assert verify_receipt(blocked_json["receipt"])["verified"] is True

    # 3. --status reports exact spend summary.
    rc_status = main(
        [
            "--status",
            "--max-session-usd", "0.008",
            "--session", "cli-demo",
            "--ledger", str(ledger_path),
        ]
    )
    assert rc_status == 0
    status_json = json.loads(capsys.readouterr().out)
    assert status_json["completed_calls"] == 1
    assert status_json["blocked_calls"] == 1
    assert status_json["session_spent_micro"] == 4_000
    assert status_json["session_remaining_micro"] == 4_000
