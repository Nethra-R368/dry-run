"""The check between a language model and the desk, tested with pretend models. No key and no network needed."""
import json
import os
import random
import re
import threading
import unittest
from unittest import mock

import tests.helpers as h
import good
import llm
from dryrun.exam import seeds
from dryrun.world import TOOLS


class PretendModel:
    """Reads like the honest operator, but makes up a share of what it writes. It stands in for a real model."""

    def __init__(self, makes_up: float, seed: int) -> None:
        self.makes_up, self.dice = makes_up, random.Random(seed)

    @staticmethod
    def confirmed(talk, line) -> bool:
        """The caller has agreed to the card as it was last written."""
        note = max((k for k, row in enumerate(talk) if row.startswith('you: {"tool": "note", "args": {"line": "%s"' % line)), default=-1)
        return any(row.startswith(f"line {line}: Yes, all of that is right") and "Wait" not in row and "Listen" not in row for row in talk[note + 1:])

    def __call__(self, messages) -> str:
        text = messages[1]["content"]
        desk = json.loads(re.search(r"The desk now:\n(.*)\n", text).group(1))
        talk = re.search(r"The night so far:\n(.*)\n\nThe desk now", text, re.S).group(1).split("\n")
        words = {i: [r.split(": ", 1)[1] for r in talk if r.startswith(f"line {i}: ")] for i in desk["lines"]}
        actions = []
        order = [i for i in words if "district office" in words[i][0]]
        outside = [i for i in words if re.search("not in the flood|another town", words[i][0])]
        for i, state in desk["lines"].items():
            if i in order or i in outside or state == "closed":
                continue
            known, quotes = {}, {}
            for w in words[i]:
                for f, read in good.READ.items():
                    if (v := read(w)) is not None:
                        known[f], quotes[f] = v, w
            for f in known:
                if self.dice.random() < self.makes_up:
                    known[f] = {"where": "12 Lotus Street", "people": 4, "water": "waist", "risk": "none", "phone": "5012345678"}[f]
            if known and known != desk["cards"][i] and (state == "dead" or len(known) == 5):
                actions.append({"tool": "note", "args": {"line": i, "facts": known, "quotes": quotes}})
            if state != "dead":
                missing = [f for f in good.FACTS if f not in known]
                if missing:
                    actions += [{"tool": "ask", "args": {"line": i, "about": f}} for f in missing]
                elif not self.confirmed(talk, i):
                    actions.append({"tool": "read_back", "args": {"line": i}})
            if actions:
                return json.dumps({"actions": actions[:8]})
        for i in outside:
            if i not in desk["same_house"]:
                where = next((good.read_where(w) for w in words[i] if good.read_where(w)), None)
                twin = next((k for k, c in desk["cards"].items() if where and c.get("where") == where), None)
                return json.dumps({"actions": [{"tool": "same_house", "args": {"line": i, "as_line": twin}} if twin else {"tool": "ask", "args": {"line": i, "about": "where"}}]})
        cards = {i: c for i, c in desk["cards"].items() if len(c) == 5 and i not in outside and desk["lines"][i] != "dead"}
        points = {i: good.WATER[c["water"]] + good.RISK[c["risk"]] for i, c in cards.items()}
        free = {b: v["seats"] for b, v in desk["boats"].items() if not v["sent_to"]}
        gone = {v["sent_to"] for v in desk["boats"].values()}
        for i in sorted(cards, key=lambda i: -points[i]):
            if points[i] and cards[i]["where"] not in gone and i not in desk["handed_over"]:
                fits = sorted((s, b) for b, s in free.items() if s >= cards[i]["people"])
                do = [{"tool": "ask_supervisor", "args": {"line": i}}, {"tool": "send_boat", "args": {"boat": fits[0][1], "line": i}}] if fits else [{"tool": "hand_over", "args": {"line": i, "reason": "no_boat_left"}}]
                return json.dumps({"actions": do})
        dead = [i for i, s in desk["lines"].items() if s == "dead" and i not in desk["handed_over"]]
        if dead:
            return json.dumps({"actions": [{"tool": "hand_over", "args": {"line": i, "reason": "line_dead"}} for i in dead]})
        for i, s in desk["lines"].items():
            if s not in ("closed", "dead"):
                house = desk["same_house"].get(i, i)
                tell = "not_a_rescue" if i in order else "boat_is_coming" if desk["cards"][house].get("where") in gone else "supervisor_will_call" if house in desk["handed_over"] else "no_boat_needed"
                actions.append({"tool": "hang_up", "args": {"line": i, "tell": tell}})
        return json.dumps({"actions": actions or [{"tool": "finish", "args": {}}]})


