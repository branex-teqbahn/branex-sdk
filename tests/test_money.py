"""Money is kept in minor units (850) and shown beside them in the Brane's currency (8.50 USD)."""
import io
import unittest
from contextlib import redirect_stdout
from unittest import mock

from branex import cli
from branex.constants import fields_text, money
from branex.guide import CURRENCY, _journal
from branex.spec import parse
from branex.ui import model, render

try:
    from importlib.resources import files
except ImportError:
    from importlib_resources import files


def bakery():
    return parse(files("branex").joinpath("examples/bakery/bakery.brane").read_text(encoding="utf-8"))[0]


class TestMoney(unittest.TestCase):
    def test_each_currency_in_its_own_places(self):
        self.assertEqual(money(850, "USD"), "8.50 USD")
        self.assertEqual(money(1700, "EUR"), "17.00 EUR")
        self.assertEqual(money(500, "JPY"), "500 JPY")
        self.assertEqual(money(12345, "KWD"), "12.345 KWD")
        self.assertEqual(money(-5, "USD"), "-0.05 USD")

    def test_a_line_keeps_the_value_and_says_what_it_means(self):
        self.assertEqual(fields_text({"item": "sourdough", "price_cents": 850, "qty": 2}, "USD"),
                         "item=sourdough, price_cents=850 (8.50 USD), qty=2")
        self.assertEqual(fields_text({"cents": 1700}, "USD"), "cents=1700 (17.00 USD)")

    def test_without_a_currency_or_a_number_nothing_is_added(self):
        self.assertEqual(fields_text({"cents": 1700}, None), "cents=1700")
        self.assertEqual(fields_text({"cents": "x", "late_cents": True}, "USD"), "cents=x, late_cents=True")
        self.assertEqual(fields_text({"centsless": 3}, "USD"), "centsless=3")


class TestTheJournalShowsMoney(unittest.TestCase):
    def setUp(self):
        cli.CURRENCY.clear()

    def test_the_cli_asks_the_currency_once_and_only_for_money(self):
        lines = [{"seq": 1, "from": "customer:ana", "to": "counter", "kind": "Order", "decision": "accepted",
                  "fields": {"item": "sourdough", "order": 1, "qty": 2}},
                 {"seq": 3, "from": "counter", "to": "ledger", "kind": "Paid", "decision": "accepted",
                  "fields": {"cents": 1700, "order": 1}},
                 {"seq": 4, "from": "counter", "to": "ledger", "kind": "Paid", "decision": "accepted",
                  "fields": {"cents": 700, "order": 2}}]
        with mock.patch("branex.client.journal", return_value=(200, {"journal": lines})), \
             mock.patch("branex.client.constants", return_value=(200, {"currency": "USD"})) as c:
            out = io.StringIO()
            with redirect_stdout(out):
                cli.cmd_journal("anas-bakery", 0)
        self.assertEqual(c.call_count, 1)
        self.assertIn("cents=1700 (17.00 USD), order=1", out.getvalue())
        self.assertIn("cents=700 (7.00 USD), order=2", out.getvalue())
        self.assertIn("item=sourdough, order=1, qty=2", out.getvalue())

    def test_a_brane_that_cant_say_its_currency_shows_the_value_alone(self):
        line = {"seq": 3, "from": "counter", "to": "ledger", "kind": "Paid", "decision": "accepted", "fields": {"cents": 1700}}
        with mock.patch("branex.client.constants", return_value=(401, {"problems": ["no key"]})):
            self.assertTrue(cli.show(line, "anas-bakery").endswith("cents=1700"))

    def test_the_guide_and_the_page_show_it_too(self):
        spec = bakery()
        CURRENCY["code"] = "USD"
        self.assertIn("price_cents=850 (8.50 USD)", _journal([{"seq": 2, "from": "counter", "to": "baker", "kind": "Bake",
                                                                 "decision": "accepted", "fields": {"price_cents": 850}}]))
        m = model(spec)
        self.assertEqual((m["currency"], m["digits"]), ("USD", 2))
        page = render(spec, "https://door.branex.cloud")
        self.assertIn('"currency": "USD"', page)
        self.assertIn("function fieldsText", page)


if __name__ == "__main__":
    unittest.main()
