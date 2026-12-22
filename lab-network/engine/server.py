"""Starlette REST and authenticated stateless Streamable HTTP MCP share one dispatcher."""

import base64
import hmac
import inspect
import json
import re
import sqlite3
from contextlib import asynccontextmanager
from contextvars import ContextVar
from importlib import import_module
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import jsonschema
import uvicorn
from cryptography.fernet import Fernet
from mcp.server.fastmcp import FastMCP
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from .adapters import build_default_adapters
from .adapters.universal_science import FACILITY_RFQ
from .approvals import Approvals
from .aso import make_starlette_routes as make_aso_routes
from .auth import authorize
from .browser import BrowserPolicy
from .campaigns import Campaigns
from .catalog import AdapterResult, CallResponse, CatalogRegistry, ExecutionEngine
from .config import EngineError, Settings, canonical, digest, string
from .db import Database, now, one, unpack
from .ledger import StripeClient
from .market import Market
from .oauth import OAuthManager, make_oauth_routes
from .orders import Orders
from .planner import plan_measurement
from .rate_limits import (
    ArchiveResponseCache,
    QPUQuotaGuard,
    RateLimiter,
    client_ip,
    has_byok_ibm_token,
    should_bypass_cache,
)
from .receipts import PublishedReceipts
from .safety import SafetyGate
from .verify_receipt import verify_receipt as verify_empirical_receipt


def _credential(headers):
    bearer = headers.get("authorization", "").split(" ", 1)
    value = bearer[1] if len(bearer) == 2 and bearer[0].lower() == "bearer" else ""
    token = headers.get("x-toorus-token", value)
    if value and token != value:
        raise EngineError(401, "ambiguous_credentials")
    return token


def _error(exc):
    if isinstance(exc, EngineError):
        headers = {"Cache-Control": "private, no-store"}
        if exc.status == 401:
            headers["WWW-Authenticate"] = "Bearer"
        if exc.status == 402:
            headers["Link"] = "<" + exc.body["topup_url"] + '>; rel="payment"'
        if exc.status == 429 and "retry_after_s" in exc.body:
            headers["Retry-After"] = str(max(1, int(exc.body["retry_after_s"])))
        return JSONResponse(exc.body, status_code=exc.status, headers=headers)
    if isinstance(exc, jsonschema.ValidationError):
        body = {
            "error": "invalid_params",
            "message": exc.message,
            "path": list(exc.path),
        }
        if isinstance(exc.schema, dict):
            if isinstance(exc.schema.get("required"), list):
                body["required"] = sorted(str(k) for k in exc.schema["required"])
            if isinstance(exc.schema.get("properties"), dict):
                body["allowed_fields"] = sorted(
                    str(k) for k in exc.schema["properties"]
                )
        if exc.context:
            details = []
            for sub in exc.context[:6]:
                item: dict = {"message": sub.message, "path": list(sub.path)}
                if isinstance(sub.schema, dict):
                    if isinstance(sub.schema.get("required"), list):
                        item["required"] = sorted(str(k) for k in sub.schema["required"])
                    if isinstance(sub.schema.get("properties"), dict):
                        item["allowed_fields"] = sorted(
                            str(k) for k in sub.schema["properties"]
                        )
                details.append(item)
            body["details"] = details
        return JSONResponse(
            body,
            status_code=422,
            headers={"Cache-Control": "private, no-store"},
        )
    if isinstance(exc, sqlite3.IntegrityError):
        return JSONResponse(
            {"error": "resource_conflict"},
            status_code=409,
            headers={"Cache-Control": "private, no-store"},
        )
    return JSONResponse(
        {"error": "invalid_request"},
        status_code=422,
        headers={"Cache-Control": "private, no-store"},
    )


