#!/usr/bin/env python3
"""Rule-based customer support chatbot.

Pipeline for every message:
    normalize -> exit check -> state handling -> intent matching -> response

Conversation states:
    GREETING   -> waiting for the user's first message
    LISTENING  -> identifying intents and resolving them
    CONFIRMING -> asked "did you mean X?" after a low-confidence match
    EXIT       -> conversation finished

Usage:
    python chatbot.py                  # uses faq.json next to this file
    python chatbot.py --data my.json   # custom dataset
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path
from typing import Optional

DEFAULT_DATA = Path(__file__).with_name("faq.json")

# Confidence thresholds (0..1)
HIGH_CONFIDENCE = 0.60   # answer directly
LOW_CONFIDENCE = 0.35    # ask "did you mean ...?"; below this -> fallback

STOPWORDS = frozenset(
    """a an the is are was were be am do does did can could will would should
    i me my we our you your it its to of in on at for with and or but if so
    what when where who how which why please tell about any some there this that
    get got have has had want need like know""".split()
)

YES_WORDS = {"yes", "y", "yeah", "yep", "yup", "yea", "sure", "correct", "right", "ok", "okay", "alright",
             "absolutely", "definitely", "k"}
NO_WORDS = {"no", "n", "nope", "nah", "wrong", "incorrect"}
HELP_WORDS = {"help", "topics", "menu", "options"}


class State(Enum):
    GREETING = auto()
    LISTENING = auto()
    CONFIRMING = auto()
    EXIT = auto()


# --------------------------------------------------------------------------- #
# Text helpers
# --------------------------------------------------------------------------- #
def normalize(text: str) -> str:
    """Lowercase, strip, drop punctuation (keeping apostrophes) and collapse spaces."""
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9'\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def stem(word: str) -> str:
    """Very light suffix stripping so 'certificates' ~ 'certificate'."""
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def keywords_of(text: str) -> set[str]:
    """Regex keyword extraction: alphanumeric tokens minus stopwords, stemmed."""
    return {stem(t) for t in re.findall(r"[a-z0-9]+", normalize(text)) if t not in STOPWORDS}


def contains_phrase(text: str, phrases) -> bool:
    """Whole-word / whole-phrase match so 'hi' does not match 'this'."""
    return any(re.search(rf"\b{re.escape(p)}\b", text) for p in phrases)


def _token_match(a: str, b: str) -> bool:
    """Exact match, or a close typo match for longer words."""
    if a == b:
        return True
    return min(len(a), len(b)) >= 6 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.85


# --------------------------------------------------------------------------- #
# Knowledge base
# --------------------------------------------------------------------------- #
@dataclass
class FAQ:
    question: str
    answer: str
    keywords: set[str]
    question_tokens: set[str]
    patterns: list[re.Pattern]

    @classmethod
    def from_dict(cls, d: dict) -> "FAQ":
        return cls(
            question=d["question"],
            answer=d["answer"],
            keywords={stem(k) for k in d.get("keywords", []) for k in re.findall(r"[a-z0-9]+", k.lower())},
            question_tokens=keywords_of(d["question"]),
            patterns=[re.compile(p, re.IGNORECASE) for p in d.get("patterns", [])],
        )

    def score(self, text: str, user_tokens: set[str]) -> float:
        """Return a confidence score in [0, 1] for how well `text` matches this FAQ."""
        if any(p.search(text) for p in self.patterns):
            return 0.95

        if not user_tokens:
            return 0.0

        # Explicit keywords the author listed (typo tolerant).
        kw_hits = sum(any(_token_match(u, k) for u in user_tokens) for k in self.keywords)
        kw_score = min(kw_hits / 2, 1.0) if self.keywords else 0.0

        # Overlap with the FAQ question itself (F1 of precision / recall).
        overlap = sum(any(_token_match(u, q) for q in self.question_tokens) for u in user_tokens)
        if overlap and self.question_tokens:
            precision = overlap / len(user_tokens)
            recall = overlap / len(self.question_tokens)
            f1 = 2 * precision * recall / (precision + recall)
        else:
            f1 = 0.0

        # Without a single shared word, character-level similarity is just noise.
        if not kw_hits and not overlap:
            return 0.0

        fuzzy = difflib.SequenceMatcher(None, text, normalize(self.question)).ratio()
        return min(0.95, 0.55 * kw_score + 0.45 * max(f1, fuzzy))


def load_data(path: Path) -> dict:
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data.get("faqs"), list) or not data["faqs"]:
        raise ValueError(f"{path}: 'faqs' must be a non-empty list")
    for i, faq in enumerate(data["faqs"]):
        if "question" not in faq or "answer" not in faq:
            raise ValueError(f"{path}: faq #{i} needs 'question' and 'answer'")
    return data


# --------------------------------------------------------------------------- #
# Chatbot
# --------------------------------------------------------------------------- #
class ChatBot:
    DEFAULT_RESPONSES = {
        "greeting": "Hello! I'm {bot_name}. How can I help you today? (type 'help' for topics, 'bye' to exit)",
        "thanks": "You're welcome! Anything else?",
        "confirm": 'Did you mean: "{question}"? (yes/no)',
        "confirm_yes": "Great, here's the answer:",
        "confirm_no": "Sorry about that. Could you rephrase your question?",
        "fallback": "I'm sorry, I didn't understand that. Could you rephrase it?",
        "fallback_repeat": "I'm still having trouble understanding. Here is what I can help with:",
        "empty": "Please type a question and I'll do my best to help.",
        "goodbye": "Goodbye!",
        "ack": "Great! What else can I help you with?",
        "negative": "No problem! If you need anything else, just ask, or type 'bye' to exit.",
        "how_are_you": "I'm doing well, thanks for asking! How can I help you today?",
        "who_are_you": "I'm {bot_name}, a support assistant. Type 'help' to see what I can answer.",
        "can_do": "I can answer common support questions. Type 'help' to see the full list.",
    }

    def __init__(self, data: dict):
        self.bot_name = data.get("bot_name", "Assistant")
        self.greetings = [normalize(g) for g in data.get("greetings", ["hello", "hi", "hey"])]
        self.exit_commands = [normalize(e) for e in data.get("exit_commands", ["bye", "exit", "quit"])]
        self.thanks = [normalize(t) for t in data.get("thanks", ["thanks", "thank you"])]
        self.acks = self._phrase_regex(data.get("acknowledgements", ["okay", "ok", "sure", "sure thing", "got it"]))
        self.negatives = self._phrase_regex(data.get("negatives", ["no", "nope", "nothing else", "that's all"]))
        self.small_talk = [
            ([re.compile(p, re.IGNORECASE) for p in item["patterns"]], item["response"])
            for item in data.get("small_talk", [])
        ]
        self.faqs = [FAQ.from_dict(f) for f in data["faqs"]]
        self.responses = {**self.DEFAULT_RESPONSES, **data.get("responses", {})}

        self.state = State.GREETING
        self.pending: Optional[FAQ] = None   # FAQ awaiting yes/no confirmation
        self.fallback_count = 0

    # -- public API ---------------------------------------------------------
    @classmethod
    def from_file(cls, path: Path = DEFAULT_DATA) -> "ChatBot":
        return cls(load_data(path))

    @property
    def finished(self) -> bool:
        return self.state is State.EXIT

    def respond(self, raw: str) -> str:
        """Process one user message and return the bot's reply."""
        text = normalize(raw)

        if not text:
            return self._say("empty")

        # Exit commands work in every state.
        if self._is_exit(text):
            self.state = State.EXIT
            return self._say("goodbye")

        if self.state is State.CONFIRMING:
            reply = self._handle_confirmation(text)
            if reply is not None:
                return reply
            # Not a yes/no -> treat as a fresh question.
            self.state, self.pending = State.LISTENING, None

        if self._is_greeting(text):
            self.state = State.LISTENING
            self.fallback_count = 0
            return self._say("greeting")

        if self.state is State.GREETING:
            self.state = State.LISTENING  # user skipped the greeting; carry on

        if text in HELP_WORDS:
            return self._topics()

        # Casual replies: "no thanks", "okay", "sure thing", "that's all" ...
        thanks_rx = self._phrase_regex(self.thanks)
        if self.negatives.search(text) and self._only_made_of(text, self.negatives, thanks_rx):
            self.fallback_count = 0
            return self._say("negative")
        if contains_phrase(text, self.thanks) and len(text.split()) <= 4:
            return self._say("thanks")
        if self._only_made_of(text, self.acks):
            self.fallback_count = 0
            return self._say("ack")

        # Small talk ("how are you", "who are you") when it isn't an FAQ question.
        faq, score = self._best_match(text)
        if not (faq and score >= HIGH_CONFIDENCE):
            for patterns, key in self.small_talk:
                if any(p.search(text) for p in patterns):
                    return self._say(key)

        return self._resolve(text)

    # -- internals ----------------------------------------------------------
    @staticmethod
    def _phrase_regex(phrases) -> re.Pattern:
        """One regex matching any phrase as whole words, longest phrases first."""
        norm = sorted({normalize(p) for p in phrases if normalize(p)}, key=len, reverse=True)
        return re.compile(r"\b(?:" + "|".join(re.escape(p) for p in norm) + r")\b")

    def _only_made_of(self, text: str, *regexes: re.Pattern) -> bool:
        """True if the message is nothing but phrases from the given sets (plus filler)."""
        rest, found = text, False
        for rx in regexes:
            rest, n = rx.subn(" ", rest)
            found = found or n > 0
        rest = re.sub(r"\b(then|please|thing|that|it|so|well|very|much|really|too|and|again|now)\b", " ", rest)
        return found and not rest.strip()

    def _say(self, key: str, **kw) -> str:
        return self.responses[key].format(bot_name=self.bot_name, **kw)

    def _is_exit(self, text: str) -> bool:
        # Exact command, or a short message containing it ("ok bye"), but not
        # a long question that merely mentions the word.
        return text in self.exit_commands or (
            len(text.split()) <= 3 and contains_phrase(text, self.exit_commands)
        )

    def _is_greeting(self, text: str) -> bool:
        # Only treat as a greeting when it is short, so "hi, when are you open?"
        # is still answered as a question.
        return len(text.split()) <= 4 and contains_phrase(text, self.greetings)

    def _topics(self) -> str:
        lines = "\n".join(f"  - {f.question}" for f in self.faqs)
        return f"You can ask me things like:\n{lines}"

    def _best_match(self, text: str) -> tuple[Optional[FAQ], float]:
        tokens = keywords_of(text)
        scored = [(faq.score(text, tokens), faq) for faq in self.faqs]
        score, faq = max(scored, key=lambda s: s[0])
        return (faq, score) if score > 0 else (None, 0.0)

    def _resolve(self, text: str) -> str:
        faq, score = self._best_match(text)

        if faq and score >= HIGH_CONFIDENCE:
            self.fallback_count = 0
            return faq.answer

        if faq and score >= LOW_CONFIDENCE:
            self.pending = faq
            self.state = State.CONFIRMING
            return self._say("confirm", question=faq.question)

        # Low confidence: graceful fallback; escalate to listing topics.
        self.fallback_count += 1
        if self.fallback_count >= 2:
            return f"{self._say('fallback_repeat')}\n{self._topics().split(chr(10), 1)[1]}"
        return self._say("fallback")

    def _handle_confirmation(self, text: str) -> Optional[str]:
        text = re.sub(r"\b(no problem|no worries|not a problem)\b", "ok", text)
        words = set(text.split())
        if words & YES_WORDS and not words & NO_WORDS:
            faq, self.pending, self.state = self.pending, None, State.LISTENING
            self.fallback_count = 0
            return f"{self._say('confirm_yes')} {faq.answer}"
        if words & NO_WORDS and not words & YES_WORDS:
            self.pending, self.state = None, State.LISTENING
            return self._say("confirm_no")
        return None


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def run_cli(bot: ChatBot) -> None:
    print(f"{bot.bot_name}: {bot._say('greeting')}")
    bot.state = State.LISTENING
    while not bot.finished:
        try:
            user = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print(f"\n{bot.bot_name}: {bot._say('goodbye')}")
            return
        print(f"{bot.bot_name}: {bot.respond(user)}")


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Rule-based support chatbot")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA, help="path to FAQ JSON dataset")
    args = parser.parse_args(argv)
    try:
        bot = ChatBot.from_file(args.data)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Could not load dataset: {exc}", file=sys.stderr)
        return 1
    run_cli(bot)
    return 0


if __name__ == "__main__":
    sys.exit(main())
