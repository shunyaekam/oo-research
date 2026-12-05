"""Serve a buyer's general research wallet and evidence tools over authenticated MCP."""

import os

import uvicorn

from lab_partner import supplier_app
from research_accounts import ResearchAccounts
from research_orders import RESEARCH_ORDER_TOOLS
from research_wallet import confirm_research_funding, fund_research, research_balance
from solver import run
from wallet_http import buyer_app


def build_app(accounts_path):
    registration = ResearchAccounts(
        accounts_path,
        int(os.getenv("OO_RESEARCH_SELF_SERVE_LIMIT", "0")),
        int(os.getenv("OO_RESEARCH_SIGNUPS_PER_HOUR", "30")),
    )
    return buyer_app(
        accounts_path,
        (
            run,
            research_balance,
            fund_research,
            confirm_research_funding,
            *RESEARCH_ORDER_TOOLS,
        ),
        os.getenv("OO_RESEARCH_PUBLIC_ORIGIN"),
        registration,
        supplier_app=supplier_app,
    )


def serve():
    os.umask(0o077)
    uvicorn.run(
        build_app(os.environ["OO_RESEARCH_ACCOUNTS"]),
        host="127.0.0.1",
        port=int(os.getenv("OO_RESEARCH_PORT", "8765")),
        access_log=False,
    )


if __name__ == "__main__":
    serve()
