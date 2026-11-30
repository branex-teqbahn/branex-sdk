"""A tool on loan can't be lent again, and comes back once, from whoever has it. And branex check says
when one sender could replace another's row."""
import json
import unittest

from branex.rules import run_tests
from branex.spec import cautions, parse

try:
    from importlib.resources import files
except ImportError:
    from importlib_resources import files


def lib(name):
    p = files("branex").joinpath(f"library/{name}")
    return p, parse(p.joinpath(f"{name}.brane").read_text(encoding="utf-8"))[0]


def rule(p, name):
    return json.loads(p.joinpath(f"rules/{name}.json").read_text(encoding="utf-8"))


class TestLending(unittest.TestCase):
    def test_a_tool_is_lent_only_while_it_is_in(self):
        p, spec = lib("lending-library")
        r = rule(p, "known-tool")
        self.assertEqual(run_tests("known-tool", r), [])
        self.assertIn({"in": {"price": 4000, "out": 3}, "out": "FAIL"}, r["tests"])
        self.assertIn("out = loans[tool].days", spec.agents["desk"].fields["gate Borrow"])

    def test_a_tool_comes_back_once_from_whoever_has_it(self):
        p, spec = lib("lending-library")
        r = rule(p, "own-loan")
        self.assertEqual(run_tests("own-loan", r), [])
        self.assertIn({"in": {"sender": "a", "owner": "a", "out": None}, "out": "FAIL"}, r["tests"])
        self.assertIn("keep loans by tool", spec.agents["desk"].fields["on Return"])

    def test_the_story_asks_for_a_tool_that_is_out(self):
        p, _ = lib("lending-library")
        steps = json.loads(p.joinpath("dataset.json").read_text(encoding="utf-8"))["steps"]
        ana = next(i for i, s in enumerate(steps) if s["as"] == "member:ana" and s.get("send") == "Borrow")
        dev = next(i for i, s in enumerate(steps) if s["as"] == "member:dev" and s.get("send") == "Borrow")
        back = next(i for i, s in enumerate(steps) if s["as"] == "member:ana" and s.get("send") == "Return")
        self.assertTrue(ana < dev < back)

    def test_check_says_when_one_sender_could_replace_anothers_row(self):
        _, spec = lib("lending-library")
        self.assertEqual(cautions(spec), [])
        open_spec = files("branex").joinpath("library/lending-library/lending-library.brane").read_text(encoding="utf-8")
        open_spec = open_spec.replace("gate Borrow: known-tool, price = constants.replace[tool], out = loans[tool].days\n", "")
        c = cautions(parse(open_spec)[0])
        self.assertEqual(len(c), 1)
        self.assertIn("anyone in member:* may send Borrow", c[0])
        self.assertIn("owner = loans[tool].sender", c[0])


if __name__ == "__main__":
    unittest.main()
