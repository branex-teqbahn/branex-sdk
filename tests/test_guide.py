"""branex guide: the cheatsheet, from samples and from a stand-in door."""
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

from branex.cli import load, main as cli_main
from branex.guide import check_steps, placeholder_steps


def main(argv):
    with contextlib.redirect_stdout(io.StringIO()):
        return cli_main(argv)


class Door(BaseHTTPRequestHandler):
    seq = 0

    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers["content-length"])))
        t = b.get("type")
        if t == "session":
            out = {"ok": True, "session_id": "s-1", "sender": b["sender"]}
        elif t == "message":
            Door.seq += 1
            if b["kind"] == "Refund":
                out = {"seq": Door.seq, "from": "stranger", "to": None, "kind": "Refund", "decision": "refused",
                       "reason": "stranger may not send Refund", "fields": b["fields"]}
            else:
                out = {"seq": Door.seq, "from": "customer:ana", "to": "shop", "kind": b["kind"], "decision": "accepted",
                       "reason": "", "fields": b["fields"]}
        elif t == "journal":
            out = {"journal": [{"seq": b["since"] + 1, "from": "shop", "to": "oven", "kind": "Bake", "decision": "accepted",
                                "fields": {"order": 1}}] if b["since"] == 1 else []}
        elif t == "report":
            out = {"seq": 9, "decision": "accepted", "result": {"fields": ["day", "cents"], "rows": [["today", 1700]], "ms": 3}}
        else:
            out = {"seq": 10, "memories": [{"score": 0.71, "memory": {"sender": "customer:ana", "kind": "Order", "fields": {"item": "sourdough"}}}]}
        data = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


def lib(name):
    return Path(str(resources.files("branex").joinpath("library", name, f"{name}.brane")))


