"""Thin command-line client for the Toorus platform REST API."""

import argparse
import json
import math
import os
import re
import secrets
import shlex
import sys
import tempfile
import time
from datetime import datetime, timezone
from decimal import Decimal
from getpass import getpass
from pathlib import Path
from urllib.parse import quote, urlsplit

import httpx

from . import DEFAULT_URL

REQUEST_TIMEOUT = 30
RATINGS = ("useful", "partly", "not_useful", "not_sure")
PLATFORM_COMMANDS = frozenset(
    [
        "config",
        "login",
        "logout",
        "whoami",
        "catalog",
        "call",
        "balance",
        "topup",
        "org",
        "secret",
        "tool",
        "plan",
        "campaign",
        "rfq",
        "order",
        "slots",
        "audit",
        "calls",
        "review",
        "feedback",
        "verify",
        "bundle",
        "serve",
        "mcp",
    ]
)


def is_platform_command(argv):
    """Recognize platform commands after leading CLI flags, leaving legacy actions alone."""
    return _first_command(argv) in PLATFORM_COMMANDS


def _first_command(argv):
    skip_next = False
    for arg in argv:
        if skip_next:
            skip_next = False
            continue
        if arg == "--url":
            skip_next = True
            continue
        if arg == "--json" or arg.startswith("--url="):
            continue
        return arg
    return None


