"""Small things a stranger met: a score by its level's name, "let in, then refused", money in reports,
a way back to a constant's spec value, and docs opening by itself."""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from branex import client
from branex.cli import main
from branex.simulate import story
from branex.spec import parse

CLINIC = Path(__file__).resolve().parent.parent / "src" / "branex" / "library" / "pet-clinic" / "pet-clinic.brane"


class TestSmall(unittest.TestCase):
    def test_simulate_names_the_level_and_says_let_in_then_refused(self):
        spec = parse(CLINIC.read_text(encoding="utf-8"))[0]
        step = {"send": "VisitRequest", "as": "client:otto", "got": {"code": 200, "body": {"decision": "accepted"}}, "then": [
            {"decision": "proposed", "fields": {"visit": "illness", "visit_p": 0.29, "soon": 1.0925, "soon_p": 0.89}},
            {"decision": "refused", "reason": "refused by desk: ... (rule sure-of-visit answered FAIL for 'client:otto')"}]}
        line = story(spec, step)
        self.assertTrue(line.startswith("let in;"))
        self.assertIn("soon=within a couple of weeks (1.09) 89%", line)
        self.assertIn("then REFUSED by sure-of-visit", line)

    def test_a_report_with_a_currency_shows_money_to_the_cent(self):
        body = {"decision": "accepted", "seq": 7, "result": {"fields": ["payments", "amount", "currency"], "rows": [[14, 242.0, "USD"]], "ms": 6}}
        out = io.StringIO()
        with mock.patch.object(client, "report", return_value=(200, body)), redirect_stdout(out):
            main(["report", "my-bakery", "owner", "takings"])
        self.assertIn("242.00", out.getvalue())
        self.assertNotIn("242.0 ", out.getvalue())

    def test_name_default_puts_the_spec_value_back(self):
        listed = {"constants": [{"name": "price.baguette", "value": "4.50 USD", "kind": "money", "unit": "USD", "changed": True, "default": "4.25 USD"}]}
        sent = {}

        def constants(brane, changes):
            if changes:
                sent.update(changes)
            return 200, dict(listed, seq=9 if changes else None)
        with mock.patch.object(client, "constants", side_effect=constants), redirect_stdout(io.StringIO()):
            main(["constants", "my-bakery", "price.baguette=default"])
        self.assertEqual(sent, {"price.baguette": "4.25 USD"})

    def test_docs_opens_the_cheat_sheet_in_a_terminal_and_not_with_no_open(self):
        import webbrowser
        with tempfile.TemporaryDirectory() as d:
            out = io.StringIO(); out.isatty = lambda: True
            with mock.patch.object(webbrowser, "open", return_value=True) as opened, redirect_stdout(out):
                main(["docs", "--out", d])
            self.assertTrue(opened.call_args[0][0].endswith("/Cheat-Sheet.html"))
            with mock.patch.object(webbrowser, "open") as never, redirect_stdout(io.StringIO()):
                main(["docs", "--out", d, "--no-open"])
            never.assert_not_called()


class TestReportsReadWhatWasKept(unittest.TestCase):
    def test_no_start_reports_on_a_kind_a_gate_can_refuse(self):
        """The starts report from their kept tables: what each agent took on, as it stands now, so a refusal never counts."""
        import re
        from importlib import resources
        root = Path(str(resources.files("branex")))
        seen = 0
        for f in sorted(list(root.glob("library/*/*.brane")) + list(root.glob("examples/*/*.brane"))):
            s = f.read_text(encoding="utf-8")
            gated = set(re.findall(r"^gate (\w+):", s, re.M))
            reports = s.split("## REPORTS", 1)[1].split("\n## ", 1)[0] if "## REPORTS" in s else ""
            for name, sql in re.findall(r"report: (\S+)\nsql: \|\n((?:  .*\n)+)", reports):
                seen += 1
                read = set(re.findall(r'"([A-Z]\w*)"', sql)) & gated
                self.assertFalse(read, f"{f.parent.name} {name} reads {read}: read the kept table instead")
        self.assertGreater(seen, 20)


if __name__ == "__main__":
    unittest.main()
