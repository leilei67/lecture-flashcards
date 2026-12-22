# Lecture flashcards

Turn a lecture-notes PDF into Anki flashcards that also read as notes: one deck per chapter, a card for every definition, theorem, proof and example.

It is a [Claude Code](https://claude.com/claude-code) skill (Claude writes the cards from your PDF), Python scripts that build the decks, and an Anki add-on.

On desktop Anki, the add-on gives you:

- clickable theorem references that open the result in a pop-up
- a view of the whole chapter as notes
- a graph of which results depend on which
- a jump to the right page of the PDF
- ★ for important results, and a menu item that copies them to an "Important proofs" deck, sorted by chapter

Formulas are written in [Typst](https://typst.app) and stored as images, so cards also work on phones.

## Install

You need [uv](https://docs.astral.sh/uv/), Anki, and the [AnkiConnect](https://ankiweb.net/shared/info/2055492159) add-on (code `2055492159`).

1. Put the skill where Claude Code looks for it:

   ```bash
   git clone https://github.com/leilei67/lecture-flashcards ~/.claude/skills/lecture-flashcards
   ```

2. Install the Anki add-on: download `lecture_notes.ankiaddon` from the [latest release](https://github.com/leilei67/lecture-flashcards/releases/latest), then in Anki use Tools → Add-ons → Install from file, and restart Anki.

3. Optional: to edit formulas inside Anki, add [Inline Typst](https://github.com/leilei67/anki-typst).

## Use

In Claude Code, open a folder for your flashcards and ask:

> Make flashcards for chapter 1 of ~/Documents/analysis-notes.pdf

Claude writes `<course>/ch1_cards.py`, builds the deck, checks it in a browser and imports it into Anki. Check the cards against your notes: it can make mistakes.

## Use without Claude

A chapter is a Python file you can write by hand. Try the example, from the skill folder:

```bash
uv run scripts/build_deck.py example/ch1_cards.py example/notes.pdf
```

This writes `example/build/Metric_Spaces_example_Ch1.apkg`, which Anki imports. The format is in [reference/card-format.md](reference/card-format.md) and the Typst notes in [reference/typst.md](reference/typst.md).

| Script | What it does |
|---|---|
| `build_deck.py` | builds a chapter's `.apkg` |
| `preview.py` | shows a chapter in the browser, without Anki |
| `anki.py` | installs the add-on, imports decks, updates cards already in Anki without touching "My Notes" |
| `share.py` | packs whole courses and the add-ons to send to friends |

Decks include the PDF you build them from, so check you may share it before sharing a deck.

Tested on macOS. Windows and Linux should work but are untested.