def _json(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def _pretty(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)


class _Parser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.add_argument(
            "--json",
            dest="machine",
            action="store_true",
            default=argparse.SUPPRESS,
            help="Use single-line JSON on stdout",
        )
        self.add_argument(
            "--url",
            dest="url_override",
            default=argparse.SUPPRESS,
            metavar="URL",
            help="Override TOORUS base URL for this command",
        )

    def error(self, message):
        raise ValueError(message)


def _usd(text):
    return _money(text, bare_micro=False)


def _micro(text):
    raw = text.strip().lower().removesuffix("micro").removesuffix("micro-usd").strip()
    if not (raw.isascii() and raw.isdecimal()):
        raise argparse.ArgumentTypeError(
            "expected nonnegative integer micro-USD"
        )
    micro = int(raw)
    if micro > 10**15:
        raise argparse.ArgumentTypeError("amount exceeds one billion USD")
    return micro


def _money(text, bare_micro=True):
    value = text.strip().lower()
    if len(value) > 32:
        raise argparse.ArgumentTypeError("amount is too long")
    if bare_micro and value.endswith(("micro-usd", "micro")):
        return _micro(value)
    if bare_micro and value.isascii() and value.isdecimal():
        micro = int(value)
    else:
        dollars = value.removeprefix("$").removesuffix("usd").strip()
        if not re.fullmatch(r"(?:[0-9]+(?:\.[0-9]{0,6})?|\.[0-9]{1,6})", dollars):
            raise argparse.ArgumentTypeError(
                "expected dollars (e.g. $25, 25usd, 25.00) or micro-USD (e.g. 25000000micro)"
            )
        micro = Decimal(dollars) * 1_000_000
    if micro > 10**15:
        raise argparse.ArgumentTypeError("amount exceeds one billion USD")
    return int(micro)


def _seconds(text):
    value = float(text)
    if not math.isfinite(value) or value < 0:
        raise argparse.ArgumentTypeError("expected nonnegative seconds")
    return value


def _data(source):
    if source == "@-":
        source = sys.stdin.read()
    elif source.startswith("@"):
        source = Path(source[1:]).read_text(encoding="utf-8")
    value = json.loads(source)
    if not isinstance(value, dict):
        raise argparse.ArgumentTypeError("--data must contain a JSON object")
    _json(value)  # Reject nonfinite JSON numbers before sending any request.
    return value


def _path_id(value, endpoint=False):
    if not value or any(part in {".", ".."} for part in value.split("/")):
        raise ValueError("invalid resource ID")
    return quote(value, safe="/" if endpoint else "")


def _config_path():
    base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / "toorus" / "config.json"


def _base_url(value):
    parts = urlsplit(value)
    if (
        parts.scheme not in {"http", "https"}
        or not parts.hostname
        or parts.username is not None
        or parts.password is not None
        or parts.query
        or parts.fragment
        or any(char.isspace() for char in value)
    ):
        raise ValueError(
            "use an HTTP(S) base URL without credentials, query, or fragment"
        )
    _ = parts.port  # Validate malformed or out-of-range ports.
    return value.rstrip("/")


class _Config:
    def __init__(self, path, url_override=None):
        self.path = path
        try:
            self.saved = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            self.saved = {}
        if not isinstance(self.saved, dict):
            raise TypeError("Toorus config must contain a JSON object")
        self.url = _base_url(
            url_override
            or os.getenv("TOORUS_URL")
            or self.saved.get("url")
            or DEFAULT_URL
        )
        self.token_source = None
        self.token = os.getenv("TOORUS_TOKEN")
        if self.token:
            self.token_source = "environment"
        elif self.saved.get("token"):
            token_url = (
                self.saved.get("token_url") or self.saved.get("url") or DEFAULT_URL
            )
            if _base_url(token_url) == self.url:
                self.token = self.saved["token"]
                self.token_source = "config"

    def save(self):
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(prefix=".toorus-", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as output:
                output.write(_json(self.saved) + "\n")
            os.replace(name, self.path)
        finally:
            Path(name).unlink(missing_ok=True)

    def set_url(self, url):
        if "token" in self.saved and "token_url" not in self.saved:
            self.saved["token_url"] = self.saved.get("url") or DEFAULT_URL
        self.saved["url"] = _base_url(url)
        self.save()
        return self.saved["url"]

    def login(self, token):
        self.saved.update(token=token, token_url=self.url)
        self.save()

    def logout(self):
        self.saved.pop("token", None)
        self.saved.pop("token_url", None)
        self.save()


def _add_route(
    group, name, method, path, *, fields=(), data=None, keyed=False, output=None
):
    parser = group.add_parser(name)
    parser.set_defaults(
        method=method,
        path=path,
        fields=fields,
        data_field=data,
        output=output,
        keyed=keyed,
    )
    if data is not None:
        parser.add_argument(
            "--data", required=True, type=_data, metavar="JSON|@FILE|@-"
        )
    if keyed:
        parser.add_argument(
            "--idempotency-key", help="Reuse the same key for the same intent"
        )
    return parser


def _group(commands, name, *, required=True):
    return commands.add_parser(name).add_subparsers(
        dest="subcommand", required=required
    )


def _wait_args(parser):
    parser.add_argument(
        "--await", dest="wait", action="store_true", help="Wait for a pending job"
    )
    parser.add_argument("--timeout", type=_seconds, default=300, metavar="SEC")
    parser.add_argument("--poll-interval", type=_seconds, default=2, metavar="SEC")


def _parser():
    parser = _Parser(prog="toorus", description="Find and run scientific measurements.")
    commands = parser.add_subparsers(dest="command", required=True)
    config = _group(commands, "config", required=False)
    config.add_parser("show")
    config.add_parser("set-url").add_argument("url")
    login = commands.add_parser("login")
    login.add_argument("--token")
    login.add_argument("--register", metavar="ORG_NAME")
    login.add_argument(
        "--guest", action="store_true", help="Start an instant $0 guest session"
    )
    login.add_argument("--email")
    login.add_argument("--password")
    login.add_argument("--idempotency-key")
    verify_cmd = commands.add_parser(
        "verify", help="Verify an empirical lab receipt JSON file or payload"
    )
    verify_cmd.add_argument("source", metavar="FILE|@FILE|JSON")
    verify_cmd.add_argument(
        "--offline",
        action="store_true",
        help="Verify canonical integrity locally without contacting the server",
    )
    bundle_cmd = commands.add_parser(
        "bundle", help="Export or verify a standalone reproducibility bundle"
    )
    bundle_cmd.add_argument("source", metavar="RECEIPT_JSON|BUNDLE_DIR")
    bundle_cmd.add_argument(
        "--out",
        dest="out_dir",
        metavar="DIR",
        help="Output directory for the exported reproducibility bundle",
    )
    bundle_cmd.add_argument(
        "--verify",
        action="store_true",
        help="Verify an existing reproducibility bundle directory",
    )
    bundle_cmd.add_argument(
        "--allow-unverified",
        action="store_true",
        help="Export a bundle even if receipt verification fails",
    )
    commands.add_parser("logout")
    _add_route(commands, "whoami", "GET", "/orgs/me")
    _add_route(commands, "balance", "GET", "/balance")
    topup = _add_route(
        commands, "topup", "POST", "/topup", fields=("amount_micro",), keyed=True
    )
    topup.add_argument("amount_micro", type=_usd, metavar="AMOUNT_USD")

    catalog = _group(commands, "catalog")
    search = _add_route(catalog, "search", "GET", "/catalog/search", output="search")
    search.add_argument("query")
    for name in ("kind", "mode", "provider", "capability"):
        search.add_argument("--" + name)
    search.add_argument("--limit", type=int, default=3)
    get = _add_route(catalog, "get", "GET", "/catalog/{endpoint_id}", output="endpoint")
    get.add_argument("endpoint_id")
    request = _add_route(
        catalog,
        "request",
        "POST",
        "/catalog/requests",
        fields=("query", "details"),
        keyed=True,
    )
    request.add_argument("query")
    request.add_argument("--details", default="")

    call = commands.add_parser("call", help="Run a catalog endpoint")
    call.add_argument("endpoint_id")
    call.add_argument("--query", action="append", default=[], metavar="KEY=VALUE")
    call.add_argument("--data", type=_data, metavar="JSON|@FILE|@-")
    cost_cap = call.add_mutually_exclusive_group()
    cost_cap.add_argument(
        "--max-cost-usd",
        dest="max_cost_usd",
        type=_usd,
        metavar="USD",
        help="Maximum allowed cost in USD (e.g. --max-cost-usd 25 -> 25000000 micro-USD)",
    )
    cost_cap.add_argument(
        "--max-cost-micro",
        dest="max_cost_micro",
        type=_micro,
        metavar="MICRO_USD",
        help="Maximum allowed cost in integer micro-USD (1 USD = 1000000 micro-USD)",
    )
    cost_cap.add_argument(
        "--max-cost",
        type=_money,
        metavar="AMOUNT",
        help="Legacy cost cap: use suffix ($25, 25usd, 25000000micro) or decimal (25.00). Bare integer = micro-USD; prefer --max-cost-usd or --max-cost-micro.",
    )
    call.add_argument("--no-cache", action="store_true")
    call.add_argument("--max-age", type=int, metavar="SEC")
    call.add_argument("--share-evidence", action="store_true")
    call.add_argument("--own-key-fallback", action="store_true")
    call.add_argument("--campaign")
    call.add_argument("--idempotency-key")
    _wait_args(call)

    org = _group(commands, "org")
    _add_route(org, "me", "GET", "/orgs/me")
    _add_route(org, "agents", "GET", "/orgs/agents")
    agent = _add_route(
        org,
        "agent-new",
        "POST",
        "/orgs/agents",
        fields=("allowed_tools", "daily_cap_micro", "per_order_cap_micro"),
        keyed=True,
    )
    agent.add_argument(
        "--tools", dest="allowed_tools", required=True, type=_tools, metavar="CSV"
    )
    agent.add_argument("--daily-cap", dest="daily_cap_micro", type=_usd, metavar="USD")
    agent.add_argument(
        "--per-order-cap", dest="per_order_cap_micro", type=_usd, metavar="USD"
    )
    remove = _add_route(
        org, "agent-rm", "DELETE", "/orgs/agents/{token_id}", keyed=True
    )
    remove.add_argument("token_id")
    rotate = _add_route(
        org, "agent-rotate", "POST", "/orgs/agents/{token_id}/rotate", keyed=True
    )
    rotate.add_argument("token_id")

    secret = _group(commands, "secret")
    add = _add_route(
        secret, "add", "POST", "/secrets", fields=("name", "value", "kind"), keyed=True
    )
    add.add_argument("name")
    source = add.add_mutually_exclusive_group(required=True)
    source.add_argument("--value")
    source.add_argument("--file", dest="value", type=_secret_file, metavar="PATH")
    add.add_argument(
        "--kind", choices=("bearer", "env", "oauth", "secret_file"), default="bearer"
    )
    _add_route(secret, "ls", "GET", "/secrets")
    _add_route(secret, "rm", "DELETE", "/secrets/{secret_id}", keyed=True).add_argument(
        "secret_id"
    )
    tool = _group(commands, "tool")
    bind = _add_route(
        tool,
        "add",
        "POST",
        "/tools",
        fields=("endpoint_id", "secret_id", "target_endpoint_id"),
        keyed=True,
    )
    bind.add_argument("endpoint_id")
    bind.add_argument("--secret", dest="secret_id", required=True)
    bind.add_argument("--target", dest="target_endpoint_id")
    _add_route(tool, "ls", "GET", "/tools")
    _add_route(tool, "rm", "DELETE", "/tools/{tool_id}", keyed=True).add_argument(
        "tool_id"
    )

    _add_route(commands, "plan", "POST", "/plan", data="")
    campaign = _group(commands, "campaign")
    _add_route(campaign, "create", "POST", "/campaigns", data="", keyed=True)
    _add_route(campaign, "ls", "GET", "/campaigns")
    _add_route(campaign, "get", "GET", "/campaigns/{id}").add_argument("id")
    _add_route(
        campaign, "advance", "POST", "/campaigns/{id}/advance", data="", keyed=True
    ).add_argument("id")

    rfq = _group(commands, "rfq")
    create = _add_route(
        rfq,
        "create",
        "POST",
        "/rfqs",
        fields=("supplier_id", "lab_email"),
        data="request",
        keyed=True,
    )
    recipient = create.add_mutually_exclusive_group(required=True)
    recipient.add_argument("--supplier", dest="supplier_id", help="Registered supplier_id (list via: toorus rfq suppliers)")
    recipient.add_argument("--lab-email", help="Invite a lab to quote by email")
    _add_route(rfq, "ls", "GET", "/rfqs")
    _add_route(rfq, "suppliers", "GET", "/suppliers")
    order = _group(commands, "order")
    accept = _add_route(
        order,
        "accept",
        "POST",
        "/quotes/{id}/accept",
        fields=("max_total_micro",),
        keyed=True,
    )
    accept.add_argument("id", metavar="QUOTE_ID")
    accept.add_argument(
        "--max-total", dest="max_total_micro", type=_usd, required=True, metavar="USD"
    )
    _add_route(order, "ls", "GET", "/orders")
    _add_route(order, "get", "GET", "/orders/{id}").add_argument("id")
    _add_route(order, "result", "GET", "/orders/{id}/result").add_argument("id")
    cancel = _add_route(
        order, "cancel", "POST", "/orders/{id}/cancel", fields=("reason",), keyed=True
    )
    cancel.add_argument("id")
    cancel.add_argument("--reason", required=True)

    slots = _group(commands, "slots")
    _add_route(slots, "ls", "GET", "/slots")
    bid = _add_route(
        slots,
        "bid",
        "POST",
        "/slots/{id}/bids",
        fields=("cap_micro", "pool_key", "allow_sharing", "requirements"),
        keyed=True,
    )
    bid.add_argument("id", metavar="SLOT_ID")
    bid.add_argument("--cap", dest="cap_micro", type=_usd, required=True, metavar="USD")
    bid.add_argument("--pool-key")
    bid.add_argument("--allow-sharing", action="store_true")
    bid.add_argument("--requirements", type=_data, metavar="JSON|@FILE|@-")

    for name in ("audit", "calls"):
        audit = commands.add_parser(name)
        audit.set_defaults(
            method="GET",
            path="/calls",
            fields=(),
            data_field=None,
            output=None,
            keyed=False,
        )
        calls = audit.add_subparsers(dest="subcommand")
        _add_route(calls, "list", "GET", "/calls")
        _add_route(calls, "get", "GET", "/calls/{call_id}").add_argument("call_id")
        result = _add_route(
            calls, "result", "GET", "/calls/{call_id}/result", output="call"
        )
        result.add_argument("call_id")
        poll = _add_route(calls, "poll", "POST", "/calls/{call_id}/poll", output="call")
        poll.add_argument("call_id")
        _wait_args(poll)
    review = _add_route(
        commands,
        "review",
        "POST",
        "/calls/{call_id}/review",
        fields=("usefulness", "reason"),
        keyed=True,
    )
    review.add_argument("call_id")
    review.add_argument("usefulness", choices=RATINGS)
    review.add_argument("--reason", default="")
    feedback = _add_route(
        commands,
        "feedback",
        "POST",
        "/feedback",
        fields=("category", "message", "call_ids"),
        keyed=True,
    )
    feedback.add_argument(
        "category", choices=("quality", "pricing", "friction", "other")
    )
    feedback.add_argument("message")
    feedback.add_argument(
        "--call-id", dest="call_ids", action="append", metavar="CALL_ID"
    )
    commands.add_parser(
        "serve", help="Requires full server install (hosted at toorus.shunyaekam.com)"
    )
    commands.add_parser(
        "mcp", help="Run the stdio-to-Streamable-HTTP MCP bridge to TOORUS"
    )
    return parser


def _tools(value):
    tools = [part.strip() for part in value.split(",")]
    if not all(tools):
        raise argparse.ArgumentTypeError(
            "provide a comma-separated list of tool scopes"
        )
    return tools


def _secret_file(path):
    return Path(path).read_text(encoding="utf-8")


def _headers(token=None, key=None):
    headers = {"Accept": "application/json"}
    if token:
        headers["X-Toorus-Token"] = token
    if key:
        headers["Idempotency-Key"] = key
    return headers


def _key(value):
    return secrets.token_urlsafe(32) if value is None else value


def _payload(response):
    try:
        return response.json()
    except ValueError:
        if response.is_success:
            raise ValueError(
                f"Expected a JSON response from Toorus (HTTP {response.status_code}). Check TOORUS_URL."
            ) from None
        return {
            "error": "invalid_response",
            "message": "Expected a JSON response from Toorus",
        }


def _field(payload, key):
    return payload.get(key) if isinstance(payload, dict) else None


def _hint(message):
    print(message, file=sys.stderr)


def _local_error(message, machine, *, call=False, key=None):
    if machine:
        payload = {"error": "client_error", "message": message}
        if key:
            payload["idempotency_key"] = key
        if call:
            payload = {
                "result": payload,
                "_toorus": dict.fromkeys(
                    ("status", "call_id", "cost_micro", "served_by", "cache")
                ),
            }
        print(_json(payload))
    else:
        _hint(f"toorus: {message}")
        if key:
            _hint(
                f"To retry this call, use the same request with --idempotency-key {shlex.quote(key)}."
            )
    return 1


def _emit_error(response, payload, *, machine, key=None, emit=True, raw_max_cost=None):
    status = response.status_code
    error = _field(payload, "error") or "request_failed"
    if status == 402:
        if not machine:
            if error == "route_max_cost":
                _hint(
                    "Route exceeds the cost cap. Check the catalog and authorize a new cap and key, or choose a cheaper endpoint."
                )
                cap_micro = _field(payload, "max_cost_micro")
                if (
                    raw_max_cost is not None
                    and str(raw_max_cost).strip().isdigit()
                    and 0 < int(str(raw_max_cost).strip()) < 1000
                    and cap_micro == int(str(raw_max_cost).strip())
                ):
                    n = int(str(raw_max_cost).strip())
                    _hint(
                        f"Note: bare --max-cost {n} means {n} micro-USD (${n / 1_000_000:.6f}). "
                        f"For ${n} USD, pass --max-cost-usd {n} (or --max-cost {n}usd)."
                    )
            else:
                required = _field(payload, "required_micro")
                available = _field(payload, "available_micro")
                amount = (
                    f" by at least {_usd_display(max(0, required - available))}"
                    if type(required) is int and type(available) is int
                    else ""
                )
                _hint(
                    f"Insufficient balance. Run toorus balance and have the owner top up{amount}."
                )
            if topup := _field(payload, "topup_url"):
                _hint(f"Top up at {topup}")
        code = 4
    elif status == 202 and error == "safety_require_approval":
        if not machine:
            review_id = _field(payload, "review_id")
            message = f"Operator approval required (review {review_id})."
            if key:
                message += f" After approval, repeat the same request with --idempotency-key {shlex.quote(key)}."
            _hint(message)
        code = 1
    else:
        if not machine:
            detail = _field(payload, "message")
            _hint(
                f"HTTP {status} {error}"
                + (f" ({detail})" if detail and detail != error else "")
            )
            if status == 401:
                _hint("Run toorus login or set TOORUS_TOKEN for this server.")
            elif status == 409 and error == "quote_required":
                suppliers = _field(payload, "supplier_ids")
                if isinstance(suppliers, list) and suppliers:
                    _hint("Valid supplier_id values: " + ", ".join(str(s) for s in suppliers))
                _hint(
                    "Run `toorus rfq suppliers` to discover valid supplier_id values, "
                    "then `toorus rfq create --supplier <SUPPLIER_ID> --data '{\"capability\":\"...\"}'`."
                )
                if instant := _field(payload, "instant_quote_endpoint"):
                    _hint(f"For an instant dry-run priced estimate, call `{instant}`.")
            elif status == 409 and error == "no_eligible_route":
                reasons = _field(payload, "reasons")
                if isinstance(reasons, list) and reasons:
                    _hint("Reasons: " + "; ".join(str(r) for r in reasons[:5]))
            elif status == 422 and error == "invalid_params":
                req = _field(payload, "required")
                if isinstance(req, list) and req:
                    _hint("Required fields: " + ", ".join(str(r) for r in req))
                allowed = _field(payload, "allowed_fields")
                if isinstance(allowed, list) and allowed:
                    _hint("Allowed fields: " + ", ".join(str(a) for a in allowed))
                details = _field(payload, "details")
                if isinstance(details, list) and details:
                    for item in details[:4]:
                        if isinstance(item, dict) and item.get("message"):
                            _hint(f"  - {item['message']}")
            elif error == "upstream_unavailable" and (fb := _field(payload, "fallback_tool")):
                fb_params = _field(payload, "fallback_params")
                suffix = f" with {fb_params}" if fb_params else ""
                _hint(f"Fallback: retry via `{fb}`{suffix}.")
        code = 2 if error == "provider_failed" else 1
    if emit and machine:
        if _approval_pending(response, payload) and key:
            payload = {**payload, "idempotency_key": key}
        print(_json(payload))
    return code


def _usd_display(micro):
    dollars = format(Decimal(micro) / 1_000_000, ".6f").rstrip("0")
    return "$" + dollars.ljust(dollars.index(".") + 3, "0")


def _cell(value):
    if value is None:
        return "—"
    if isinstance(value, (dict, list)):
        return _json(value)
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value).replace("\n", "\\n").replace("\r", "\\r")


def _table(labels, rows):
    if not rows:
        print("No results.")
        return
    widths = [
        max(len(label), *(len(row[i]) for row in rows))
        for i, label in enumerate(labels)
    ]
    print(
        "  ".join(label.ljust(width) for label, width in zip(labels, widths)).rstrip()
    )
    for row in rows:
        print(
            "  ".join(value.ljust(width) for value, width in zip(row, widths)).rstrip()
        )


def _price(item):
    amount = item.get("price_micro")
    mode = item.get("mode")
    if mode == "quote":
        return "Quote required"
    if item.get("kind") == "routed":
        return "See route prices"
    return (
        f"{_usd_display(amount)} ({amount} micro-USD)" if type(amount) is int else "—"
    )


def _works(value):
    return f"{value:g}%" if value is not None else "—"


def _last_ok(value):
    return (
        datetime.fromtimestamp(value, timezone.utc).isoformat(timespec="seconds")
        if value is not None
        else "—"
    )


def _catalog_output(payload, output):
    if output == "search":
        print("Match  " + payload["verdict"])
        _table(
            ("ENDPOINT", "KIND", "MODE", "PROVIDER", "PRICE", "WORKS %", "DESCRIPTION"),
            [
                (
                    _cell(row["id"]),
                    _cell(row["kind"]),
                    _cell(row["mode"]),
                    _cell(row["provider"]),
                    _price(row),
                    _works(row.get("works_pct")),
                    _cell(row.get("description") or "")[:76],
                )
                for row in payload["options"]
            ],
        )
        return
    print(_cell(payload["id"]))
    if description := payload.get("description"):
        print(description)
    print()
    metadata = payload.get("metadata") or {}
    fallback_price = payload.get("platform_price_micro")
    pricing = [("Price", _price(payload))]
    if type(fallback_price) is int:
        pricing.append(
            (
                "Platform fallback",
                f"{_usd_display(fallback_price)} ({fallback_price} micro-USD)",
            )
        )
    _table(
        ("FIELD", "VALUE"),
        [
            ("Provider", _cell(payload.get("provider"))),
            ("Kind / mode", f"{payload.get('kind')} / {payload.get('mode')}"),
            *pricing,
            ("Price unit", _cell(payload.get("price_unit"))),
            ("Evidence", _cell(metadata.get("evidence_kind"))),
            ("WORKS %", _works(payload.get("works_pct"))),
            ("Samples", _cell(payload.get("sample_size"))),
            ("Median latency (ms)", _cell(payload.get("median_ms"))),
            ("Last OK (UTC)", _last_ok(payload.get("last_ok"))),
            ("Alternatives", ", ".join(payload.get("alternatives") or []) or "—"),
        ],
    )
    print("\nParameters (JSON Schema)")
    schema = payload.get("input_schema", {})
    print(_pretty(schema))
    if descriptor := payload.get("async_descriptor"):
        print("\nAsync polling")
        print(_pretty(descriptor))
    invocation = f"toorus call {shlex.quote(payload['id'])}"
    if schema.get("required"):
        invocation += " --data @params.json"
    if payload.get("async_descriptor"):
        invocation += " --await"
    print("\n" + invocation)


def _display(payload, machine, output=None):
    if machine:
        print(_json(payload))
    elif output in {"search", "endpoint"}:
        _catalog_output(payload, output)
    elif isinstance(payload, dict):
        _table(
            ("FIELD", "VALUE"), [(key, _cell(value)) for key, value in payload.items()]
        )
    elif isinstance(payload, list) and all(isinstance(row, dict) for row in payload):
        fields = list(dict.fromkeys(key for row in payload for key in row))
        _table(
            [key.upper() for key in fields],
            [tuple(_cell(row.get(key)) for key in fields) for row in payload],
        )
    else:
        print(_pretty(payload))


def _receipt(response, payload):
    cost = response.headers.get("X-Toorus-Cost-Micro")
    return {
        "status": response.status_code,
        "call_id": response.headers.get("X-Toorus-Call-Id")
        or _field(payload, "call_id"),
        "cost_micro": int(cost) if cost is not None else None,
        "served_by": response.headers.get("X-Toorus-Served-By"),
        "cache": response.headers.get("X-Toorus-Cache"),
    }


def _call_output(response, payload, machine):
    receipt = _receipt(response, payload)
    if machine:
        print(_json({"result": payload, "_toorus": receipt}))
    elif response.is_success and not _approval_pending(response, payload):
        # Keep provider evidence intact. Put the receipt and resumable hints on stderr.
        output = response.text
        print(output, end="" if output.endswith("\n") else "\n")
        if response.status_code == 200 and receipt["cost_micro"] is not None:
            _hint(
                f"{receipt['call_id']}  {_usd_display(receipt['cost_micro'])}  "
                f"{receipt['served_by']}  cache {receipt['cache']}"
            )


def _approval_pending(response, payload):
    return (
        response.status_code == 202
        and _field(payload, "error") == "safety_require_approval"
    )


def _pending(response, payload):
    return (
        response.status_code == 202
        and not _approval_pending(response, payload)
        and "X-Toorus-Async" in response.headers
        and _receipt(response, payload)["call_id"]
    )


def _wait(client, response, payload, args, headers):
    call_id = _pending(response, payload)
    if not call_id:
        return response, payload, False
    if not args.machine:
        _hint(
            f"Call {call_id} is pending. Resume with toorus calls poll {shlex.quote(call_id)} --await"
        )
    if not getattr(args, "wait", False):
        return response, payload, False
    path = f"/calls/{_path_id(call_id)}/poll"
    deadline = time.monotonic() + args.timeout
    descriptor = json.loads(response.headers["X-Toorus-Async"])
    interval = max(args.poll_interval, descriptor.get("interval", 0))
    while time.monotonic() < deadline:
        time.sleep(min(interval, max(0, deadline - time.monotonic())))
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        try:
            next_response = client.post(
                path, headers=headers, timeout=min(REQUEST_TIMEOUT, remaining)
            )
        except httpx.TransportError:
            continue
        next_payload = _payload(next_response)
        if (
            next_response.status_code == 503
            and _field(next_payload, "error") == "poll_retry"
        ):
            continue
        response, payload = next_response, next_payload
        if not _pending(response, payload):
            return response, payload, False
    if not args.machine:
        _hint(f"Wait timed out. Call {call_id} can still complete.")
    return response, payload, True


def _finish_call(client, response, args, token, key=None, raw_max_cost=None):
    payload = _payload(response)
    response, payload, timed_out = _wait(
        client, response, payload, args, _headers(token)
    )
    approval_pending = _approval_pending(response, payload)
    if approval_pending and key:
        payload = {**payload, "idempotency_key": key}
    _call_output(response, payload, args.machine)
    if timed_out:
        return 3
    if not response.is_success or approval_pending:
        return _emit_error(
            response,
            payload,
            machine=args.machine,
            key=key,
            emit=False,
            raw_max_cost=raw_max_cost,
        )
    return 0


def _call(client, args, token):
    query = {}
    for arg in args.query:
        field, sep, value = arg.partition("=")
        if not field or not sep or field in query:
            raise ValueError("--query requires unique KEY=VALUE pairs")
        query[field] = value
    if args.max_age is not None and args.max_age < 0:
        raise ValueError("--max-age must be nonnegative")
    key = _key(args.idempotency_key)
    headers = _headers(token, key)
    raw_max_cost = getattr(args, "raw_max_cost", None)
    if args.max_cost_usd is not None:
        headers["X-Toorus-Route-Max-Cost"] = str(args.max_cost_usd)
    elif args.max_cost_micro is not None:
        headers["X-Toorus-Route-Max-Cost"] = str(args.max_cost_micro)
    elif args.max_cost is not None:
        headers["X-Toorus-Route-Max-Cost"] = str(args.max_cost)
    if args.no_cache:
        headers["Cache-Control"] = "no-cache"
    if args.max_age is not None:
        headers["X-Toorus-Max-Age"] = str(args.max_age)
    if args.share_evidence:
        headers["X-Toorus-Share-Evidence"] = "true"
    if args.own_key_fallback:
        headers["X-Toorus-Own-Key-Fallback"] = "true"
    if args.campaign:
        headers["X-Toorus-Campaign"] = args.campaign
    path = "/call/" + _path_id(args.endpoint_id, endpoint=True)
    try:
        if args.data is None and query:
            params = {"params": _json(query)} if set(query) == {"params"} else query
            response = client.get(path, params=params, headers=headers)
        else:
            data = args.data or {}
            if data.keys() & query.keys():
                raise ValueError("--query and --data must not repeat the same field")
            response = client.post(path, json={**query, **data}, headers=headers)
    except httpx.RequestError as exc:
        return _local_error(str(exc), args.machine, call=True, key=key)
    return _finish_call(client, response, args, token, key, raw_max_cost=raw_max_cost)


def _route(client, args, token):
    values = vars(args)
    path = args.path.format_map(
        {
            name: _path_id(values[name], endpoint=name == "endpoint_id")
            for name in re.findall(r"{(\w+)}", args.path)
        }
    )
    body = {field: values[field] for field in args.fields if values[field] is not None}
    if args.data_field == "":
        body.update(args.data)
    elif args.data_field:
        body[args.data_field] = args.data
    if args.command == "review":
        # The wire contract stores a binary vote. Keep the qualified rating in the reason.
        if args.usefulness in {"partly", "not_sure"}:
            body["reason"] = f"[{args.usefulness}] {args.reason}".rstrip()
        body["usefulness"] = args.usefulness in {"useful", "partly"}
    key = _key(args.idempotency_key) if args.keyed else None
    headers = _headers(token, key)
    if args.output == "search":
        filters = {
            key: values[key]
            for key in ("kind", "mode", "provider", "capability")
            if values[key] is not None
        }
        response = client.get(
            path,
            headers=headers,
            params={
                "query": args.query,
                "limit": args.limit,
                "filters": _json(filters),
            },
        )
    else:
        request = {"json": body} if args.method == "POST" else {}
        response = client.request(args.method, path, headers=headers, **request)
    if args.output == "call":
        return _finish_call(client, response, args, token)
    payload = _payload(response)
    if not response.is_success or response.status_code == 202:
        return _emit_error(response, payload, machine=args.machine, key=key)
    _display(payload, args.machine, args.output)
    return 0


def _sign_in(client, config, args):
    if getattr(args, "guest", False):
        if any(
            value is not None
            for value in (args.token, args.email, args.password, args.register)
        ):
            raise ValueError("--guest cannot be combined with other login flags")
        response = client.post("/orgs/guest", json={}, headers=_headers())
        payload = _payload(response)
        token = _field(payload, "token")
    elif args.token is not None and any(
        value is not None for value in (args.email, args.password, args.register)
    ):
        raise ValueError(
            "--token cannot be combined with email, password, or registration"
        )
    elif args.password is not None and not args.email:
        raise ValueError("--password requires --email")
    elif args.register is not None or args.email:
        body = {"name": args.register} if args.register is not None else {}
        if args.email:
            password = args.password
            if password is None and sys.stdin.isatty():
                password = getpass("Password: ")
            if not password:
                raise ValueError("provide --password when signing in with --email")
            body.update(email=args.email, password=password)
        path = "/orgs" if args.register is not None else "/login"
        response = client.post(
            path, json=body, headers=_headers(key=_key(args.idempotency_key))
        )
        payload = _payload(response)
        token = _field(payload, "token")
    else:
        token = args.token if args.token is not None else config.token
        if not token and sys.stdin.isatty():
            token = getpass("Toorus token: ").strip()
        if not token:
            raise ValueError(
                "use login --guest, login --token, login --email, or login --register"
            )
        response = client.get("/orgs/me", headers=_headers(token))
        payload = _payload(response)

    if not response.is_success:
        return _emit_error(response, payload, machine=args.machine)
    if not token:
        raise ValueError("Toorus did not return a login token")
    config.login(token)
    _display(
        {key: value for key, value in payload.items() if key != "token"}, args.machine
    )
    return 0


def _verify(client, args, token):
    source = args.source
    if source == "@-" or source == "-":
        raw = sys.stdin.read()
    elif source.startswith("@"):
        raw = Path(source[1:]).read_text(encoding="utf-8")
    elif Path(source).is_file():
        raw = Path(source).read_text(encoding="utf-8")
    else:
        raw = source
    receipt = json.loads(raw)
    if not isinstance(receipt, dict):
        raise TypeError("receipt must be a JSON object")
    if isinstance(receipt.get("empirical_receipt"), dict) and "schema_version" not in receipt:
        receipt = receipt["empirical_receipt"]
    if args.offline:
        from .verify_receipt import verify_receipt as verify_local

        result = verify_local(receipt)
        _display(result, args.machine)
        return 0 if result.get("verified") else 2
    response = client.post("/verify", json={"receipt": receipt}, headers=_headers(token))
    payload = _payload(response)
    if not response.is_success:
        return _emit_error(response, payload, machine=args.machine)
    _display(payload, args.machine)
    return 0 if payload.get("verified") else 2


def _bundle(args):
    from .bundle import export_bundle, verify_bundle

    source = args.source
    if args.verify:
        result = verify_bundle(source)
        _display(result, args.machine)
        return 0 if result.get("verified") else 1

    if source == "@-" or source == "-":
        raw = sys.stdin.read()
        default_out = Path("toorus-bundle")
    elif source.startswith("@"):
        src_path = Path(source[1:])
        raw = src_path.read_text(encoding="utf-8")
        default_out = src_path.parent / f"{src_path.stem}-bundle"
    elif Path(source).is_file():
        src_path = Path(source)
        raw = src_path.read_text(encoding="utf-8")
        default_out = src_path.parent / f"{src_path.stem}-bundle"
    else:
        raw = source
        default_out = Path("toorus-bundle")

    payload = json.loads(raw)
    if not isinstance(payload, dict):
        raise TypeError("receipt must be a JSON object")

    raw_payload = None
    if (
        isinstance(payload.get("empirical_receipt"), dict)
        and "schema_version" not in payload
    ):
        receipt = payload["empirical_receipt"]
        raw_payload = payload
    elif (
        isinstance(payload.get("result"), dict)
        and isinstance(payload["result"].get("empirical_receipt"), dict)
    ):
        receipt = payload["result"]["empirical_receipt"]
        raw_payload = payload["result"]
    else:
        receipt = payload

    out_dir = Path(args.out_dir) if args.out_dir else default_out
    result = export_bundle(
        receipt,
        out_dir,
        raw_payload=raw_payload,
        base_url=os.getenv("TOORUS_URL", ""),
        allow_unverified=args.allow_unverified,
    )
    _display(result, args.machine)
    return 0


def _mcp(url_override=None, token=None):
    from .mcp_bridge import run as run_mcp_bridge

    return run_mcp_bridge(raw_url=url_override, token=token)


def _extract_url_override(argv):
    """Extract --url URL / --url=URL anywhere on the command line."""
    cleaned = []
    override = None
    idx = 0
    while idx < len(argv):
        tok = argv[idx]
        if tok == "--":
            cleaned.extend(argv[idx:])
            break
        if tok == "--url":
            if idx + 1 >= len(argv):
                raise ValueError("--url requires a URL value")
            override = argv[idx + 1]
            idx += 2
            continue
        if tok.startswith("--url="):
            override = tok.split("=", 1)[1]
            idx += 1
            continue
        cleaned.append(tok)
        idx += 1
    return override, cleaned


def main(argv=None, client_factory=None) -> int:
    """Run one CLI invocation. The factory accepts the usual httpx.Client kwargs."""
    argv = list(sys.argv[1:] if argv is None else argv)
    args = None
    parser = _parser()
    try:
        url_override, cleaned_argv = _extract_url_override(argv)
        args = parser.parse_args(cleaned_argv)
        args.machine = getattr(args, "machine", False)
        args.url_override = url_override
        args.raw_max_cost = None
        for idx, tok in enumerate(cleaned_argv):
            if tok == "--max-cost" and idx + 1 < len(cleaned_argv):
                args.raw_max_cost = cleaned_argv[idx + 1]
                break
            if tok.startswith("--max-cost="):
                args.raw_max_cost = tok.split("=", 1)[1]
                break
        if args.command == "serve":
            _hint(
                "toorus: the lightweight PyPI client does not bundle the full server runtime. "
                f"Use the hosted server at {DEFAULT_URL} or install the full server from lab-network/."
            )
            return 1
        if args.command == "bundle":
            return _bundle(args)
        config = _Config(_config_path(), url_override=args.url_override)
        if args.command == "mcp":
            return _mcp(url_override=config.url, token=config.token)
        if args.command == "config":
            if args.subcommand == "set-url":
                _display({"url": config.set_url(args.url)}, args.machine)
            else:
                _display(
                    {
                        "url": config.url,
                        "token_source": config.token_source,
                        "config_path": str(config.path),
                    },
                    args.machine,
                )
            return 0
        if args.command == "logout":
            config.logout()
            _display(
                {
                    "logged_out": True,
                    "environment_token_active": bool(os.getenv("TOORUS_TOKEN")),
                },
                args.machine,
            )
            return 0
        with (client_factory or httpx.Client)(
            base_url=config.url,
            timeout=REQUEST_TIMEOUT,
            follow_redirects=False,
        ) as client:
            if args.command == "login":
                return _sign_in(client, config, args)
            if args.command == "verify":
                return _verify(client, args, config.token)
            if args.command == "call":
                return _call(client, args, config.token)
            return _route(client, args, config.token)
    except (ValueError, TypeError, OSError, httpx.HTTPError, httpx.InvalidURL) as exc:
        machine = args.machine if args is not None else "--json" in argv
        command = args.command if args is not None else _first_command(argv)
        return _local_error(str(exc), machine, call=command == "call")
    except KeyboardInterrupt:
        return 130
    except SystemExit as exc:
        return exc.code


if __name__ == "__main__":
    sys.exit(main())
