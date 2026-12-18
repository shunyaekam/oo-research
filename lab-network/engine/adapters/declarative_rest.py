"""Declarative HTTPS REST adapter with rate-limit shield, L1 TTL LRU cache, and receipts.

Loads compiled Apache-2.0 ToolUniverse-compatible REST packs (default:
``lab-network/registry/tooluniverse_rest_pack.json``) into native TOORUS catalog
entries indexed automatically by SQLite FTS5.

Security & Performance Shield:
- Strict HTTPS-only host allowlist derived strictly from the compiled pack.
- Manual redirect validation rejecting redirects to disallowed hosts or non-HTTPS.
- Strict path-parameter validation (``^[A-Za-z0-9._:+-]{1,128}$``, no ``..``) + URL encoding.
- Per-provider thread-safe Token-Bucket rate limiter (``TokenBucket``).
- Thread-safe L1 TTL LRU response cache (256 entries, 300s default TTL; bypassed
  when ``evidence_policy="fresh_independent"`` or context requests no-cache).
- Persistent pooled ``httpx.Client`` with 1 fast retry on ``429/502/503/504``.
- Deterministic payload projection/truncation + ``toorus.empirical_receipt.v1``.
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import math
import re
import socket
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from copy import deepcopy
from pathlib import Path
from typing import Any
from urllib.parse import quote, urljoin, urlsplit

import httpx
from jsonschema import Draft202012Validator

from ..catalog import AdapterResult, ExecutionContext
from ..verify_receipt import build_receipt, canonical_json
from . import DRAFT, ProviderAdapter, entry, provider_params

USER_AGENT = "Toorus/0.3.0 (https://toorus.shunyaekam.com; declarative-rest-adapter)"
PACK_SCHEMA_VERSION = "toorus.declarative_rest_pack.v1"
DEFAULT_PACK_PATH = (
    Path(__file__).resolve().parents[2] / "registry" / "tooluniverse_rest_pack.json"
)

PATH_PARAM_RE = re.compile(r"^[A-Za-z0-9._:+-]{1,128}$")
PLACEHOLDER_RE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
RETRYABLE_STATUS_CODES = frozenset({429, 502, 503, 504})
REDIRECT_STATUS_CODES = frozenset({301, 302, 303, 307, 308})
MAX_REDIRECTS = 3
MAX_RESPONSE_BYTES = 10 * 1024 * 1024
MAX_RATE_LIMIT_RPS = 100.0
DEFAULT_MAX_WALL_SECONDS = 25.0
DEFAULT_CACHE_MAX_ENTRIES = 256
DEFAULT_CACHE_TTL_SECONDS = 300.0
DEFAULT_MAX_BYTES = 16384
DEFAULT_MAX_LIST_ITEMS = 20
DEFAULT_MAX_DEPTH = 6
STRIPPED_HEADER_NAMES = frozenset(
    {
        "authorization",
        "cookie",
        "host",
        "proxy-authorization",
        "connection",
        "content-length",
        "transfer-encoding",
        "x-forwarded-for",
        "x-real-ip",
    }
)
FORBIDDEN_HOST_SUFFIXES = (".local", ".internal", ".localhost", ".localdomain")


class SecurityViolationError(ValueError):
    """Raised when a declarative REST request violates SSRF or parameter guards."""


class TokenBucket:
    """Thread-safe per-provider token-bucket rate limiter."""

    def __init__(
        self,
        rate_per_sec: float,
        capacity: float | None = None,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        if (
            isinstance(rate_per_sec, bool)
            or not isinstance(rate_per_sec, (int, float))
            or not math.isfinite(rate_per_sec)
            or rate_per_sec <= 0
            or rate_per_sec > MAX_RATE_LIMIT_RPS
        ):
            raise ValueError(
                f"rate_per_sec must be finite and in (0, {MAX_RATE_LIMIT_RPS}]"
            )
        self.rate = float(rate_per_sec)
        self.capacity = float(
            capacity if capacity is not None else max(1.0, self.rate)
        )
        if not math.isfinite(self.capacity) or self.capacity <= 0:
            raise ValueError("capacity must be finite and > 0")
        self._tokens = self.capacity
        self._clock = clock
        self._sleeper = sleeper
        self._last = self._clock()
        self._lock = threading.Lock()

    def _refill_locked(self, now: float) -> None:
        elapsed = max(0.0, now - self._last)
        if elapsed > 0.0:
            self._tokens = min(self.capacity, self._tokens + elapsed * self.rate)
            self._last = now

    @property
    def available_tokens(self) -> float:
        with self._lock:
            self._refill_locked(self._clock())
            return max(0.0, self._tokens)

    def try_acquire(self, tokens: float = 1.0) -> bool:
        if tokens <= 0:
            return True
        with self._lock:
            self._refill_locked(self._clock())
            if self._tokens >= tokens:
                self._tokens -= tokens
                return True
            return False

    def acquire(self, tokens: float = 1.0, timeout: float = 10.0) -> float:
        """Reservation-based acquire: sleeps at most once with zero thundering herd."""
        if tokens <= 0:
            return 0.0
        if tokens > self.capacity:
            raise ValueError("Requested tokens exceed bucket capacity")
        with self._lock:
            now = self._clock()
            self._refill_locked(now)
            if self._tokens >= tokens:
                self._tokens -= tokens
                return 0.0
            deficit = tokens - self._tokens
            wait = deficit / self.rate
            if wait > timeout:
                raise TimeoutError(
                    f"Rate limiter wait ({wait:.3f}s) exceeded timeout ({timeout:.3f}s)"
                )
            self._tokens -= tokens
        self._sleeper(wait)
        return wait


class _TTLLRUCache:
    """Thread-safe L1 TTL LRU cache returning deep copies to prevent mutation leaks."""

    def __init__(
        self,
        max_entries: int = DEFAULT_CACHE_MAX_ENTRIES,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if max_entries < 1:
            raise ValueError("max_entries must be >= 1")
        self.max_entries = max_entries
        self._clock = clock
        self._lock = threading.Lock()
        self._store: OrderedDict[str, tuple[float, dict[str, Any]]] = OrderedDict()
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> dict[str, Any] | None:
        now = self._clock()
        with self._lock:
            entry_pair = self._store.get(key)
            if entry_pair is None:
                self.misses += 1
                return None
            expires_at, value = entry_pair
            if now >= expires_at:
                del self._store[key]
                self.misses += 1
                return None
            self._store.move_to_end(key)
            self.hits += 1
            return deepcopy(value)

    def set(self, key: str, value: dict[str, Any], ttl_seconds: float) -> None:
        if ttl_seconds <= 0:
            return
        expires_at = self._clock() + ttl_seconds
        with self._lock:
            self._store[key] = (expires_at, deepcopy(value))
            self._store.move_to_end(key)
            while len(self._store) > self.max_entries:
                self._store.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()

    def __len__(self) -> int:
        with self._lock:
            return len(self._store)


def _validate_path_param(name: str, raw_value: Any) -> str:
    if isinstance(raw_value, bool) or raw_value is None:
        raise SecurityViolationError(f"invalid_path_param:{name}")
    text = str(raw_value)
    if text in {".", ".."} or ".." in text:
        raise SecurityViolationError(f"path_traversal_rejected:{name}")
    if not PATH_PARAM_RE.fullmatch(text):
        raise SecurityViolationError(f"invalid_path_param_chars:{name}")
    return quote(text, safe="")


def _render_url(spec: dict[str, Any], params: dict[str, Any]) -> str:
    url_template = spec["url"]
    path_map = spec.get("path_params") or {}
    encoded_values: dict[str, str] = {}
    for param_name, placeholder in path_map.items():
        if param_name not in params:
            raise SecurityViolationError(f"missing_path_param:{param_name}")
        encoded_values[placeholder] = _validate_path_param(param_name, params[param_name])

    def _replace(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in encoded_values:
            raise SecurityViolationError(f"unbound_path_placeholder:{key}")
        return encoded_values[key]

    return PLACEHOLDER_RE.sub(_replace, url_template)


def _render_template_value(template: Any, params: dict[str, Any]) -> Any:
    """Safely render a declarative JSON body template using structured substitution."""
    if isinstance(template, dict):
        return {k: _render_template_value(v, params) for k, v in template.items()}
    if isinstance(template, list):
        return [_render_template_value(v, params) for v in template]
    if isinstance(template, str) and template.startswith("$"):
        expr = template[1:]
        if "|" in expr:
            key, default_raw = expr.split("|", 1)
            if key in params:
                return params[key]
            try:
                return json.loads(default_raw)
            except json.JSONDecodeError:
                return default_raw
        return params.get(expr)
    return template


def _extract_root(data: Any, root_path: str | None) -> Any:
    if not root_path:
        return data
    current = data
    for segment in root_path.split("."):
        if isinstance(current, dict) and segment in current:
            current = current[segment]
        else:
            return None
    return current


def _clip_structure(
    value: Any,
    *,
    max_list_items: int,
    max_depth: int,
    depth: int = 0,
) -> tuple[Any, bool]:
    if depth >= max_depth:
        if isinstance(value, (dict, list)):
            return (f"<{type(value).__name__} depth_truncated len={len(value)}>", True)
        return value, False
    if isinstance(value, dict):
        truncated = False
        out: dict[str, Any] = {}
        items = list(value.items())
        if len(items) > max_list_items * 4:
            items = items[: max_list_items * 4]
            truncated = True
        for k, v in items:
            clipped_v, child_trunc = _clip_structure(
                v,
                max_list_items=max_list_items,
                max_depth=max_depth,
                depth=depth + 1,
            )
            out[str(k)] = clipped_v
            truncated = truncated or child_trunc
        return out, truncated
    if isinstance(value, list):
        truncated = len(value) > max_list_items
        out_list = []
        for item in value[:max_list_items]:
            clipped_item, child_trunc = _clip_structure(
                item,
                max_list_items=max_list_items,
                max_depth=max_depth,
                depth=depth + 1,
            )
            out_list.append(clipped_item)
            truncated = truncated or child_trunc
        return out_list, truncated
    if isinstance(value, str) and len(value) > 2048:
        return value[:2048] + "...[truncated]", True
    return value, False


def _filter_fields(data: Any, fields: list[str] | None) -> Any:
    if not fields:
        return data
    wanted = set(fields)
    if isinstance(data, list):
        return [
            {k: v for k, v in item.items() if k in wanted}
            if isinstance(item, dict)
            else item
            for item in data
        ]
    if isinstance(data, dict):
        return {k: v for k, v in data.items() if k in wanted}
    return data


def project_payload(
    raw_bytes: bytes,
    raw_text: str,
    *,
    response_format: str,
    projection: dict[str, Any] | None,
) -> tuple[Any, bool, int]:
    """Project and cap an upstream payload so it never blows up agent context windows."""
    cfg = projection or {}
    max_bytes = int(cfg.get("max_bytes", DEFAULT_MAX_BYTES))
    max_list_items = int(cfg.get("max_list_items", DEFAULT_MAX_LIST_ITEMS))
    max_depth = int(cfg.get("max_depth", DEFAULT_MAX_DEPTH))
    fields = cfg.get("fields") if isinstance(cfg.get("fields"), list) else None
    root_path = cfg.get("root_path") if isinstance(cfg.get("root_path"), str) else None
    original_bytes = len(raw_bytes)

    if response_format == "text":
        encoded = raw_text.encode("utf-8", errors="replace")
        truncated = len(encoded) > max_bytes
        if truncated:
            text_out = encoded[:max_bytes].decode("utf-8", errors="ignore")
        else:
            text_out = raw_text
        return {"text": text_out, "lines": len(text_out.splitlines())}, truncated, original_bytes

    def _reject_non_finite(token: str) -> Any:
        raise ValueError(f"Non-finite JSON constant rejected: {token}")

    parsed = json.loads(raw_text, parse_constant=_reject_non_finite)
    selected = _extract_root(parsed, root_path)
    selected = _filter_fields(selected, fields)
    clipped, truncated = _clip_structure(
        selected, max_list_items=max_list_items, max_depth=max_depth
    )

    def _size(obj: Any) -> int:
        return len(canonical_json(obj).encode("utf-8"))

    # Progressively tighten list sizes if the serialized JSON still exceeds max_bytes.
    cur_limit = max_list_items
    while _size(clipped) > max_bytes and cur_limit > 1:
        cur_limit = max(1, cur_limit // 2)
        clipped, _ = _clip_structure(
            selected, max_list_items=cur_limit, max_depth=max(2, max_depth - 1)
        )
        truncated = True

    if _size(clipped) > max_bytes:
        preview = canonical_json(clipped).encode("utf-8")[: max(256, max_bytes - 256)].decode(
            "utf-8", errors="ignore"
        )
        clipped = {"preview": preview, "truncated_due_to_byte_cap": True}
        truncated = True

    return clipped, truncated, original_bytes


def _load_pack(pack_path: Path) -> dict[str, Any]:
    data = json.loads(pack_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version") != PACK_SCHEMA_VERSION:
        raise ValueError(f"Invalid declarative REST pack schema in {pack_path}")
    tools = data.get("tools")
    if not isinstance(tools, list) or not tools:
        raise ValueError(f"Declarative REST pack {pack_path} has no tools")
    return data


def _is_forbidden_ip(ip_str: str) -> bool:
    ip = ipaddress.ip_address(ip_str)
    return not ip.is_global or any(
        (
            ip.is_private,
            ip.is_loopback,
            ip.is_link_local,
            ip.is_multicast,
            ip.is_reserved,
            ip.is_unspecified,
        )
    )


def _validate_host_string(host: str) -> str:
    clean = host.lower().rstrip(".")
    if not clean or clean == "localhost" or any(
        clean.endswith(suffix) for suffix in FORBIDDEN_HOST_SUFFIXES
    ):
        raise SecurityViolationError(f"forbidden_host:{clean}")
    try:
        ipaddress.ip_address(clean)
    except ValueError:
        pass
    else:
        raise SecurityViolationError(f"ip_literal_blocked:{clean}")
    return clean


def _sanitize_headers(headers: dict[str, Any] | None) -> dict[str, str]:
    clean: dict[str, str] = {}
    if not isinstance(headers, dict):
        return clean
    for k, v in headers.items():
        key = str(k).strip()
        if not key or key.lower() in STRIPPED_HEADER_NAMES:
            continue
        val = str(v)
        if "\r" in key or "\n" in key or "\r" in val or "\n" in val:
            continue
        clean[key] = val
    return clean


def _verify_host_resolves_public(host: str) -> None:
    """Reject hostnames resolving to loopback, link-local, or private IPs."""
    try:
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise httpx.ConnectError(f"DNS resolution failed for {host}: {exc}") from exc
    if not infos:
        raise SecurityViolationError(f"dns_no_records:{host}")
    for info in infos:
        sockaddr = info[4]
        if not sockaddr:
            continue
        ip_str = str(sockaddr[0]).split("%", 1)[0]
        if _is_forbidden_ip(ip_str):
            raise SecurityViolationError(f"private_ip_blocked:{host}:{ip_str}")


def _check_url_against_allowlist(url: str, allowed_hosts: frozenset[str]) -> str:
    parts = urlsplit(url)
    if parts.scheme.lower() != "https":
        raise SecurityViolationError(f"non_https_blocked:{parts.scheme}")
    if parts.username is not None or parts.password is not None:
        raise SecurityViolationError("url_userinfo_blocked")
    if parts.port is not None and parts.port != 443:
        raise SecurityViolationError(f"non_443_port_blocked:{parts.port}")
    host = _validate_host_string(parts.hostname or "")
    if host not in allowed_hosts:
        raise SecurityViolationError(f"host_not_allowlisted:{host}")
    for segment in parts.path.split("/"):
        if segment in {".", ".."}:
            raise SecurityViolationError("path_traversal_blocked")
    return host


def _should_bypass_cache(raw_params: dict[str, Any], context: ExecutionContext) -> bool:
    if raw_params.get("evidence_policy") == "fresh_independent":
        return True
    for attr in ("no_cache", "fresh", "bypass_cache"):
        if getattr(context, attr, False):
            return True
    return False


class DeclarativeRestAdapter(ProviderAdapter):
    """Execute declarative HTTPS scientific REST packs with SSRF, rate-limit, and cache shields."""

    def __init__(
        self,
        pack_path: Path | str | None = None,
        *,
        adapter_id: str = "declarative_rest",
        transport: httpx.BaseTransport | None = None,
        http_client: httpx.Client | None = None,
        timeout: float = 15.0,
        cache_max_entries: int = DEFAULT_CACHE_MAX_ENTRIES,
        cache_ttl_seconds: float | None = None,
        retry_backoff_seconds: float = 0.25,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        self.pack_path = Path(pack_path) if pack_path is not None else DEFAULT_PACK_PATH
        self.pack = _load_pack(self.pack_path)
        self.transport = transport
        self.http_client = http_client
        self.timeout = timeout
        self.default_cache_ttl = (
            float(cache_ttl_seconds)
            if cache_ttl_seconds is not None
            else DEFAULT_CACHE_TTL_SECONDS
        )
        self.retry_backoff_seconds = retry_backoff_seconds
        self._clock = clock
        self._sleeper = sleeper

        self._pool_lock = threading.Lock()
        self._shared_client: httpx.Client | None = None
        self._cache = _TTLLRUCache(max_entries=cache_max_entries, clock=clock)
        self._specs: dict[str, dict[str, Any]] = {}
        self._validators: dict[str, Draft202012Validator] = {}
        self._buckets: dict[str, TokenBucket] = {}

        hosts: set[str] = set()
        operations: list[tuple[dict[str, Any], Callable[..., AdapterResult]]] = []
        for tool in self.pack["tools"]:
            parts = urlsplit(tool["url"])
            if parts.scheme.lower() != "https" or not parts.hostname:
                raise SecurityViolationError(
                    f"Pack tool {tool['id']} uses unsafe URL: {tool['url']}"
                )
            if parts.username is not None or parts.password is not None:
                raise SecurityViolationError(
                    f"Pack tool {tool['id']} contains URL userinfo"
                )
            if parts.port is not None and parts.port != 443:
                raise SecurityViolationError(
                    f"Pack tool {tool['id']} uses non-443 port: {parts.port}"
                )
            if any(seg in {".", ".."} for seg in parts.path.split("/")):
                raise SecurityViolationError(
                    f"Pack tool {tool['id']} contains path traversal"
                )
            host = _validate_host_string(parts.hostname)
            hosts.add(host)

            sanitized_tool = dict(tool)
            sanitized_tool["headers"] = _sanitize_headers(tool.get("headers"))

            rps = float(sanitized_tool.get("rate_limit_rps", 3.0))
            if host in self._buckets:
                # Use the strictest rate limit declared for a shared host.
                if rps < self._buckets[host].rate:
                    self._buckets[host] = TokenBucket(
                        rps, clock=clock, sleeper=sleeper
                    )
            else:
                self._buckets[host] = TokenBucket(rps, clock=clock, sleeper=sleeper)

            raw_schema = {
                k: v for k, v in sanitized_tool["input_schema"].items() if k != "$schema"
            }
            item = entry(
                sanitized_tool["id"],
                sanitized_tool["provider"],
                sanitized_tool["capability"],
                raw_schema,
                sanitized_tool["description"],
                kind="data",
                mode="free",
                price=0,
                evidence=sanitized_tool.get("evidence_kind", "archive"),
                ttl=int(
                    sanitized_tool.get("cache_ttl_seconds", DEFAULT_CACHE_TTL_SECONDS)
                ),
                metadata={
                    "upstream_url": sanitized_tool["url"],
                    "http_method": sanitized_tool["method"],
                    "rate_limit_rps": rps,
                    "source_pack": self.pack.get("source", "declarative-rest"),
                    "license": sanitized_tool.get("license", "Apache-2.0"),
                    "source_name": sanitized_tool.get("source_name", sanitized_tool["id"]),
                    "response_projection": sanitized_tool.get("response_projection", {}),
                },
            )
            item["output_schema"] = {"$schema": DRAFT, "type": "object"}
            self._specs[sanitized_tool["id"]] = sanitized_tool
            self._validators[sanitized_tool["id"]] = Draft202012Validator(
                item["input_schema"]
            )
            operations.append((item, self._make_handler(sanitized_tool["id"])))

        self.allowed_hosts: frozenset[str] = frozenset(hosts)
        super().__init__(adapter_id, operations)

    @property
    def cache_stats(self) -> dict[str, int]:
        return {
            "entries": len(self._cache),
            "hits": self._cache.hits,
            "misses": self._cache.misses,
            "max_entries": self._cache.max_entries,
        }

    def close(self) -> None:
        with self._pool_lock:
            if self._shared_client is not None and not self._shared_client.is_closed:
                self._shared_client.close()
                self._shared_client = None

    def _build_client(self) -> httpx.Client:
        return httpx.Client(
            transport=self.transport,
            timeout=self.timeout,
            trust_env=False,
            follow_redirects=False,
            limits=httpx.Limits(
                max_connections=64,
                max_keepalive_connections=32,
                keepalive_expiry=60.0,
            ),
            headers={"User-Agent": USER_AGENT},
        )

    def _get_client(self) -> httpx.Client:
        if self.http_client is not None:
            return self.http_client
        with self._pool_lock:
            if self._shared_client is None or self._shared_client.is_closed:
                self._shared_client = self._build_client()
            return self._shared_client

    def _request_with_shield(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, str, bytes, str]:
        current_url = url
        current_method = method
        current_params = params
        current_json = json_body
        clean_headers = _sanitize_headers(headers)
        has_ua = any(k.lower() == "user-agent" for k in clean_headers)
        merged_headers = (
            dict(clean_headers)
            if has_ua
            else {"User-Agent": USER_AGENT, **clean_headers}
        )
        client = self._get_client()
        enforce_dns = self.transport is None and self.http_client is None
        deadline = self._clock() + DEFAULT_MAX_WALL_SECONDS

        for _redirect_hop in range(MAX_REDIRECTS + 1):
            host = _check_url_against_allowlist(current_url, self.allowed_hosts)
            if enforce_dns:
                _verify_host_resolves_public(host)
            bucket = self._buckets[host]

            status_code: int | None = None
            resp_headers: httpx.Headers | None = None
            raw_bytes = b""
            raw_text = ""
            last_error: Exception | None = None
            for attempt in range(2):
                remaining = deadline - self._clock()
                if remaining <= 0:
                    raise TimeoutError("Request wall-clock deadline exceeded.")
                bucket.acquire(1.0, timeout=min(10.0, remaining))
                try:
                    with client.stream(
                        current_method,
                        current_url,
                        params=current_params,
                        json=current_json,
                        headers=merged_headers,
                    ) as response:
                        status_code = response.status_code
                        resp_headers = response.headers
                        if status_code in RETRYABLE_STATUS_CODES and attempt == 0:
                            retry_after = response.headers.get("Retry-After")
                            delay = self.retry_backoff_seconds
                            if retry_after:
                                try:
                                    delay = min(1.0, max(0.0, float(retry_after)))
                                except ValueError:
                                    pass
                            self._sleeper(delay)
                            continue
                        if status_code in REDIRECT_STATUS_CODES:
                            break
                        if status_code >= 400:
                            response.read()
                            response.raise_for_status()
                        buf = bytearray()
                        for chunk in response.iter_bytes():
                            buf.extend(chunk)
                            if len(buf) > MAX_RESPONSE_BYTES:
                                raise SecurityViolationError("response_too_large")
                        raw_bytes = bytes(buf)
                        encoding = response.encoding or "utf-8"
                        raw_text = raw_bytes.decode(encoding, errors="replace")
                        break
                except httpx.RequestError as exc:
                    last_error = exc
                    if attempt == 0:
                        self._sleeper(self.retry_backoff_seconds)
                        continue
                    raise

            if status_code is None or resp_headers is None:
                if last_error is not None:
                    raise last_error
                raise httpx.ConnectError("No response received from upstream.")

            if status_code in REDIRECT_STATUS_CODES:
                location = resp_headers.get("Location")
                if not location:
                    raise httpx.HTTPStatusError(
                        f"Redirect {status_code} missing Location header",
                        request=httpx.Request(current_method, current_url),
                        response=httpx.Response(status_code),
                    )
                next_url = urljoin(current_url, location)
                next_host = _check_url_against_allowlist(next_url, self.allowed_hosts)
                if next_host != host:
                    if status_code in {307, 308} and (
                        current_method == "POST" or current_json is not None
                    ):
                        raise SecurityViolationError("cross_host_post_redirect_blocked")
                    merged_headers = {"User-Agent": USER_AGENT}
                current_url = next_url
                if status_code in {301, 302, 303}:
                    current_method = "GET"
                    current_params = None
                    current_json = None
                continue

            return status_code, current_url, raw_bytes, raw_text

        raise SecurityViolationError("too_many_redirects")

    def _make_handler(
        self, endpoint_id: str
    ) -> Callable[[dict[str, Any], ExecutionContext], AdapterResult]:
        def _handler(
            clean_params: dict[str, Any], context: ExecutionContext
        ) -> AdapterResult:
            return self._execute_spec(endpoint_id, clean_params, bypass_cache=False)

        return _handler

    def _cache_key(self, endpoint_id: str, clean_params: dict[str, Any]) -> str:
        spec = self._specs[endpoint_id]
        raw = canonical_json(
            {
                "endpoint_id": endpoint_id,
                "url": spec["url"],
                "headers": spec.get("headers") or {},
                "params": clean_params,
            }
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _execute_spec(
        self,
        endpoint_id: str,
        clean_params: dict[str, Any],
        *,
        bypass_cache: bool,
    ) -> AdapterResult:
        spec = self._specs[endpoint_id]
        ttl = min(
            float(spec.get("cache_ttl_seconds", self.default_cache_ttl)),
            self.default_cache_ttl,
        )
        cache_key = self._cache_key(endpoint_id, clean_params)
        if not bypass_cache and ttl > 0:
            cached = self._cache.get(cache_key)
            if cached is not None:
                cached["cache_status"] = "hit"
                return AdapterResult(payload=cached, cost_micro=0)

        rendered_url = _render_url(spec, clean_params)
        _check_url_against_allowlist(rendered_url, self.allowed_hosts)

        method = spec["method"]
        query_payload: dict[str, Any] = dict(spec.get("static_query_params") or {})
        for param_name, upstream_name in (spec.get("query_params") or {}).items():
            if param_name in clean_params:
                query_payload[upstream_name] = clean_params[param_name]

        json_body: Any = None
        if method == "POST":
            if "json_body_template" in spec:
                json_body = _render_template_value(
                    spec["json_body_template"], clean_params
                )
            else:
                body_map = spec.get("body_params") or {}
                if body_map:
                    json_body = {
                        upstream_name: clean_params[param_name]
                        for param_name, upstream_name in body_map.items()
                        if param_name in clean_params
                    }
                else:
                    json_body = {}

        status_code, final_url, raw_bytes, raw_text = self._request_with_shield(
            method,
            rendered_url,
            params=query_payload or None,
            json_body=json_body,
            headers=spec.get("headers") or None,
        )
        raw_sha256 = hashlib.sha256(raw_bytes).hexdigest()
        response_format = spec.get("response_format", "json")
        projection = spec.get("response_projection") or {}
        max_bytes = int(projection.get("max_bytes", DEFAULT_MAX_BYTES))
        projected_data, truncated, original_bytes = project_payload(
            raw_bytes,
            raw_text,
            response_format=response_format,
            projection=projection,
        )
        projected_bytes = len(canonical_json(projected_data).encode("utf-8"))

        receipt = build_receipt(
            endpoint_id=endpoint_id,
            claim_scope=f"declarative_rest:{spec['capability']}",
            inputs=clean_params,
            outputs={
                "data": projected_data,
                "truncated": truncated,
                "original_bytes": original_bytes,
            },
            provider_refs=[
                {
                    "name": spec["provider"],
                    "url": final_url,
                    "method": method,
                    "status_code": status_code,
                    "raw_sha256": raw_sha256,
                }
            ],
            negative_controls=[
                {
                    "name": "host_allowlist_and_https",
                    "passed": True,
                    "detail": f"Verified HTTPS host in strict pack allowlist ({urlsplit(final_url).hostname}).",
                },
                {
                    "name": "payload_bounded",
                    "passed": projected_bytes <= max_bytes + 512,
                    "detail": f"Projected payload {projected_bytes} bytes (cap={max_bytes}, original={original_bytes}).",
                },
            ],
            evidence_kind=spec.get("evidence_kind", "archive"),
            claim_boundary={
                "verified": (
                    f"Live {method} HTTPS response from {spec['provider']} ({urlsplit(final_url).hostname}) "
                    f"under strict allowlist and rate-limit shield."
                ),
                "unestablished": (
                    "Upstream database curation accuracy or independent experimental replication."
                ),
            },
        )

        payload: dict[str, Any] = {
            "source": spec["provider"],
            "endpoint_id": endpoint_id,
            "data": projected_data,
            "truncated": truncated,
            "original_bytes": original_bytes,
            "cache_status": "bypass" if bypass_cache else "miss",
            "empirical_receipt": receipt,
        }
        if not bypass_cache and ttl > 0:
            self._cache.set(cache_key, payload, ttl)
        return AdapterResult(payload=payload, cost_micro=0)

    def execute(
        self, endpoint_id: str, params: dict, context: ExecutionContext
    ) -> AdapterResult:
        if endpoint_id != context.endpoint_id:
            return AdapterResult(
                state="failed", payload={"error": "endpoint_context_mismatch"}
            )
        if endpoint_id not in self._specs:
            return AdapterResult(
                state="failed", payload={"error": "endpoint_not_found"}
            )
        try:
            json.dumps(params, allow_nan=False)
        except (TypeError, ValueError):
            return AdapterResult(
                state="failed", payload={"error": "invalid_rest_input"}
            )
        if not self._validators[endpoint_id].is_valid(params):
            return AdapterResult(
                state="failed", payload={"error": "invalid_rest_input"}
            )
        bypass_cache = _should_bypass_cache(params, context)
        clean_params = provider_params(params)
        try:
            return self._execute_spec(
                endpoint_id, clean_params, bypass_cache=bypass_cache
            )
        except SecurityViolationError as exc:
            return AdapterResult(
                state="failed",
                payload={"error": "security_policy_violation", "detail": str(exc)},
            )
        except httpx.HTTPStatusError as exc:
            return AdapterResult(
                state="failed",
                payload={
                    "error": "upstream_http_error",
                    "status": exc.response.status_code,
                },
            )
        except TimeoutError as exc:
            return AdapterResult(
                state="failed",
                payload={"error": "rate_limit_timeout", "detail": str(exc)},
            )
        except (httpx.RequestError, OSError, ValueError, TypeError):
            return AdapterResult(
                state="failed", payload={"error": "upstream_unavailable"}
            )
