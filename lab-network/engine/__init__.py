"""Toorus production measurement and commerce engine."""

from .auth import Auth, Principal, SecretVault
from .campaigns import Campaigns
from .catalog import (
    Adapter,
    AdapterResult,
    CallResponse,
    CatalogRegistry,
    ExecutionContext,
    ExecutionEngine,
)
from .config import EngineError, Settings
from .db import Database
from .ledger import Ledger, StripeClient
from .market import Market, split_price
from .orders import Orders
from .planner import plan_measurement, update_posteriors
from .safety import SafetyGate


def __getattr__(name):
    # Keep the server module executable with python -m engine.server.
    if name in {"create_app", "serve"}:
        from . import server

        return getattr(server, name)
    raise AttributeError(name)


__version__ = "0.3.0"
__all__ = [
    "Adapter",
    "AdapterResult",
    "Auth",
    "CallResponse",
    "Campaigns",
    "CatalogRegistry",
    "Database",
    "EngineError",
    "ExecutionContext",
    "ExecutionEngine",
    "Ledger",
    "Market",
    "Orders",
    "Principal",
    "SafetyGate",
    "SecretVault",
    "Settings",
    "StripeClient",
    "create_app",
    "plan_measurement",
    "serve",
    "split_price",
    "update_posteriors",
]
