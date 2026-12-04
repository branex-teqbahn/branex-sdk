"""Play: the page carries the Brane's story, and plays it through the door as its senders."""
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from branex.cli import main
from branex.spec import parse
from branex.ui import render

try:
    from importlib.resources import files
except ImportError:
    from importlib_resources import files


def lib(name):
    p = files("branex").joinpath(f"library/{name}")
    return p, parse(p.joinpath(f"{name}.brane").read_text(encoding="utf-8"))[0]


def story_of(page):
    line = next(l for l in page.splitlines() if l.startswith("const STORY = "))
    return json.loads(line[len("const STORY = "):].rstrip(";"))


class TestPlay(unittest.TestCase):
    def test_branex_ui_carries_the_story_beside_the_spec(self):
        with tempfile.TemporaryDirectory() as d:
            here = os.getcwd()
            os.chdir(d)
            try:
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(main(["new", "My Desk", "--from", "help-desk"]), 0)
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(main(["ui", "my-desk/my-desk.brane"]), 0)
                page = Path("my-desk/my-desk.html").read_text(encoding="utf-8")
            finally:
                os.chdir(here)
        steps = json.loads(files("branex").joinpath("library/help-desk/dataset.json").read_text(encoding="utf-8"))["steps"]
        self.assertEqual(len(story_of(page)["steps"]), len(steps))
        said = out.getvalue()
        self.assertIn("Press Play its story", said)
        self.assertIn("Key box", said)                      # the step people miss, said plainly
        self.assertIn(os.path.join("my-desk", "my-desk.html"), said)   # as the Builder's own system writes a path
        self.assertIn('id="play"', page)
        self.assertIn('id="keyhint"', page)                 # a start-here line until a key is in
        self.assertIn("/^bxk_[0-9a-f]{64}$/", page)          # a fingerprint pasted as a key is never sent
        self.assertIn("if (KEY && !isKey(KEY)) return", page)
        self.assertIn("For a whole list, a count or a total, run a report", page)
        self.assertIn('id="howmany"', page)
        self.assertIn("history.replaceState", page)            # a key handed over by branex ui leaves the address at once
        self.assertIn("offerSender(l.from)", page)              # customer:sam joins Send as once sam has written in
        self.assertIn("familyHint(", page)                      # a bare sam, refused, is told to try customer:sam

    def test_without_a_story_the_page_has_none(self):
        _, spec = lib("help-desk")
        self.assertIsNone(story_of(render(spec, "https://door.branex.cloud")))

    def test_the_story_is_data_never_markup(self):
        _, spec = lib("help-desk")
        page = render(spec, "https://door.branex.cloud", "", {"about": "</script><b>x", "steps": [{"as": "customer:a", "send": "Ticket", "fields": {}}]})
        self.assertNotIn("</script><b>x", page)
        self.assertEqual(story_of(page)["about"], "</script><b>x")

    def test_a_key_the_door_turns_away_stops_the_story_with_its_reason(self):
        page = (files("branex") / "ui_template.html").read_text(encoding="utf-8")
        self.assertIn("The door won't play this story with the key above", page)
        self.assertIn("Stopped at step", page)
        self.assertIn("lines in the journal", page)

    def test_a_members_brane_points_to_the_terminal(self):
        page = (files("branex") / "ui_template.html").read_text(encoding="utf-8")
        self.assertIn("plays from a terminal, where test tokens are made", page)


if __name__ == "__main__":
    unittest.main()


class TestUiOpens(unittest.TestCase):
    def test_branex_ui_hands_the_key_to_the_page_through_a_private_opener(self):
        # a browser opening a local file can drop what follows #, so the key never rides on the address it is given
        import json, stat, subprocess, webbrowser
        from unittest import mock
        seen = {}

        def browser(url):
            from urllib.parse import unquote, urlparse
            seen["url"] = url
            path = unquote(urlparse(url).path)
            if os.name == "nt" and path.startswith("/"):
                path = path[1:]
            seen["mode"] = stat.S_IMODE(os.stat(path).st_mode)
            seen["html"] = Path(path).read_text(encoding="utf-8")
            return True

        with tempfile.TemporaryDirectory() as d:
            here = os.getcwd(); os.chdir(d)
            key = "bxk_" + "0f" * 32
            try:
                with redirect_stdout(io.StringIO()):
                    main(["new", "My Desk", "--from", "help-desk"])
                out = io.StringIO()
                out.isatty = lambda: True
                with mock.patch.dict(os.environ, {"BRANEX_KEY": key}), mock.patch.object(webbrowser, "open", side_effect=browser), \
                     mock.patch.object(subprocess, "Popen") as tidy, redirect_stdout(out):
                    self.assertEqual(main(["ui", "my-desk/my-desk.brane"]), 0)
                page = (Path(d) / "my-desk" / "my-desk.html").resolve().as_uri()
                with redirect_stdout(io.StringIO()), mock.patch.object(webbrowser, "open") as never:
                    main(["ui", "my-desk/my-desk.brane", "--no-open"])
            finally:
                os.chdir(here)
        self.assertNotIn(key, seen["url"])                                     # the browser is given no key
        self.assertTrue(seen["url"].endswith("/open.html"))
        if os.name != "nt":
            self.assertEqual(seen["mode"], 0o600)                              # the opener is the user's alone
        self.assertIn(json.dumps(page + "#key=" + key), seen["html"])           # it sends the browser on, key after #
        self.assertIn("rmtree", tidy.call_args[0][0][2])                       # and is deleted after
        self.assertIn("already in it", out.getvalue())
        self.assertNotIn(key, out.getvalue())                                  # the key is never printed
        never.assert_not_called()


class TestPageLocks(unittest.TestCase):
    def test_the_address_and_a_known_key_are_locked_and_the_view_can_be_reset(self):
        page = (Path(__file__).resolve().parent.parent / "src" / "branex" / "ui_template.html").read_text(encoding="utf-8")
        self.assertIn('id="host" size="26" readonly', page)                   # the address is never typed over
        self.assertNotIn('localStorage.getItem("branex.host.', page)           # nor remembered from an older page
        self.assertIn('$("devkey").readOnly = locked', page)                   # a known key is shown locked
        self.assertIn('id="otherkey"', page)                                   # with a way to use another
        self.assertIn('id="resetview"', page)                                  # the canvas comes back
        self.assertIn("cy.minZoom(z * 0.5)", page)                             # and can't shrink to a speck
        self.assertIn("didn't deploy", page)                                   # "not your Brane", said plainly
