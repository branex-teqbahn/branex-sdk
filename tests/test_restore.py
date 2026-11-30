"""branex retired and branex restore: a retired Brane is listed, and comes back through the one door."""
import contextlib
import io
import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

from branex.cli import main


class Shelf(BaseHTTPRequestHandler):
    calls = []

    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers["content-length"])))
        Shelf.calls.append(b)
        if b["type"] == "retired":
            out, code = {"ok": True, "retired": [{"brane": "anas-bakery", "kept": "anas-bakery-1795988157", "at": 1795988157, "journal_lines": 54}]}, 200
        elif b["type"] == "journal" and b.get("brane") == "running-one":
            out, code = {"brane": "running-one", "journal": []}, 200
        elif b["type"] == "restore" and b["brane"] == "anas-bakery":
            out, code = {"ok": True, "restored": "anas-bakery", "from": "retired/anas-bakery-1795988157"}, 200
        else:
            out, code = {"ok": False, "problems": [f"no retired Brane {b.get('brane')} of yours. branex retired lists the ones you can bring back"]}, 404
        data = json.dumps(out).encode()
        self.send_response(code); self.send_header("content-type", "application/json"); self.end_headers(); self.wfile.write(data)

    def log_message(self, *a):
        pass


class TestRestore(unittest.TestCase):
    def setUp(self):
        Shelf.calls = []
        self.srv = HTTPServer(("127.0.0.1", 0), Shelf)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.env = mock.patch.dict(os.environ, {"BRANEX_HOST": f"http://127.0.0.1:{self.srv.server_port}", "BRANEX_KEY": "bx-test"})
        self.env.start()

    def tearDown(self):
        self.env.stop(); self.srv.shutdown(); self.srv.server_close()

    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(list(args))
        return code, out.getvalue()

    def test_retired_lists_and_restore_brings_back(self):
        code, text = self.run_cli("retired")
        self.assertEqual(code, 0)
        self.assertIn("anas-bakery", text)
        self.assertIn("54", text)
        self.assertIn("branex restore <brane>", text)
        code, text = self.run_cli("restore", "anas-bakery")
        self.assertEqual(code, 0)
        self.assertIn("alive again", text)
        self.assertEqual(Shelf.calls[-1], {"type": "restore", "brane": "anas-bakery"})

    def test_a_brane_not_yours_is_refused_with_the_reason(self):
        code, text = self.run_cli("restore", "someone-else", "--kept", "someone-else-1")
        self.assertEqual(code, 1)
        self.assertIn("branex retired lists", text)
        self.assertEqual([c for c in Shelf.calls if c["type"] == "restore"][-1]["kept"], "someone-else-1")

    def test_restoring_a_running_brane_says_it_is_running(self):
        code, text = self.run_cli("restore", "running-one")
        self.assertEqual(code, 1)
        self.assertIn("running-one is running now", text)


if __name__ == "__main__":
    unittest.main()
