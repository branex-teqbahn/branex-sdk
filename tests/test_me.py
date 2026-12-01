"""A report may name {me}, the sender asking. branex check accepts it bare, and nothing else in braces."""
import unittest
from pathlib import Path

from branex.spec import check

HERE = Path(__file__).resolve().parent.parent / "src" / "branex" / "examples" / "members" / "bakery.brane"


def problems(text):
    return [str(getattr(p, "message", p)) for p in check(text)[1]]


class TestMe(unittest.TestCase):
    def test_the_members_bakery_has_my_orders_and_checks_clean(self):
        text = HERE.read_text(encoding="utf-8")
        self.assertIn("customer:*   may report  my-orders", text)
        self.assertIn("WHERE sender = {me}", text)
        self.assertEqual([m for m in problems(text) if "my-orders" in m], [])

    def test_only_me_is_filled_in(self):
        text = HERE.read_text(encoding="utf-8").replace("WHERE sender = {me}", "WHERE sender = {me} AND item = {item}")
        self.assertTrue(any("{item} is not something BraneX fills in" in m for m in problems(text)))

    def test_me_goes_in_without_quotes(self):
        text = HERE.read_text(encoding="utf-8").replace("WHERE sender = {me}", "WHERE sender = '{me}'")
        self.assertTrue(any("write {me} without quotes" in m for m in problems(text)))


if __name__ == "__main__":
    unittest.main()
