"""Drop-in micro-USD spend-cap proxy & receipt emitter (answers Zaoqu-Liu/ScienceClaw#4).

Zero external dependencies beyond Python stdlib and TOORUS's ``verify_receipt`` helper.
Enforces hard per-call and per-session micro-USD budgets BEFORE executing any wrapped
function or subprocess command, persists an immutable ledger (SQLite or JSONL), emits
tamper-evident ``toorus.empirical_receipt.v1`` receipts, and optionally publishes them
to a live ``/r/<sha256>`` endpoint.

CLI usage:
    python -m engine.budget_proxy \\
        --max-call-usd 0.005 \\
        --max-session-usd 0.01 \\
        --cost-usd 0.004 \\
        --session demo \\
        --ledger .toorus/budget_ledger.sqlite \\
        -- python3 my_tool.py --arg value

Python usage (3 lines for ToolUniverse / Biomni / ScienceClaw / Claude Code):
    from engine.budget_proxy import BudgetGuard
    guard = BudgetGuard(max_call_usd=0.005, max_session_usd=0.02, ledger_path="ledger.sqlite")
    res = guard.call("my_tool", my_fn, x=1, estimated_cost_usd=0.003)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any, TypeVar

from .verify_receipt import build_receipt, sha256_canonical

T = TypeVar("T")

EXIT_OK = 0
EXIT_BUDGET_EXCEEDED = 4
USD_TO_MICRO = 1_000_000
DEFAULT_LEDGER = ".toorus/budget_ledger.sqlite"
DEFAULT_MAX_OUTPUT_PREVIEW = 4096


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def usd_to_micro(usd: float | str | Decimal) -> int:
    """Convert USD to integer micro-USD without binary floating-point drift."""
    dec = Decimal(str(usd))
    if dec < 0:
        raise ValueError("USD amount must be non-negative")
    return int((dec * Decimal(USD_TO_MICRO)).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def micro_to_usd(micro: int) -> float:
    """Convert integer micro-USD to USD rounded to 6 decimal places."""
    return round(micro / USD_TO_MICRO, 6)


def _normalize_micro(
    micro: int | None, usd: float | str | Decimal | None, *, label: str
) -> int | None:
    if micro is not None and usd is not None:
        raise ValueError(f"Supply either {label}_micro or {label}_usd, not both.")
    if micro is not None:
        if not isinstance(micro, int) or isinstance(micro, bool) or micro < 0:
            raise ValueError(f"{label}_micro must be a non-negative integer.")
        return micro
    if usd is not None:
        return usd_to_micro(usd)
    return None


class BudgetExceededError(RuntimeError):
    """Raised deterministically BEFORE execution when a call would exceed a spend cap."""

    def __init__(
        self,
        *,
        code: str,
        tool_name: str,
        session_id: str,
        estimated_cost_micro: int,
        max_call_micro: int | None,
        max_session_micro: int | None,
        session_spent_micro: int,
        receipt: dict[str, Any],
        published: dict[str, Any] | None = None,
    ):
        self.code = code
        self.tool_name = tool_name
        self.session_id = session_id
        self.estimated_cost_micro = estimated_cost_micro
        self.max_call_micro = max_call_micro
        self.max_session_micro = max_session_micro
        self.session_spent_micro = session_spent_micro
        self.receipt = receipt
        self.receipt_sha256 = receipt["receipt_sha256"]
        self.published = published
        super().__init__(
            f"Budget exceeded ({code}) for tool={tool_name!r} session={session_id!r}: "
            f"estimated={estimated_cost_micro} micro-USD, spent={session_spent_micro} micro-USD, "
            f"max_call={max_call_micro}, max_session={max_session_micro}"
        )

    def to_payload(self) -> dict[str, Any]:
        return {
            "ok": False,
            "error": "budget_exceeded",
            "code": self.code,
            "exit_code": EXIT_BUDGET_EXCEEDED,
            "tool_name": self.tool_name,
            "session_id": self.session_id,
            "estimated_cost_micro": self.estimated_cost_micro,
            "estimated_cost_usd": micro_to_usd(self.estimated_cost_micro),
            "max_call_micro": self.max_call_micro,
            "max_session_micro": self.max_session_micro,
            "session_spent_micro": self.session_spent_micro,
            "session_spent_usd": micro_to_usd(self.session_spent_micro),
            "charged_micro": 0,
            "halted_before_execution": True,
            "receipt_sha256": self.receipt_sha256,
            "receipt": self.receipt,
            **({"published": self.published} if self.published is not None else {}),
        }


class BudgetLedger:
    """Append-only spend ledger supporting both SQLite (.sqlite/.db) and JSONL (.jsonl)."""

    def __init__(self, path: str | Path = DEFAULT_LEDGER, *, ledger_format: str | None = None):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if ledger_format is not None:
            fmt = ledger_format.lower()
        elif self.path.suffix.lower() == ".jsonl":
            fmt = "jsonl"
        else:
            fmt = "sqlite"
        if fmt not in {"sqlite", "jsonl"}:
            raise ValueError("ledger_format must be 'sqlite' or 'jsonl'")
        self.format = fmt
        if self.format == "sqlite":
            self._init_sqlite()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.path), timeout=10.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_sqlite(self) -> None:
        conn = self._connect()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS budget_entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    tool_name TEXT NOT NULL,
                    estimated_cost_micro INTEGER NOT NULL,
                    actual_cost_micro INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    receipt_sha256 TEXT NOT NULL,
                    receipt_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_budget_session ON budget_entries(session_id)"
            )
        finally:
            conn.close()

    def session_spent_micro(self, session_id: str) -> int:
        if self.format == "sqlite":
            conn = self._connect()
            try:
                row = conn.execute(
                    """
                    SELECT COALESCE(SUM(actual_cost_micro), 0) AS total
                    FROM budget_entries
                    WHERE session_id = ? AND status IN ('completed', 'failed')
                    """,
                    (session_id,),
                ).fetchone()
                return int(row["total"]) if row is not None else 0
            finally:
                conn.close()

        if not self.path.exists():
            return 0
        total = 0
        with self.path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                if rec.get("session_id") == session_id and rec.get("status") in {
                    "completed",
                    "failed",
                }:
                    total += int(rec.get("actual_cost_micro", 0))
        return total

    def record(
        self,
        *,
        session_id: str,
        tool_name: str,
        estimated_cost_micro: int,
        actual_cost_micro: int,
        status: str,
        receipt: dict[str, Any],
        created_at: str | None = None,
    ) -> dict[str, Any]:
        ts = created_at or _utc_now_iso()
        entry = {
            "session_id": session_id,
            "tool_name": tool_name,
            "estimated_cost_micro": int(estimated_cost_micro),
            "actual_cost_micro": int(actual_cost_micro),
            "status": status,
            "receipt_sha256": receipt["receipt_sha256"],
            "receipt": receipt,
            "created_at": ts,
        }
        if self.format == "sqlite":
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(
                    """
                    INSERT INTO budget_entries(
                        session_id, tool_name, estimated_cost_micro, actual_cost_micro,
                        status, receipt_sha256, receipt_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        session_id,
                        tool_name,
                        entry["estimated_cost_micro"],
                        entry["actual_cost_micro"],
                        status,
                        entry["receipt_sha256"],
                        json.dumps(receipt, sort_keys=True, separators=(",", ":")),
                        ts,
                    ),
                )
                conn.execute("COMMIT")
            except BaseException:
                conn.execute("ROLLBACK")
                raise
            finally:
                conn.close()
        else:
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, sort_keys=True, separators=(",", ":")) + "\n")
        return entry

    def summary(self, session_id: str) -> dict[str, Any]:
        entries = self.entries(session_id)
        spent = sum(
            int(e["actual_cost_micro"])
            for e in entries
            if e["status"] in {"completed", "failed"}
        )
        blocked = sum(1 for e in entries if str(e["status"]).startswith("blocked_"))
        completed = sum(1 for e in entries if e["status"] == "completed")
        return {
            "session_id": session_id,
            "ledger_path": str(self.path),
            "ledger_format": self.format,
            "total_records": len(entries),
            "completed_calls": completed,
            "blocked_calls": blocked,
            "session_spent_micro": spent,
            "session_spent_usd": micro_to_usd(spent),
        }

    def entries(self, session_id: str | None = None) -> list[dict[str, Any]]:
        if self.format == "sqlite":
            conn = self._connect()
            try:
                if session_id is not None:
                    rows = conn.execute(
                        "SELECT * FROM budget_entries WHERE session_id = ? ORDER BY id ASC",
                        (session_id,),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        "SELECT * FROM budget_entries ORDER BY id ASC"
                    ).fetchall()
                return [
                    {
                        "id": r["id"],
                        "session_id": r["session_id"],
                        "tool_name": r["tool_name"],
                        "estimated_cost_micro": int(r["estimated_cost_micro"]),
                        "actual_cost_micro": int(r["actual_cost_micro"]),
                        "status": r["status"],
                        "receipt_sha256": r["receipt_sha256"],
                        "receipt": json.loads(r["receipt_json"]),
                        "created_at": r["created_at"],
                    }
                    for r in rows
                ]
            finally:
                conn.close()

        if not self.path.exists():
            return []
        result: list[dict[str, Any]] = []
        with self.path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                if session_id is None or rec.get("session_id") == session_id:
                    result.append(rec)
        return result


