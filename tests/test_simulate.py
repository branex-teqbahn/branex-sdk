"""branex simulate: every dataset fits its spec, and a run reads back as a story."""
import contextlib
import io
import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib import resources
from pathlib import Path

from branex.cli import load, main
from branex.guide import check_steps
from branex.spec import split_list


def every_start():
    root = resources.files("branex")
    for group in ("library", "examples"):
        for e in root.joinpath(group).iterdir():
            if e.is_dir():
                spec = next(Path(str(e)).glob("*.brane"))
                yield e.name, spec, Path(str(e)) / "dataset.json"


class Desk(BaseHTTPRequestHandler):
    """A stand-in help desk: every ticket is accepted, the decision model proposes, and unsure tickets are refused."""
    lines = []

    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers["content-length"])))
        t, L = b.get("type"), Desk.lines
        if t == "session":
            out = {"ok": True, "session_id": "s-" + b["sender"], "sender": b["sender"]}
        elif t == "message":
            sender = b["session_id"][2:]
            first = {"seq": len(L) + 1, "from": sender, "to": "desk", "kind": "Ticket", "decision": "accepted", "reason": "", "fields": b["fields"]}
            sure = 0.4 if len(b["fields"].get("body", "")) < 20 else 0.93
            L.append(first)
            L.append({"seq": len(L) + 1, "from": "desk", "to": None, "kind": "Ask", "decision": "proposed",
                      "fields": {"department": "billing", "department_p": sure, "urgency": 1.4, "urgency_p": 0.5}, "reason": "proposes"})
            if sure < 0.5:
                L.append({"seq": len(L) + 1, "from": "desk", "to": None, "kind": "Ticket", "decision": "refused",
                          "fields": {}, "reason": f"refused by desk: rule sure-enough answered FAIL for '{sender}'"})
            else:
                L.append({"seq": len(L) + 1, "from": "desk", "to": "router", "kind": "Route", "decision": "accepted", "fields": {"priority": 2}, "reason": ""})
            out = {**first, "asking": False}
        elif t == "journal":
            out = {"journal": [l for l in L if l["seq"] > b.get("since", 0)]}
        elif t == "report":
            out = {"seq": len(L), "decision": "accepted", "result": {"fields": ["department", "tickets"], "rows": [["billing", 3]], "ms": 2}}
        else:
            out = {"seq": len(L), "memories": [{"score": 0.61, "memory": {"sender": "customer:mara", "kind": "Ticket", "fields": {}}}]}
        data = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


class TestDatasets(unittest.TestCase):
    def test_every_start_has_a_dataset_that_fits_its_spec(self):
        seen = 0
        for name, spec_file, data in every_start():
            seen += 1
            self.assertTrue(data.is_file(), name)
            spec, problems = load(spec_file)
            d = json.loads(data.read_text(encoding="utf-8"))
            self.assertTrue(d.get("about"), name)
            steps = d["steps"]
            self.assertGreaterEqual(len(steps), 20, name)
            self.assertEqual(check_steps(spec, steps), [], name)
            fields = {m.name: {x.split(":")[0].strip() for x in split_list(m.fields.get("fields", "")) if ":" in x} for m in spec.messages.values()}
            for i, s in enumerate(steps, 1):
                if "send" in s:
                    self.assertEqual(set(s["fields"]), fields[s["send"]], f"{name} step {i}")
            asks = sum(len(split_list(v)) * sum(1 for s in steps if s.get("send") == k[4:])
                       for a in spec.agents.values() for k, v in a.fields.items() if k.startswith("ask "))
            self.assertLessEqual(asks, 50, f"{name}: {asks} asks would not fit early access's 60 an hour with room to spare")
        self.assertEqual(seen, 14)

    def test_new_from_carries_the_dataset(self):
        with tempfile.TemporaryDirectory() as d:
            cwd = os.getcwd()
            os.chdir(d)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(main(["new", "My Desk", "--from", "help-desk"]), 0)
                self.assertTrue(Path("my-desk/dataset.json").is_file())
            finally:
                os.chdir(cwd)


class TestSimulate(unittest.TestCase):
    def test_a_run_reads_back_as_a_story(self):
        from unittest import mock
        Desk.lines = []
        srv = HTTPServer(("127.0.0.1", 0), Desk)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"BRANEX_HOST": f"http://127.0.0.1:{srv.server_port}", "BRANEX_KEY": "bx-test"}):
                cwd = os.getcwd()
                os.chdir(d)
                try:
                    with contextlib.redirect_stdout(io.StringIO()):
                        main(["new", "My Desk", "--from", "help-desk"])
                    out = io.StringIO()
                    with contextlib.redirect_stdout(out):
                        self.assertEqual(main(["simulate", "my-desk/my-desk.brane"]), 0)
                    text = out.getvalue()
                    self.assertIn("playing 27 steps from dataset.json", text)
                    self.assertIn("report my-tickets", text)      # the story ends with a customer asking for their own
                    self.assertIn("proposed department=billing 93%", text)
                    self.assertIn("REFUSED by sure-enough", text)
                    self.assertIn("Route to router", text)
                    self.assertIn("the decision model on department: billing", text)
                    self.assertIn("rule sure-enough refused", text)
                    self.assertTrue(Path("my-desk/my-desk-ontology/ontology.html").is_file())
                    self.assertNotIn("bx-test", text)
                finally:
                    os.chdir(cwd)
        finally:
            srv.shutdown()
            srv.server_close()

    def test_no_dataset_says_where_to_find_one(self):
        with tempfile.TemporaryDirectory() as d:
            cwd = os.getcwd()
            os.chdir(d)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    main(["new", "My Desk", "--from", "help-desk"])
                Path("my-desk/dataset.json").unlink()
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(main(["simulate", "my-desk/my-desk.brane"]), 2)
                self.assertIn("branex new --from", out.getvalue())
            finally:
                os.chdir(cwd)


class TestYesOrNo(unittest.TestCase):
    def test_a_yes_or_no_reads_as_leaning_yes_or_no(self):
        from branex.ontology import build, render
        from branex.simulate import story, summary
        spec, _ = load(next(p for n, p, _ in every_start() if n == "tutoring"))
        lines = [{"seq": i, "from": "inbox", "kind": "Ask", "decision": "proposed",
                  "fields": {"subject": "math", "subject_p": 0.9, "exam": u, "exam_p": max(u, 1 - u)}}
                 for i, u in enumerate([0.1, 0.54, 0.2, 0.53, 0.09], 1)]
        self.assertIn("the decision model on exam: 5 answers, 2 leaning yes, 3 leaning no", summary(spec, lines))
        page = render(build(spec, {}, lines, "x"))
        self.assertIn("2 leaning yes, 3 leaning no", page)
        step = {"send": "HelpRequest", "got": {"code": 200, "body": {"decision": "accepted"}}, "then": [lines[1]]}
        self.assertIn("exam=yes 54%", story(spec, step))


if __name__ == "__main__":
    unittest.main()
