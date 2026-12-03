"""Recall finds what was said, by meaning: closeness in words, grouped by who, the distant tucked away, and a question
about a price, a count, a list or a total pointed to Constants or a report."""
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from branex import client
from branex.cli import main

MEMS = [
    {"score": 0.719, "memory": {"sender": "customer:eli", "kind": "Order", "fields": {"item": "baguette", "order": 14, "qty": 2}}},
    {"score": 0.707, "memory": {"sender": "customer:eli", "kind": "Order", "fields": {"item": "baguette", "order": 15, "qty": 2}}},
    {"score": 0.472, "memory": {"sender": "customer:ben", "kind": "Order", "fields": {"item": "croissant", "order": 2, "qty": 6}}},
    {"score": 0.152, "memory": {"sender": "customer:cy", "kind": "Order", "fields": {"item": "rye", "order": 3, "qty": 1}}},
]


def recall(question, *extra, mems=MEMS, more=None):
    out = io.StringIO()
    body = {"decision": "accepted", "seq": 9, "memories": mems, **(more or {})}
    with mock.patch.object(client, "recall", return_value=(200, body)), redirect_stdout(out):
        main(["recall", "my-bakery", "owner", "customers", question, *extra])
    return out.getvalue()


class TestRecall(unittest.TestCase):
    def test_grouped_by_who_closeness_in_words_and_the_distant_left_out(self):
        out = recall("who orders baguettes?")
        self.assertIn("customer:eli  2 memories, close", out)
        self.assertIn("customer:ben  1 memory, related", out)
        self.assertNotIn("customer:cy", out)
        self.assertIn("1 distant left out (--all shows them)", out)
        self.assertIn("customer:cy", recall("who orders baguettes?", "--all"))

    def test_one_memory_that_stands_out_is_shown_even_when_none_is_close(self):
        ben = {"score": 0.348, "memory": {"sender": "customer:ben", "kind": "Refund", "fields": {"note": "Two were squashed in the box.", "order": 2}}}
        out = recall("anything squashed or damaged?", mems=[ben] + MEMS[3:])
        self.assertIn("one memory stands out from the rest", out)
        self.assertIn("customer:ben  1 memory, the best match, though not close", out)
        self.assertIn("squashed in the box", out)
        self.assertNotIn("distant  0.348", out)                    # the row agrees with its heading
        self.assertNotIn("customer:cy", out)

    def test_nothing_close_says_so(self):
        flat = [dict(MEMS[3]), {"score": 0.140, "memory": {"sender": "customer:ana", "kind": "Order", "fields": {"item": "rye"}}}]
        out = recall("anything squashed?", mems=flat)
        self.assertIn("Nothing close to that in customers", out)
        self.assertNotIn("stands out", out)

    def test_price_and_count_questions_are_pointed_elsewhere(self):
        self.assertIn("Prices aren't memories: branex constants my-bakery", recall("what is the price of rye?"))
        self.assertIn("a report answers exactly", recall("list of customers"))
        self.assertNotIn("a report answers exactly", recall("who orders rye?"))

    def test_the_page_does_the_same(self):
        page = (Path(__file__).resolve().parent.parent / "src" / "branex" / "ui_template.html").read_text(encoding="utf-8")
        for piece in ("function memoriesHTML(", "const CUT = { close: 0.6, related: 0.4, stands_out: 0.12 }", "r.cutoffs, r.ready",
                      "ms.every(m => m.closeness)", 'ms[0].closeness === "best"',
                      "still being read by its memory model", "Nothing close to that", "Prices aren’t memories", "distant ${far.length === 1"):
            self.assertIn(piece, page)

    def test_the_hosts_own_judgement_is_shown(self):
        """The host judges each answer against its own graph, and says so in a word: recall shows that word."""
        def m(score, lift, word, who, kind, fields):
            return {"score": score, "lift": lift, "closeness": word, "memory": {"sender": who, "kind": kind, "fields": fields}}
        rule = {"rule": {"by": "how far an answer rises above its graph's 25th percentile"}, "background": 0.389}
        baguettes = [m(0.568, 0.179, "related", "customer:eli", "Order", {"item": "baguette", "order": 5, "qty": 2}),
                     m(0.565, 0.176, "related", "customer:eli", "Order", {"item": "baguette", "order": 14, "qty": 2}),
                     m(0.468, 0.079, "distant", "customer:hana", "Order", {"item": "croissant", "order": 9, "qty": 4})]
        out = recall("who orders baguettes?", mems=baguettes, more=rule)
        self.assertIn("customer:eli  2 memories, related", out)
        self.assertNotIn("customer:hana", out)                    # 0.468 is a high score, but no higher than a bakery's orders
        self.assertIn("1 distant left out", out)
        squashed = [m(0.390, 0.152, "best", "customer:ben", "Refund", {"note": "Two were squashed in the box.", "order": 2}),
                    m(0.289, 0.051, "distant", "customer:gus", "Order", {"item": "sourdough", "order": 8, "qty": 1})]
        out = recall("anything squashed?", mems=squashed, more=rule)
        self.assertIn("one memory stands out from the rest", out)
        self.assertIn("customer:ben  1 memory, the best match, though not close", out)
        self.assertNotIn("customer:gus", out)
        dog = [m(0.211, 0.036, "distant", "customer:hana", "Order", {"item": "croissant", "order": 9, "qty": 4})]
        out = recall("who mentioned their dog?", mems=dog, more=rule)
        self.assertIn("Nothing close to that in customers", out)
        self.assertNotIn("stands out", out)

    def test_an_older_host_is_judged_by_its_cutoffs(self):
        gemma = {"cutoffs": {"close": 0.40, "related": 0.27, "stands_out": 0.06}}
        mems = [{"score": 0.452, "memory": {"sender": "customer:ben", "kind": "Refund", "fields": {"note": "Two were squashed in the box.", "order": 2}}},
                {"score": 0.301, "memory": {"sender": "customer:cy", "kind": "Refund", "fields": {"note": "Refund me instead.", "order": 1}}},
                {"score": 0.201, "memory": {"sender": "customer:ana", "kind": "Order", "fields": {"item": "rye", "order": 7, "qty": 2}}}]
        out = recall("anything squashed?", mems=mems, more=gemma)
        self.assertIn("customer:ben  1 memory, close", out)
        self.assertIn("customer:cy  1 memory, related", out)
        self.assertNotIn("customer:ana", out)

    def test_a_memory_still_being_read_says_so(self):
        out = recall("anything squashed?", more={"ready": {"memories": 32, "of": 70}})
        self.assertIn("still being read by its memory model: 32 of 70 memories ready", out)
        self.assertNotIn("still being read", recall("anything squashed?"))

    def test_the_bakery_remembers_refund_notes(self):
        here = Path(__file__).resolve().parent.parent / "src" / "branex" / "examples"
        for f in ("bakery/bakery.brane", "members/bakery.brane"):
            self.assertIn("on Refund: keep refunds by order, remember customers", (here / f).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()


class TestCheatSheet(unittest.TestCase):
    def test_the_cheat_sheet_ships_and_branex_docs_writes_it_first(self):
        import tempfile
        here = Path(__file__).resolve().parent.parent
        sheet = (here / "src" / "branex" / "guides" / "Cheat-Sheet.md").read_text(encoding="utf-8")
        for step in ("## 1. Install", "## 3. Early access", "## 6. Its page", "## 9. Ask it", "## 11. Your room", "## When something goes wrong"):
            self.assertIn(step, sheet)
        self.assertIn("Cheat-Sheet.md", (here / "README.md").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as d, redirect_stdout(io.StringIO()) as out:
            main(["docs", "--out", d])
            page = (Path(d) / "Cheat-Sheet.html").read_text(encoding="utf-8")
        self.assertIn("UI-Guide.html", page)                               # its links work offline too
        self.assertLess(out.getvalue().index("Cheat-Sheet"), out.getvalue().index("Builders-Guide"))


class TestCommandBlocks(unittest.TestCase):
    def test_no_command_block_holds_a_comment_or_an_angle_placeholder(self):
        # zsh on a Mac reads a pasted "# comment" as more words for the command, and "<you>" as a redirect
        import re
        here = Path(__file__).resolve().parent.parent
        files = [here / "README.md", here / "AGENTS.md"] + sorted((here / "src" / "branex" / "guides").glob("*.md"))
        bad = []
        for f in files:
            inside, lang = False, ""
            for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                if line.startswith("```"):
                    inside, lang = not inside, line[3:].strip()
                    continue
                if inside and lang in ("bash", "sh", "shell", "zsh") and (re.search(r"\s#\s", line) or re.search(r"<[A-Za-z_]+>", line)):
                    bad.append(f"{f.name}:{n}: {line}")
        self.assertEqual(bad, [])

    def test_guide_pages_and_the_drawer_have_copy_buttons(self):
        here = Path(__file__).resolve().parent.parent / "src" / "branex"
        self.assertIn('addCopyButtons(document.getElementById("guidebody"))', (here / "ui_template.html").read_text(encoding="utf-8"))
        self.assertIn("addCopyButtons(document)", (here / "cli.py").read_text(encoding="utf-8"))
