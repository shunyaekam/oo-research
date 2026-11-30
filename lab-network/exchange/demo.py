"""Replay one paper auction, including the supplier protocol and raw observations."""
from pathlib import Path
import json
import tempfile
from market import Market
from supplier import ecl_packet


def offer():
    return dict(lot="optics-001", lab="demo-lab", instrument="cuvette-01",
                samples=["red-standard", "blue-standard"], blank="water-blank", wavelength_nm=520,
                method="VIS-01: same calibrated 10 mm cuvette method; three blank-corrected readings",
                max_u95=0.02, closes=100, starts=120, finishes=180, reserve_cents=600)


def simulate(path):
    now = [90]
    market = Market(path, clock=lambda: now[0])
    slot = offer()
    market.offer(**slot)
    for buyer in ("alpha", "beta", "gamma"):
        market.grant(buyer, 1000)
    lot = slot["lot"]
    market.bid(lot, "alpha", "red-standard", 500, 0.40)
    market.bid(lot, "beta", "red-standard", 400, 0.48)
    market.bid(lot, "gamma", "blue-standard", 700, 0.35)
    now[0] = 100
    award = market.clear(lot)
    packet = ecl_packet(market, lot, dict(method=slot["method"], instrument=slot["instrument"],
                         samples={"red-standard": "id:DemoR", "water-blank": "id:DemoW"},
                         spectrophotometer_id="id:DemoS"))
    now[0] = 170
    market.report(lot, run_id="fixture-run-1", calibration="fixture-calibration-1",
                  readings_au=[0.449, 0.450, 0.451], u95_au=0.01, provenance="fixture")
    orders = {buyer: market.order(lot, buyer) for buyer in ("alpha", "beta", "gamma")}
    return {"award": award, "supplier_packet": packet, "wallets": {b: market.wallet(b) for b in orders}, "orders": orders, "real_money_spent_cents": 0}


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        print(json.dumps(simulate(Path(folder) / "demo.sqlite"), indent=2))
