"""branex draft against a stand-in model: the first answer has a problem, the second fixes it."""
import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

LIB = Path(__file__).parent.parent / "src/branex/library/help-desk"


def answer(slug, broken):
    spec = (LIB / "help-desk.brane").read_text(encoding="utf-8").replace("brane_id: help-desk", f"brane_id: {slug}")
    if broken:
        spec = spec.replace("billing = payments or refunds or", "billing = payments, refunds or")
    files = [f"=== {slug}.brane\n{spec}"]
    for f in sorted((LIB / "rules").iterdir()):
        files.append(f"=== rules/{f.name}\n{f.read_text(encoding='utf-8')}")
    return "\n".join(files)


class Model(BaseHTTPRequestHandler):
    calls = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        Model.calls.append(body)
        text = answer("tool-shed", broken=len(Model.calls) == 1)
        out = json.dumps({"choices": [{"message": {"role": "assistant", "content": text}}]}).encode()
        self.send_response(200); self.send_header("content-type", "application/json"); self.end_headers(); self.wfile.write(out)

    def log_message(self, *a):
        pass


class TestDraft(unittest.TestCase):
    def test_draft_loops_until_check_says_ok(self):
        srv = HTTPServer(("127.0.0.1", 0), Model)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        old = os.getcwd()
        with tempfile.TemporaryDirectory() as d:
            os.chdir(d)
            os.environ.update(BRANEX_LLM_URL=f"http://127.0.0.1:{srv.server_port}/v1", BRANEX_LLM_MODEL="stand-in")
            try:
                from branex.draft import draft
                import contextlib, io
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(draft("a tool shed for a street", "tool-shed", "help-desk", 3), 0)
                self.assertEqual(len(Model.calls), 2)
                self.assertIn("A description can't contain a comma", Model.calls[1]["messages"][-1]["content"])
                self.assertTrue(Path("tool-shed/tool-shed.brane").is_file())
                self.assertTrue(Path("tool-shed/rules/sure-enough.json").is_file())
            finally:
                os.chdir(old)
                srv.shutdown()


class TestAgentsCopy(unittest.TestCase):
    def test_the_packaged_agents_md_is_the_repository_one(self):
        root = Path(__file__).parent.parent
        self.assertEqual((root / "AGENTS.md").read_text(encoding="utf-8"), (root / "src/branex/guides/AGENTS.md").read_text(encoding="utf-8"),
                         "copy AGENTS.md to src/branex/guides/AGENTS.md")


class TestExport(unittest.TestCase):
    def test_export_writes_the_whole_journal_and_constants(self):
        from unittest import mock
        from branex import cli
        lines = [{"seq": 1, "from": "customer:ana", "to": "desk", "kind": "Ticket", "decision": "accepted", "reason": "", "fields": {"id": 1}},
                 {"seq": 2, "from": "desk", "to": None, "kind": "Ask", "decision": "proposed", "reason": "…", "fields": {"department": "billing"}}]
        with tempfile.TemporaryDirectory() as d, \
             mock.patch("branex.client.journal", return_value=(200, {"journal": lines})), \
             mock.patch("branex.client.constants", return_value=(200, {"constants": {"currency": "USD"}})):
            import contextlib, io
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cli.cmd_export("my-desk", d), 0)
            got = [json.loads(l) for l in (Path(d) / "journal.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual([l["seq"] for l in got], [1, 2])
            self.assertIn("USD", (Path(d) / "constants.json").read_text(encoding="utf-8"))
