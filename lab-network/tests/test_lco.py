"""Regression tests for the public Las Cumbres Observatory adapter."""

import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evidence"))
import lco


class LcoArchiveTests(TestCase):
    def test_search_encodes_exact_public_name_and_limits_pagination(self):
        with patch.object(
            lco,
            "read",
            return_value=(
                {"results": [{"id": 7}], "count": 3, "next": "unused"},
                {},
            ),
        ) as read:
            result = lco.lco_public_frames(" M 31 ", limit=2)
        self.assertEqual(result["next_offset"], 2)
        self.assertEqual(result["records"][0]["detail_url"], lco.BASE + "frames/7/")
        self.assertEqual(
            parse_qs(urlsplit(read.call_args.args[0]).query),
            {
                "limit": ["2"],
                "offset": ["0"],
                "public": ["true"],
                "target_name_exact": ["M 31"],
                "reduction_level": ["91"],
            },
        )

    def test_detail_preserves_file_checksums_and_filters_headers(self):
        row = {
            "id": 7,
            "url": "https://example.test/file",
            "version_set": [{"id": 10, "md5": "digest", "key": "unneeded"}],
        }
        with patch.object(
            lco,
            "read",
            side_effect=[
                (row, {"sha256": "detail"}),
                (
                    {"data": {"OBJECT": "M 31", "USERID": "unneeded"}},
                    {"sha256": "headers"},
                ),
            ],
        ):
            result = lco.lco_public_frame(7)
        self.assertEqual(result["versions"][0]["md5"], "digest")
        self.assertNotIn("key", result["versions"][0])
        self.assertEqual(result["fits_headers"], {"OBJECT": "M 31"})
        self.assertEqual(result["fits_headers_receipt"], {"sha256": "headers"})

    def test_related_supports_actual_list_response_and_honors_limit(self):
        with patch.object(
            lco, "read", return_value=([{"id": 1}, {"id": 2}], {})
        ) as read:
            result = lco.lco_public_related_frames(7, limit=1)
        read.assert_called_once_with("frames/7/related/")
        self.assertEqual(result["count"], 2)
        self.assertEqual([item["id"] for item in result["records"]], [1])

    def test_thumbnail_resolves_exact_basename_and_filters_wrong_ids(self):
        rows = {
            "count": 2,
            "results": [
                {
                    "id": 11,
                    "frame": 7,
                    "url": "https://example.test/thumb",
                    "key": "unneeded",
                },
                {"id": 12, "frame": 8},
            ],
        }
        with patch.object(
            lco,
            "read",
            side_effect=[
                ({"id": 7, "basename": "some-frame"}, {"sha256": "detail"}),
                (rows, {"sha256": "thumbnail"}),
            ],
        ) as read:
            result = lco.lco_public_thumbnails(7, "small", limit=2)
        self.assertEqual(read.call_args_list[0].args[0], "frames/7/")
        self.assertEqual(
            parse_qs(urlsplit(read.call_args_list[1].args[0]).query),
            {
                "frame_basename": ["some-frame"],
                "limit": ["2"],
                "size": ["small"],
            },
        )
        self.assertEqual([item["id"] for item in result["records"]], [11])
        self.assertNotIn("key", result["records"][0])
        self.assertTrue(result["links_expire"])

    def test_invalid_input_stops_before_network(self):
        with patch.object(lco, "read") as read:
            for func, args in [
                (lco.lco_public_frames, ("",)),
                (lco.lco_public_frame, (True,)),
                (lco.lco_public_related_frames, (1, 21)),
                (lco.lco_public_thumbnails, (1, "other")),
            ]:
                with self.subTest(func=func.__name__), self.assertRaises(ValueError):
                    func(*args)
            read.assert_not_called()
