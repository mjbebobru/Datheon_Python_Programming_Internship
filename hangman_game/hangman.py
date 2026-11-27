#!/usr/bin/env python3
"""Terminal Hangman - guess the hidden word letter by letter in 6 mistakes."""

import os
import random
import string

MAX_MISTAKES = 6
MIN_WORD_LENGTH = 5
WORDLIST_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "words.txt")

# Fallback used if words.txt is missing or unreadable.
FALLBACK_WORDS = [
    "python", "keyboard", "gallows", "network", "monitor", "science",
    "program", "journey", "culture", "balance", "picture", "weather",
]

STAGES = [
    r"""
   +---+
   |   |
       |
       |
       |
       |
 =========
""",
    r"""
   +---+
   |   |
   O   |
       |
       |
       |
 =========
""",
    r"""
   +---+
   |   |
   O   |
   |   |
       |
       |
 =========
""",
    r"""
   +---+
   |   |
   O   |
  /|   |
       |
       |
 =========
""",
    r"""
   +---+
   |   |
   O   |
  /|\  |
       |
       |
 =========
""",
    r"""
   +---+
   |   |
   O   |
  /|\  |
  /    |
       |
 =========
""",
    r"""
   +---+
   |   |
   O   |
  /|\  |
  / \  |
       |
 =========
""",
]


def load_words():
    """Load words from words.txt (alphabetic, >= MIN_WORD_LENGTH); else fallback."""
    try:
        with open(WORDLIST_FILE, encoding="utf-8") as f:
            words = [w.strip().lower() for w in f
                     if w.strip().isalpha() and len(w.strip()) >= MIN_WORD_LENGTH]
        if words:
            return words
    except OSError:
        pass
    return FALLBACK_WORDS


def masked(word, correct):
    return " ".join(c.upper() if c in correct else "_" for c in word)


def draw(word, correct, wrong):
    print(STAGES[len(wrong)])
    print("Word:  ", masked(word, correct))
    print("Wrong: ", " ".join(sorted(l.upper() for l in wrong)) or "-")
    print(f"Lives: {MAX_MISTAKES - len(wrong)} / {MAX_MISTAKES}\n")


def play_round(words):
    word = random.choice(words)
    correct, wrong = set(), set()
    letters = set(word)

    print("\n=== HANGMAN ===")
    while len(wrong) < MAX_MISTAKES and not letters <= correct:
        draw(word, correct, wrong)
        guess = input("Guess a letter: ").strip().lower()

        if len(guess) != 1 or guess not in string.ascii_lowercase:
            print("-> Please enter a single letter (A-Z).")
            continue
        if guess in correct or guess in wrong:
            print(f"-> You already guessed '{guess.upper()}'. No penalty - try another.")
            continue

        if guess in letters:
            correct.add(guess)
            print(f"-> Nice! '{guess.upper()}' is in the word.")
        else:
            wrong.add(guess)
            print(f"-> Sorry, '{guess.upper()}' is not in the word.")

    draw(word, correct, wrong)
    if letters <= correct:
        print(f"*** You WIN! The word was '{word.upper()}'. ***")
    else:
        print(f"*** You lose. The word was '{word.upper()}'. ***")


def main():
    words = load_words()
    try:
        while True:
            play_round(words)
            if input("\nPlay again? (y/n): ").strip().lower() not in ("y", "yes"):
                break
    except (KeyboardInterrupt, EOFError):
        print()
    print("Thanks for playing!")


if __name__ == "__main__":
    main()
