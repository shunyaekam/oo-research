# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp==1.30.0", "qiskit==2.6.2", "qiskit-ibm-runtime==0.52.1", "quickjs==1.19.4"]
# ///
"""Serve the operator-funded pilot on loopback behind a TLS reverse proxy."""
import hashlib
import json
import os
import re
from pathlib import Path

import uvicorn
from mcp.server.fastmcp import FastMCP
from starlette.responses import Response
from agent import find_labs, get_lab, discover_instruments, search_measurements, search_facilities, directory_coverage
from quantum_agent import buyer_account, prepare_rigetti_order, quantum_offers, submit_open_quantum, quantum_result, run
from research_wallet import WALLET_TOOLS
from upstream import UPSTREAM_TOOLS
from measurement_plan import BETA_TOOLS


def build_app(accounts_path):
    root = Path(accounts_path).resolve().parent
    accounts = json.loads(Path(accounts_path).read_text())
    buyers = {}
    for row in accounts:
        digest = row["token_sha256"]
        name = row["buyer"]
        limit = row["order_limit"]
        if (not re.fullmatch("[0-9a-f]{64}", digest) or digest in buyers
                or not re.fullmatch("[A-Za-z0-9_-]{1,64}", name)
                or type(limit) is not int or limit < 0):
            raise ValueError("Invalid buyer account")
        buyers[digest] = (str(root / (name + ".sqlite")), limit)
    if len({db for db, _ in buyers.values()}) != len(buyers):
        raise ValueError("Each buyer must have a separate database")
    api = FastMCP("oo science labs", stateless_http=True, json_response=True)
    for tool in [find_labs, get_lab, discover_instruments, search_measurements, search_facilities, directory_coverage,
                 quantum_offers, prepare_rigetti_order, submit_open_quantum, quantum_result, run, *WALLET_TOOLS, *UPSTREAM_TOOLS, *BETA_TOOLS]:
        api.tool()(tool)
    inner = api.streamable_http_app()

    async def app(scope, receive, send):
        if scope["type"] == "lifespan":
            return await inner(scope, receive, send)
        header = dict(scope.get("headers", [])).get(b"authorization", b"")
        scheme, _, secret = header.partition(b" ")
        identity = buyers.get(hashlib.sha256(secret).hexdigest())
        if scheme.lower() != b"bearer" or not secret or identity is None:
            return await Response(status_code=401, headers={"WWW-Authenticate": "Bearer"})(scope, receive, send)
        token = buyer_account.set(identity)
        try:
            await inner(scope, receive, send)
        finally:
            buyer_account.reset(token)
    return app


if __name__ == "__main__":
    os.umask(0o077)
    uvicorn.run(build_app(os.environ["OO_QUANTUM_ACCOUNTS"]), host="127.0.0.1",
                port=int(os.getenv("OO_QUANTUM_PORT", "8765")), access_log=False)
