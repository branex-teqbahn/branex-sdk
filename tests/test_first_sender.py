"""An id a sender chooses belongs to the first sender who used it.

A kind a whole family may send (customer:*, tenant:*) and that an agent keeps by one of its own
fields could otherwise let one sender replace another's row by reusing the value. Every start in
the Library and the examples gates such a kind on who holds that row now, except where keeping the
latest is the point (a stock count) or the row is a shared thing, not a person's (a tool on loan)."""
import re
import unittest

from branex.cli import load
from test_simulate import every_start

LATEST_IS_THE_POINT = {("inventory-reorder", "Count"), ("lending-library", "Borrow")}


class TestFirstSender(unittest.TestCase):
    def test_family_kinds_kept_by_their_own_field_are_gated_on_the_row_owner(self):
        checked = 0
        for name, spec_file, _ in every_start():
            spec, _ = load(spec_file)
            family = {k for _, sender, kinds in spec.membrane if sender.endswith(":*") for k in kinds}
            for a in spec.agents.values():
                gates = {k[5:]: v for k, v in a.fields.items() if k.startswith("gate ")}
                for k, wiring in a.fields.items():
                    if not k.startswith("on ") or k[3:] not in family:
                        continue
                    kind = k[3:]
                    for table, by in re.findall(r"keep ([\w-]+) by ([\w-]+)", wiring):
                        if (name, kind) in LATEST_IS_THE_POINT:
                            continue
                        checked += 1
                        self.assertRegex(gates.get(kind, ""), r"\w+\[" + re.escape(by) + r"\]\.sender",
                                         f"{name}: {kind} is kept by {by}, which its sender chooses; gate it on who holds that row")
        self.assertGreaterEqual(checked, 12)


if __name__ == "__main__":
    unittest.main()
