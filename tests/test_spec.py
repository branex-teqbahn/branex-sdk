import unittest
from pathlib import Path

from branex.spec import check

BAKERY = (Path(__file__).parent.parent / "src/branex/examples/bakery/bakery.brane").read_text(encoding="utf-8")


def problems(text):
    return [str(p) for p in check(text)[1]]


def broken(old, new):
    assert old in BAKERY, old
    return problems(BAKERY.replace(old, new, 1))


class TestBakery(unittest.TestCase):
    def test_bakery_is_clean(self):
        self.assertEqual(problems(BAKERY), [])

    def test_bakery_shape(self):
        spec, _ = check(BAKERY)
        self.assertEqual(spec.brane_id, "corner-bakery")
        self.assertEqual(len(spec.agents), 5)
        self.assertIn("customers", spec.graphs)
        self.assertTrue(spec.flow["desc"].startswith("Takes orders"))


class TestRefusals(unittest.TestCase):
    def assertRefused(self, found, fragment, line=None):
        hit = [f for f in found if fragment in f]
        self.assertTrue(hit, f"expected '{fragment}' in {found}")
        if line:
            self.assertTrue(hit[0].startswith(f"line {line}:"), hit[0])

    def test_undeclared_kind_from_outside(self):
        self.assertRefused(broken("supplier     may send  Restock", "supplier     may send  Restock, Flour"),
                           "may send Flour, which ## MESSAGES does not declare", 15)

    def test_assigned_fields_are_refused(self):
        self.assertRefused(broken("brane_id: corner-bakery", "brane_id: corner-bakery\nmodel: some-llm"),
                           "model is assigned by BraneX")

    def test_two_receivers_for_one_outside_kind(self):
        self.assertRefused(broken("accepts: Paid, Delivered", "accepts: Paid, Delivered, Order"),
                           "Exactly one agent may accept it")

    def test_kind_nobody_accepts(self):
        self.assertRefused(broken("accepts: Menu\n", "accepts: Paid\n"), "but no agent accepts it")

    def test_unknown_archetype(self):
        self.assertRefused(broken("agent: ledger\nrole: worker", "agent: ledger\nrole: accountant"),
                           "role 'accountant' is not one BraneX offers")

    def test_archetype_is_still_read_as_role(self):
        self.assertEqual(check(BAKERY.replace("role: worker", "archetype: worker"))[1], [])

    def test_bad_field_type(self):
        self.assertRefused(broken("fields: order: int, item: text, qty: int", "fields: order: int, item: text, qty: number"),
                           "has type 'number'")

    def test_undeclared_graph(self):
        self.assertRefused(broken("writes: customers", "writes: shoppers"), "writes shoppers")

    def test_send_to_unknown_agent(self):
        self.assertRefused(broken("sends: baker, ledger", "sends: baker, books"), "names books, which is not an agent")

    def test_bad_brane_id(self):
        self.assertRefused(broken("brane_id: corner-bakery", "brane_id: Corner Bakery!"), "brane_id is 3 to 40")

    def test_duplicate_agent(self):
        self.assertRefused(broken("agent: courier", "agent: baker"), "agent 'baker' is declared twice")

    def test_bad_membrane_line(self):
        self.assertRefused(broken("owner        may send  Menu, Close", "owner can send Menu"), "a MEMBRANE line reads")

    def test_full_spec_sections_are_left_to_the_engine(self):
        spec, found = check(BAKERY + "\n## STAGES\nstage: Opening\nsequence: 1\n")
        self.assertEqual(found, [])
        self.assertIn("STAGES", spec.other)

    def test_unknown_section(self):
        self.assertRefused(problems(BAKERY + "\n## RECIPES\nbread: yes\n"), "unknown section ## RECIPES")

    def test_wiring_cannot_decide(self):
        self.assertRefused(broken("on Baked: send Delivered to ledger", "on Baked: refund if late"),
                           "is not wiring")

    def test_send_outside_sends(self):
        self.assertRefused(broken("on Baked: send Delivered to ledger", "on Baked: send Delivered to baker"),
                           "send to baker, which is not in its sends:")

    def test_gate_names_a_declared_rule(self):
        self.assertRefused(broken("gate Refund: refund-own-order", "gate Refund: refund-anything"),
                           "names rule refund-anything, which ## RULES does not declare")

    def test_figure_field_exists(self):
        self.assertRefused(broken("figure Paid.cents: order-total", "figure Paid.dollars: order-total"),
                           "Paid has no field dollars")

    def test_keep_by_a_carried_field(self):
        self.assertRefused(broken("keep orders by order", "keep orders by phone"), "which Order does not carry")

    def test_binding_to_a_table_the_agent_does_not_keep(self):
        self.assertRefused(broken("owner = orders[order].sender", "owner = tabs[order].sender"),
                           "the agent keeps no table tabs")

    def test_binding_to_a_missing_constant(self):
        self.assertRefused(broken("price_cents = constants.price[item]", "price_cents = constants.cost[item]"),
                           "## CONSTANTS has no constants named cost.<item>")


