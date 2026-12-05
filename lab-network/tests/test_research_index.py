import hashlib
import json
import sys
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evidence"))
import research_index as index
import zenodo_files as zenodo


class ResearchIndexTests(unittest.TestCase):
    def test_topic_search_and_classification(self):
        row = index.search_research_topics("radio astronomy", limit=1)["topics"][0]
        self.assertGreater(row["dataset_records"], 0)
        other_topic = {"results": [{"primary_topic": {"id": "T999"}, "type": "dataset"}]}
        with patch.object(index, "api", return_value=(other_topic, "", {})):
            with self.assertRaisesRegex(ValueError, "outside"):
                index.topic_datasets(row["id"])

    def test_indicator_zero_missing_and_scope(self):
        key = "SP.DYN.LE00.IN"
        def call(rows):
            with patch.object(index, "request", return_value=(json.dumps([{}, rows]).encode(), {})):
                return index.read_indicator(key, "CAN", 2022)
        row = {"indicator": {"id": key}, "countryiso3code": "CAN", "date": "2022",
               "country": {"value": "Canada"}, "value": 0}
        self.assertEqual(call([row])["value"], 0)
        self.assertEqual(call([dict(row, value=None)])["status"], "no_value")
        self.assertEqual(call(None)["status"], "no_record")
        with self.assertRaisesRegex(ValueError, "did not match"):
            call([dict(row, countryiso3code="USA")])
        with patch.object(index, "request", return_value=(b'[{"message":"invalid"}]', {})):
            with self.assertRaisesRegex(ValueError, "rejected"):
                index.read_indicator(key, "CAN", 2022)

    def test_file_checksum_and_bound(self):
        raw = b"date,value\n2022,0\n"
        headers = Message()
        headers["Content-Type"] = "text/csv"
        item = {"name": "data.csv", "size": len(raw), "checksum": "md5:" + hashlib.md5(raw).hexdigest(),
                "download_url": "https://zenodo.org/api/records/1/files/data.csv/content"}
        doc = {"doi": "10.5281/zenodo.1", "source": "https://zenodo.org/api/records/1", "files": [item]}
        with patch.object(zenodo, "manifest", return_value=doc):
            with patch.object(zenodo, "request", return_value=(raw, headers)):
                self.assertEqual(zenodo.read_zenodo_file(doc["doi"], item["name"])["text"], raw.decode())
                item["checksum"] = "md5:" + "0" * 32
                with self.assertRaisesRegex(ValueError, "does not match"):
                    zenodo.read_zenodo_file(doc["doi"], item["name"])
            item["size"] = zenodo.INLINE_LIMIT + 1
            with patch.object(zenodo, "request", side_effect=AssertionError("unexpected download")):
                self.assertEqual(zenodo.read_zenodo_file(doc["doi"], item["name"])["status"], "external_download_required")

    def test_dataset_identity(self):
        record = {"id": 765, "doi": "10.5281/zenodo.123", "metadata": {"resource_type": {"type": "dataset"}}}
        with patch.object(zenodo, "request", return_value=(json.dumps(record).encode(), {})):
            with self.assertRaisesRegex(ValueError, "requested Zenodo dataset"):
                zenodo.manifest("10.5281/zenodo.765")
