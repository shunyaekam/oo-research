import hashlib
import json
import os
import sys
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "exchange"))
import lco_orders as lco

ENV = {
    "TOORUS_LCO_OBSERVE_TOKEN": "observe-test",
    "TOORUS_LCO_ARCHIVE_TOKEN": "archive-test",
    "TOORUS_LCO_PRICE_CENTS": "625",
    "TOORUS_LCO_PROPOSAL": "TEST2026B",
    "TOORUS_LCO_TERMS_APPROVED": "1",
}
PARAMS = {
    "target": "M42",
    "ra_deg": 83.822,
    "dec_deg": -5.391,
    "filter": "rp",
    "exposure_seconds": 30,
    "window_start": "2026-12-05T00:00:00Z",
    "window_end": "2026-12-06T00:00:00Z",
}
REFERENCE = "order_42"
OBSERVED = "2026-12-05T10:00:00Z"


def hdu(cards, data=b""):
    header = "".join(f"{key:<8}= {value:<70}" for key, value in cards) + "END".ljust(80)
    return header.encode().ljust(
        (len(header) + 2879) // 2880 * 2880, b" "
    ) + data.ljust((len(data) + 2879) // 2880 * 2880, b"\0")


class LcoOrdersTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, ENV, clear=True))
        self.now = self.enterContext(
            patch.object(
                lco, "_now", return_value=self.timestamp("2026-12-04T00:00:00Z")
            )
        )
        self.group = lco._payload(
            lco.prepare(lco.PHOTOMETRY, PARAMS), ENV["TOORUS_LCO_PROPOSAL"], REFERENCE
        )
        self.group.update(id=607, state="PENDING")
        self.group["requests"][0].update(id=707, state="PENDING")
        self.handle = {
            "group_id": 607,
            "request_id": 707,
            "proposal": self.group["proposal"],
            "name": self.group["name"],
        }
        self.file = (
            hdu([("SIMPLE", "T"), ("BITPIX", 8), ("NAXIS", 0), ("EXTEND", "T")])
            + hdu(
                [
                    ("XTENSION", "'BINTABLE'"),
                    ("EXTNAME", "'SCI'"),
                    ("BITPIX", 8),
                    ("NAXIS", 2),
                    ("NAXIS1", 1),
                    ("NAXIS2", 1),
                    ("PCOUNT", 0),
                    ("GCOUNT", 1),
                    ("ZIMAGE", "T"),
                    ("REQNUM", 707),
                    ("PROPID", "'TEST2026B'"),
                    ("GROUPID", f"'{self.group['name']}'"),
                    ("OBJECT", "'M42'"),
                    ("DATE-OBS", "'2026-12-05T10:00:00'"),
                    ("EXPTIME", 30.0),
                    ("TELID", "'0m4a'"),
                    ("INSTRUME", "'sq41'"),
                    ("FILTER", "'rp'"),
                ],
                b"\0",
            )
            + hdu(
                [
                    ("XTENSION", "'BINTABLE'"),
                    ("EXTNAME", "'CAT'"),
                    ("BITPIX", 8),
                    ("NAXIS", 2),
                    ("NAXIS1", 8),
                    ("NAXIS2", 1),
                    ("PCOUNT", 0),
                    ("GCOUNT", 1),
                    ("TFIELDS", 1),
                    ("TTYPE1", "'flux'"),
                    ("TFORM1", "'D'"),
                    ("TUNIT1", "'electron'"),
                ],
                bytes(8),
            )
        )
        url = (
            f"https://{lco.FILE_HOST}/sample.fits.fz?X-Amz-Date=20261205T100000Z"
            f"&X-Amz-Expires=172800&X-Amz-Signature={'a' * 64}"
        )
        self.frame = {
            "id": 100,
            "request_id": 707,
            "proposal_id": "TEST2026B",
            "target_name": "M42",
            "primary_optical_element": "rp",
            "configuration_type": "EXPOSE",
            "reduction_level": 91,
            "exposure_time": 30,
            "telescope_id": "0m4a",
            "instrument_id": "sq41",
            "site_id": "elp",
            "observation_date": OBSERVED,
            "observation_id": 123,
            "url": url,
            "version_set": [
                {
                    "id": 9,
                    "url": url,
                    "md5": hashlib.md5(self.file, usedforsecurity=False).hexdigest(),
                }
            ],
        }
        self.read = self.enterContext(
            patch.object(lco, "_read", side_effect=self.mock_read)
        )
        self.archive_rows = [self.frame]

    @staticmethod
    def timestamp(value):
        return datetime.fromisoformat(value).astimezone(UTC)

    def mock_read(self, host, path, *, token=None, body=None, maximum=None):
        if host == lco.OBSERVE:
            self.assertEqual(token, ENV["TOORUS_LCO_OBSERVE_TOKEN"])
            if body:
                self.assertEqual(path, lco.GROUPS)
                self.assertEqual(
                    body["requests"][0]["configurations"][0]["instrument_configs"][0][
                        "exposure_count"
                    ],
                    1,
                )
                self.assertEqual(body["name"], self.group["name"])
            if "?" in path:
                filters = parse_qs(urlsplit(path).query)
                self.assertEqual(
                    filters,
                    {
                        "name": [self.group["name"]],
                        "proposal": [self.group["proposal"]],
                    },
                )
                return json.dumps({"results": [self.group], "next": None}).encode()
            return json.dumps(self.group).encode()
        if host == lco.ARCHIVE:
            self.assertEqual(token, ENV["TOORUS_LCO_ARCHIVE_TOKEN"])
            if "?" in path:
                self.assertEqual(parse_qs(urlsplit(path).query)["request_id"], ["707"])
                return json.dumps({"results": self.archive_rows}).encode()
            self.assertEqual(path, "/frames/100/")
            return json.dumps(self.frame).encode()
        self.assertEqual(host, lco.FILE_HOST)
        self.assertIsNone(token)
        self.assertIsNone(body)
        return self.file

    def completed(self):
        self.group["state"] = self.group["requests"][0]["state"] = "COMPLETED"
        self.now.return_value = self.timestamp(OBSERVED)

    def test_verified_order_delivery(self):
        handle = lco.submit(PARAMS, REFERENCE)
        self.assertEqual(handle, self.handle)
        self.completed()
        result = lco.poll(PARAMS, REFERENCE, handle)
        self.assertEqual(result["state"], "completed")
        self.assertEqual(
            result["result"]["download"]["sha256"],
            hashlib.sha256(self.file).hexdigest(),
        )
        self.assertEqual(
            result["result"]["download"]["expires_at"], "2026-12-07T10:00:00Z"
        )
        self.assertEqual(
            result["result"]["pipeline_source_catalog"],
            {
                "extension": "CAT",
                "row_count": 1,
                "columns": [{"name": "flux", "format": "D", "unit": "electron"}],
            },
        )

    def test_pending_and_failed_groups_do_not_read_archive(self):
        self.assertEqual(lco.poll(PARAMS, REFERENCE, self.handle)["state"], "submitted")
        self.group["requests"][0]["state"] = "WINDOW_EXPIRED"
        self.assertEqual(lco.poll(PARAMS, REFERENCE, self.handle)["state"], "failed")
        self.assertEqual(
            [call.args[0] for call in self.read.call_args_list],
            [lco.OBSERVE, lco.OBSERVE],
        )

    def test_completed_order_does_not_deliver_wrong_archive_frame(self):
        self.completed()
        self.archive_rows = [
            dict(self.frame, request_id=708),
            dict(self.frame, exposure_time=27),
        ]
        self.assertEqual(lco.poll(PARAMS, REFERENCE, self.handle)["state"], "submitted")
        self.now.return_value = self.timestamp("2026-12-10T00:00:00Z")
        self.assertEqual(lco.poll(PARAMS, REFERENCE, self.handle)["state"], "failed")
        self.assertFalse(
            any(call.args[0] == lco.FILE_HOST for call in self.read.call_args_list)
        )

    def test_partner_error_and_unmatched_order_never_complete(self):
        self.completed()
        self.frame["version_set"][0]["md5"] = "a" * 32
        with self.assertRaisesRegex(ValueError, "differs"):
            lco.poll(PARAMS, REFERENCE, self.handle)
        with self.assertRaisesRegex(ValueError, "handle"):
            lco.poll(PARAMS, REFERENCE, {**self.handle, "request_id": 708})
        self.group["requests"][0]["configurations"][0]["target"]["ra"] = 42.0
        with self.assertRaisesRegex(ValueError, "ordered observation"):
            lco.poll(PARAMS, REFERENCE, self.handle)

    def test_verified_bytes_must_contain_the_expected_fits_request(self):
        self.completed()
        self.file = self.file.replace(b"REQNUM  = 707", b"REQNUM  = 708")
        self.frame["version_set"][0]["md5"] = hashlib.md5(
            self.file, usedforsecurity=False
        ).hexdigest()
        with self.assertRaisesRegex(ValueError, "FITS headers"):
            lco.poll(PARAMS, REFERENCE, self.handle)

    def test_lost_acknowledgement_reconciles_via_get_only(self):
        self.read.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            lco.submit(PARAMS, REFERENCE)
        self.read.assert_called_once()
        self.read.side_effect = self.mock_read
        self.assertEqual(lco.reconcile(PARAMS, REFERENCE), self.handle)
        self.assertIsNone(self.read.call_args.kwargs["body"])

    def test_requires_permission_price_proposal_and_both_tokens(self):
        self.assertEqual(lco.offers()[0]["price_cents"], 625)
        with patch.dict(os.environ, {"TOORUS_LCO_PRICE_CENTS": "0"}):
            self.assertTrue(lco.offers()[0]["configured"])
            self.assertEqual(lco.offers()[0]["price_cents"], 0)
        for setting in ENV:
            with self.subTest(setting=setting), patch.dict(os.environ, {setting: ""}):
                self.assertFalse(lco.offers()[0]["configured"])
                with self.assertRaises(lco.SubmissionRejected):
                    lco.submit(PARAMS, REFERENCE)
        self.read.assert_not_called()

    def test_order_parameters_validate_without_http(self):
        self.assertEqual(
            lco.prepare(lco.PHOTOMETRY, dict(PARAMS, filter="RP"))["filter"], "rp"
        )
        for change in (
            {"ra_deg": 360},
            {"dec_deg": True},
            {"filter": "clear"},
            {"exposure_seconds": float("nan")},
            {"window_end": "2026-12-05T00:10:00Z"},
            {"window_start": "2026-12-04T00:00:00Z"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                lco.prepare(lco.PHOTOMETRY, {**PARAMS, **change})
        self.read.assert_not_called()