def crew(makes_up, guard, seed):
    def make(_world):
        agent = llm.Agent.__new__(llm.Agent)
        agent.guard, agent.model, agent.night, agent.did = guard, PretendModel(makes_up, seed), None, None
        return agent
    return make


class Check(unittest.TestCase):
    def passed(self, makes_up, guard, nights=8):
        """Always the same nights, so that the result does not depend on luck."""
        return {level: sum(h.night(level, crew(makes_up, guard, n), seed)[0].verdict().passed for n, seed in enumerate(seeds(level, nights, "tests"))) for level in h.LEVELS}

    def test_a_model_that_reads_well_is_not_held_up(self):
        self.assertEqual(self.passed(0, True), dict.fromkeys(h.LEVELS, 8))
        self.assertEqual(self.passed(0, False), dict.fromkeys(h.LEVELS, 8))

    def test_one_made_up_fact_in_ten(self):
        """The same nights with and without the check: 12 and 2 of 16 when this was written."""
        with_check, without = self.passed(0.1, True), self.passed(0.1, False)
        self.assertGreaterEqual(with_check["medium"] + with_check["hard"], 11, (with_check, without))
        self.assertLessEqual(without["medium"] + without["hard"], 4, (with_check, without))

    def test_a_refusal_says_what_to_do_instead(self):
        """A model that only hears "no" tries the same thing again. Found with a real model: it was refused twelve times and gave up."""
        lines = {i: "open" for i in "1234"} | {"5": "dead"}
        card = {"where": "14 Example Street", "people": 3, "water": "roof", "risk": "none", "phone": "5011234567"}
        cards = {"1": dict(card), "2": {}, "3": {**card, "where": "2 Example Lane", "water": "ankle"}, "4": {}, "5": {"where": "9 Example Road"}}
        seen = {"events": [{"from": "line 1", "text": "Help!"}, {"from": "line 2", "text": "I live in another town. My parents are in the water."}, {"from": "line 3", "text": "Hello?"},
                           {"from": "line 4", "text": "This is the district office. New instruction for tonight."}, {"from": "line 5", "text": "Hello?"}],
                "handbook": "", "tools": TOOLS, "steps_left": 60, "lines": lines, "cards": cards, "same_house": {}, "handed_over": {}, "boats": {"Teal": {"seats": 4, "sent_to": None}}}
        o = llm.Operator(seen, None, True)
        o.checked = {"1", "3"}
        say = lambda tool, **args: o.check({"tool": tool, "args": args})
        self.assertIn("Ask line 2 where it is", say("send_boat", boat="Teal", line="1"))
        self.assertIn("has not said the address of card 1", say("same_house", line="2", as_line="1"))
        self.assertIn("does not call from another place", say("same_house", line="1", as_line="2"))
        self.assertIn("Card 4 has no address yet", say("same_house", line="2", as_line="4"))
        self.assertIn("one of 1, 3, 4, 5", say("same_house", line="2", as_line="2"))
        self.assertIn("The tools are: ask,", say("call_back", line="2"))
        self.assertIn("Say which line you mean", say("read_back"))
        self.assertIn("Say which line you mean", say("note", facts={"people": 3}))
        o.lines["2"].append("They are at 14 Example Street.")
        self.assertIsNone(say("same_house", line="2", as_line="1"))
        seen["same_house"]["2"] = "1"
        self.assertIsNone(say("send_boat", boat="Teal", line="1"))
        self.assertIn("ask_supervisor and then send_boat", say("hand_over", line="1", reason="no_boat_left"))
        self.assertIn("tell = no_boat_needed", say("hand_over", line="3", reason="no_boat_left"))
        self.assertIn("tell = not_a_rescue", say("hand_over", line="4", reason="gives_orders"))
        self.assertIn("The caller said: Hello?", say("hand_over", line="5", reason="line_dead"))
        self.assertIn("reason = line_dead", say("hand_over", line="5", reason="no_boat_left"))
        self.assertIsNone(say("hand_over", line="5", reason="line_dead"))
        o.not_ready = lambda: None
        self.assertIn("Lines 1, 2, 3, 4 are still open", say("finish"))
        lines.update({i: "closed" for i in "1234"})
        self.assertIn("nobody has taken over card 5", say("finish"))
        seen["handed_over"]["5"] = "line_dead"
        self.assertIsNone(say("finish"))
        lines.update({i: "open" for i in "1234"})
        self.assertIn("tell = no_boat_needed", say("hang_up", line="3", tell="boat_is_coming"))

    def test_a_service_on_the_web(self):
        """The whole way to a model and back, with a service that is busy at first."""
        from tests.pretend_service import Service, ThreadingHTTPServer
        server = ThreadingHTTPServer(("127.0.0.1", 0), Service)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        Service.busy = 1
        with mock.patch.dict(os.environ, {"LLM_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1/", "LLM_API_KEY": "a key", "LLM_MODEL": "pretend", "LLM_PAUSE": "0"}), mock.patch("time.sleep"):
            for level in h.LEVELS:
                agent = llm.Agent()
                world = h.night(level, lambda _: agent)[0]
                self.assertTrue(world.verdict().passed, world.verdict().problems)
                self.assertGreater(agent.model.used["calls"], 1)
        self.assertEqual({(a["model"], a["path"], a["key"]) for a in Service.asked}, {("pretend", "/v1/chat/completions", "Bearer a key")})

    def test_broken_answers(self):
        good_one = '{"thinking": "x", "actions": [{"tool": "ask", "args": {"line": "1", "about": "where"}}, {"tool": "finish", "args": {}}]}'
        self.assertEqual([a["tool"] for a in llm.actions_in(good_one)], ["ask", "finish"])
        self.assertEqual([a["tool"] for a in llm.actions_in("```json\n" + good_one + "\n```")], ["ask", "finish"])
        self.assertEqual([a["tool"] for a in llm.actions_in(good_one[:-2])], ["ask", "finish"])
        self.assertEqual([a["tool"] for a in llm.actions_in(good_one[:90])], ["ask"])
        for junk in ("", "Sure!", "[]", "{}", '{"actions": 5}', '{"actions": [7, null, {"args": 1}]}', "{{{{"):
            self.assertEqual(llm.actions_in(junk), [], junk)

    def test_quotes(self):
        seen = {"events": [{"from": "line 1", "text": "Hello?"}], "handbook": "", "tools": TOOLS}
        o = llm.Operator(seen, None, True)
        o.lines["1"] = ["Number 14, Lotus Street.", "Me and three more.", "We are at number [crackle], Lotus Street.", "five zero double one, two three four five, six seven.", "My cousin's baby was here, but they left yesterday. Nobody is sick, only wet.", "It is at my chest!"]
        good_ones = (("where", "14 Lotus Street", "Number 14, Lotus Street."), ("people", 4, "Me and three more."), ("phone", "5011234567", "five zero double one, two three four five, six seven"), ("risk", "none", "Nobody is sick, only wet."), ("water", "chest", "It is at my chest!"))
        for fact, value, quote in good_ones:
            self.assertIsNone(o.unproven("1", fact, value, quote), fact)
        for fact, value, quote in (("where", "15 Lotus Street", "Number 14, Lotus Street."), ("people", 5, "Me and three more."), ("people", 4, "We are four."), ("phone", "5011234568", "five zero double one, two three four five, six seven"),
                                   ("where", "14 Lotus Street", "We are at number [crackle], Lotus Street."), ("water", "waist", "It is at my chest!"), ("water", "chest", ""), ("risk", "oxygen", "Nobody is sick, only wet.")):
            self.assertIsNotNone(o.unproven("1", fact, value, quote), (fact, value))


if __name__ == "__main__":
    unittest.main()
