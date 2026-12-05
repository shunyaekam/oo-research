"""One buyer identity for the research wallet and optional quantum instruments."""

import os
from contextvars import ContextVar

buyer_account = ContextVar("toorus_buyer_account", default=None)


def account():
    bound = buyer_account.get()
    if bound is not None:
        return bound
    db = os.getenv("OO_RESEARCH_DB") or os.getenv("OO_QUANTUM_DB")
    limit = os.getenv("OO_RESEARCH_ORDER_LIMIT") or os.getenv(
        "OO_QUANTUM_ORDER_LIMIT", "1"
    )
    return db, int(limit)
