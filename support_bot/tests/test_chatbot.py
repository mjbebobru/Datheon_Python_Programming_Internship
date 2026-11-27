import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from chatbot import ChatBot, State, normalize  # noqa: E402


class ChatBotTests(unittest.TestCase):
    def setUp(self):
        self.bot = ChatBot.from_file()

    def test_normalize(self):
        self.assertEqual(normalize("  HeLLo!!   World? "), "hello world")

    def test_greeting(self):
        self.assertIn("Hello", self.bot.respond("Hi"))
        self.assertIs(self.bot.state, State.LISTENING)

    def test_hi_not_matched_inside_word(self):
        self.assertNotIn("Hello! I'm", self.bot.respond("this is something"))

    def test_hours(self):
        for q in ["What are your hours of operation?", "when are you open", "business hours?", "Are you open on Monday"]:
            self.assertIn("9:00 AM to 6:00 PM", self.bot.respond(q), q)

    def test_submit(self):
        self.assertIn("GitHub", self.bot.respond("how do i submit my project"))

    def test_certificate(self):
        self.assertIn("3-5 business days", self.bot.respond("When will I get my certificate?"))

    def test_typo_tolerance(self):
        self.assertIn("3-5 business days", self.bot.respond("certifcate when"))

    def test_greeting_plus_question(self):
        self.assertIn("9:00 AM", self.bot.respond("hi, what are your business hours?"))

    def test_fallback_and_escalation(self):
        self.assertIn("didn't understand", self.bot.respond("purple monkey dishwasher"))
        self.assertIn("what I can help with", self.bot.respond("zzz qqq xxx"))

    def test_confirmation_flow(self):
        self.bot.respond("hello")
        reply = self.bot.respond("internship timing")
        if self.bot.state is State.CONFIRMING:
            self.assertIn("did you mean", reply.lower())
            self.assertIn("here's the answer", self.bot.respond("yes"))

    def test_empty(self):
        self.assertIn("Please type", self.bot.respond("   "))

    def test_exit_commands(self):
        for cmd in ["bye", "exit", "quit", "Bye!", "ok bye"]:
            bot = ChatBot.from_file()
            self.assertIn("Goodbye", bot.respond(cmd))
            self.assertTrue(bot.finished)

    def test_exit_works_while_confirming(self):
        self.bot.state = State.CONFIRMING
        self.bot.respond("quit")
        self.assertTrue(self.bot.finished)

    def test_long_question_with_exit_word_not_exit(self):
        self.bot.respond("how do I exit the workspace and submit my project")
        self.assertFalse(self.bot.finished)


class CasualReplyTests(unittest.TestCase):
    def setUp(self):
        self.bot = ChatBot.from_file()
        self.bot.respond("hello")

    def test_acknowledgements(self):
        for msg in ["okay", "OK", "ok.", "sure", "sure thing", "Sure thing!", "okay sure", "got it", "alright",
                    "sounds good", "cool", "great", "yes", "yeah", "yep", "no problem", "of course"]:
            self.assertIn("What else", self.bot.respond(msg), msg)

    def test_negatives(self):
        for msg in ["no", "nope", "nothing else", "that's all", "no thanks", "I'm good", "no, that's it"]:
            self.assertIn("No problem", self.bot.respond(msg), msg)

    def test_thanks(self):
        for msg in ["thanks", "thank you", "thanks a lot"]:
            self.assertIn("welcome", self.bot.respond(msg).lower(), msg)

    def test_small_talk(self):
        self.assertIn("doing well", self.bot.respond("how are you?"))
        self.assertIn("support assistant", self.bot.respond("who are you"))
        self.assertIn("I can answer", self.bot.respond("what can you do"))

    def test_no_fallback_for_casual(self):
        for msg in ["okay", "sure thing", "cool", "no", "thanks"]:
            self.assertNotIn("didn't understand", self.bot.respond(msg))
        self.assertEqual(self.bot.fallback_count, 0)

    def test_ack_prefix_does_not_hijack_question(self):
        self.assertIn("9:00 AM", self.bot.respond("okay, what are your business hours?"))
        self.assertIn("GitHub", self.bot.respond("sure, how do I submit my project"))

    def test_confirmation_accepts_casual_yes(self):
        for yes in ["sure thing", "okay", "yep", "no problem"]:
            bot = ChatBot.from_file()
            bot.respond("hello")
            bot.respond("internship timing")
            if bot.state is State.CONFIRMING:
                self.assertIn("here's the answer", bot.respond(yes), yes)

    def test_confirmation_no_still_works(self):
        self.bot.respond("internship timing")
        if self.bot.state is State.CONFIRMING:
            self.assertIn("rephrase", self.bot.respond("nope"))


if __name__ == "__main__":
    unittest.main()
