import sys
from pathlib import Path
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "exchange"))
import upstream


class UpstreamReads(IsolatedAsyncioTestCase):
    async def test_catalogue_and_schema_do_not_contact_the_supplier(self):
        with patch.object(upstream, "_read", new_callable=AsyncMock) as rpc:
            catalog = await upstream.upstream_read("skywatch")
            self.assertEqual(len(catalog["operations"]), 4)
            schema = await upstream.upstream_read("skywatch", "get_offerings")
            self.assertIn("limit", schema["input"]["properties"])
            rpc.assert_not_awaited()

    async def test_only_approved_reads_and_parameters_are_dispatched(self):
        with patch.object(upstream, "_read", new_callable=AsyncMock) as rpc:
            bad = [
                ("cancel_job_tool", {}),
                ("setup_ibm_quantum_account_tool", {}),
                ("get_backend_calibration_tool", {"backend_name": "fake_device"}),
                (
                    "get_coupling_map_tool",
                    {"backend_name": "ibm_kingston", "account": "test"},
                ),
            ]
            for name, args in bad:
                with self.subTest(operation=name), self.assertRaises(ValueError):
                    await upstream.upstream_read("ibm-quantum", name, args)
            rpc.assert_not_awaited()
            rpc.return_value.structuredContent = {
                "status": "success",
                "backend_name": "ibm_kingston",
            }
            result = await upstream.upstream_read(
                "ibm-quantum", "least_busy_backend_tool", {}
            )
            rpc.assert_awaited_once_with("ibm-quantum", "least_busy_backend_tool", {})
            self.assertEqual(result["data"]["backend_name"], "ibm_kingston")
