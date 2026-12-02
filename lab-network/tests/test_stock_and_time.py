import base64
import io
import json
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest import TestCase, mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "exchange"))
import reference_clock as clock
import stock_optics as optics


class ClockTests(TestCase):
    def test_real_receipts_replay_and_tamper(self):
        path = (
            Path(__file__).resolve().parents[2]
            / "toorus/routes/reference-clock-receipts.json"
        )
        for row in json.loads(path.read_text()):
            self.assertEqual(clock.verify_clock_receipt(row), row["result"])
            with self.assertRaises(ValueError):
                clock.verify_clock_receipt(dict(row, sent_ns=row["sent_ns"] + 1000000))

    def test_repeat_and_conflicting_round(self):
        with (
            tempfile.TemporaryDirectory() as root,
            mock.patch.dict(os.environ, TOORUS_CLOCK_STATE=root),
            mock.patch.object(clock, "acquire", side_effect=OSError) as acquire,
        ):
            first = clock.measure_reference_clock("round")
            self.assertEqual(clock.measure_reference_clock("round"), first)
            self.assertEqual(acquire.call_count, 1)
            with self.assertRaises(ValueError):
                clock.measure_reference_clock("round", "PTB")
            with self.assertRaises(ValueError):
                clock.measure_reference_clock("another")


class StockTests(TestCase):
    def test_supplier_owned_specimen_and_single_acquisition(self):
        from PIL import Image

        stream = io.BytesIO()
        Image.new("RGB", (30, 20), (80, 110, 140)).save(stream, "JPEG")
        jpeg = stream.getvalue()
        calls = []

        class Device(BaseHTTPRequestHandler):
            def do_POST(self):
                calls.append(
                    (
                        self.path,
                        json.loads(
                            self.rfile.read(int(self.headers["Content-Length"]))
                        ),
                    )
                )
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.end_headers()
                self.wfile.write(jpeg)

            def log_message(self, *args):
                pass

        with (
            ThreadingHTTPServer(("127.0.0.1", 0), Device) as server,
            tempfile.TemporaryDirectory() as root,
        ):
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            path = Path(root) / "stock.json"
            attrs = {
                "lot": "fixture1",
                "material": "quartz",
                "sample_id": "supplier-001",
                "supplier": "Test supplier",
                "instrument": "fixture",
                "mode": "fixture",
                "buyer_cost_cents": 0,
                "valid_until": "2099-01-01T00:00:00Z",
                "api_base": f"http://127.0.0.1:{server.server_port}/api/v2",
            }
            path.write_text(json.dumps({"lots": [attrs]}))
            try:
                with mock.patch.dict(os.environ, TOORUS_OPTICS_STOCK=str(path)):
                    lot = optics.list_stocked_optics("quartz")["lots"][0]
                    self.assertNotIn("api_base", lot)

                    def capture(_):
                        return optics.capture_stocked_optics(
                            lot["lot"], "round", "Inspect surface"
                        )

                    with ThreadPoolExecutor(2) as pool:
                        list(pool.map(capture, range(2)))
                    row = capture(0)
                    self.assertEqual(row["status"], "fixture_image")
                    self.assertEqual(row["pixels"], [30, 20])
                    self.assertEqual(
                        calls,
                        [
                            (
                                "/api/v2/actions/camera/ram-capture",
                                {"use_video_port": True, "bayer": False},
                            )
                        ],
                    )
                    data = bytearray()
                    while len(data) < row["bytes"]:
                        chunk = optics.read_stocked_image("round", len(data), 113)
                        data.extend(base64.b64decode(chunk["content"]))
                    self.assertEqual(bytes(data), jpeg)
                    self.assertEqual(sha256(data).hexdigest(), row["sha256"])
                    self.assertEqual(optics.list_stocked_optics()["lots"], [])
                    with self.assertRaises(ValueError):
                        optics.capture_stocked_optics(
                            "fixture1", "round2", "Another view"
                        )
            finally:
                server.shutdown()
                thread.join()
