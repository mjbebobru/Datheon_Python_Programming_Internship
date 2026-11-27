# Rule-Based Support Chatbot

A keyword- and regex-driven customer support assistant written in pure Python 3 (standard library only).

## Run

    python chatbot.py                 # uses faq.json
    python chatbot.py --data my.json  # custom dataset

Exit with `bye`, `exit` or `quit`. Type `help` to list topics.

## Test

    python -m unittest discover -s tests

## How it works

1. **Normalize**: lowercase, strip, remove punctuation, collapse whitespace.
2. **Exit check**: `bye` / `exit` / `quit` work in every state.
3. **State machine**: `GREETING -> LISTENING -> CONFIRMING -> EXIT`.
4. **Intent matching**: each FAQ is scored 0-1 using
   - regex `patterns` (strong signal),
   - author-listed `keywords` (typo tolerant, lightly stemmed),
   - word overlap and string similarity with the FAQ question.
5. **Confidence handling**
   - score >= 0.60: answer directly
   - 0.35 to 0.60: ask "Did you mean ...? (yes/no)"
   - below 0.35: fallback message; after two misses in a row, list available topics.

## Dataset format (`faq.json`)

The original `greetings` + `faqs` (`question`, `answer`) format is supported. Optional fields:
`bot_name`, `exit_commands`, `thanks`, `responses` (message templates), and per-FAQ `keywords` and `patterns`.
To add a topic, append an entry to `faqs`; no code changes needed.
