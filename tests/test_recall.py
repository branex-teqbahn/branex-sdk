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


def recall(question, *extra, mems=MEMS):
    out = io.StringIO()
    with mock.patch.object(client, "recall", return_value=(200, {"decision": "accepted", "seq": 9, "memories": mems})), redirect_stdout(out):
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
        for piece in ("function memoriesHTML(", "const CLOSE = 0.6, RELATED = 0.4", "Nothing close to that", "Prices aren’t memories", "distant ${far.length === 1"):
            self.assertIn(piece, page)

    def test_the_bakery_remembers_refund_notes(self):
        here = Path(__file__).resolve().parent.parent / "src" / "branex" / "examples"
        for f in ("bakery/bakery.brane", "members/bakery.brane"):
            self.assertIn("on Refund: keep refunds by order, remember customers", (here / f).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
