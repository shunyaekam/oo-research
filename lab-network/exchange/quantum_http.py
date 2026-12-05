# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp==1.30.0", "qiskit==2.6.2", "qiskit-ibm-runtime==0.52.1", "quickjs==1.19.4"]
# ///
"""Serve the operator-funded pilot on loopback behind a TLS reverse proxy."""
import os

import uvicorn
from wallet_http import buyer_app
from agent import find_labs, get_lab, discover_instruments, search_measurements, search_facilities, directory_coverage
from quantum_agent import prepare_rigetti_order, quantum_offers, submit_open_quantum, quantum_result, run
from research_wallet import WALLET_TOOLS
from upstream import UPSTREAM_TOOLS
from measurement_plan import BETA_TOOLS


def build_app(accounts_path):
    tools = (find_labs, get_lab, discover_instruments, search_measurements, search_facilities, directory_coverage,
             quantum_offers, prepare_rigetti_order, submit_open_quantum, quantum_result, run,
             *WALLET_TOOLS, *UPSTREAM_TOOLS, *BETA_TOOLS)
    return buyer_app(accounts_path, tools, os.getenv("OO_QUANTUM_PUBLIC_ORIGIN"))


def serve():
    os.umask(0o077)
    uvicorn.run(build_app(os.environ["OO_QUANTUM_ACCOUNTS"]), host="127.0.0.1",
                port=int(os.getenv("OO_QUANTUM_PORT", "8765")), access_log=False)


if __name__ == "__main__":
    serve()
