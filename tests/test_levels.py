"""A score the decision model proposes reads with the level nearest it, and food hazards are fixed today."""
import json
import unittest

from branex import guide
from branex.rules import run_tests
from branex.spec import parse
from branex.ui import model, render, scores

try:
    from importlib.resources import files
except ImportError:
    from importlib_resources import files


def lib(name):
    p = files("branex").joinpath(f"library/{name}")
    return p, parse(p.joinpath(f"{name}.brane").read_text(encoding="utf-8"))[0]


class TestLevels(unittest.TestCase):
    def test_a_score_reads_with_the_level_nearest_it(self):
        _, spec = lib("help-desk")
        self.assertEqual(scores(spec), {"urgency": ["not urgent", "somewhat urgent", "urgent", "critical"]})
        guide.CURRENCY["scores"] = scores(spec)
        line = guide._journal([{"seq": 9, "from": "desk", "to": "router", "kind": "Route", "decision": "accepted",
                                "fields": {"department": "support", "id": 14, "priority": 1, "urgency": 2.06}}])
        self.assertIn("urgency=2.06 (urgent)", line)
        self.assertIn("function level", render(spec, "https://door.branex.cloud"))
        self.assertEqual(model(spec)["scores"]["urgency"][3], "critical")

    def test_a_warm_fridge_is_a_hazard_fixed_today(self):
        p, spec = lib("field-inspections")
        self.assertIn("food = a fridge", spec.questions["hazard"].fields["options"])
        rule = json.loads(p.joinpath("rules/fix-days.json").read_text(encoding="utf-8"))
        self.assertEqual(run_tests("fix-days", rule), [])
        self.assertIn({"in": {"hazard": "food", "level": 0.3, "sure": 0.6}, "out": 0}, rule["tests"])
        steps = json.loads(p.joinpath("dataset.json").read_text(encoding="utf-8"))["steps"]
        self.assertTrue(any("fridge" in s.get("fields", {}).get("note", "") for s in steps))


if __name__ == "__main__":
    unittest.main()
