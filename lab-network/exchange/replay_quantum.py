# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp==1.30.0", "qiskit==2.6.2", "qiskit-ibm-runtime==0.52.1", "quickjs==1.19.4"]
# ///
"""Replay a saved hardware receipt through two isolated HTTP MCP clients without another hardware job."""
import asyncio
import hashlib
import json
import os
import secrets
import socket
import tempfile
from collections import Counter
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import httpx
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from quantum_agent import buyer_account, orders
from quantum_http import build_app


async def main():
    receipt = json.loads((Path(__file__).resolve().parents[1] / "evidence/quantum/kingston-bell-256.json").read_text())
    bits = receipt["raw_shots"]
    assert Counter(bits) == receipt["counts"] and len(bits) == receipt["request"]["shots"]
    assert hashlib.sha256(("\n".join(bits) + "\n").encode()).hexdigest() == receipt["raw_sha256"]
    oid = receipt["order_id"]
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "accounts.json"
        keys = [secrets.token_urlsafe(32) for _ in range(2)]
        rows = [dict(buyer=name, token_sha256=hashlib.sha256(k.encode()).hexdigest(), order_limit=0)
                for name, k in zip(["first", "second"], keys)]
        path.write_text(json.dumps(rows))
        token = buyer_account.set((str(path.parent / "first.sqlite"), 0))
        try:
            with closing(orders()) as conn, conn:
                conn.execute("INSERT INTO orders VALUES(?,?,?,?,?)", (oid, json.dumps(receipt["request"], sort_keys=True),
                             "replay", receipt["provider_job_id"], json.dumps(receipt)))
        finally:
            buyer_account.reset(token)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            url = f"http://127.0.0.1:{sock.getsockname()[1]}/mcp"
            with patch.dict(os.environ, {"OO_QUANTUM_PUBLIC_ORIGIN":"https://wallet.example.test:9443"}):
                host = uvicorn.Server(uvicorn.Config(build_app(path), log_level="error"))
            task = asyncio.create_task(host.serve(sockets=[sock]))
            try:
                while not host.started:
                    if task.done():
                        await task
                        raise RuntimeError("Server failed to start")
                    await asyncio.sleep(.01)
                async with httpx.AsyncClient() as anon:
                    assert (await anon.get(url)).status_code == 401
                    origin = url.removesuffix("/mcp")
                    portal = await anon.get(origin + "/pay")
                    assert portal.status_code == 200 and "Research wallet" in portal.text
                    assert portal.headers["cache-control"] == "no-store"
                    for asset in ("wallet.js", "wallet.css"):
                        assert (await anon.get(origin + "/" + asset)).status_code == 200
                    assert (await anon.post(origin + "/pay")).status_code == 401
                    headers = {"Authorization":"Bearer " + keys[0], "Host":"wallet.example.test:9443",
                               "Origin":"https://wallet.example.test:9443", "Accept":"application/json, text/event-stream"}
                    packet = {"jsonrpc":"2.0", "id":1, "method":"tools/call",
                              "params":{"name":"research_balance", "arguments":{}}}
                    with patch.dict(os.environ, {"OO_BILLING_MODE":"test","OO_BILLING_DB":str(path.parent/"wallet.sqlite")}):
                        response = await anon.post(url, headers=headers, json=packet)
                    assert response.status_code == 200, response.text
                    result = response.json()["result"]
                    assert not result.get("isError"), result
                    balance = result.get("structuredContent") or json.loads(result["content"][0]["text"])
                    assert balance["available_cents"] == 0 and balance["mode"] == "test"
                    assert (await anon.post(url, headers={**headers,"Origin":"https://elsewhere.example"}, json=packet)).status_code == 403
                    assert (await anon.post(url, headers={**headers,"Host":"elsewhere.example"}, json=packet)).status_code == 421
                for i, key in enumerate(keys):
                    async with httpx.AsyncClient(headers={"Authorization": "Bearer " + key}) as http:
                        async with streamable_http_client(url, http_client=http) as (r, w, _), ClientSession(r,w) as client:
                            await client.initialize()
                            wallet_names = {"fund_research", "confirm_research_funding", "research_balance",
                                            "quote_rigetti", "book_rigetti", "paid_rigetti_result"}
                            assert wallet_names <= {tool.name for tool in (await client.list_tools()).tools}
                            balance = await client.call_tool("research_balance", {})
                            assert not balance.isError and json.loads(balance.content[0].text)["available_cents"] == 0
                            response = await client.call_tool("quantum_result", {"order_id": oid})
                            prior = await client.call_tool("run", {
                                "source": "prior_quantum",
                                "args": dict(device=receipt["device"], qubits=2, gates=["h 0","cx 0 1"], min_shots=256),
                                "select": "data.match && data.match.raw_sha256"})
                            assert not prior.isError
                            assert json.loads(prior.content[0].text)["value"] == (receipt["raw_sha256"] if i == 0 else None)
                            if i == 1:
                                assert response.isError and "Unknown order" in response.content[0].text
                                continue
                            assert not response.isError and json.loads(response.content[0].text) == receipt
                            retry = await client.call_tool("submit_open_quantum", dict(order_id=oid, **receipt["request"]))
                            assert not retry.isError and json.loads(retry.content[0].text)["provider_job_id"] == receipt["provider_job_id"]
                            conflict = await client.call_tool("submit_open_quantum", dict(receipt["request"], order_id=oid, shots=1))
                            assert conflict.isError
            finally:
                host.should_exit = True
                await task
    print("Verified all shots, receipt digest, HTTP authentication, buyer isolation, exact proxy origin, browser wallet assets and order retry.")


if __name__ == "__main__":
    asyncio.run(main())
