"""branex erase: a dry run first, always, and only --yes erases. What it prints is what the door answered."""
import io
import unittest
from contextlib import redirect_stdout
from unittest import mock

from branex import client
from branex.cli import main, show


def run(argv, reply):
    sent = []
    def door(body):
        sent.append(body)
        return reply
    out = io.StringIO()
    with mock.patch.object(client, "door", side_effect=door), redirect_stdout(out):
        code = main(argv)
    return code, out.getvalue(), sent


FOUND = {"ok": True, "brane": "anas-bakery", "apply": False, "log_lines": 1, "branes": [
    {"in": "branes/anas-bakery", "found": {"lines": 5, "rows": 2, "memories": 1}},
    {"in": "retired/anas-bakery-1796347427", "found": {"lines": 3, "rows": 1, "memories": 0, "untraced_before": 40}}]}


class TestErase(unittest.TestCase):
    def test_dry_run_first_changes_nothing(self):
        code, out, sent = run(["erase", "anas-bakery", "customer:ana"], (200, FOUND))
        self.assertEqual(code, 2)
        self.assertEqual(sent, [{"type": "erase", "brane": "anas-bakery", "sender": "customer:ana", "apply": False}])
        self.assertIn("5 journal lines, 2 kept rows, 1 memory", out)
        self.assertIn("3 journal lines, 1 kept row, 0 memories", out)
        self.assertIn("the door log", out)
        self.assertIn("lines before #40", out)
        self.assertIn("--mentions <their name>", out)
        self.assertIn("Nothing has changed yet", out)
        self.assertIn("branex erase anas-bakery customer:ana --yes", out)

    def test_yes_erases_and_says_where_copies_remain(self):
        done = {**FOUND, "apply": True, "branes": [{"in": "branes/anas-bakery", "found": {"lines": 5, "rows": 2, "memories": 1, "receipt": 12}}],
                "problems": [], "copies": "BraneX's nightly copies still hold them: the erasure is noted, and reaches them with the next host update."}
        code, out, sent = run(["erase", "anas-bakery", "customer:ana", "--mentions", "Ana", "--yes"], (200, done))
        self.assertEqual(code, 0)
        self.assertEqual(sent[0]["apply"], True)
        self.assertEqual(sent[0]["mentions"], "Ana")
        self.assertIn("the erasure is #12", out)
        self.assertIn("nightly copies", out)
        self.assertIn("branex export", out)

    def test_mentions_are_listed_before_they_go(self):
        found = {**FOUND, "branes": [{"in": "branes/anas-bakery", "found": {"lines": 1, "rows": 0, "memories": 0, "mentioned": [
            {"seq": 6, "kind": "Refund", "from": "customer:cy", "fields": {"order": 1, "note": "Ana's loaves were mine"}}]}}]}
        code, out, _ = run(["erase", "anas-bakery", "customer:ana", "--mentions", "Ana"], (200, found))
        self.assertIn("customer:cy", out)
        self.assertIn("Ana's loaves were mine", out)

    def test_nothing_found_says_so(self):
        empty = {"ok": True, "apply": False, "log_lines": 0, "branes": [{"in": "branes/anas-bakery", "found": {"lines": 0, "rows": 0, "memories": 0}}]}
        code, out, _ = run(["erase", "anas-bakery", "customer:zed"], (200, empty))
        self.assertEqual(code, 0)
        self.assertIn("holds nothing from customer:zed", out)

    def test_refused_by_the_door(self):
        code, out, _ = run(["erase", "anas-bakery", "customer:ana"], (403, {"problems": ["anas-bakery is not your Brane"]}))
        self.assertEqual(code, 1)
        self.assertIn("not your Brane", out)

    def test_a_tombstone_shows_its_place_and_not_its_person(self):
        line = show({"seq": 3, "ts": 1.0, "to": "ledger", "kind": "Paid", "decision": "erased", "erased_by": 12})
        self.assertIn("#03", line)
        self.assertIn("(erased)", line)
        self.assertIn("ERASED", line)
        self.assertIn("#12", line)


if __name__ == "__main__":
    unittest.main()
