"""Owner entry point: recorded mode must work without a live run or robot."""
import json
from pathlib import Path
import re
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import start
from lab import history_store as history


class DemoTests(unittest.TestCase):
    def test_tampered_three_package_is_rejected_before_extraction(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "package-lock"):
                start.unpack_three(b"wrong bytes", "sha512-unknown", Path(folder))
            self.assertFalse(list(Path(folder).iterdir()))

    def test_browser_links_and_data_use_the_sealed_batches(self):
        with start.Lab(0, False, handler=start.Replay) as server:
            server.recordings = start.demo_files()
            server.modules = start.THREE
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()

            def read(path):
                with urlopen(server.origin + path, timeout=5) as response:
                    return response.read()

            try:
                self.assertIn(b"<html data-replay", read("/?lab&lang=en"))
                for kind, ident in start.DEMO.items():
                    self.assertEqual(json.loads(read("/" + kind + ".json"))["archiveId"], ident)
                for name in ("sprint-walk.bin", "round-251.bin", "chorus.wav"):
                    self.assertEqual(read("/"+name+"?v=demo"),
                                     history.resource(server.recordings["/"+name], name))
                for ident in set(re.findall(history.ID, (start.ROOT/"web/catalog.js").read_text())):
                    self.assertTrue(history.resource(ident, "behaviors.json"))
                with patch.object(server, "start_batch") as launch:
                    for route in ("/run", "/drive"):
                        with self.assertRaises(HTTPError) as failure:
                            urlopen(Request(server.origin+route, data=b"{}",
                                            headers={"Origin": server.origin, "X-Microduck": "run"}))
                        self.assertEqual(failure.exception.code, 405)
                        failure.exception.close()
                    launch.assert_not_called()
                for route in ("/.env", "/../.env", "/duckvoice/../.env", "/demo-zero-other-0.bin"):
                    with self.assertRaises(HTTPError) as failure:
                        read(route)
                    self.assertEqual(failure.exception.code, 404)
                    failure.exception.close()
            finally:
                server.shutdown()
                thread.join()
