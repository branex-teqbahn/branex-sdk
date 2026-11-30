"""The page helps: looked-up fields are a list, counted numbers fill themselves, the guides read well."""
import unittest
from pathlib import Path

from branex.cli import load
from branex.ui import choices, counters, guide_html

ROOT = Path(__file__).parent.parent / "src/branex"


class TestPage(unittest.TestCase):
    def test_the_bakery_offers_its_items_and_counts_its_orders(self):
        spec, _ = load(ROOT / "examples/bakery/bakery.brane")
        self.assertEqual(choices(spec), {"item": ["croissant", "rye", "sourdough"]})
        self.assertEqual(counters(spec), {"Order": "order"})

    def test_a_number_from_elsewhere_is_not_counted(self):
        spec, _ = load(ROOT / "library/shop-returns/shop-returns.brane")
        self.assertEqual(counters(spec), {})

    def test_the_guides_reader(self):
        page = guide_html("> **A.** one\n>\n> **B.** two\n\n#### Deep\n\nSee `customer:* may send Refund` and *this*.")
        self.assertIn("<blockquote><p><b>A.</b> one</p><p><b>B.</b> two</p></blockquote>", page)
        self.assertIn("<h5>Deep</h5>", page)
        self.assertIn("<code>customer:* may send Refund</code>", page)
        self.assertIn("<i>this</i>", page)


if __name__ == "__main__":
    unittest.main()