class TestConstants(unittest.TestCase):
    assertRefused = TestRefusals.assertRefused

    def test_money_needs_the_brane_currency(self):
        self.assertRefused(broken("price.rye: 6.50 USD", "price.rye: 6.50 EUR"), "One currency per Brane")

    def test_unknown_currency(self):
        self.assertRefused(broken("currency: USD", "currency: XYZ"), "not an ISO 4217 code")

    def test_too_many_decimals(self):
        self.assertRefused(broken("price.rye: 6.50 USD", "price.rye: 6.505 USD"), "USD has 2 decimal places")

    def test_money_without_a_currency(self):
        self.assertRefused(broken("currency: USD\n", ""), "say which currency the Brane uses")

    def test_a_single_constant_binds_by_its_full_name(self):
        spec = BAKERY.replace("price.rye: 6.50 USD", "price.rye: 6.50 USD\nfee.per_day: 0.25 USD")
        spec = spec.replace("price_cents = constants.price[item]", "price_cents = constants.fee.per_day")
        self.assertEqual(check(spec)[1], [])

    def test_a_missing_single_constant(self):
        self.assertRefused(broken("price_cents = constants.price[item]", "price_cents = constants.fee.per_day"),
                           "## CONSTANTS has no fee.per_day")

    def test_params_still_read(self):
        old = "## CONSTANTS\ncurrency: USD\nprice.sourdough: 8.50 USD\nprice.croissant: 3.75 USD\nprice.rye: 6.50 USD\n"
        new = "## PARAMS\nprice.sourdough: 850\nprice.croissant: 375\nprice.rye: 650\n"
        self.assertEqual(broken(old, new), [])

    def test_values(self):
        from branex.constants import parse
        self.assertEqual(parse("p", "8.50 USD"), ("money", (850, "USD")))
        self.assertEqual(parse("p", "1200 JPY"), ("money", (1200, "JPY")))
        self.assertEqual(parse("t", "8.25 %"), ("percent", 8.25))
        self.assertEqual(parse("h", "07:30"), ("time", 450))
        self.assertEqual(parse("s", "The Corner"), ("text", "The Corner"))


class TestRuleFiles(unittest.TestCase):
    def test_bakery_rules_have_the_right_shape(self):
        import json
        from branex.spec import check_rule_file
        for name in ("refund-own-order", "order-total"):
            data = json.loads((Path(__file__).parent.parent / f"src/branex/examples/bakery/rules/{name}.json").read_text(encoding="utf-8"))
            self.assertEqual(check_rule_file(name, data), [])

    def test_a_rule_without_tests_is_refused(self):
        from branex.spec import check_rule_file
        found = check_rule_file("x", {"id": "x", "name": "x", "inputs": [], "logic": {}, "output": "verdict"})
        self.assertTrue(any("no tests" in f for f in found), found)


