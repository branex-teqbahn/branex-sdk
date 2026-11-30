"""branex ontology: a view of the spec, and what the journal shows, naming no one."""
import contextlib
import io
import json
import tempfile
import unittest
from importlib import resources
from pathlib import Path

from branex.cli import load, main as cli_main
from branex.ontology import build


def main(argv):
    with contextlib.redirect_stdout(io.StringIO()):
        return cli_main(argv)


def spec_of(group, name, file=None):
    return Path(str(resources.files("branex").joinpath(group, name, f"{file or name}.brane")))


JOURNAL = [
    {"seq": 1, "from": "customer:ana", "to": "desk", "kind": "Ticket", "decision": "accepted", "fields": {"id": 1}},
    {"seq": 2, "from": "desk", "to": None, "kind": "Ask", "decision": "proposed",
     "fields": {"department": "billing", "department_p": 0.95, "urgency": 1.4, "urgency_p": 0.5}},
    {"seq": 3, "from": "desk", "to": "router", "kind": "Route", "decision": "accepted", "fields": {"id": 1}},
    {"seq": 4, "from": "customer:ben", "to": "desk", "kind": "Ticket", "decision": "accepted", "fields": {"id": 2}},
    {"seq": 5, "from": "desk", "to": None, "kind": "Ask", "decision": "proposed",
     "fields": {"department": "support", "department_p": 0.48, "urgency": 0.7, "urgency_p": 0.45}},
    {"seq": 6, "from": "desk", "to": None, "kind": "Ticket", "decision": "refused",
     "reason": "refused by desk: rule sure-enough answered FAIL for 'customer:ben'", "fields": {"id": 2}},
    {"seq": 7, "from": "mallory", "to": None, "kind": "Ticket", "decision": "refused", "reason": "mallory may not send Ticket"},
    {"seq": 8, "from": "owner", "to": None, "kind": "Report", "decision": "accepted", "fields": {"report": "open-tickets"}},
]


class TestOntology(unittest.TestCase):
    def test_every_archetype_and_example_has_one(self):
        lib = resources.files("branex").joinpath("library")
        specs = [spec_of("library", e.name) for e in lib.iterdir() if e.is_dir()]
        specs += [spec_of("examples", "bakery"), spec_of("examples", "members", "bakery")]
        for p in specs:
            spec, problems = load(p)
            self.assertEqual(problems, [], p)
            onto = build(spec, {}, None, p.name)
            ids = {c["id"] for c in onto["concepts"]}
            for r in onto["relations"]:
                for end in (r["s"], r["o"]):
                    if end.split(":")[0] in ("actor", "message", "agent", "memory", "table", "question", "option", "report", "constant", "field"):
                        self.assertIn(end, ids, f"{p.name}: {r}")
            self.assertTrue(any(c["type"] == "Message" and c.get("where") == "boundary" for c in onto["concepts"]), p)

    def test_help_desk_declares_its_world(self):
        spec, _ = load(spec_of("library", "help-desk"))
        rel = {(r["s"], r["p"], r["o"]) for r in build(spec, {}, None, "x")["relations"]}
        for want in [("actor:customer:*", "may_send", "message:Ticket"), ("agent:desk", "asks", "question:department"),
                     ("question:department", "about", "field:Ticket.subject"), ("rule:sure-enough", "decides", "message:Ticket"),
                     ("rule:priority-from-urgency", "decides", "field:Route.priority"), ("agent:router", "keeps", "table:router_routes"),
                     ("report:open-tickets", "reads", "table:router_routes"), ("question:department", "may_answer", "option:department=billing")]:
            self.assertIn(want, rel)

    def test_what_the_journal_shows_names_no_one(self):
        spec, _ = load(spec_of("library", "help-desk"))
        onto = build(spec, {}, JOURNAL, "x")
        text = json.dumps(onto)
        for name in ("ana", "ben", "mallory"):
            self.assertNotIn(name, text)
        obs = [r for r in onto["relations"] if r["layer"] == "observed"]
        self.assertIn({"s": "actor:customer:*", "p": "sent", "o": "message:Ticket", "layer": "observed", "decision": "accepted", "count": 2}, obs)
        self.assertIn({"s": "rule:sure-enough", "p": "refused", "o": "message:Ticket", "layer": "observed", "count": 1}, obs)
        self.assertEqual(onto["observed"]["from_outside_the_membrane"], 1)
        self.assertEqual(onto["observed"]["answers"]["department"]["options"]["billing"]["count"], 1)

    def test_the_command_writes_a_page_json_and_jsonl(self):
        with tempfile.TemporaryDirectory() as d:
            ex = Path(d) / "export"
            ex.mkdir()
            (ex / "journal.jsonl").write_text("".join(json.dumps(l) + "\n" for l in JOURNAL), encoding="utf-8")
            out = Path(d) / "o"
            self.assertEqual(main(["ontology", str(spec_of("library", "help-desk")), "--export", str(ex), "--out", str(out)]), 0)
            rows = [json.loads(l) for l in (out / "ontology.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(rows[0]["brane"], "help-desk")
            self.assertTrue(any("relation" in r and r["relation"]["layer"] == "observed" for r in rows))
            self.assertEqual(json.loads((out / "ontology.json").read_text(encoding="utf-8"))["brane"], "help-desk")
            page = (out / "ontology.html").read_text(encoding="utf-8")
            self.assertIn("The Actor is its state space.", page)
            self.assertNotIn("customer:ana", page)
            out2 = Path(d) / "o2"
            self.assertEqual(main(["ontology", str(spec_of("examples", "bakery")), "--declared", "--out", str(out2)]), 0)
            self.assertNotIn("observed", json.loads((out2 / "ontology.json").read_text(encoding="utf-8")))


class TestStrangerWording(unittest.TestCase):
    def test_a_stranger_meets_plain_words(self):
        from unittest import mock
        import os
        with tempfile.TemporaryDirectory() as d:
            cwd = os.getcwd(); os.chdir(d)
            try:
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(cli_main(["new", "Riverside Repairs", "--from", "property-care"]), 0)
                self.assertIn("from the property-care archetype", out.getvalue())
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(cli_main(["new", "Ana's Bakery", "--from", "bakery"]), 0)
                self.assertIn("from the bakery example", out.getvalue())
                spec = "riverside-repairs/riverside-repairs.brane"
                self.assertEqual(main(["guide", spec]), 0)
                page = Path("riverside-repairs/riverside-repairs-guide.html").read_text(encoding="utf-8")
                self.assertIn("<code>tenant:ana</code>", page)
                self.assertNotIn("customer:ana", page)
                self.assertIn("<code>riverside-repairs.html</code>", page)
                out = io.StringIO()
                with mock.patch("branex.client.journal", return_value=(401, {"problems": ["this Builder's key is not known here yet. Send the line"]})), contextlib.redirect_stdout(out):
                    self.assertEqual(cli_main(["ontology", spec]), 0)
                self.assertIn("once your key is added", out.getvalue())
                self.assertNotIn("not known here yet", out.getvalue())
                onto = Path("riverside-repairs/riverside-repairs-ontology/ontology.html").read_text(encoding="utf-8")
                self.assertIn("A score along this scale", onto)
            finally:
                os.chdir(cwd)


if __name__ == "__main__":
    unittest.main()
