import asyncio
import os
import sys
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import httpx

lab = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(lab / "exchange"))
sys.path.insert(0, str(lab / "registry"))
import supplier_access as s
from seismic import seismic_observation


class SupplierAccessTest(TestCase):
    def test_scientist_uses_operator_bearer_and_returns_public_fields(self):
        def route(request):
            self.assertEqual(str(request.url).split("?")[0], s.SCIENTIST)
            self.assertEqual(request.headers["Authorization"], "Bearer test-only")
            self.assertEqual(request.url.params["q"], "X-ray diffraction")
            return httpx.Response(
                200,
                json={
                    "provider_refs": [
                        {"id": "p", "name": "Example", "private": "hidden"}
                    ]
                },
            )

        client = httpx.AsyncClient(transport=httpx.MockTransport(route))
        with (
            patch.dict(os.environ, {"SCIENTIST_API_TOKEN": "test-only"}),
            patch.object(s.httpx, "AsyncClient", return_value=client),
        ):
            out = asyncio.run(s.scientist_material_suppliers("X-ray diffraction"))
        self.assertEqual(out["suppliers"], [{"id": "p", "name": "Example"}])

    def test_missing_access_and_unregistered_inputs(self):
        with patch.dict(os.environ, {"SCIENTIST_API_TOKEN": ""}):
            self.assertEqual(
                asyncio.run(s.scientist_material_suppliers("X-ray diffraction"))[
                    "status"
                ],
                "operator_access_required",
            )
        with self.assertRaises(ValueError):
            asyncio.run(s.live_material_offer("https://example.com"))
        with self.assertRaises(ValueError):
            asyncio.run(seismic_observation("unknown", "archive", "GE", "MORC"))
