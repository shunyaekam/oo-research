import hashlib
import json
import os
import sys
from pathlib import Path
from unittest import TestCase
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "exchange"), str(ROOT / "evidence")]
import research_providers as r

PAID = {"station": "10637", "date": "2025-06-01"}
ENV = {
    "TOORUS_METEOSTAT_RAPIDAPI_KEY": "test-only",
    "TOORUS_METEOSTAT_PRICE_CENTS": "12",
    "TOORUS_METEOSTAT_TERMS_APPROVED": "1",
}


class ResearchProviders(TestCase):
    def test_catalog_and_fixed_operator_price(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(
                [o["configured"] for o in r.offers()], [True, True, False, True, False]
            )
            self.assertIsNone(
                next(o for o in r.offers() if o["id"] == r.HOURLY)["price_cents"]
            )
            with (
                patch.object(
                    r, "_read", side_effect=AssertionError("Unexpected API call")
                ),
                self.assertRaises(ValueError),
            ):
                r.deliver(r.HOURLY, PAID)
        with patch.dict(os.environ, ENV, clear=True):
            self.assertEqual(
                next(o for o in r.offers() if o["id"] == r.HOURLY)["price_cents"], 12
            )
            self.assertTrue(
                next(o for o in r.offers() if o["id"] == r.HOURLY)["configured"]
            )
        with patch.dict(
            os.environ, {**ENV, "TOORUS_METEOSTAT_TERMS_APPROVED": "0"}, clear=True
        ):
            self.assertFalse(
                next(o for o in r.offers() if o["id"] == r.HOURLY)["configured"]
            )

    def test_local_validation(self):
        with patch.object(
            r, "_read", side_effect=AssertionError("Unexpected API call")
        ):
            for params in [
                dict(PAID, url="https://example.com"),
                dict(PAID, station="A&B=2"),
                dict(PAID, date="2025-30-01"),
                dict(PAID, date="2999-01-01"),
                dict(PAID, station=10637),
                dict(PAID, date="20250601"),
            ]:
                with self.subTest(params=params), self.assertRaises(ValueError):
                    r.prepare(r.HOURLY, params)
            self.assertEqual(r.prepare(r.HOURLY, PAID), PAID)

    def test_paid_observations_and_no_key_in_receipt(self):
        raw = json.dumps(
            {
                "data": [
                    {
                        "time": "2025-06-01 03:00:00",
                        "temp": 0.0,
                        "prcp": 0,
                        "wpgt": None,
                    },
                    {"time": "2025-06-01 07:00:00", "temp": 12},
                ]
            }
        ).encode()
        with (
            patch.dict(os.environ, ENV, clear=True),
            patch.object(r, "_read", return_value=raw) as call,
        ):
            out = r.deliver(r.HOURLY, PAID)
        call.assert_called_once()
        self.assertIn("model=false", call.call_args.args[1])
        self.assertEqual(call.call_args.args[3]["X-RapidAPI-Key"], "test-only")
        self.assertEqual(out["records"][0]["values"], {"temp": 0.0, "prcp": 0})
        self.assertEqual(out["units"]["temp"], "°C")
        self.assertEqual(out["source_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertNotIn("test-only", json.dumps(out))

    def test_reject_empty_duplicate_and_out_of_scope_data(self):
        sample = {"time": "2025-06-01 01:00:00", "temp": 2}
        for rows in (
            [],
            [sample, sample],
            [dict(sample, time="2025-06-02 01:00:00")],
            [dict(sample, temp=None)],
            [dict(sample, station="OTHER")],
            [dict(sample, temp=True)],
            [dict(sample, temp=float("nan"))],
        ):
            with (
                self.subTest(rows=rows),
                patch.dict(os.environ, ENV, clear=True),
                patch.object(
                    r, "_read", return_value=json.dumps({"data": rows}).encode()
                ) as call,
            ):
                with self.assertRaises(ValueError):
                    r.deliver(r.HOURLY, PAID)
                call.assert_called_once()

    def test_timeout_redirect_or_quota_do_not_repeat(self):
        for status in (302, 403, 429, 500):
            fake = MagicMock()
            fake.return_value.getresponse.return_value.status = status
            with (
                patch.dict(os.environ, ENV, clear=True),
                patch.object(r, "HTTPSConnection", fake),
                self.assertRaises(RuntimeError),
            ):
                r.deliver(r.HOURLY, PAID)
            fake.return_value.request.assert_called_once()
            fake.return_value.close.assert_called_once()
        with (
            patch.dict(os.environ, ENV, clear=True),
            patch.object(r, "_read", side_effect=TimeoutError) as call,
            self.assertRaises(TimeoutError),
        ):
            r.deliver(r.HOURLY, PAID)
        call.assert_called_once()

    def test_tide_excludes_preliminary_and_inferred(self):
        values = [
            {"q": "v", "f": "0,0,0,0", "v": "0.000", "t": "2025-06-01 00:00"},
            {"q": "v", "f": "1,0,0,0", "v": "1.000", "t": "2025-06-01 00:06"},
            {"q": "p", "f": "0,0,0,0", "v": "1.100", "t": "2025-06-01 00:12"},
        ]
        params = {"station": "8518750", "date": "2025-06-01"}
        raw = json.dumps(
            {"metadata": {"id": params["station"]}, "data": values}
        ).encode()
        with patch.object(r, "_read", return_value=raw) as call:
            out = r.deliver(r.TIDE, params)
        call.assert_called_once()
        self.assertEqual(
            out["records"], [{"time_utc": "2025-06-01T00:00:00Z", "value": 0.0}]
        )
        self.assertEqual(out["datum"], "MLLW")

    def test_ghcn_quality_and_scope(self):
        params = {"station": "USW00094728", "date": "2025-06-01", "element": "TMAX"}
        sample = {
            "STATION": params["station"],
            "DATE": params["date"],
            "TMAX": "0",
            "TMAX_ATTRIBUTES": ",,W,",
        }
        with patch.object(r, "_read", return_value=json.dumps([sample]).encode()):
            out = r.deliver(r.DAILY, params)
            self.assertEqual(out["records"][0]["value"], 0.0)
        for bad in [
            dict(sample, TMAX_ATTRIBUTES=",X,W,"),
            dict(sample, STATION="OTHER"),
        ]:
            with (
                patch.object(r, "_read", return_value=json.dumps([bad]).encode()),
                self.assertRaises(ValueError),
            ):
                r.deliver(r.DAILY, params)
