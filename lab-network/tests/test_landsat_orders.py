import copy
import hashlib
import json
import os
import struct
import sys
import zlib
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "exchange"))
import landsat_orders as landsat
import research_providers as providers

DAY = "2019-06-20"
ENV = {
    "TOORUS_LANDSAT_AWS_PROFILE": "calibration-only",
    "TOORUS_LANDSAT_PRICE_CENTS": "5",
    "TOORUS_LANDSAT_REQUESTER_PAYS_APPROVED": "1",
}


class LandsatOrders(TestCase):
    def test_only_registered_dates_and_fixed_footprint(self):
        scenes = landsat.catalog()["scenes"]
        self.assertEqual(len({tuple(s["upper_left_edge_m"]) for s in scenes}), 1)
        self.assertEqual(len(scenes), 3)
        for bad in [
            {"date": "2026-06-01"},
            {"date": DAY, "longitude": 0},
            {"date": DAY, "key": "x"},
            None,
        ]:
            with self.assertRaises(ValueError):
                landsat.prepare(bad)
        with (
            patch.dict(os.environ, {}, clear=True),
            patch.object(landsat, "aws_tile", side_effect=AssertionError),
        ):
            with self.assertRaises(ValueError):
                providers.deliver(landsat.SERVICE, {"date": DAY})
            self.assertTrue(landsat.free_offer()["configured"])
            self.assertEqual(landsat.free_offer()["price_cents"], 0)

    def test_aws_range_charge_and_science_are_verified(self):
        data = copy.deepcopy(landsat.catalog())
        scene = data["scenes"][0]
        asset = scene["assets"]["red"]
        dn = 20000
        one = struct.pack("<H", dn)
        tile = zlib.compress(one * 256 * 256)
        n = len(tile)
        asset.update(
            length=n,
            offset=150,
            full_size=9999,
            tile_sha256=hashlib.sha256(tile).hexdigest(),
        )
        scene.update(
            audited_dn_sum=dn * 1024,
            sample_dn_sha256=hashlib.sha256(one * 1024).hexdigest(),
        )

        def dispatch(cmd, **kw):
            self.assertEqual(kw["env"]["AWS_MAX_ATTEMPTS"], "1")
            self.assertIn("requester", cmd)
            self.assertIn("https://s3.us-west-2.amazonaws.com", cmd)
            self.assertIn(f"bytes=150-{149 + n}", cmd)
            Path(cmd[-1]).write_bytes(tile)
            return SimpleNamespace(
                returncode=0,
                stdout=json.dumps(
                    {
                        "ContentLength": n,
                        "ContentRange": f"bytes 150-{149 + n}/9999",
                        "RequestCharged": "requester",
                        "ETag": "example",
                    }
                ),
            )

        with (
            patch.dict(os.environ, ENV, clear=True),
            patch.object(landsat.shutil, "which", return_value="/bin/aws"),
            patch.object(landsat, "catalog", return_value=data),
            patch.object(landsat.subprocess, "run", side_effect=dispatch) as call,
        ):
            result = providers.deliver(landsat.SERVICE, {"date": DAY})
            call.assert_called_once()
            self.assertAlmostEqual(result["records"][0]["value"], 0.35)
            self.assertEqual(result["records"][0]["record_count"], 1024)
            self.assertEqual(result["delivery"]["RequestCharged"], "requester")
            self.assertNotIn(tile.hex(), json.dumps(result))
        with self.assertRaises(ValueError):
            landsat.summarize(scene, tile[:-1] + b"x")
        scene["audited_dn_sum"] += 1
        with self.assertRaises(ValueError):
            landsat.summarize(scene, tile)

    def test_aws_failure_never_repeats(self):
        a = landsat.catalog()["scenes"][0]["assets"]["red"]
        with (
            patch.dict(os.environ, ENV, clear=True),
            patch.object(
                landsat.subprocess, "run", return_value=SimpleNamespace(returncode=1)
            ) as command,
        ):
            with self.assertRaises(RuntimeError):
                landsat.aws_tile(a)
            command.assert_called_once()
        with (
            patch.object(landsat.subprocess, "run", side_effect=AssertionError),
            self.assertRaises(ValueError),
        ):
            landsat.aws_tile({**a, "s3_uri": "s3://other-bucket/other-key"})

    def test_free_signer_cannot_redirect_reads(self):
        first = MagicMock()
        first.getresponse.return_value.status = 200
        first.getresponse.return_value.read.return_value = (
            b'{"href":"https://example.net/image?signature=temp"}'
        )
        with patch.object(landsat, "HTTPSConnection", return_value=first) as connect:
            with self.assertRaises(ValueError):
                landsat.mirror_tile(landsat.catalog()["scenes"][0]["assets"]["red"])
            connect.assert_called_once_with(
                "planetarycomputer.microsoft.com", timeout=20
            )