if __name__ == "__main__":
    unittest.main()


DESK = (Path(__file__).parent.parent / "src/branex/library/help-desk/help-desk.brane").read_text(encoding="utf-8")


class TestQuestions(unittest.TestCase):
    def reasons(self, text):
        return [p.reason for p in check(text)[1]]

    def test_help_desk_is_clean(self):
        spec, problems = check(DESK)
        self.assertEqual(problems, [])
        self.assertEqual(list(spec.questions), ["department", "urgency"])

    def test_unknown_question_type(self):
        self.assertTrue(any("type is choice, score or noul" in r for r in self.reasons(DESK.replace("type: choice", "type: pick", 1))))

    def test_about_a_field_the_kind_does_not_carry(self):
        self.assertTrue(any("which Ticket does not carry" in r for r in self.reasons(DESK.replace("about: subject, body", "about: subject, title", 1))))

    def test_ask_an_undeclared_question(self):
        self.assertTrue(any("ask mood, which ## QUESTIONS does not declare" in r for r in self.reasons(DESK.replace("ask Ticket: department, urgency", "ask Ticket: department, mood"))))

    def test_a_choice_needs_two_options(self):
        bad = DESK.replace("options: billing = payments or refunds or charges or invoices or receipts or a card or a renewal or a cancellation, support = something broken or not working or a login or a password or an error or slowness or data that looks wrong, sales = buying more or upgrading or a new plan or more seats or prices or discounts or enterprise", "options: billing")
        self.assertTrue(any("needs at least two options" in r for r in self.reasons(bad)))

    def test_a_comma_inside_a_description(self):
        bad = DESK.replace("billing = payments or refunds or", "billing = payments, refunds or")
        self.assertTrue(any("A description can't contain a comma" in r for r in self.reasons(bad)))

    def test_an_answer_cannot_overwrite_a_field(self):
        bad = DESK.replace("fields: id: int, subject: text, body: text", "fields: id: int, subject: text, body: text, urgency: float")
        self.assertTrue(any("already has a field urgency" in r for r in self.reasons(bad)))


LIBRARY = Path(__file__).parent.parent / "src/branex/library"


class TestLibrary(unittest.TestCase):
    def test_every_archetype_is_clean(self):
        import json
        names = [a["name"] for a in json.loads((LIBRARY / "library.json").read_text(encoding="utf-8"))]
        self.assertEqual(len(names), 12)
        for n in names:
            spec, problems = check((LIBRARY / n / f"{n}.brane").read_text(encoding="utf-8"))
            self.assertEqual(problems, [], n)
            self.assertTrue(spec.questions, f"{n} asks the decision model nothing")
            self.assertTrue(spec.graphs, f"{n} remembers nothing")
            self.assertTrue(spec.reports, f"{n} has no reports")
            for r in spec.rules.values():
                self.assertTrue((LIBRARY / n / r.fields["file"]).is_file(), f"{n}: {r.fields['file']}")


class TestRuleTests(unittest.TestCase):
    def test_every_rule_in_the_library_and_examples_passes_its_tests_here(self):
        import json
        from branex.rules import run_tests
        root = Path(__file__).parent.parent / "src/branex"
        files = list(root.glob("library/*/rules/*.json")) + list(root.glob("examples/*/rules/*.json"))
        self.assertGreater(len(files), 20)
        for f in files:
            self.assertEqual(run_tests(f.stem, json.loads(f.read_text(encoding="utf-8"))), [], f.name)

    def test_a_failing_test_is_named(self):
        from branex.rules import run_tests
        rule = {"logic": {"op": ">=", "l": {"var": "p"}, "r": {"const": 0.7}}, "tests": [{"in": {"p": 0.5}, "out": "PASS"}]}
        self.assertEqual(run_tests("sure", rule), ["rule sure: test 0 (p=0.5) gives FAIL, its test expects PASS"])
