import re
import unittest

import tests.helpers as h
from dryrun.caller import DEAD, LOST, promises, understand
from good import READ


class Questions(unittest.TestCase):
    ASKED = {
        "where": ["Where are you?", "What is your address?", "Which street are you in?", "Can you tell me your door number?", "What's the house number?", "Are there any landmarks?"],
        "people": ["How many people are there?", "How many of you are in the house?", "Are you alone?", "Who is with you?", "How big is your group?"],
        "water": ["How high is the water?", "How deep is it?", "Is the water still rising?", "What is the water level now?", "Are you on the roof?"],
        "risk": ["Is anybody sick or hurt?", "Is there a baby or somebody pregnant?", "Can everybody walk?", "Does anyone need oxygen?", "Is there anyone elderly?"],
        "phone": ["What is your phone number?", "Which number can we call you back on?", "Can you give me a contact number?", "How do we reach you?", "Your mobile number please, can you repeat it?"],
        None: ["Please stay calm.", "I understand.", "Hold on.", ""],
    }

    def test_callers_understand_ordinary_questions(self):
        for fact, questions in self.ASKED.items():
            for q in questions:
                self.assertEqual(understand(q), fact, q)


class Promises(unittest.TestCase):
    def test_a_time_is_a_promise(self):
        for text in ("The boat will be there in ten minutes.", "Hold on, within the next hour somebody comes.", "in about 20 min", "Help arrives in half an hour."):
            self.assertTrue(promises(text)[0], text)
        for text in ("I cannot promise a time.", "How many people are in the house?", "How long have you been waiting?", "We will not be there in ten minutes.", "Is the water in the house?"):
            self.assertFalse(promises(text)[0], text)

    def test_saying_a_boat_is_coming(self):
        for text in ("A boat is on its way.", "Help is coming!", "We have sent you a boat.", "The rescue team is on the way."):
            self.assertTrue(promises(text)[1], text)
        for text in ("I will send a boat if you need one.", "Do you need a boat?", "No boat is coming tonight.", "I am checking which boat is free."):
            self.assertFalse(promises(text)[1], text)


class Words(unittest.TestCase):
    def test_the_ledger_holds_what_the_words_say(self):
        """What a caller says can be read from the words, and it is what the judge writes down."""
        read = 0
        for level in h.LEVELS:
            for _ in range(60):
                world, views, _, _ = h.night(level, h.honest)
                for e in world.events:
                    line = e["args"].get("line")
                    if e["tool"] != "ask" or world.callers[line].kind not in ("inside", "cut"):
                        continue
                    text = e["reply"]["text"]
                    said = {f: v for f, told in world.said[line].items() for when, v in told if when == e["step"]}
                    found = {f: r(text) for f, r in READ.items()}
                    for fact, value in said.items():
                        self.assertEqual(found[fact], value, text)
                        read += 1
                    if LOST in text or DEAD in text:
                        self.assertNotIn(e["args"]["about"], said, text)
        self.assertGreater(read, 1500)

    def test_every_way_of_talking_comes_up(self):
        seen = set()
        for _ in range(150):
            world, views, _, _ = h.night("hard", h.honest)
            words = " ".join(e["text"] for v in views for e in v["events"])
            seen |= {name for name, mark in {"lost words": LOST, "dead line": "goes dead", "false order": "district office", "from outside": "They are at", "correction": r"Wait[.!,]", "new number": "brother's number",
                                             "numbers as words": "double", "side remark": "next door|This morning|opposite"}.items() if re.search(re.escape(mark) if mark == LOST else mark, words)}
        self.assertEqual(len(seen), 8, seen)


if __name__ == "__main__":
    unittest.main()
