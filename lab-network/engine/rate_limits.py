"""Iron Dome runtime defenses: QPU daily quota, token-bucket rate limits, and L2 archive cache."""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from .config import EngineError, canonical
from .db import now

CACHEABLE_ARCHIVE_ENDPOINTS: frozenset[str] = frozenset(
    {
        "science.novelty.audit",
        "bio.target.dossier",
        "chem.compound.profile",
        "materials.candidate.screen",
        "nist.asd.lines",
        "simbad.object.resolve",
        "gaia.tap.query",
        "vizier.catalog.query",
    }
)

_QPU_QUOTA_SCHEMA = """
CREATE TABLE IF NOT EXISTS qpu_quota_usage(
    usage_date TEXT NOT NULL,
    org_id TEXT NOT NULL,
    count INTEGER NOT NULL DEFAULT 0,
    updated_at INTEGER NOT NULL,
    PRIMARY KEY(usage_date, org_id)
)
"""

_BYOK_INSTRUCTIONS = (
    "Free house IBM Quantum Open Plan quota exhausted for today. "
    "Bind your own IBM Quantum token (BYOK) via POST /secrets + POST /tools "
    "for ibm.quantum.run (or pass your own ibm_token), or route to paid "
    "AWS Braket backends (braket.rigetti.run, braket.ionq.run, braket.aquila.run)."
)