def create_app(settings=None, adapters=None, stripe_client=None):
    settings = settings or Settings.from_env()
    db = Database(settings)
    if adapters is None:
        adapters = build_default_adapters(data_dir=settings.data_dir)
    registry = CatalogRegistry(db, adapters)
    approvals = Approvals(db)
    receipts = PublishedReceipts(db)
    engine = ExecutionEngine(db, registry, approvals=approvals)
    auth = engine.auth
    if isinstance(stripe_client, httpx.Client):
        stripe = StripeClient(db, client=stripe_client)
    elif isinstance(stripe_client, httpx.BaseTransport):
        stripe = StripeClient(db, transport=stripe_client)
    else:
        stripe = stripe_client or StripeClient(db)
    orders = Orders(db, stripe, approvals=approvals)
    market = Market(db)
    campaigns = Campaigns(db)
    safety = SafetyGate(db)
    oauth = OAuthManager(db, auth=auth)
    rate_limiter = RateLimiter(billing_mode=settings.billing_mode)
    qpu_quota = QPUQuotaGuard(db)
    archive_cache = ArchiveResponseCache()
    fs_adapter = registry.adapters.get("frontier_science")
    if fs_adapter is not None and hasattr(fs_adapter, "archive_cache"):
        fs_adapter.archive_cache = archive_cache
    comp_adapter = registry.adapters.get("composite_science")
    if comp_adapter is not None:

        class _CachedCompositeAdapter:
            def __init__(self, inner, cache):
                self._inner = inner
                self._cache = cache
                self.id = inner.id

            def catalog_entries(self):
                return self._inner.catalog_entries()

            def execute(self, endpoint_id, params, context):
                bypass = should_bypass_cache(params, no_cache=context.no_cache)
                if self._cache.is_cacheable(endpoint_id):
                    cached = self._cache.get(
                        endpoint_id, params, no_cache=bypass
                    )
                    if cached is not None:
                        return AdapterResult(payload=cached, cost_micro=0)
                result = self._inner.execute(endpoint_id, params, context)
                if (
                    self._cache.is_cacheable(endpoint_id)
                    and not bypass
                    and result.state == "completed"
                ):
                    self._cache.set(endpoint_id, params, result.payload)
                return result

            def poll(self, provider_ref, context):
                return self._inner.poll(provider_ref, context)

            def cancel(self, provider_ref, context):
                return self._inner.cancel(provider_ref, context)

            def __getattr__(self, name):
                return getattr(self._inner, name)

        registry.adapters["composite_science"] = _CachedCompositeAdapter(
            comp_adapter, archive_cache
        )
    envelope = Fernet(base64.urlsafe_b64encode(settings.key("mutation-replay-v1")))
    # mcp context is populated by the authenticated ASGI boundary and inherited by worker threads.
    headers_var = ContextVar("toorus_headers")
    actor_var = ContextVar("toorus_actor")
    routes = []
    tools = {}
    contracts = []

    def org():
        return actor_var.get().org_id

    def token_id():
        return actor_var.get().token_id

    def rows(sql, args=()):
        with db.read() as c:
            return [unpack(r) for r in c.execute(sql, args)]

    def remove(table, id_field, value):
        with db.transaction() as c:
            if not c.execute(
                f"DELETE FROM {table} WHERE org_id=? AND {id_field}=?", (org(), value)
            ).rowcount:
                raise EngineError(404, "not_found")
        return {"deleted": True}

    def authenticate(role, h, path_params=None):
        raw = _credential(h)
        if role == "admin":
            auth.admin(raw)
            return "admin"
        if role == "supplier":
            if raw.startswith("rfq1."):
                params = path_params or {}
                with db.read() as c:
                    if "rfq_id" in params:
                        rid = params["rfq_id"]
                    elif "order_id" in params:
                        rid = one(
                            c,
                            "SELECT rfq_id FROM orders WHERE order_id=?",
                            (params["order_id"],),
                        )["rfq_id"]
                    else:
                        raise EngineError(401, "supplier_account_required")
                    orders.verify_supplier_token(rid, raw)
                    return one(
                        c,
                        """SELECT supplier_id FROM rfqs JOIN suppliers USING(supplier_id)
                                     WHERE rfq_id=? AND active=1""",
                        (rid,),
                    )["supplier_id"]
            return auth.supplier(raw)
        if role == "public":
            return None
        p = auth.authenticate(raw)
        if role == "human" and p.kind != "human":
            raise EngineError(403, "human_token_required")
        return p

    def invoke(op, body, h, actor):
        fn, role, mode, scope = op
        body = dict(body)
        key = body.pop("idempotency_key", None)
        if key is not None:
            if "idempotency-key" in h and h["idempotency-key"] != key:
                raise EngineError(409, "idempotency_conflict")
            h = {**h, "idempotency-key": key}
        key = h.get("idempotency-key")
        if mode in {"mutation", "external", "call"}:
            string(key, "Idempotency-Key", 200)
        try:
            inspect.signature(fn).bind(**body)
        except TypeError as exc:
            raise EngineError(
                422, "invalid_arguments", fields=list(inspect.signature(fn).parameters)
            ) from exc
        ht = headers_var.set(h)
        at = actor_var.set(actor)
        try:
            if scope and role == "buyer":
                with db.read() as c:
                    authorize(c, org(), token_id(), scope)
            if mode not in {"external", "mutation"}:
                return fn(**body)
            tenant = actor if isinstance(actor, str) or actor is None else actor.org_id
            if role == "public":
                if not body.get("password") and not re.fullmatch(
                    r"[a-zA-Z0-9_-]{32,200}", key
                ):
                    raise EngineError(422, "use_random_registration_key")
                key = digest(key)
            # Include token identity so another token cannot replay a credential issuance.
            namespace = canonical([role, tenant, getattr(actor, "token_id", None)])
            request_hash = hmac.digest(
                settings.key("request-signature"),
                canonical([scope or fn.__name__, body]).encode(),
                "sha256",
            ).hex()
            if mode == "external":
                # Persist intent before I/O. Each external operation has its own stable
                # provider/resource key, so a restart can resume without another charge.
                with db.transaction() as c:
                    old = c.execute(
                        "SELECT * FROM mutations WHERE org_id=? AND key=?",
                        (namespace, key),
                    ).fetchone()
                    if old:
                        if old["request_hash"] != request_hash:
                            raise EngineError(409, "idempotency_conflict")
                        if old["result_json"]:
                            return json.loads(
                                envelope.decrypt(old["result_json"].encode())
                            )
                    else:
                        c.execute(
                            "INSERT INTO mutations VALUES(?,?,?,NULL)",
                            (namespace, key, request_hash),
                        )
                result = fn(**body)
                with db.transaction() as c:
                    c.execute(
                        "UPDATE mutations SET result_json=? WHERE org_id=? AND key=?",
                        (
                            envelope.encrypt(canonical(result).encode()).decode(),
                            namespace,
                            key,
                        ),
                    )
                return result
            with db.transaction() as c:
                old = c.execute(
                    "SELECT * FROM mutations WHERE org_id=? AND key=?", (namespace, key)
                ).fetchone()
                if old:
                    if old["request_hash"] != request_hash:
                        raise EngineError(409, "idempotency_conflict")
                    if old["result_json"]:
                        return json.loads(envelope.decrypt(old["result_json"].encode()))
                else:
                    c.execute(
                        "INSERT INTO mutations VALUES(?,?,?,NULL)",
                        (namespace, key, request_hash),
                    )
                try:
                    result = fn(**body)
                except EngineError as exc:
                    if exc.body["error"].startswith("safety_") or (
                        exc.body["error"] == "price_exceeds_cap"
                        and "approval_id" in exc.body
                    ):
                        # Commit the safety review or spend approval sheet while declining the mutation.
                        return CallResponse(
                            exc.body,
                            exc.status,
                            {"Cache-Control": "private, no-store"},
                        )
                    raise
                encrypted = envelope.encrypt(canonical(result).encode()).decode()
                c.execute(
                    "UPDATE mutations SET result_json=? WHERE org_id=? AND key=?",
                    (encrypted, namespace, key),
                )
                return result
        finally:
            actor_var.reset(at)
            headers_var.reset(ht)

    def endpoint(method, path, role, fn, mode="read", name=None, scope=None, mcp=False):
        op = (
            fn,
            role,
            mode,
            scope
            or (
                name
                if role == "buyer" and name not in {"call", "poll_call", "call_result"}
                else None
            ),
        )
        label = name or fn.__name__
        if not op[3] and mode in {"mutation", "external"}:
            op = (*op[:3], label)
        parameters = []
        for param in inspect.signature(fn).parameters.values():
            required = param.default is inspect.Parameter.empty
            field = {"name": param.name, "required": required}
            if not required:
                field["default"] = param.default
            if param.annotation is not inspect.Parameter.empty:
                field["type"] = inspect.formatannotation(param.annotation)
            parameters.append(field)
        contracts.append(
            {
                "method": method,
                "path": path,
                "role": role,
                "operation": label,
                "mcp": label if mcp else None,
                "idempotency_key": mode in {"mutation", "external", "call"},
                "parameters": parameters,
            }
        )

        async def handler(request):
            try:
                h = dict(request.headers)
                actor = await run_in_threadpool(
                    authenticate, role, h, request.path_params
                )
                if method == "POST" and label == "guest_session":
                    rate_limiter.check(
                        f"ip:{client_ip(request)}", rate_limiter.guest_rpm
                    )
                elif method == "POST" and label == "call" and actor is not None:
                    rate_limiter.check(
                        f"org:{actor.org_id}", rate_limiter.call_rpm
                    )
                body = {}
                if method == "POST":
                    payload = bytearray()
                    limit = (
                        45 * 1024 * 1024
                        if path.endswith("/deliver")
                        else 2 * 1024 * 1024
                    )
                    async for chunk in request.stream():
                        if len(payload) + len(chunk) > limit:
                            raise EngineError(413, "request_too_large")
                        payload.extend(chunk)
                    if payload:
                        body = json.loads(payload)
                else:
                    body = dict(request.query_params)
                    if label == "catalog_search":
                        for field in ("limit", "offset"):
                            if field in body:
                                body[field] = int(body[field])
                        if "filters" in body:
                            body["filters"] = json.loads(body["filters"])
                    elif label == "call" and set(body) == {"params"}:
                        body = json.loads(body["params"])
                if not isinstance(body, dict):
                    raise EngineError(422, "expected_object")
                if label == "call":
                    body = {"params": body}
                elif label == "verify_receipt" and "receipt" not in body:
                    body = {"receipt": body}
                if body.keys() & request.path_params.keys():
                    raise EngineError(422, "duplicate_path_parameter")
                result = await run_in_threadpool(
                    invoke, op, {**body, **request.path_params}, h, actor
                )
                if isinstance(result, CallResponse):
                    if result.raw_body is not None:
                        return Response(
                            result.raw_body,
                            media_type="application/json",
                            status_code=result.status,
                            headers={
                                "Cache-Control": "private, no-store",
                                **result.headers,
                            },
                        )
                    return JSONResponse(
                        result.payload,
                        status_code=result.status,
                        headers={
                            "Cache-Control": "private, no-store",
                            **result.headers,
                        },
                    )
                return JSONResponse(
                    result, headers={"Cache-Control": "private, no-store"}
                )
            except (
                ValueError,
                KeyError,
                TypeError,
                AttributeError,
                sqlite3.IntegrityError,
                jsonschema.ValidationError,
                jsonschema.SchemaError,
            ) as exc:
                return _error(exc)

        routes.append(Route(path, handler, methods=[method], name=label))

        if mcp:

            async def tool(**kwargs):
                h = headers_var.get()
                try:
                    result = await run_in_threadpool(
                        invoke, op, kwargs, h, authenticate(role, h)
                    )
                    if isinstance(result, CallResponse):
                        return {
                            "status": result.status,
                            "headers": result.headers,
                            "result": result.payload,
                        }
                    return result
                except EngineError as exc:
                    return {"status": exc.status, **exc.body}

            sig = inspect.signature(fn)
            params = list(sig.parameters.values())
            if mode in {"mutation", "external", "call"}:
                params.append(
                    inspect.Parameter(
                        "idempotency_key",
                        inspect.Parameter.KEYWORD_ONLY,
                        annotation=str | None,
                        default=None,
                    )
                )
            tool.__signature__ = sig.replace(parameters=params)
            tool.__name__ = label
            tool.__doc__ = fn.__doc__ or label.replace("_", " ")
            tools[label] = tool

    def catalog_org():
        token = _credential(headers_var.get())
        return auth.authenticate(token).org_id if token else None

    def catalog_search(
        query: str = "",
        q: str | None = None,
        filters: dict | None = None,
        limit: int = 3,
        offset: int | None = None,
    ):
        effective_query = query if query else (q or "")
        return registry.search(effective_query, filters, limit, catalog_org(), offset)

    def call(endpoint_id: str, params: dict, headers: dict | None = None):
        h = dict(headers_var.get())
        for k, v in (headers or {}).items():
            if k.lower() not in {
                "x-toorus-route-max-cost",
                "x-toorus-own-key-fallback",
                "x-toorus-max-age",
                "x-toorus-share-evidence",
                "cache-control",
                "x-toorus-campaign",
            } or not isinstance(v, str):
                raise EngineError(422, "invalid_call_header")
            h[k.lower()] = v
        reservation = None
        if isinstance(params, dict) and params.get("execute_live") is True:
            caller_org = org()
            with db.read() as c:
                alias_row = c.execute(
                    "SELECT target FROM tool_aliases WHERE org_id=? AND alias=?",
                    (caller_org, endpoint_id),
                ).fetchone()
                resolved_endpoint = alias_row[0] if alias_row else endpoint_id
                idem_key = h.get("idempotency-key")
                is_replay = bool(
                    idem_key
                    and c.execute(
                        "SELECT 1 FROM calls WHERE org_id=? AND idempotency_key=?",
                        (caller_org, idem_key),
                    ).fetchone()
                )
            if resolved_endpoint == "ibm.quantum.run" and not is_replay:
                vault_secret = engine.vault._resolve(caller_org, endpoint_id) or (
                    engine.vault._resolve(caller_org, resolved_endpoint)
                    if resolved_endpoint != endpoint_id
                    else None
                )
                is_byok = has_byok_ibm_token(params, vault_secret=vault_secret)
                reservation = qpu_quota.reserve(
                    caller_org, is_byok=is_byok, params=params
                )
        try:
            response = engine.call(org(), _credential(h), endpoint_id, params, h)
        except Exception:
            qpu_quota.refund(reservation)
            raise
        if reservation is not None and (
            response.status >= 400
            or (
                isinstance(response.payload, dict)
                and response.payload.get("state") in {"failed", "refunded"}
            )
        ):
            qpu_quota.refund(reservation)
        return response

    def balance():
        return engine.ledger.balance(org())

    def topup(amount_micro, return_to=None):
        key = headers_var.get()["idempotency-key"]
        if return_to is None:
            return stripe.checkout(org(), amount_micro, key)
        return stripe.checkout(org(), amount_micro, key, return_to=return_to)

    def poll_call(call_id: str):
        row = engine._read(org(), call_id)
        with db.read() as c:
            authorize(c, org(), token_id(), row["endpoint_id"])
        return engine.poll_call(org(), call_id)

    def request_quote(
        supplier_id: str | list[str] | None = None,
        request: dict | None = None,
        staged_call_id: str | None = None,
        lab_email: str | None = None,
    ):
        """Request quotes from registered suppliers using a request or staged RFQ call."""
        if staged_call_id is not None:
            if request is not None:
                raise EngineError(422, "provide_request_or_staged_call")
            row = engine._read(org(), staged_call_id)
            with db.read() as c:
                authorize(c, org(), token_id(), row["endpoint_id"])
            if row["served_by"] != FACILITY_RFQ or row["state"] != "completed":
                raise EngineError(422, "invalid_staged_rfq")
            request = {**row["result"]["request"], "staged_call_id": staged_call_id}
        return orders.create_rfq(org(), supplier_id, request, lab_email)

    def place_order(
        quote_id: str,
        max_total_micro: int,
        campaign_id: str | None = None,
        approval_id: str | None = None,
    ):
        return orders.place_order(
            org(), quote_id, max_total_micro, token_id(), campaign_id, approval_id
        )

    def get_order(order_id: str):
        return orders.get_order(org(), order_id)

    def cancel_order(order_id: str, reason: str):
        return orders.cancel_order(org(), order_id, reason)

    def get_result(order_id: str):
        return orders.get_result(org(), order_id)

    def advance_campaign(campaign_id: str, receipt_or_observation: dict):
        return campaigns.advance_campaign(org(), campaign_id, receipt_or_observation)

    def place_bid(
        slot_id: str,
        cap_micro: int,
        pool_key: str | None = None,
        allow_sharing: bool = False,
        requirements: dict | None = None,
    ):
        return market.place_bid(
            org(), slot_id, cap_micro, pool_key, allow_sharing, requirements, token_id()
        )

    def catalog_request(query: str, details: dict | str = ""):
        return engine.request_catalog(org(), query, details)

    def review(call_id: str, usefulness: bool, reason: str = ""):
        return engine.submit_review(org(), call_id, usefulness, reason)

    def feedback(category: str, message: str, call_ids: list[str] | None = None):
        return engine.submit_feedback(org(), category, message, call_ids)

    def catalog_get(endpoint_id: str):
        return registry.get(endpoint_id, catalog_org())

    def plan(
        hypotheses: dict | list,
        measurements: list,
        decision_utilities: dict | None = None,
        min_eig_bits: float = 1e-9,
    ):
        return plan_measurement(
            hypotheses, measurements, decision_utilities, min_eig_bits
        )

    def agent_new(allowed_tools, daily_cap_micro=None, per_order_cap_micro=None):
        return auth.mint_agent(
            org(), allowed_tools, daily_cap_micro, per_order_cap_micro
        )

    def create_campaign(
        source_problem,
        hypotheses,
        measurements,
        budget_cap_micro,
        max_runs,
        stopping_rule=None,
        require_fresh_replicate=False,
        decision_utilities=None,
        prior_observations=None,
    ):
        return campaigns.create_campaign(
            org(),
            source_problem,
            hypotheses,
            measurements,
            budget_cap_micro,
            max_runs,
            stopping_rule,
            require_fresh_replicate,
            decision_utilities,
            prior_observations,
        )

    def get_rfq(rfq_id):
        with db.read() as c:
            rfq = unpack(
                one(
                    c, "SELECT * FROM rfqs WHERE org_id=? AND rfq_id=?", (org(), rfq_id)
                )
            )
            result = {
                **rfq,
                "quotes": [
                    unpack(row)
                    for row in c.execute(
                        "SELECT * FROM quotes WHERE rfq_id=? ORDER BY price_micro,quote_id",
                        (rfq_id,),
                    )
                ],
            }
            if actor_var.get().kind == "human":
                outbox = c.execute(
                    """SELECT magic_link,delivery_status,created_at FROM outbound_emails
                       WHERE rfq_id=?""",
                    (rfq_id,),
                ).fetchone()
                if outbox:
                    result["outbox"] = dict(outbox)
            return result

    def submit_quote(
        rfq_id,
        request_hash,
        price_micro,
        payout_micro,
        expires_at,
        deliverables,
        sample_policy,
        terms=None,
    ):
        return orders.submit_quote(
            actor_var.get(),
            rfq_id,
            request_hash,
            price_micro,
            payout_micro,
            expires_at,
            deliverables,
            sample_policy,
            **(terms or {}),
        )

    def deliver(order_id, filename, data_base64, metadata=None):
        return orders.deliver_order(
            actor_var.get(),
            order_id,
            base64.b64decode(data_base64, validate=True),
            filename,
            metadata,
        )

    def create_slot(
        reserve_micro,
        closes_at,
        method,
        allow_pooling=False,
        sample_constraints=None,
        rights=None,
        start_at=None,
        end_at=None,
        sample_policy="digital",
        deliverables=None,
    ):
        return market.create_slot(
            actor_var.get(),
            reserve_micro,
            closes_at,
            method,
            allow_pooling,
            sample_constraints,
            rights,
            start_at,
            end_at,
            sample_policy,
            deliverables,
        )

    def bind_tool(endpoint_id, secret_id, target_endpoint_id=None):
        entry = registry._entry(target_endpoint_id or endpoint_id)
        if entry["kind"] == "routed" or entry["mode"] == "quote":
            raise EngineError(422, "direct_adapter_required")
        if target_endpoint_id and (
            endpoint_id in registry.entries
            or not re.fullmatch(r"[a-zA-Z0-9_.-]{1,200}", endpoint_id)
        ):
            raise EngineError(422, "invalid_private_endpoint")
        return engine.vault.bind(org(), endpoint_id, secret_id, target_endpoint_id)

    def call_record(call_id):
        row = engine._read(org(), call_id)
        with db.read() as c:
            authorize(c, org(), token_id(), row["endpoint_id"])
        return {
            k: v
            for k, v in row.items()
            if k not in {"options", "request_hash", "idempotency_key"}
        }

    def list_calls():
        if actor_var.get().kind == "agent":
            return rows(
                "SELECT call_id,endpoint_id,state,charged_micro,created_at FROM calls WHERE org_id=? AND token_id=? ORDER BY created_at DESC",
                (org(), token_id()),
            )
        return rows(
            "SELECT call_id,endpoint_id,state,charged_micro,created_at FROM calls WHERE org_id=? ORDER BY created_at DESC",
            (org(),),
        )

    def buyer(method, path, fn, name, mode="read", mcp=False):
        endpoint(method, path, "buyer", fn, mode, name, mcp=mcp)

    endpoint(
        "GET",
        "/health",
        "public",
        lambda: {"status": "ok", "version": "0.3.0"},
        name="health",
    )
    endpoint(
        "GET",
        "/metrics",
        "admin",
        lambda: {
            "catalog_entries": len(registry.entries),
            "calls": rows("SELECT state,count(*) AS count FROM calls GROUP BY state"),
        },
        name="metrics",
    )
    endpoint(
        "GET",
        "/catalog/search",
        "public",
        catalog_search,
        name="catalog_search",
        mcp=True,
    )
    endpoint(
        "GET",
        "/catalog/{endpoint_id:path}",
        "public",
        catalog_get,
        name="catalog_get",
        mcp=True,
    )
    buyer(
        "POST",
        "/catalog/requests",
        catalog_request,
        "catalog_request",
        "mutation",
        True,
    )
    buyer("POST", "/call/{endpoint_id:path}", call, "call", "call", True)
    buyer("GET", "/call/{endpoint_id:path}", call, "call", "call")
    # Reading or polling a call checks its underlying endpoint scope directly.
    endpoint("GET", "/calls", "buyer", list_calls)
    endpoint("GET", "/calls/{call_id}", "buyer", call_record)
    endpoint(
        "GET",
        "/calls/{call_id}/result",
        "buyer",
        lambda call_id: engine._response(call_record(call_id), True),
        name="call_result",
    )
    endpoint(
        "POST", "/calls/{call_id}/poll", "buyer", poll_call, name="poll_call", mcp=True
    )
    buyer("POST", "/calls/{call_id}/review", review, "review", "mutation", True)
    endpoint("POST", "/orgs", "public", auth.register, "mutation", "register")
    endpoint("POST", "/orgs/guest", "public", auth.guest, "read", "guest_session")
    endpoint("POST", "/login", "public", auth.login, "mutation", "login")

    def verify_receipt_endpoint(receipt: dict):
        """Verify an empirical lab receipt's canonical integrity, claim boundary, and negative controls."""
        if not isinstance(receipt, dict) or not receipt:
            raise EngineError(422, "receipt_required")
        return verify_empirical_receipt(receipt)

    endpoint(
        "POST",
        "/verify",
        "public",
        verify_receipt_endpoint,
        "read",
        "verify_receipt",
        mcp=True,
    )
    endpoint(
        "GET",
        "/orgs/me",
        "buyer",
        lambda: {"org_id": org(), "token_id": token_id(), "kind": actor_var.get().kind},
        name="me",
    )
    endpoint("POST", "/orgs/agents", "human", agent_new, "mutation", "agent_new")
    endpoint(
        "GET",
        "/orgs/agents",
        "human",
        lambda: rows(
            "SELECT token_id,kind,allowed_tools_json,daily_cap_micro,per_order_cap_micro,revoked_at FROM tokens WHERE org_id=? AND kind='agent'",
            (org(),),
        ),
        name="list_agents",
    )
    endpoint(
        "DELETE",
        "/orgs/agents/{token_id}",
        "human",
        lambda token_id: auth.revoke(org(), token_id),
        "mutation",
        "revoke_agent",
    )
    endpoint(
        "POST",
        "/orgs/agents/{token_id}/rotate",
        "human",
        lambda token_id: auth.rotate(org(), token_id),
        "mutation",
        "rotate_agent",
    )
    endpoint(
        "POST",
        "/secrets",
        "human",
        lambda name, value, kind="bearer": engine.vault.put(org(), name, value, kind),
        "mutation",
        "put_secret",
    )
    endpoint(
        "GET",
        "/secrets",
        "human",
        lambda: rows(
            "SELECT secret_id,name,kind FROM secrets WHERE org_id=?", (org(),)
        ),
        name="list_secrets",
    )
    endpoint(
        "DELETE",
        "/secrets/{secret_id}",
        "human",
        lambda secret_id: remove("secrets", "secret_id", secret_id),
        "mutation",
        "delete_secret",
    )
    endpoint("POST", "/tools", "human", bind_tool, "mutation", "bind_tool")
    endpoint(
        "GET",
        "/tools",
        "human",
        lambda: rows(
            "SELECT t.*,a.target AS target_endpoint_id FROM org_tools t LEFT JOIN tool_aliases a USING(tool_id,org_id) WHERE t.org_id=?",
            (org(),),
        ),
        name="list_tools",
    )
    endpoint(
        "DELETE",
        "/tools/{tool_id}",
        "human",
        lambda tool_id: remove("org_tools", "tool_id", tool_id),
        "mutation",
        "delete_tool",
    )
    buyer("GET", "/balance", balance, "balance", mcp=True)
    endpoint(
        "GET", "/wallet", "human", lambda: engine.ledger.wallet(org()), name="wallet"
    )
    endpoint(
        "POST",
        "/topup",
        "human",
        topup,
        "external",
        "topup",
    )
    buyer("POST", "/plan", plan, "plan_measurement", mcp=True)
    buyer("POST", "/campaigns", create_campaign, "create_campaign", "mutation")
    buyer(
        "GET",
        "/campaigns",
        lambda: rows(
            "SELECT campaign_id,state,spent_micro FROM campaigns WHERE org_id=?",
            (org(),),
        ),
        "list_campaigns",
    )
    buyer(
        "GET",
        "/campaigns/{campaign_id}",
        lambda campaign_id: campaigns.get(org(), campaign_id),
        "get_campaign",
    )
    buyer(
        "POST",
        "/campaigns/{campaign_id}/advance",
        advance_campaign,
        "advance_campaign",
        "mutation",
        True,
    )
    def list_suppliers():
        """List active registered RFQ suppliers (safe public fields only)."""
        with db.read() as c:
            out = []
            for row in c.execute(
                """SELECT supplier_id, name, capabilities_json
                   FROM suppliers
                   WHERE active=1 AND supplier_id NOT GLOB 'mail_*'
                   ORDER BY supplier_id"""
            ):
                caps = json.loads(row["capabilities_json"] or "[]")
                out.append(
                    {
                        "supplier_id": row["supplier_id"],
                        "name": row["name"],
                        "capabilities": caps if isinstance(caps, list) else [],
                    }
                )
            return out

    endpoint("GET", "/suppliers", "public", list_suppliers, name="list_suppliers", mcp=True)
    buyer("POST", "/rfqs", request_quote, "request_quote", "mutation", True)
    buyer(
        "GET",
        "/rfqs",
        lambda: rows("SELECT * FROM rfqs WHERE org_id=?", (org(),)),
        "list_rfqs",
    )
    buyer("GET", "/rfqs/{rfq_id}", get_rfq, "get_rfq")
    buyer(
        "POST",
        "/quotes/{quote_id}/accept",
        place_order,
        "place_order",
        "mutation",
        True,
    )
    buyer(
        "GET",
        "/orders",
        lambda: rows("SELECT * FROM orders WHERE org_id=?", (org(),)),
        "list_orders",
    )
    buyer("GET", "/orders/{order_id}", get_order, "get_order", mcp=True)
    buyer(
        "POST",
        "/orders/{order_id}/cancel",
        cancel_order,
        "cancel_order",
        "mutation",
        True,
    )
    buyer(
        "POST",
        "/orders/{order_id}/dispute",
        lambda order_id, reason: orders.dispute_order(org(), order_id, reason),
        "dispute_order",
        "mutation",
    )
    buyer("GET", "/orders/{order_id}/result", get_result, "get_result", mcp=True)
    def create_approval(
        endpoint_id: str,
        supplier: str,
        amount_micro: int,
        cap_micro: int | None = None,
        reason: str = "price_exceeds_cap",
        request_summary: dict | None = None,
        eig_bits_per_usd: float | None = None,
        agent_token_id: str | None = None,
        ttl_seconds: int = 900,
    ):
        caller = actor_var.get()
        if caller.kind != "human":
            with db.read() as c:
                authorize(c, org(), caller.token_id, endpoint_id)
            effective_agent_token_id = caller.token_id
        else:
            effective_agent_token_id = (
                agent_token_id if agent_token_id is not None else caller.token_id
            )
        return approvals.create_approval(
            org_id=org(),
            endpoint_id=endpoint_id,
            supplier=supplier,
            amount_micro=amount_micro,
            cap_micro=cap_micro,
            reason=reason,
            request_summary=request_summary,
            eig_bits_per_usd=eig_bits_per_usd,
            agent_token_id=effective_agent_token_id,
            ttl_seconds=ttl_seconds,
        )

    def list_approvals(limit: int = 50, offset: int = 0):
        return approvals.list_approvals(org(), limit=limit, offset=offset)

    buyer("POST", "/approvals", create_approval, "create_approval", "mutation")
    buyer("GET", "/approvals", list_approvals, "list_approvals")
    buyer("GET", "/slots", market.list_slots, "list_slots", mcp=True)
    buyer("POST", "/slots/{slot_id}/bids", place_bid, "place_bid", "mutation", True)
    buyer("POST", "/feedback", feedback, "feedback", "mutation", True)

    def supplier(method, path, fn, name, mode="read"):
        endpoint(method, "/supplier/api/" + path, "supplier", fn, mode, name)

    def supplier_rfq(rfq_id):
        with db.read() as c:
            rfq = unpack(
                one(
                    c,
                    "SELECT * FROM rfqs WHERE rfq_id=? AND supplier_id=?",
                    (rfq_id, actor_var.get()),
                )
            )
            return {
                **rfq,
                "orders": [
                    unpack(r)
                    for r in c.execute(
                        "SELECT * FROM orders WHERE rfq_id=? AND supplier_id=?",
                        (rfq_id, actor_var.get()),
                    )
                ],
            }

    def supplier_order(order_id):
        with db.read() as c:
            row = one(
                c,
                "SELECT org_id FROM orders WHERE order_id=? AND supplier_id=?",
                (order_id, actor_var.get()),
            )
        return orders.get_order(row["org_id"], order_id)

    endpoint(
        "GET", "/supplier/rfq/{rfq_id}", "supplier", supplier_rfq, name="supplier_rfq"
    )
    endpoint(
        "POST",
        "/supplier/rfq/{rfq_id}/quote",
        "supplier",
        submit_quote,
        "mutation",
        "submit_quote",
    )
    supplier("GET", "orders/{order_id}", supplier_order, "supplier_order")

    supplier(
        "GET",
        "rfqs",
        lambda: rows("SELECT * FROM rfqs WHERE supplier_id=?", (actor_var.get(),)),
        "supplier_rfqs",
    )
    supplier("POST", "rfqs/{rfq_id}/quote", submit_quote, "submit_quote", "mutation")
    supplier(
        "GET",
        "orders",
        lambda: rows("SELECT * FROM orders WHERE supplier_id=?", (actor_var.get(),)),
        "supplier_orders",
    )
    supplier(
        "POST",
        "orders/{order_id}/state",
        lambda order_id, state, details=None: orders.advance_order_state(
            actor_var.get(), order_id, state, details
        ),
        "advance_order_state",
        "mutation",
    )
    supplier("POST", "orders/{order_id}/deliver", deliver, "deliver_order", "external")
    supplier(
        "POST",
        "orders/{order_id}/decline",
        lambda order_id, reason: orders.decline(actor_var.get(), order_id, reason),
        "decline_order",
        "mutation",
    )
    supplier("POST", "slots", create_slot, "create_slot", "mutation")
    supplier(
        "POST",
        "slots/{slot_id}/clear",
        lambda slot_id: market.clear_slot(actor_var.get(), slot_id),
        "clear_slot",
        "mutation",
    )

    def admin(method, path, fn, name, mode="read"):
        endpoint(method, "/admin/api/" + path, "admin", fn, mode, name)

    admin(
        "GET",
        "safety",
        lambda: rows("SELECT * FROM safety_reviews ORDER BY created_at DESC"),
        "safety_queue",
    )
    for verdict in ("approve", "deny"):

        def decide(value):
            return lambda review_id, reason: safety.decide(review_id, value, reason)

        admin(
            "POST",
            "safety/{review_id}/" + verdict,
            decide(verdict),
            verdict,
            "mutation",
        )
    admin(
        "GET",
        "orders",
        lambda: rows(
            "SELECT * FROM orders WHERE state IN ('dispatching','failed','disputed') ORDER BY created_at"
        ),
        "stalled_orders",
    )
    admin(
        "POST",
        "orders/{order_id}/refund",
        orders.refund_order,
        "refund_order",
        "mutation",
    )

    def recover_order(order_id, state, reason, details=None):
        with db.transaction() as c:
            row = one(c, "SELECT supplier_id FROM orders WHERE order_id=?", (order_id,))
            string(reason, "reason")
            if state == "failed":
                return orders.decline(
                    row["supplier_id"], order_id, "Operator reconciliation: " + reason
                )
            return orders.advance_order_state(
                row["supplier_id"],
                order_id,
                state,
                {**(details or {}), "operator_reason": reason},
            )

    admin(
        "POST", "orders/{order_id}/recover", recover_order, "recover_order", "mutation"
    )
    admin(
        "GET",
        "rfqs",
        lambda: rows("SELECT * FROM rfqs ORDER BY rowid DESC"),
        "admin_rfqs",
    )
    admin("POST", "suppliers", auth.add_supplier, "add_supplier", "mutation")
    admin(
        "POST",
        "outbound-emails/{rfq_id}/retry",
        orders.dispatch_email,
        "retry_outbound_email",
        "external",
    )
    admin(
        "GET",
        "suppliers",
        lambda: rows(
            "SELECT supplier_id,name,capabilities_json,stripe_account,active,email FROM suppliers"
        ),
        "suppliers",
    )
    admin(
        "GET",
        "catalog-requests",
        lambda: rows("SELECT * FROM catalog_requests"),
        "catalog_requests",
    )
    admin(
        "GET",
        "ledger",
        lambda: rows("SELECT * FROM ledger_entries ORDER BY entry_id DESC"),
        "ledger_audit",
    )
    admin(
        "GET",
        "payouts",
        lambda: rows("SELECT * FROM payouts ORDER BY rowid DESC"),
        "payouts",
    )
    admin(
        "GET",
        "calls",
        lambda: rows(
            "SELECT call_id,org_id,endpoint_id,served_by,state,provider_ref,created_at FROM calls WHERE state='reconciliation' OR (state='running' AND created_at<?)",
            (now() - 3600,),
        ),
        "stalled_calls",
    )
    admin(
        "POST",
        "calls/{call_id}/reconcile",
        engine.reconcile,
        "reconcile_call",
        "mutation",
    )
    admin(
        "GET",
        "payout-batches",
        lambda: rows("SELECT * FROM payout_batches ORDER BY started_at DESC"),
        "payout_batches",
    )
    admin("POST", "payouts/{ref}/retry", stripe.transfer, "retry_payout", "external")
    endpoint("GET", "/contracts", "public", lambda: contracts, name="contracts")

    # Existing public discovery and evidence readers retain their original argument
    # schemas. Physical/commercial operations must enter through an installed adapter.
    legacy_readers = {
        "provider_coverage",
        "science_field_coverage",
        "search_measurements",
        "find_labs",
        "search_facilities",
        "get_lab",
        "discover_instruments",
        "directory_coverage",
        "search_specimens",
        "search_data_networks",
        "search_research_topics",
        "list_data_sources",
        "topic_datasets",
        "search_indicators",
        "read_indicator",
        "compare_specimen_quotes",
        "allocate_lab_budget",
        "plan_material_measurement",
        "find_evidence",
        "replay_reference_quantum",
        "choose_measurement",
        "interpret_measurement",
        "check_paper_measurement",
        "battery_lot_test",
        "htem_sample",
        "starrydata_curves",
        "lco_public_frames",
        "lco_public_frame",
        "lco_public_related_frames",
        "lco_public_thumbnails",
        "check_water_level",
        "latest_water_level",
        "check_questions",
        "list_research_services",
        "list_stocked_optics",
        "search_reference_structures",
    }

    legacy_routes = {}
    for entry in registry.entries.values():
        action = entry["metadata"].get("legacy_action")
        if action:
            if (
                action in legacy_routes
                or action in tools
                or action in {"start", "list", "describe"}
            ):
                raise ValueError("Duplicate legacy action")
            legacy_routes[action] = entry["id"]

    def legacy_solver():
        # The v0.2 launcher bootstraps its absolute sibling imports the same way.
        import sys

        exchange = str(Path(__file__).resolve().parents[1] / "exchange")
        if exchange not in sys.path:
            sys.path.insert(0, exchange)
        if "." in __package__:
            return import_module("..exchange.solver", __package__)
        return import_module("exchange.solver")

    async def run(
        action: str = "start",
        args: dict | None = None,
        select: str = "",
        reference: str | None = None,
    ):
        """Compact discovery and invocation. Select a dotted result field or echo a caller reference."""
        args = args or {}
        if action == "start":
            result = {
                **(await run_in_threadpool(legacy_solver)).START,
                "actions": sorted(tools),
                "catalog": "catalog_search",
                "planner": "plan_measurement",
            }
        elif action == "list":
            result = {
                "actions": sorted(set(tools) | legacy_readers | set(legacy_routes))
            }
        elif action == "describe":
            found = next(
                (t for t in await api.list_tools() if t.name == args.get("name")), None
            )
            if args.get("name") in legacy_routes:
                target = registry.get(legacy_routes[args["name"]])
                result = {
                    "name": args["name"],
                    "input": target["input_schema"],
                    "endpoint_id": target["id"],
                }
            elif found is None:
                if args.get("name") not in legacy_readers:
                    raise ValueError("Unknown action")
                return await (await run_in_threadpool(legacy_solver)).run(
                    action, args, select, reference
                )
            else:
                result = {"name": found.name, "input": found.inputSchema}
        elif action in legacy_routes:
            params = dict(args)
            key = params.pop("idempotency_key", None)
            response = await tools["call"](
                endpoint_id=legacy_routes[action], params=params, idempotency_key=key
            )
            result = response.get("result", response)
        elif action in tools:
            result = await tools[action](**args)
        elif action in legacy_readers:
            p = auth.authenticate(_credential(headers_var.get()))
            with db.read() as c:
                authorize(c, p.org_id, p.token_id, action)
            safety.require(p.org_id, {"legacy_action": action, "params": args})
            return await (await run_in_threadpool(legacy_solver)).run(
                action, args, select, reference
            )
        else:
            raise ValueError("Unknown action")
        if select:
            if not re.fullmatch(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+){0,11}", select):
                raise ValueError("Invalid field selection")
            for part in select.split("."):
                result = result[int(part)] if isinstance(result, list) else result[part]
            result = {"value": result}
        return (
            {"reference": reference, "result": result}
            if reference is not None
            else result
        )

    def build_mcp():
        api = FastMCP(
            "toorus", stateless_http=True, json_response=True, streamable_http_path="/"
        )
        parts = urlsplit(settings.public_origin)
        security = api.settings.transport_security
        security.allowed_hosts.append(parts.netloc)
        security.allowed_origins.append(settings.public_origin)
        for name, handler in tools.items():
            api.add_tool(handler, name=name, structured_output=False)
        api.add_tool(run)
        return api

    api = build_mcp()
    first_lifespan = True

    def _public_base_url(request):
        origin = getattr(settings, "public_origin", "") or ""
        if origin and "localhost" not in origin and "127.0.0.1" not in origin:
            return origin.rstrip("/")
        return str(request.base_url).rstrip("/")

    async def protected_mcp(scope, receive, send):
        h = dict(Headers(scope=scope))
        try:
            await run_in_threadpool(authenticate, "buyer", h)
        except EngineError as exc:
            resp = _error(exc)
            if exc.status == 401:
                resp.headers["WWW-Authenticate"] = oauth.www_authenticate_header(
                    _public_base_url(Request(scope))
                )
            return await resp(scope, receive, send)
        transport = scope.get("state", {}).get("toorus_mcp_app")
        if transport is None:
            return await _error(EngineError(503, "mcp_lifespan_required"))(
                scope, receive, send
            )
        marker = headers_var.set(h)
        try:
            await transport(scope, receive, send)
        finally:
            headers_var.reset(marker)

    routes.append(Mount("/mcp", app=protected_mcp))

    async def webhook(request):
        try:
            raw = bytearray()
            async for chunk in request.stream():
                if len(raw) + len(chunk) > 2 * 1024 * 1024:
                    raise EngineError(413, "request_too_large")
                raw.extend(chunk)
            return JSONResponse(
                await run_in_threadpool(
                    stripe.webhook,
                    bytes(raw),
                    request.headers.get("stripe-signature", ""),
                )
            )
        except (ValueError, TypeError, KeyError) as exc:
            return _error(exc)

    routes.append(Route("/stripe/webhook", webhook, methods=["POST"]))
    contracts.append(
        {
            "method": "POST",
            "path": "/stripe/webhook",
            "role": "Stripe-Signature",
            "operation": "webhook",
            "body": "raw signed Stripe event JSON",
        }
    )

    async def artifact(request):
        try:
            q = request.query_params
            path, mime, name = await run_in_threadpool(
                orders.download,
                request.path_params["sha"],
                q["org"],
                q["order"],
                int(q["expires"]),
                q["signature"],
            )
            return FileResponse(
                path,
                media_type=mime,
                filename=name,
                headers={
                    "Cache-Control": "private, no-store",
                    "X-Content-Type-Options": "nosniff",
                },
            )
        except (ValueError, KeyError) as exc:
            return _error(exc)

    routes.append(Route("/artifacts/{sha}", artifact))
    contracts.append(
        {
            "method": "GET",
            "path": "/artifacts/{sha}",
            "role": "signed URL",
            "operation": "download",
            "query": ["org", "order", "expires", "signature"],
        }
    )
    web = Path(__file__).with_name("web")
    guides_dir = Path(__file__).with_name("guides")
    toorus_dir = Path(__file__).resolve().parents[2] / "toorus"
    guides = ("start.txt", "llms.txt", "SKILL.md", "install.sh")

    def _guide_file(relpath):
        for root in (guides_dir, toorus_dir):
            candidate = root / relpath
            if candidate.is_file():
                return candidate
        return None

    async def static(request):
        name = request.url.path.lstrip("/")
        if name == "supplier":
            # Uvicorn builds its access log from this scope at response start.
            request.scope["query_string"] = b""
        if name in guides:
            found = _guide_file(name)
            if found is None:
                return JSONResponse({"error": "not_found"}, status_code=404)
            return FileResponse(found, media_type="text/plain")
        return FileResponse(web / ("console.html" if name == "app" else name + ".html"))

    async def skill_file(request):
        slug = request.path_params["slug"]
        if not re.fullmatch(r"[a-z0-9_-]{1,64}", slug):
            return JSONResponse({"error": "not_found"}, status_code=404)
        found = _guide_file(f"skills/{slug}/SKILL.md")
        if found is None:
            return JSONResponse({"error": "not_found"}, status_code=404)
        return FileResponse(found, media_type="text/plain")

    def _reject_query_token(request):
        has_token_query = (
            "token" in request.query_params or "approval_token" in request.query_params
        )
        request.scope["query_string"] = b""
        if has_token_query:
            raise EngineError(
                400,
                "token_in_query_forbidden",
                "Send approval token in X-Toorus-Approval-Token header, never in query string.",
            )

    async def approval_inspect(request):
        try:
            _reject_query_token(request)
            token = request.headers.get("x-toorus-approval-token", "")
            result = await run_in_threadpool(
                approvals.inspect_approval,
                request.path_params["approval_id"],
                token,
            )
            return JSONResponse(result, headers={"Cache-Control": "private, no-store"})
        except (ValueError, KeyError, TypeError) as exc:
            return _error(exc)

    async def approval_decide(request):
        try:
            _reject_query_token(request)
            token = request.headers.get("x-toorus-approval-token", "")
            principal = await run_in_threadpool(
                authenticate, "human", dict(request.headers)
            )
            raw = bytearray()
            async for chunk in request.stream():
                if len(raw) + len(chunk) > 64 * 1024:
                    raise EngineError(413, "request_too_large")
                raw.extend(chunk)
            body = json.loads(raw) if raw else {}
            if not isinstance(body, dict):
                raise EngineError(422, "expected_object")
            result = await run_in_threadpool(
                lambda: approvals.decide_approval(
                    request.path_params["approval_id"],
                    token,
                    body.get("decision"),
                    f"human:{principal.token_id}",
                    expected_org_id=principal.org_id,
                )
            )
            return JSONResponse(result, headers={"Cache-Control": "private, no-store"})
        except (ValueError, KeyError, TypeError) as exc:
            return _error(exc)

    async def approve_page(request):
        approval_id = request.path_params["approval_id"]
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", approval_id):
            return JSONResponse({"error": "not_found"}, status_code=404)
        request.scope["query_string"] = b""
        return FileResponse(web / "approve.html")

    routes.append(
        Route(
            "/api/approvals/{approval_id}",
            approval_inspect,
            methods=["GET"],
            name="inspect_approval",
        )
    )
    routes.append(
        Route(
            "/api/approvals/{approval_id}/decide",
            approval_decide,
            methods=["POST"],
            name="decide_approval",
        )
    )
    routes.append(
        Route(
            "/approve/{approval_id}",
            approve_page,
            methods=["GET"],
            name="approve_page",
        )
    )
    contracts.extend(
        [
            {
                "method": "GET",
                "path": "/approve/{approval_id}",
                "role": "public",
                "operation": "approve_page",
            },
            {
                "method": "GET",
                "path": "/api/approvals/{approval_id}",
                "role": "X-Toorus-Approval-Token",
                "operation": "inspect_approval",
            },
            {
                "method": "POST",
                "path": "/api/approvals/{approval_id}/decide",
                "role": "X-Toorus-Approval-Token",
                "operation": "decide_approval",
            },
        ]
    )

    async def receipt_page(request):
        sha = request.path_params["sha256"].lower()
        if not re.fullmatch(r"[0-9a-f]{64}", sha):
            return JSONResponse({"error": "not_found"}, status_code=404)
        return FileResponse(web / "receipt.html")

    async def receipt_get_api(request):
        try:
            result = await run_in_threadpool(
                receipts.get, request.path_params["sha256"]
            )
            return JSONResponse(result)
        except (ValueError, KeyError, TypeError) as exc:
            return _error(exc)

    async def receipt_list_api(request):
        try:
            raw_limit = request.query_params.get("limit", "20")
            limit = int(raw_limit) if raw_limit.isdigit() else 20
            result = await run_in_threadpool(receipts.list_recent, limit)
            return JSONResponse(result)
        except (ValueError, KeyError, TypeError) as exc:
            return _error(exc)

    async def receipt_publish_api(request):
        try:
            raw = bytearray()
            async for chunk in request.stream():
                if len(raw) + len(chunk) > 600 * 1024:
                    raise EngineError(413, "receipt_too_large")
                raw.extend(chunk)
            body = json.loads(raw) if raw else {}
            if not isinstance(body, dict):
                raise EngineError(422, "expected_object")
            caller_org = None
            raw_tok = _credential(dict(request.headers))
            if raw_tok:
                caller_org = (
                    await run_in_threadpool(auth.authenticate, raw_tok)
                ).org_id
            result = await run_in_threadpool(
                lambda: receipts.publish(body, org_id=caller_org)
            )
            return JSONResponse(result, headers={"Cache-Control": "private, no-store"})
        except (ValueError, KeyError, TypeError) as exc:
            return _error(exc)

    routes.extend(
        [
            Route("/r/{sha256}", receipt_page, methods=["GET"], name="receipt_page"),
            Route(
                "/api/receipts/{sha256}",
                receipt_get_api,
                methods=["GET"],
                name="get_receipt",
            ),
            Route(
                "/api/receipts",
                receipt_list_api,
                methods=["GET"],
                name="list_receipts_api",
            ),
            Route(
                "/api/receipts",
                receipt_publish_api,
                methods=["POST"],
                name="publish_receipt_api",
            ),
            Route(
                "/receipts",
                receipt_list_api,
                methods=["GET"],
                name="list_receipts",
            ),
            Route(
                "/receipts",
                receipt_publish_api,
                methods=["POST"],
                name="publish_receipt",
            ),
        ]
    )
    contracts.extend(
        [
            {"method": "GET", "path": "/r/{sha256}", "role": "public", "operation": "receipt_page"},
            {"method": "GET", "path": "/api/receipts/{sha256}", "role": "public", "operation": "get_receipt"},
            {"method": "GET", "path": "/api/receipts", "role": "public", "operation": "list_receipts"},
            {"method": "POST", "path": "/api/receipts", "role": "public", "operation": "publish_receipt"},
        ]
    )

    # OAuth 2.1 + PKCE + RFC 7591 DCR + RFC 8414 + RFC 9728 discovery routes.
    routes.extend(make_oauth_routes(oauth, _public_base_url))

    # Zero-404 ASO / AI-Taste machine discovery routes (mounted before static guides/root).
    routes.extend(
        r
        for r in make_aso_routes(
            registry,
            base_url_fn=_public_base_url,
            receipts_fn=lambda: [
                {"sha256": r["receipt_sha256"], "endpoint_id": r["endpoint_id"]}
                for r in receipts.list_recent(10)
            ],
        )
        if r.name != "aso_llms_txt"
    )

    routes.append(Route("/skills/{slug}/SKILL.md", skill_file))
    for path in [*guides, "pay", "supplier", "admin", "console", "app"]:
        routes.append(Route("/" + path, static))
    if web.is_dir():
        routes.append(Mount("/web", app=StaticFiles(directory=web)))
        routes.append(Mount("/", app=StaticFiles(directory=web)))

    @asynccontextmanager
    async def lifespan(app):
        nonlocal first_lifespan
        # Each FastMCP transport owns a one-shot task group. Keep the transport
        # in ASGI lifespan state so each request uses its own running group.
        active = api if first_lifespan else build_mcp()
        first_lifespan = False
        app.state.mcp = active
        transport = active.streamable_http_app()
        try:
            async with active.session_manager.run():
                yield {"toorus_mcp_app": transport}
        finally:
            registry.close()
            for adapter in registry.adapters.values():
                close_fn = getattr(adapter, "close", None)
                if callable(close_fn):
                    try:
                        close_fn()
                    except Exception:  # noqa: BLE001, S110
                        pass

    class _McpPathNormalizer:
        def __init__(self, inner):
            self.inner = inner

        async def __call__(self, scope, receive, send):
            if scope["type"] == "http" and scope.get("path") == "/mcp":
                scope = {**scope, "path": "/mcp/"}
                if scope.get("raw_path") == b"/mcp":
                    scope["raw_path"] = b"/mcp/"
            await self.inner(scope, receive, send)

    class _OAuthCspOverride:
        def __init__(self, inner):
            self.inner = inner

        async def __call__(self, scope, receive, send):
            if scope["type"] != "http":
                await self.inner(scope, receive, send)
                return

            async def rewrite_csp(message):
                if message["type"] == "http.response.start":
                    custom_csp = scope.get("_toorus_oauth_csp")
                    if custom_csp:
                        MutableHeaders(scope=message)["Content-Security-Policy"] = (
                            custom_csp
                        )
                await send(message)

            await self.inner(scope, receive, rewrite_csp)

    app = Starlette(routes=routes, lifespan=lifespan)
    app.add_middleware(_McpPathNormalizer)
    app.add_middleware(BrowserPolicy)
    app.add_middleware(_OAuthCspOverride)
    for name, obj in {
        "settings": settings,
        "db": db,
        "auth": auth,
        "ledger": engine.ledger,
        "registry": registry,
        "engine": engine,
        "orders": orders,
        "market": market,
        "campaigns": campaigns,
        "safety": safety,
        "oauth": oauth,
        "approvals": approvals,
        "receipts": receipts,
        "rate_limiter": rate_limiter,
        "qpu_quota": qpu_quota,
        "archive_cache": archive_cache,
        "stripe": stripe,
        "mcp": api,
    }.items():
        setattr(app.state, name, obj)
    return app


def serve():
    settings = Settings.from_env()
    if settings.billing_mode == "live" and not all(
        (settings.admin_token, settings.stripe_key, settings.stripe_webhook_secret)
    ):
        raise SystemExit(
            "Live billing requires the admin token, Stripe key and webhook secret."
        )
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port)


if __name__ == "__main__":
    serve()
