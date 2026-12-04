"""## PEOPLE and chat: who may talk with whom is checked here as the host checks it, and say and chat print what the
door answered."""
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from branex import client
from branex.cli import main, show
from branex.spec import check, parse

BAKERY = (Path(__file__).resolve().parent.parent / "src/branex/examples/bakery/bakery.brane").read_text()


def problems(text):
    return [p.reason for p in check(text)[1]]


def run(argv, reply):
    sent = []
    def door(body):
        sent.append(body)
        return reply(body) if callable(reply) else reply
    out = io.StringIO()
    with mock.patch.object(client, "door", side_effect=door), redirect_stdout(out):
        code = main(argv)
    return code, out.getvalue(), sent


class TestPeople(unittest.TestCase):
    def test_the_bakery_reads(self):
        spec, ps = parse(BAKERY)
        self.assertEqual(ps, [])
        self.assertEqual(spec.room[0][1], ["owner", "staff:*"])
        self.assertEqual([a for _, a, _ in spec.held], ["counter", "baker"])
        self.assertEqual([(w, t) for _, w, t in spec.talks], [("customer:*", ["owner", "counter"]), ("supplier", ["baker"])])

    def test_an_agent_no_one_holds_cant_be_talked_with(self):
        text = BAKERY.replace("baker       is held by     owner, staff:*\n", "")
        self.assertTrue(any("no one holds baker" in m for m in problems(text)), problems(text))

    def test_only_agents_are_held(self):
        text = BAKERY.replace("baker       is held by", "oven        is held by")
        self.assertTrue(any("oven is not an agent" in m for m in problems(text)))

    def test_a_garbled_line_is_named(self):
        text = BAKERY.replace("supplier    may talk with  baker", "supplier talks to baker")
        spec, ps = parse(text)
        self.assertTrue(any("a PEOPLE line reads" in p.reason for p in ps))


class TestSayAndChat(unittest.TestCase):
    def door(self, body):
        if body["type"] == "session":
            return 200, {"session_id": "s-1", "sender": body.get("sender")}
        if body["type"] == "say":
            return 200, {"seq": 7, "from": "customer:ana", "kind": "Say", "decision": "accepted",
                         "fields": {"text": body["text"], "party": "customer:ana", "with": body["to"]}}
        return 200, {"chat": [
            {"seq": 7, "ts": 1796400000, "from": "customer:ana", "party": "customer:ana", "with": "owner", "text": "can I collect at 6?"},
            {"seq": 8, "ts": 1796400060, "from": "owner", "party": "customer:ana", "with": "owner", "text": "yes, see you at 6"}]}

    def test_say_sends_the_words_and_shows_the_line(self):
        code, out, sent = run(["say", "corner-bakery", "customer:ana", "owner", "can", "I", "collect", "at", "6?"], self.door)
        self.assertEqual(code, 0)
        self.assertEqual(sent[-1], {"brane": "corner-bakery", "session_id": "s-1", "type": "say", "to": "owner", "text": "can I collect at 6?"})
        self.assertIn("customer:ana in customer:ana's line with owner: can I collect at 6?", out)

    def test_say_as_an_agent(self):
        _, _, sent = run(["say", "corner-bakery", "staff:priya", "supplier", "rye", "by", "Friday?", "--as", "baker"], self.door)
        self.assertEqual(sent[-1]["as"], "baker")

    def test_a_refusal_is_said(self):
        refused = lambda b: (200, {"session_id": "s-1"}) if b["type"] == "session" else (200, {"seq": 9, "from": "stranger", "kind": "Say", "decision": "refused", "reason": "refused at the membrane: 'stranger' may not talk with 'owner'"})
        code, out, _ = run(["say", "corner-bakery", "stranger", "owner", "hello"], refused)
        self.assertEqual(code, 1)
        self.assertIn("may not talk with", out)

    def test_chat_reads_by_conversation(self):
        code, out, _ = run(["chat", "corner-bakery", "owner"], self.door)
        self.assertEqual(code, 0)
        self.assertIn("customer:ana with owner", out)
        self.assertIn("owner: yes, see you at 6", out)

    def test_a_say_line_in_the_journal(self):
        line = show({"seq": 3, "from": "staff:priya", "kind": "Say", "decision": "accepted",
                     "fields": {"text": "rye is short", "party": "room", "with": "room"}})
        self.assertEqual(line, "#03  staff:priya in the room: rye is short")


if __name__ == "__main__":
    unittest.main()