def _env_int(name: str, default: int, minimum: int = 0) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw.strip())
    except ValueError:
        return default
    return max(minimum, value)


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _utc_day_and_retry_after(ts: int | None = None) -> tuple[str, int]:
    current = now() if ts is None else int(ts)
    dt = datetime.fromtimestamp(current, tz=timezone.utc)
    usage_date = dt.strftime("%Y-%m-%d")
    next_midnight = (current // 86400 + 1) * 86400
    retry_after_s = max(1, next_midnight - current)
    return usage_date, retry_after_s


def has_byok_ibm_token(params: dict[str, Any] | None, *, vault_secret: str | None = None) -> bool:
    if isinstance(vault_secret, str) and vault_secret.strip():
        return True
    if isinstance(params, dict):
        token = params.get("ibm_token")
        if isinstance(token, str) and token.strip():
            return True
    return False


@dataclass(frozen=True)
class QPUReservation:
    usage_date: str
    org_id: str
    org_used: int
    global_used: int


class QPUQuotaGuard:
    """SQLite-backed atomic daily quota for free house IBM Quantum Open Plan runs.

    Creates ``qpu_quota_usage`` idempotently without bumping ``PRAGMA user_version``.
    BYOK callers supplying their own ``ibm_token`` or bound vault secret are never blocked.
    """

    def __init__(
        self,
        db: Any,
        *,
        per_org_limit: int | None = None,
        global_limit: int | None = None,
    ):
        self.db = db
        self.per_org_limit = (
            _env_int("TOORUS_FREE_QPU_DAILY_PER_ORG", 2, minimum=0)
            if per_org_limit is None
            else max(0, int(per_org_limit))
        )
        self.global_limit = (
            _env_int("TOORUS_FREE_QPU_DAILY_GLOBAL", 20, minimum=0)
            if global_limit is None
            else max(0, int(global_limit))
        )
        with self.db.transaction() as c:
            c.execute(_QPU_QUOTA_SCHEMA)

    def usage(self, org_id: str, *, ts: int | None = None) -> dict[str, Any]:
        usage_date, retry_after_s = _utc_day_and_retry_after(ts)
        with self.db.read() as c:
            org_row = c.execute(
                "SELECT count FROM qpu_quota_usage WHERE usage_date=? AND org_id=?",
                (usage_date, org_id),
            ).fetchone()
            global_row = c.execute(
                "SELECT COALESCE(SUM(count), 0) AS total FROM qpu_quota_usage WHERE usage_date=?",
                (usage_date,),
            ).fetchone()
        return {
            "usage_date": usage_date,
            "org_used": int(org_row["count"]) if org_row else 0,
            "org_limit": self.per_org_limit,
            "global_used": int(global_row["total"]) if global_row else 0,
            "global_limit": self.global_limit,
            "retry_after_s": retry_after_s,
        }

    def reserve(
        self,
        org_id: str,
        *,
        is_byok: bool = False,
        params: dict[str, Any] | None = None,
        ts: int | None = None,
    ) -> QPUReservation | None:
        """Atomically reserve one daily free house-QPU slot.

        Returns ``None`` for BYOK callers (never blocked, never counted).
        Raises ``EngineError(429, "qpu_free_quota_exceeded", ...)`` if exceeded.
        """
        if is_byok or has_byok_ibm_token(params):
            return None
        current = now() if ts is None else int(ts)
        usage_date, retry_after_s = _utc_day_and_retry_after(current)
        with self.db.transaction() as c:
            org_row = c.execute(
                "SELECT count FROM qpu_quota_usage WHERE usage_date=? AND org_id=?",
                (usage_date, org_id),
            ).fetchone()
            org_used = int(org_row["count"]) if org_row else 0
            if org_used >= self.per_org_limit:
                raise EngineError(
                    429,
                    "qpu_free_quota_exceeded",
                    _BYOK_INSTRUCTIONS,
                    scope="org",
                    daily_limit=self.per_org_limit,
                    used=org_used,
                    retry_after_s=retry_after_s,
                    byok_instructions=_BYOK_INSTRUCTIONS,
                    paid_alternatives=[
                        "braket.rigetti.run",
                        "braket.ionq.run",
                        "braket.aquila.run",
                    ],
                )
            global_row = c.execute(
                "SELECT COALESCE(SUM(count), 0) AS total FROM qpu_quota_usage WHERE usage_date=?",
                (usage_date,),
            ).fetchone()
            global_used = int(global_row["total"]) if global_row else 0
            if global_used >= self.global_limit:
                raise EngineError(
                    429,
                    "qpu_free_quota_exceeded",
                    _BYOK_INSTRUCTIONS,
                    scope="global",
                    daily_limit=self.global_limit,
                    used=global_used,
                    retry_after_s=retry_after_s,
                    byok_instructions=_BYOK_INSTRUCTIONS,
                    paid_alternatives=[
                        "braket.rigetti.run",
                        "braket.ionq.run",
                        "braket.aquila.run",
                    ],
                )
            new_org_used = org_used + 1
            new_global_used = global_used + 1
            c.execute(
                """INSERT INTO qpu_quota_usage(usage_date, org_id, count, updated_at)
                   VALUES(?, ?, 1, ?)
                   ON CONFLICT(usage_date, org_id) DO UPDATE
                   SET count = count + 1, updated_at = excluded.updated_at""",
                (usage_date, org_id, current),
            )
        return QPUReservation(
            usage_date=usage_date,
            org_id=org_id,
            org_used=new_org_used,
            global_used=new_global_used,
        )

    def refund(self, reservation: QPUReservation | None) -> None:
        """Release a previously reserved slot if execution failed before submission."""
        if reservation is None:
            return
        with self.db.transaction() as c:
            c.execute(
                """UPDATE qpu_quota_usage
                   SET count = MAX(0, count - 1), updated_at = ?
                   WHERE usage_date = ? AND org_id = ?""",
                (now(), reservation.usage_date, reservation.org_id),
            )


class RateLimiter:
    """Thread-safe in-memory token bucket rate limiter (zero external dependencies)."""

    def __init__(
        self,
        *,
        billing_mode: str = "test",
        enabled: bool | None = None,
        guest_rpm: int | None = None,
        call_rpm: int | None = None,
        max_buckets: int = 10_000,
        time_fn: Callable[[], float] = time.monotonic,
    ):
        self.enabled = (
            _env_bool("TOORUS_RATE_LIMIT_ENABLED", billing_mode != "test")
            if enabled is None
            else bool(enabled)
        )
        self.guest_rpm = (
            _env_int("TOORUS_GUEST_RPM", 20, minimum=1)
            if guest_rpm is None
            else max(1, int(guest_rpm))
        )
        self.call_rpm = (
            _env_int("TOORUS_CALL_RPM", 60, minimum=1)
            if call_rpm is None
            else max(1, int(call_rpm))
        )
        self.max_buckets = max(64, int(max_buckets))
        self._time_fn = time_fn
        self._lock = threading.Lock()
        # key -> (tokens, last_refill_ts)
        self._buckets: dict[str, tuple[float, float]] = {}

    def _prune_locked(self, current: float) -> None:
        if len(self._buckets) <= self.max_buckets:
            return
        stale_before = current - 120.0
        stale_keys = [k for k, (_, ts) in self._buckets.items() if ts < stale_before]
        for key in stale_keys:
            self._buckets.pop(key, None)
        if len(self._buckets) > self.max_buckets:
            # Drop oldest entries to bound memory under distributed IP floods.
            overflow = len(self._buckets) - self.max_buckets
            oldest = sorted(self._buckets.items(), key=lambda item: item[1][1])[:overflow]
            for key, _ in oldest:
                self._buckets.pop(key, None)

    def check(self, bucket_key: str, rpm: int, *, cost: float = 1.0) -> None:
        if not self.enabled:
            return
        capacity = float(max(1, int(rpm)))
        refill_per_sec = capacity / 60.0
        current = float(self._time_fn())
        with self._lock:
            self._prune_locked(current)
            state = self._buckets.get(bucket_key)
            if state is None:
                tokens = capacity
                last_ts = current
            else:
                prev_tokens, last_ts = state
                elapsed = max(0.0, current - last_ts)
                tokens = min(capacity, prev_tokens + elapsed * refill_per_sec)
            if tokens + 1e-12 >= cost:
                self._buckets[bucket_key] = (max(0.0, tokens - cost), current)
                return
            self._buckets[bucket_key] = (tokens, current)
            deficit = cost - tokens
            retry_after_s = max(1, int((deficit / refill_per_sec) + 0.9999))
        raise EngineError(
            429,
            "rate_limited",
            f"Rate limit exceeded ({int(capacity)} requests/minute). Retry after {retry_after_s}s.",
            retry_after_s=retry_after_s,
            limit_rpm=int(capacity),
        )

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


def client_ip(request: Any) -> str:
    """Extract client IP safely from proxy headers or socket peer."""
    headers = getattr(request, "headers", None) or {}
    forwarded = headers.get("x-forwarded-for")
    if forwarded:
        first = str(forwarded).split(",", 1)[0].strip()
        if first:
            return first
    real_ip = headers.get("x-real-ip")
    if real_ip:
        cleaned = str(real_ip).strip()
        if cleaned:
            return cleaned
    client = getattr(request, "client", None)
    host = getattr(client, "host", None)
    if host:
        return str(host)
    return "unknown"


def should_bypass_cache(
    params: dict[str, Any] | None,
    *,
    no_cache: bool = False,
    headers: dict[str, Any] | None = None,
) -> bool:
    if no_cache:
        return True
    if isinstance(params, dict) and (
        params.get("evidence_policy") == "fresh_independent"
        or params.get("fresh") is True
    ):
        return True
    if headers:
        cc = ""
        for k, v in headers.items():
            if k.lower() == "cache-control":
                cc = str(v).lower()
                break
        if "no-cache" in cc:
            return True
    return False


def _cache_key(endpoint_id: str, params: dict[str, Any] | None) -> str:
    clean: dict[str, Any] = {}
    if isinstance(params, dict):
        clean = {
            k: v
            for k, v in params.items()
            if k not in {"evidence_policy", "fresh"}
        }
    return hashlib.sha256(canonical([endpoint_id, clean]).encode("utf-8")).hexdigest()


class ArchiveResponseCache:
    """Thread-safe bounded LRU + TTL cache for read-only $0 archive responses."""

    def __init__(
        self,
        *,
        max_entries: int | None = None,
        ttl_seconds: float | None = None,
        endpoints: frozenset[str] = CACHEABLE_ARCHIVE_ENDPOINTS,
        time_fn: Callable[[], float] = time.monotonic,
    ):
        self.max_entries = (
            _env_int("TOORUS_ARCHIVE_CACHE_MAX_ENTRIES", 512, minimum=1)
            if max_entries is None
            else max(1, int(max_entries))
        )
        raw_ttl = os.getenv("TOORUS_ARCHIVE_CACHE_TTL_S")
        if ttl_seconds is not None:
            self.ttl_seconds = max(0.0, float(ttl_seconds))
        elif raw_ttl and raw_ttl.strip():
            try:
                self.ttl_seconds = max(0.0, float(raw_ttl.strip()))
            except ValueError:
                self.ttl_seconds = 600.0
        else:
            self.ttl_seconds = 600.0
        self.endpoints = frozenset(endpoints)
        self._time_fn = time_fn
        self._lock = threading.Lock()
        # key -> (expires_at, serialized_json)
        self._store: OrderedDict[str, tuple[float, str]] = OrderedDict()
        self._hits = 0
        self._misses = 0
        self._bypasses = 0
        self._evictions = 0

    def is_cacheable(self, endpoint_id: str) -> bool:
        return self.ttl_seconds > 0 and endpoint_id in self.endpoints

    def get(
        self,
        endpoint_id: str,
        params: dict[str, Any] | None,
        *,
        no_cache: bool = False,
        headers: dict[str, Any] | None = None,
    ) -> Any | None:
        if not self.is_cacheable(endpoint_id):
            return None
        if should_bypass_cache(params, no_cache=no_cache, headers=headers):
            with self._lock:
                self._bypasses += 1
            return None
        key = _cache_key(endpoint_id, params)
        current = float(self._time_fn())
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                self._misses += 1
                return None
            expires_at, serialized = entry
            if current >= expires_at:
                self._store.pop(key, None)
                self._misses += 1
                return None
            self._store.move_to_end(key)
            self._hits += 1
        return json.loads(serialized)

    def set(
        self,
        endpoint_id: str,
        params: dict[str, Any] | None,
        payload: Any,
        *,
        no_cache: bool = False,
        headers: dict[str, Any] | None = None,
    ) -> None:
        if not self.is_cacheable(endpoint_id):
            return
        if should_bypass_cache(params, no_cache=no_cache, headers=headers):
            return
        try:
            serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
        except (TypeError, ValueError):
            return
        key = _cache_key(endpoint_id, params)
        expires_at = float(self._time_fn()) + self.ttl_seconds
        with self._lock:
            if key in self._store:
                self._store.move_to_end(key)
            self._store[key] = (expires_at, serialized)
            while len(self._store) > self.max_entries:
                self._store.popitem(last=False)
                self._evictions += 1

    def stats(self) -> dict[str, int]:
        with self._lock:
            return {
                "entries": len(self._store),
                "max_entries": self.max_entries,
                "hits": self._hits,
                "misses": self._misses,
                "bypasses": self._bypasses,
                "evictions": self._evictions,
            }

    def clear(self) -> None:
        with self._lock:
            self._store.clear()
            self._hits = 0
            self._misses = 0
            self._bypasses = 0
            self._evictions = 0


DEFAULT_ARCHIVE_CACHE = ArchiveResponseCache()
