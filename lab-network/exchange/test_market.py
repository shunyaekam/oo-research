import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from demo import offer, simulate
from market import Market


class MarketTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "market.sqlite"
        self.now = 90
        self.m = Market(self.path, lambda: self.now)
        self.lot = offer()["lot"]
        self.m.offer(**offer())
        self.m.grant("a", 1000)

    def test_complete_transaction(self):
        out = simulate(self.path.with_name("other.sqlite"))
        a, b, c = out["orders"].values()
        self.assertEqual([a["settled_paper_cents"], b["settled_paper_cents"], c["settled_paper_cents"]], [389, 311, 0])
        self.assertEqual([a["decision"], b["decision"], c["state"]], ["supported", "contradicted", "unfilled"])
        self.assertEqual(a["receipt"]["sha256"], b["receipt"]["sha256"])

    def test_unreported_and_unfunded(self):
        self.m.bid(self.lot, "a", "red-standard", 900, 0.4)
        self.m.offer(**dict(offer(), lot="next", closes=181, starts=200, finishes=210))
        with self.assertRaises(ValueError):
            self.m.bid("next", "a", "red-standard", 101, 0.4)
        self.now = 101
        self.m.clear(self.lot)
        self.assertEqual(self.m.wallet("a")["held_paper_cents"], 600)
        self.now = 100000
        for _ in range(2):
            self.m.expire(self.lot)
        self.assertEqual(self.m.wallet("a"), {"available_paper_cents":1000, "held_paper_cents":0})

    def test_overlap_cap_and_cutoff(self):
        with self.assertRaises(ValueError):
            self.m.offer(**dict(offer(), lot="another"))
        self.m.bid(self.lot, "a", "red-standard", 250, 1)
        with self.assertRaises(ValueError):
            self.m.bid(self.lot, "a", "red-standard", 1000, 1)
        with self.assertRaises(ValueError):
            self.m.clear(self.lot)
        self.now = 101
        with self.assertRaises(ValueError):
            self.m.bid(self.lot, "b", "blue-standard", 777, 1)
        self.assertEqual(self.m.clear(self.lot)["state"], "unsold")

    def test_concurrent_retries_and_evidence(self):
        def place(_):
            return self.m.bid(self.lot, "a", "red-standard", 800, 0.4)
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(place, range(8)))
        self.now = 110
        with ThreadPoolExecutor(4) as pool:
            awards = list(pool.map(lambda _: self.m.clear(self.lot), range(8)))
        self.assertTrue(all(a["price_cents"] == 600 for a in awards))
        self.now = 180
        result = dict(run_id="r", calibration="c", readings_au=[0.6]*3, u95_au=0.03, provenance="instrument")
        with self.assertRaises(ValueError):
            self.m.report(self.lot, **result)
        meta = dict(instrument=offer()["instrument"], blank=offer()["blank"], method=offer()["method"],
                    wavelength_nm=520, sample="red-standard", raw_sha256="0"*64,
                    raw_uri="https://example.org/fixture", measured_at=170)
        for _ in range(2):
            self.m.report(self.lot, **result, acquisition=meta)
        self.assertEqual(self.m.order(self.lot, "a")["decision"], "inconclusive")
        self.assertEqual(self.m.wallet("a")["available_paper_cents"], 1000)
        with self.assertRaises(ValueError):
            self.m.report(self.lot, **dict(result, u95_au=0.01), acquisition=meta)


if __name__ == "__main__":
    unittest.main()
