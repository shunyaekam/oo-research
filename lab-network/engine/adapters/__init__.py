"""Default catalog and a compatibility bridge for script-style providers."""

import builtins
import os
import sys
from asyncio import run
from collections import ChainMap
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
from inspect import isawaitable
from pathlib import Path
from threading import RLock
from types import SimpleNamespace

from ..catalog import Adapter, AdapterResult, ExecutionContext

ROOT = Path(__file__).resolve().parents[2]
DRAFT = "https://json-schema.org/draft/2020-12/schema"
_PROVIDER_PATHS = {
    name: ROOT / directory / (name + ".py")
    for directory, names in {
        "evidence": (
            "data_networks",
            "source_expansion",
            "research_index",
            "science",
            "zenodo_files",
            "lco",
            "starrydata",
            "htem",
        ),
        "registry": (
            "registry",
            "facilities",
            "global_crawler",
            "measurements",
            "science_fields",
            "specimens",
        ),
        "exchange": (
            "research_providers",
            "landsat_orders",
            "measurement_plan",
            "seismic",
            "reference_clock",
            "lco_orders",
            "supplier_access",
            "upstream",
            "stock_optics",
        ),
        ".": ("field_checks",),
    }.items()
    for name in names
}
_PROVIDER_LOCK = RLock()
_ENV = ContextVar("toorus_adapter_environment", default=None)


@contextmanager
def provider_env(overrides):
    """Supply legacy provider configuration per call without mutating the process."""
    token = _ENV.set({**(_ENV.get() or {}), **overrides})
    try:
        yield
    finally:
        _ENV.reset(token)


class _ProviderOS:
    @property
    def environ(self):
        return ChainMap(_ENV.get() or {}, os.environ)

    def getenv(self, key, default=None):
        return self.environ.get(key, default)

    def __getattr__(self, name):
        return getattr(os, name)


def _provider_import(name, globals=None, locals=None, fromlist=(), level=0):
    if not level:
        if name == "os":
            return _ProviderOS()
        if name == "evidence.data_networks" and fromlist:
            return provider("data_networks")
        if name in _PROVIDER_PATHS:
            return provider(name)
        if name == "sys" and globals["__name__"].endswith(
            "._legacy_research_providers"
        ):
            # research_providers prepends its standalone script path on import.
            return SimpleNamespace(path=list(sys.path))
    return builtins.__import__(name, globals, locals, fromlist, level)


def provider(name):
    """Resolve legacy sibling imports only inside the checked-in providers."""
    qualified = f"{__name__}._legacy_{name}"
    with _PROVIDER_LOCK:
        if qualified not in sys.modules:
            spec = spec_from_file_location(qualified, _PROVIDER_PATHS[name])
            module = module_from_spec(spec)
            module.__package__ = ""  # Use the legacy modules' standalone import branch.
            module.__dict__["__builtins__"] = {
                **vars(builtins),
                "__import__": _provider_import,
            }
            sys.modules[qualified] = module
            try:
                spec.loader.exec_module(module)
            except BaseException:
                del sys.modules[qualified]
                raise
        return sys.modules[qualified]


def obj(properties=None, required=()):
    return {
        "type": "object",
        "properties": properties or {},
        "required": list(required),
        "additionalProperties": False,
    }


def string(maximum=None, *, minimum=0, pattern=None):
    schema = {"type": "string"}
    if minimum:
        schema["minLength"] = minimum
    if maximum is not None:
        schema["maxLength"] = maximum
    if pattern:
        schema["pattern"] = pattern
    return schema


def integer(minimum, maximum=None):
    schema = {"type": "integer", "minimum": minimum}
    if maximum is not None:
        schema["maximum"] = maximum
    return schema


def choices(*values):
    return {"enum": list(values)}


def _call_schema(schema):
    # The engine reads this envelope field before validating concrete candidates.
    if "properties" in schema:
        return {
            **schema,
            "properties": {
                **schema["properties"],
                "evidence_policy": {
                    **choices("fresh_independent"),
                    "description": (
                        "Optional: omit for normal live archive/API queries. "
                        "Set 'fresh_independent' ONLY to reject archives and require a new physical instrument measurement."
                    ),
                },
            },
        }
    return {**schema, "anyOf": [_call_schema(choice) for choice in schema["anyOf"]]}


def provider_params(params):
    return {key: value for key, value in params.items() if key != "evidence_policy"}


def entry(
    endpoint,
    provider_name,
    capability,
    schema,
    description,
    *,
    kind="data",
    mode="free",
    price=0,
    evidence="archive",
    ttl=0,
    legacy=None,
    asynchronous=False,
    metadata=None,
):
    details = {
        "evidence_kind": evidence,
        "cache_ttl_seconds": ttl,
        **(metadata or {}),
    }
    if legacy:
        details["legacy_action"] = legacy
    result = {
        "id": endpoint,
        "provider": provider_name,
        "capability": capability,
        "kind": kind,
        "mode": mode,
        "price_micro": price,
        "description": description,
        "input_schema": {"$schema": DRAFT, **_call_schema(schema)},
        "metadata": details,
    }
    if asynchronous:
        result["async_descriptor"] = {
            "poll_method": "POST",
            "poll_url": "/calls/{call_id}/poll",
        }
    return result


class ProviderAdapter:
    def __init__(self, adapter_id, operations):
        self.id = adapter_id
        self._entries = [item for item, _ in operations]
        self._handlers = {item["id"]: handler for item, handler in operations}

    def catalog_entries(self):
        return deepcopy(self._entries)

    def execute(
        self, endpoint_id: str, params: dict, context: ExecutionContext
    ) -> AdapterResult:
        return self._handlers[endpoint_id](provider_params(params), context)

    def poll(self, provider_ref: str, context: ExecutionContext) -> AdapterResult:
        return AdapterResult(state="failed")

    def cancel(self, provider_ref: str, context: ExecutionContext) -> AdapterResult:
        return AdapterResult(state="failed")


def invoke(function, *args, **kwargs):
    response = function(*args, **kwargs)
    return run(response) if isawaitable(response) else response


def build_default_adapters(data_dir=None) -> list[Adapter]:
    from .composite_science import CompositeScienceAdapter
    from .declarative_rest import DeclarativeRestAdapter
    from .free_science import build_free_science
    from .frontier_science import FrontierScienceAdapter
    from .global_instruments import GlobalInstrumentsAdapter
    from .labs_and_hardware import build_labs_and_hardware
    from .paid_science import PaidScienceArbitrageAdapter
    from .physical_labs import PhysicalLabsAdapter
    from .routed import build_routed
    from .universal_science import UniversalScienceAdapter

    data_dir = Path(
        data_dir if data_dir is not None else os.getenv("TOORUS_DATA_DIR", ".toorus")
    )
    adapters = [
        build_free_science(data_dir),
        build_labs_and_hardware(data_dir),
        GlobalInstrumentsAdapter(data_dir),
        UniversalScienceAdapter(),
        FrontierScienceAdapter(),
        DeclarativeRestAdapter(),
        CompositeScienceAdapter(),
        PhysicalLabsAdapter(),
        PaidScienceArbitrageAdapter(),
    ]
    return [*adapters, build_routed(adapters)]
