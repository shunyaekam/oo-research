import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root / "exchange"), str(root / "evidence")]
import data_networks as networks
from field_checks import check
from funded_quotes import (
    QuoteGroup,
    SupplierQuote,
    allocate_lab_budget,
    compare_specimen_quotes,
)


class DataNetworks(TestCase):
    def test_scope_and_unknown_source(self):
        self.assertGreater(
            networks.list_data_sources(network="gbif")["matching_sources"], 1000
        )
        with patch.object(
            networks, "request", side_effect=AssertionError("Unexpected network I/O")
        ):
            self.assertEqual(
                networks.search_data_networks(source_ids=["dataverse:example.invalid"])[
                    "results"
                ][0]["status"],
                "unknown_source",
            )
            with self.assertRaises(ValueError):
                networks.read_network_record("cmr:POCLOUD", "C12-ANOTHER")
            with self.assertRaises(ValueError):
                networks.observation(
                    {"basisOfRecord": "HUMAN_OBSERVATION", "publishingOrgKey": "other"},
                    "required",
                )

    def test_digest_failure(self):
        with patch.object(networks, "repository_bytes", return_value=(b"wrong", {})):
            r = networks.read_repository_file(
                "dataverse:borealisdata.ca", 1, "MD5", "0" * 32
            )
        self.assertEqual(r["status"], "checksum_mismatch")
        self.assertNotIn("text", r)

    def test_locale_and_replay(self):
        q = {
            "question": "Did the maximum exceed 20?",
            "evidence": "recorded_value",
            "source": "https://example.org/d",
            "csv_text": "day;max\n1;20,53\n",
            "delimiter": ";",
            "decimal_mark": ",",
            "match": {"day": "1"},
            "column": "max",
            "op": "gt",
            "unit": "C",
            "threshold": 20,
        }
        self.assertEqual(check(q)["recorded_value"], "20.53")
        self.assertEqual(
            check(dict(q, expected_sha256="changed"))["status"], "unresolved"
        )

    def test_only_complete_affordable_quote_selected(self):
        q = {
            "question": "What is the soil pH?",
            "service": "soil_acidity",
            "evidence": "new_experiment",
            "requirements": {"site": "A"},
            "budget": {"maximum_minor": 50000, "currency": "USD"},
        }
        packet = check(q)["quote_request"]
        when = datetime.now(timezone.utc) + timedelta(days=4)
        good = {
            "supplier": "Sample Lab",
            "source": "https://example.org/q1",
            "request_id": packet["request_id"],
            "total_delivered_minor": 50000,
            "currency": "USD",
            "binding_total": True,
            "supplier_sources_specimen": True,
            "confirms_request_requirements": True,
            "deliverables": packet["deliverables"],
            "valid_until": when,
            "delivery_by": when,
        }
        offers = [
            dict(good, total_delivered_minor=50001),
            dict(good, supplier_sources_specimen=False),
            good,
        ]
        out = compare_specimen_quotes(q, [SupplierQuote(**o) for o in offers])
        self.assertEqual(out["selected"]["input_index"], 2)
        self.assertEqual(out["spent_minor"], 0)
        changed = compare_specimen_quotes(
            dict(q, requirements={"site": "B"}), [SupplierQuote(**good)]
        )
        self.assertIsNone(changed["selected"])

    def test_single_shared_cap(self):
        groups = []
        when = datetime.now(timezone.utc) + timedelta(days=2)
        for site, price in (("A", 45000), ("B", 27000), ("C", 22000)):
            question = {
                "question": "Measure soil pH at " + site,
                "service": "soil_acidity",
                "evidence": "new_experiment",
                "requirements": {"site": site},
                "budget": {"currency": "USD", "maximum_minor": 50000},
            }
            packet = check(question)["quote_request"]
            quote = SupplierQuote(
                supplier="Fixture",
                source="https://example.org/fixture",
                currency="USD",
                total_delivered_minor=price,
                request_id=packet["request_id"],
                binding_total=True,
                supplier_sources_specimen=True,
                confirms_request_requirements=True,
                deliverables=packet["deliverables"],
                valid_until=when,
                delivery_by=when,
            )
            groups.append(QuoteGroup(question=question, quotes=[quote]))
        result = allocate_lab_budget("USD", 50000, groups)
        self.assertEqual([r["input_index"] for r in result["selected"]], [2, 1])
        self.assertEqual(
            (
                result["planned_minor"],
                result["unallocated_minor"],
                result["spent_minor"],
            ),
            (49000, 1000, 0),
        )
        with self.assertRaises(ValueError):
            allocate_lab_budget("USD", 50000, [groups[0], groups[0]])
