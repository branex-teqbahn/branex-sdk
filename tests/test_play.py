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
        self.assertIn("press Play", out.getvalue())
        self.assertIn('id="play"', page)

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