def publish_receipt(
    publish_url: str,
    receipt: dict[str, Any],
    *,
    token: str | None = None,
    timeout: float = 10.0,
) -> dict[str, Any]:
    """Optionally publish a receipt to a live TOORUS /r/<sha256> endpoint."""
    url = publish_url.strip()
    data = json.dumps(receipt, sort_keys=True, separators=(",", ":")).encode("utf-8")
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            body: Any = None
            try:
                body = json.loads(raw)
            except ValueError:
                body = raw[:300]
            receipt_sha = receipt["receipt_sha256"]
            base = url.rstrip("/")
            base = base.removesuffix("/receipts")
            view_url = (
                body.get("url")
                if isinstance(body, dict) and isinstance(body.get("url"), str)
                else f"{base}/r/{receipt_sha}"
            )
            return {
                "ok": 200 <= resp.status < 300,
                "status_code": resp.status,
                "url": view_url,
                "response": body,
            }
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


class BudgetGuard:
    """Hard per-call and per-session micro-USD spend guard with receipt emission."""

    def __init__(
        self,
        *,
        max_call_usd: float | str | Decimal | None = None,
        max_session_usd: float | str | Decimal | None = None,
        max_call_micro: int | None = None,
        max_session_micro: int | None = None,
        session_id: str = "default",
        ledger_path: str | Path = DEFAULT_LEDGER,
        ledger_format: str | None = None,
        publish_url: str | None = None,
        publish_token: str | None = None,
    ):
        self.max_call_micro = _normalize_micro(
            max_call_micro, max_call_usd, label="max_call"
        )
        self.max_session_micro = _normalize_micro(
            max_session_micro, max_session_usd, label="max_session"
        )
        self.session_id = session_id
        self.ledger = BudgetLedger(ledger_path, ledger_format=ledger_format)
        self.publish_url = publish_url
        self.publish_token = publish_token or os.getenv("TOORUS_PUBLISH_TOKEN")

    def session_spent_micro(self) -> int:
        return self.ledger.session_spent_micro(self.session_id)

    def session_remaining_micro(self) -> int | None:
        if self.max_session_micro is None:
            return None
        return max(0, self.max_session_micro - self.session_spent_micro())

    def _emit_receipt(
        self,
        *,
        tool_name: str,
        inputs: Any,
        outputs: Any,
        cap_enforced: bool,
        status: str,
    ) -> tuple[dict[str, Any], dict[str, Any] | None]:
        receipt = build_receipt(
            f"budget_proxy:{tool_name}",
            f"Micro-USD budget-guarded execution ({status}) for session '{self.session_id}'.",
            inputs,
            outputs,
            provider_refs=[
                {
                    "proxy": "toorus.budget_proxy",
                    "session_id": self.session_id,
                    "ledger": str(self.ledger.path),
                }
            ],
            negative_controls=[
                {
                    "name": "budget_cap_enforced",
                    "passed": cap_enforced,
                    "detail": (
                        f"max_call_micro={self.max_call_micro}, "
                        f"max_session_micro={self.max_session_micro}, status={status}."
                    ),
                },
                {
                    "name": "halted_before_overspend",
                    "passed": True,
                    "detail": "Pre-execution cap check completed prior to tool invocation.",
                },
            ],
            evidence_kind="validation",
            replay_command=f"python -m engine.budget_proxy --status --session {self.session_id} --ledger {self.ledger.path}",
            claim_boundary={
                "verified": (
                    f"Deterministic pre-execution spend-cap evaluation and recorded ledger entry "
                    f"for tool '{tool_name}' in session '{self.session_id}'."
                ),
                "unestablished": (
                    "External upstream billing reconciles independently; estimated_cost_micro "
                    "reflects the caller-declared or extractor-reported charge."
                ),
            },
        )
        published = None
        if self.publish_url:
            published = publish_receipt(
                self.publish_url, receipt, token=self.publish_token
            )
        return receipt, published

    def _enforce_pre_call(
        self, tool_name: str, estimated_cost_micro: int, inputs: Any
    ) -> int:
        if estimated_cost_micro < 0:
            raise ValueError("estimated_cost_micro must be non-negative")
        spent = self.session_spent_micro()
        violation_code: str | None = None
        status: str | None = None

        if self.max_call_micro is not None and estimated_cost_micro > self.max_call_micro:
            violation_code = "per_call_cap_exceeded"
            status = "blocked_call_cap"
        elif (
            self.max_session_micro is not None
            and spent + estimated_cost_micro > self.max_session_micro
        ):
            violation_code = "session_cap_exceeded"
            status = "blocked_session_cap"

        if violation_code is not None and status is not None:
            outputs = {
                "allowed": False,
                "code": violation_code,
                "halted_before_execution": True,
                "estimated_cost_micro": estimated_cost_micro,
                "session_spent_micro": spent,
                "max_call_micro": self.max_call_micro,
                "max_session_micro": self.max_session_micro,
                "charged_micro": 0,
            }
            receipt, published = self._emit_receipt(
                tool_name=tool_name,
                inputs={
                    "tool_name": tool_name,
                    "session_id": self.session_id,
                    "estimated_cost_micro": estimated_cost_micro,
                    "args": inputs,
                },
                outputs=outputs,
                cap_enforced=True,
                status=status,
            )
            self.ledger.record(
                session_id=self.session_id,
                tool_name=tool_name,
                estimated_cost_micro=estimated_cost_micro,
                actual_cost_micro=0,
                status=status,
                receipt=receipt,
            )
            raise BudgetExceededError(
                code=violation_code,
                tool_name=tool_name,
                session_id=self.session_id,
                estimated_cost_micro=estimated_cost_micro,
                max_call_micro=self.max_call_micro,
                max_session_micro=self.max_session_micro,
                session_spent_micro=spent,
                receipt=receipt,
                published=published,
            )
        return spent

    def call(
        self,
        tool_name: str,
        fn: Callable[..., T],
        *args: Any,
        estimated_cost_micro: int | None = None,
        estimated_cost_usd: float | str | Decimal | None = None,
        cost_extractor: Callable[[T], int] | None = None,
        inputs: Any = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Execute a Python callable behind hard micro-USD budget enforcement."""
        est = _normalize_micro(
            estimated_cost_micro, estimated_cost_usd, label="estimated_cost"
        )
        est_micro = 0 if est is None else est
        safe_inputs = (
            inputs
            if inputs is not None
            else {"args": repr(args), "kwargs_keys": sorted(kwargs.keys())}
        )
        self._enforce_pre_call(tool_name, est_micro, safe_inputs)

        try:
            result = fn(*args, **kwargs)
        except Exception as exc:
            receipt, published = self._emit_receipt(
                tool_name=tool_name,
                inputs={
                    "tool_name": tool_name,
                    "session_id": self.session_id,
                    "estimated_cost_micro": est_micro,
                    "args": safe_inputs,
                },
                outputs={
                    "allowed": True,
                    "status": "failed",
                    "error": f"{type(exc).__name__}: {exc}",
                    "actual_cost_micro": 0,
                },
                cap_enforced=True,
                status="failed",
            )
            self.ledger.record(
                session_id=self.session_id,
                tool_name=tool_name,
                estimated_cost_micro=est_micro,
                actual_cost_micro=0,
                status="failed",
                receipt=receipt,
            )
            raise

        actual_micro = (
            int(cost_extractor(result)) if cost_extractor is not None else est_micro
        )
        if actual_micro < 0:
            raise ValueError("cost_extractor returned a negative cost")

        try:
            result_digest = sha256_canonical(result)
            result_json_ok = True
        except (TypeError, ValueError):
            result_digest = hashlib.sha256(repr(result).encode("utf-8")).hexdigest()
            result_json_ok = False

        outputs = {
            "allowed": True,
            "status": "completed",
            "estimated_cost_micro": est_micro,
            "actual_cost_micro": actual_micro,
            "result_sha256": result_digest,
            **({"result": result} if result_json_ok else {"result_repr": repr(result)[:DEFAULT_MAX_OUTPUT_PREVIEW]}),
        }
        receipt, published = self._emit_receipt(
            tool_name=tool_name,
            inputs={
                "tool_name": tool_name,
                "session_id": self.session_id,
                "estimated_cost_micro": est_micro,
                "args": safe_inputs,
            },
            outputs=outputs,
            cap_enforced=True,
            status="completed",
        )
        self.ledger.record(
            session_id=self.session_id,
            tool_name=tool_name,
            estimated_cost_micro=est_micro,
            actual_cost_micro=actual_micro,
            status="completed",
            receipt=receipt,
        )
        spent_after = self.session_spent_micro()
        remaining = (
            max(0, self.max_session_micro - spent_after)
            if self.max_session_micro is not None
            else None
        )
        return {
            "ok": True,
            "tool_name": tool_name,
            "session_id": self.session_id,
            "result": result,
            "cost_micro": actual_micro,
            "cost_usd": micro_to_usd(actual_micro),
            "session_spent_micro": spent_after,
            "session_remaining_micro": remaining,
            "receipt_sha256": receipt["receipt_sha256"],
            "receipt": receipt,
            **({"published": published} if published is not None else {}),
        }

    def run_command(
        self,
        cmd: list[str],
        *,
        tool_name: str | None = None,
        estimated_cost_micro: int = 0,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        """Execute a subprocess command behind hard micro-USD budget enforcement."""
        if not cmd:
            raise ValueError("Command must not be empty")
        name = tool_name or Path(cmd[0]).name
        self._enforce_pre_call(name, estimated_cost_micro, {"cmd": cmd})

        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        status = "completed" if proc.returncode == 0 else "failed"
        stdout_sha = hashlib.sha256(proc.stdout.encode("utf-8")).hexdigest()
        stderr_sha = hashlib.sha256(proc.stderr.encode("utf-8")).hexdigest()
        outputs = {
            "allowed": True,
            "status": status,
            "returncode": proc.returncode,
            "estimated_cost_micro": estimated_cost_micro,
            "actual_cost_micro": estimated_cost_micro,
            "stdout_sha256": stdout_sha,
            "stderr_sha256": stderr_sha,
            "stdout_preview": proc.stdout[:DEFAULT_MAX_OUTPUT_PREVIEW],
            "stderr_preview": proc.stderr[:DEFAULT_MAX_OUTPUT_PREVIEW],
        }
        receipt, published = self._emit_receipt(
            tool_name=name,
            inputs={
                "tool_name": name,
                "session_id": self.session_id,
                "estimated_cost_micro": estimated_cost_micro,
                "cmd": cmd,
            },
            outputs=outputs,
            cap_enforced=True,
            status=status,
        )
        self.ledger.record(
            session_id=self.session_id,
            tool_name=name,
            estimated_cost_micro=estimated_cost_micro,
            actual_cost_micro=estimated_cost_micro,
            status=status,
            receipt=receipt,
        )
        spent_after = self.session_spent_micro()
        remaining = (
            max(0, self.max_session_micro - spent_after)
            if self.max_session_micro is not None
            else None
        )
        return {
            "ok": proc.returncode == 0,
            "exit_code": proc.returncode,
            "tool_name": name,
            "session_id": self.session_id,
            "cost_micro": estimated_cost_micro,
            "cost_usd": micro_to_usd(estimated_cost_micro),
            "session_spent_micro": spent_after,
            "session_remaining_micro": remaining,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "receipt_sha256": receipt["receipt_sha256"],
            "receipt": receipt,
            **({"published": published} if published is not None else {}),
        }


def guarded_call(
    tool_name: str,
    fn: Callable[..., T],
    *args: Any,
    max_call_usd: float | str | Decimal | None = None,
    max_session_usd: float | str | Decimal | None = None,
    estimated_cost_usd: float | str | Decimal | None = None,
    estimated_cost_micro: int | None = None,
    session_id: str = "default",
    ledger_path: str | Path = DEFAULT_LEDGER,
    publish_url: str | None = None,
    cost_extractor: Callable[[T], int] | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """One-line convenience wrapper for ToolUniverse / Biomni / ScienceClaw agents."""
    guard = BudgetGuard(
        max_call_usd=max_call_usd,
        max_session_usd=max_session_usd,
        session_id=session_id,
        ledger_path=ledger_path,
        publish_url=publish_url,
    )
    return guard.call(
        tool_name,
        fn,
        *args,
        estimated_cost_micro=estimated_cost_micro,
        estimated_cost_usd=estimated_cost_usd,
        cost_extractor=cost_extractor,
        **kwargs,
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m engine.budget_proxy",
        description="Drop-in micro-USD budget proxy with tamper-evident SHA-256 receipts.",
    )
    parser.add_argument("--max-call-usd", type=str, default=None, help="Hard per-call spend cap in USD (e.g. 0.005).")
    parser.add_argument("--max-session-usd", type=str, default=None, help="Hard per-session spend cap in USD (e.g. 0.01).")
    parser.add_argument("--cost-usd", type=str, default="0", help="Estimated cost of this call in USD.")
    parser.add_argument("--session", type=str, default="default", help="Budget session ID.")
    parser.add_argument("--tool", type=str, default=None, help="Logical tool name for receipts.")
    parser.add_argument("--ledger", type=str, default=DEFAULT_LEDGER, help="SQLite (.sqlite) or JSONL (.jsonl) ledger path.")
    parser.add_argument("--publish-url", type=str, default=None, help="Optional URL to POST receipts for live /r/<sha256> links.")
    parser.add_argument("--timeout", type=float, default=None, help="Optional subprocess timeout in seconds.")
    parser.add_argument("--status", action="store_true", help="Print session spend summary JSON and exit.")
    return parser


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    if "--" in raw:
        split_at = raw.index("--")
        proxy_args, cmd = raw[:split_at], raw[split_at + 1 :]
    else:
        proxy_args, cmd = raw, []

    parser = _build_parser()
    args = parser.parse_args(proxy_args)

    guard = BudgetGuard(
        max_call_usd=args.max_call_usd,
        max_session_usd=args.max_session_usd,
        session_id=args.session,
        ledger_path=args.ledger,
        publish_url=args.publish_url,
    )

    if args.status:
        summary = guard.ledger.summary(args.session)
        summary["max_call_micro"] = guard.max_call_micro
        summary["max_session_micro"] = guard.max_session_micro
        summary["session_remaining_micro"] = guard.session_remaining_micro()
        print(json.dumps(summary, indent=2, sort_keys=True))
        return EXIT_OK

    if not cmd:
        parser.error("Provide a command after '--' or pass --status.")

    est_micro = usd_to_micro(args.cost_usd)
    try:
        outcome = guard.run_command(
            cmd,
            tool_name=args.tool,
            estimated_cost_micro=est_micro,
            timeout=args.timeout,
        )
    except BudgetExceededError as exc:
        print(json.dumps(exc.to_payload(), indent=2, sort_keys=True))
        return EXIT_BUDGET_EXCEEDED

    print(json.dumps(outcome, indent=2, sort_keys=True))
    return int(outcome["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
