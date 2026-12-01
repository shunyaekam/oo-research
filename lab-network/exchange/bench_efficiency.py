# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp==1.30.0", "qiskit==2.6.2", "qiskit-ibm-runtime==0.52.1", "quickjs==1.19.4", "tiktoken==0.14.0"]
# ///
"""Compare answer-equivalent calls on a warm local MCP client. Uses a recorded hardware job."""
import asyncio
import json
import sqlite3
import statistics
import sys
import tempfile
import time
from pathlib import Path

import tiktoken
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    here = Path(__file__).resolve().parent
    receipt = json.loads((here.parent / "evidence/quantum/kingston-bell-256.json").read_text())
    enc = tiktoken.get_encoding("o200k_base")
    encode = lambda obj: enc.encode(json.dumps(obj, separators=(",", ":")))
    oid = receipt["order_id"]
    args = {"query":"qualitative powder XRD","currency":"EUR","unit":"sample","cheapest_first":True}
    project_prices = "data.measurements.map(m=>[m.id,m.listed_low_with_disclosed_fees,m.price.tax])"
    prices = [["mineralanalytik/qualitative",66.2,"included_for_eu_customer"],
              ["measurlabs/powder-xrd-measurement-qualitative-analysis",194,"excluded"]]
    def scan(d):
        return [[m["id"],m["listed_low_with_disclosed_fees"],m["price"]["tax"]] for m in d["measurements"]]
    cases = [
        ("catalogue/full","search_measurements",args,scan,prices),
        ("catalogue/prices","search_measurements",dict(args,view="prices"),lambda d:d["rows"],prices),
        ("catalogue/JS","run",dict(source="search_measurements",args=args,select=project_prices),
         lambda d:d["value"],prices),
        ("counts/full","quantum_result",dict(order_id=oid),lambda d:d["counts"],receipt["counts"]),
        ("counts/compact","quantum_result",dict(order_id=oid,include_shots=False),lambda d:d["counts"],receipt["counts"]),
        ("counts/JS","run",dict(source="quantum_result",args=dict(order_id=oid),select="data.counts"),
         lambda d:d["value"],receipt["counts"]),
    ]
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)/"buyer.sqlite"
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE orders(id TEXT PRIMARY KEY, request TEXT, tag TEXT, job TEXT, receipt TEXT)")
            db.execute("INSERT INTO orders VALUES(?,?,?,?,?)",(oid,json.dumps(receipt["request"]),"replay",
                                                                receipt["provider_job_id"],json.dumps(receipt)))
        config = StdioServerParameters(command=sys.executable,args=[str(here/"quantum_agent.py")],
                                       env={"OO_QUANTUM_DB":str(path),"OO_QUANTUM_ORDER_LIMIT":"0"})
        async with stdio_client(config) as pair, ClientSession(*pair) as client:
            await client.initialize()
            listed = (await client.list_tools()).tools
            schema = next(t for t in listed if t.name=="run")
            print("One-time incremental run definition, tokenizer estimate:",
                  len(encode(schema.model_dump(exclude_none=True))))
            for label, tool, inputs, extract, expected in cases:
                elapsed = []
                for _ in range(12):
                    start = time.perf_counter()
                    res = await client.call_tool(tool,inputs)
                    elapsed.append((time.perf_counter()-start)*1000)
                    assert not res.isError, res.content
                    text = res.content[0].text
                    assert extract(json.loads(text)) == expected
                tokens = len(encode({"name":tool,"arguments":inputs})) + len(enc.encode(text))
                print(f"{label:20} {tokens:4} tokens {statistics.median(elapsed[1:]):6.1f} ms")
            request = receipt["request"]
            args = dict(device=request["device"],qubits=2,gates=["H 0","cx 0 1"],min_shots=256,
                        since_utc=receipt["finished_at"])
            for changes, has_match in [({},True),({"min_shots":257},False),({"gates":["h 1","cx 0 1"]},False),
                                       ({"device":"another-device"},False),({"since_utc":"2099-01-01T00:00:00Z"},False)]:
                result = await client.call_tool("run",dict(source="prior_quantum",args=args|changes))
                assert not result.isError
                data=json.loads(result.content[0].text)
                assert bool(data["match"]) == has_match and data["new_hardware_orders"]==0
                if has_match:
                    assert data["match"]["raw_sha256"]==receipt["raw_sha256"]
            with sqlite3.connect(path) as db:
                assert db.execute("SELECT count(*) FROM orders").fetchone()[0] == 1
            print("Passed exact reuse and four disqualifying requests. No supplier calls or hardware orders.")


if __name__=="__main__":
    asyncio.run(main())