class TestGuide(unittest.TestCase):
    def test_every_archetype_ships_samples_its_spec_allows(self):
        names = [e.name for e in resources.files("branex").joinpath("library").iterdir() if e.is_dir()]
        self.assertEqual(len(names), 12)
        for n in names:
            spec, problems = load(lib(n))
            steps = json.loads(lib(n).with_name("samples.json").read_text(encoding="utf-8"))["steps"]
            self.assertEqual(check_steps(spec, steps), [], n)
            self.assertTrue(any("recall" in s for s in steps) and any("send" in s for s in steps), n)

    def test_a_spec_without_samples_gets_steps_from_its_types(self):
        spec, _ = load(lib("help-desk"))
        steps = placeholder_steps(spec)
        self.assertEqual(steps[0]["as"], "customer:ana")
        self.assertEqual(check_steps(spec, steps), [])

    def test_a_sample_the_spec_does_not_allow_is_named(self):
        spec, _ = load(lib("help-desk"))
        self.assertEqual(check_steps(spec, [{"as": "owner", "report": "nope"}]), ["step 1: the spec has no report nope"])

    def test_static_guide_fills_in_the_values(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "g.html"
            self.assertEqual(main(["guide", str(lib("help-desk")), "--out", str(out)]), 0)
            page = out.read_text(encoding="utf-8")
            self.assertIn("Refund not received", page)
            self.assertIn("customer:ana", page)
            self.assertIn("--live", page)
            self.assertIn('data-view="tabs"', page)
            self.assertNotIn("__INSIGHT_CSS__", page)

    def test_live_guide_shows_what_came_back(self):
        srv = HTTPServer(("127.0.0.1", 0), Door)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        old = dict(os.environ)
        try:
            os.environ.update(BRANEX_HOST=f"http://127.0.0.1:{srv.server_port}", BRANEX_KEY="bx-test")
            os.environ.pop("BRANEX_MEMBER_TOKEN", None)
            with tempfile.TemporaryDirectory() as d:
                spec = Path(str(resources.files("branex").joinpath("examples", "bakery", "bakery.brane")))
                out = Path(d) / "g.html"
                self.assertEqual(main(["guide", str(spec), "--live", "--out", str(out)]), 0)
                page = out.read_text(encoding="utf-8")
                self.assertIn("stranger may not send Refund", page)
                self.assertIn("Bake", page)
                self.assertIn("1700", page)
                self.assertIn("0.710", page)
                self.assertNotIn("bx-test", page)
        finally:
            os.environ.clear()
            os.environ.update(old)
            srv.shutdown()
            srv.server_close()

    def test_new_from_carries_the_samples(self):
        with tempfile.TemporaryDirectory() as d:
            cwd = os.getcwd()
            os.chdir(d)
            try:
                self.assertEqual(main(["new", "Riverside Desk", "--from", "help-desk"]), 0)
                self.assertTrue(Path("riverside-desk/samples.json").is_file())
            finally:
                os.chdir(cwd)



class TestJournalSummary(unittest.TestCase):
    def test_a_held_message_is_counted(self):
        from unittest import mock
        from branex import cli
        lines = [{"seq": 1, "decision": "accepted"}, {"seq": 2, "decision": "held", "reason": "no answer"},
                 {"seq": 3, "decision": "refused", "reason": "not allowed"}]
        out = io.StringIO()
        with mock.patch("branex.client.journal", return_value=(200, {"journal": lines})), contextlib.redirect_stdout(out):
            cli.cmd_journal("b", 0)
        self.assertIn("3 messages journaled, 1 refused, 1 held, each with its reason", out.getvalue())


class TestKeyWording(unittest.TestCase):
    def test_a_new_key_points_at_the_early_access_issue(self):
        import tempfile
        from unittest import mock
        from branex import keys
        with tempfile.TemporaryDirectory() as d:
            out = io.StringIO()
            with mock.patch.object(keys, "KEY_FILE", Path(d) / "key"), mock.patch.dict(os.environ, {"HOME": d}), contextlib.redirect_stdout(out):
                os.environ.pop("BRANEX_KEY", None)
                self.assertEqual(cli_main(["key", "new", "--name", "ana"]), 0)
            text = out.getvalue()
            self.assertIn("issues/new?template=early-access.md", text)
            self.assertNotIn("administrator", text)
            self.assertNotIn("never leaves", text)


class TestOnlyHttps(unittest.TestCase):
    def test_no_key_travels_over_plain_http_off_the_lan(self):
        from unittest import mock
        from branex import client
        for url, plain in [("http://door.branex.cloud", True), ("https://door.branex.cloud", False),
                           ("http://10.0.0.5:8080", False), ("http://127.0.0.1:9", False),
                           ("http://localhost:8080", False), ("http://192.168.1.4", False), ("http://8.8.8.8", True)]:
            self.assertEqual(client.plain_http(url), plain, url)
        with mock.patch.dict(os.environ, {"BRANEX_HOST": "http://door.branex.cloud", "BRANEX_KEY": "bx-secret"}), \
             mock.patch("urllib.request.urlopen") as opened:
            code, body = client.call("POST", "/message", {"type": "journal"})
            opened.assert_not_called()
        self.assertEqual(code, 0)
        self.assertIn("only over HTTPS", body["problems"][0])


class MemberDoor(BaseHTTPRequestHandler):
    """A stand-in door for a Brane that requires members: a key alone opens no session."""
    sessions, calls = {}, []

    def do_POST(self):
        import base64
        b = json.loads(self.rfile.read(int(self.headers["content-length"])))
        MemberDoor.calls.append(b.get("type"))
        code, out = 200, {}
        if b.get("type") == "session":
            if "token" not in b:
                code, out = 403, {"ok": False, "problems": [f"{b['brane']} requires members: open a session with a token from its sign-in"]}
            else:
                claims = json.loads(base64.urlsafe_b64decode(b["token"].split(".")[1] + "=="))
                sender = ("owner:" if claims.get("role") == "staff" else "customer:") + claims["sub"]
                sid = f"s-{len(MemberDoor.sessions)}"
                MemberDoor.sessions[sid] = sender
                out = {"ok": True, "session_id": sid, "sender": sender}
        elif b.get("type") == "message":
            out = {"seq": len(MemberDoor.calls), "from": MemberDoor.sessions[b["session_id"]], "to": "counter",
                   "kind": b["kind"], "decision": "accepted", "reason": "", "fields": b["fields"]}
        elif b.get("type") == "journal":
            out = {"journal": []}
        elif b.get("type") == "report":
            out = {"seq": 1, "decision": "accepted", "result": {"fields": ["cents"], "rows": [[1700]], "ms": 1}}
        else:
            out = {"seq": 1, "memories": []}
        data = json.dumps(out).encode()
        self.send_response(code)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


class Refusing(BaseHTTPRequestHandler):
    calls = 0

    def do_POST(self):
        self.rfile.read(int(self.headers["content-length"]))
        Refusing.calls += 1
        data = json.dumps({"ok": False, "problems": ["this Builder's key is not known here yet"]}).encode()
        self.send_response(401)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


class TestLiveGuideAsAStranger(unittest.TestCase):
    def serve(self, handler):
        srv = HTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        return f"http://127.0.0.1:{srv.server_port}"

    def test_members_sign_in_with_test_tokens_made_here(self):
        from unittest import mock
        from branex.members import secret_for
        host = self.serve(MemberDoor)
        with tempfile.TemporaryDirectory() as d:
            spec = Path(d) / "bakery.brane"
            src = Path(str(resources.files("branex").joinpath("examples", "members")))
            spec.write_text((src / "bakery.brane").read_text(encoding="utf-8"), encoding="utf-8")
            (Path(d) / "rules").mkdir()
            for r in (src / "rules").iterdir():
                (Path(d) / "rules" / r.name).write_text(r.read_text(encoding="utf-8"), encoding="utf-8")
            (Path(d) / "samples.json").write_text((src / "samples.json").read_text(encoding="utf-8"), encoding="utf-8")
            env = {"BRANEX_HOST": host, "BRANEX_KEY": "bx-test", "BRANEX_KEY_FILE": str(Path(d) / "key")}
            with mock.patch.dict(os.environ, env):
                os.environ.pop("BRANEX_MEMBER_TOKEN", None)
                spec_obj, _ = load(spec)
                secret_for(spec_obj.brane_id, create=True)
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(cli_main(["guide", str(spec), "--live", "--out", str(Path(d) / "g.html")]), 0)
                self.assertNotIn("BRANEX_MEMBER_TOKEN", os.environ)
            self.assertEqual(sorted(set(MemberDoor.sessions.values())), ["customer:ana", "customer:ben", "owner:mo"])
            self.assertNotIn("requires members", out.getvalue())
            self.assertNotIn("bx-test", (Path(d) / "g.html").read_text(encoding="utf-8"))

    def test_a_refusal_for_everything_is_said_once(self):
        from unittest import mock
        host = self.serve(Refusing)
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"BRANEX_HOST": host, "BRANEX_KEY": "bx-unknown"}):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(cli_main(["guide", str(lib("lending-library")), "--live", "--out", str(Path(d) / "g.html")]), 0)
            text = out.getvalue()
            self.assertEqual(Refusing.calls, 1)
            self.assertEqual(text.count("not known here yet"), 1)
            self.assertEqual(text.count("not sent: "), 6)
            self.assertIn("Not sent", (Path(d) / "g.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
