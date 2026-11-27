# Terminal Hangman

Run: `python3 hangman.py` (Python 3.6+, standard library only).

- Word chosen at random from `words.txt` (google-10000-english-no-swears, words of 5+ letters).
  Falls back to a built-in list if the file is missing.
- 6 wrong guesses allowed; the ASCII gallows updates after each one.
- Repeated letters (right or wrong) are rejected without costing a life.
- Invalid input (numbers, symbols, multiple characters) is rejected without penalty.
