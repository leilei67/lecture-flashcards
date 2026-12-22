---
name: lecture-flashcards
description: Anki flashcards from a lecture-notes PDF, one deck per chapter, in the lecture-note layout (Typst maths, clickable theorem links, chapter notes view, graph, PDF jump) via the bundled lecture_notes add-on. Use when making flashcards for a course, adding or fixing cards in such decks, or changing the card tooling or add-on.
---

# Lecture flashcards

One **course** = one PDF of lecture notes = one top-level Anki deck (`Analysis`, `Linear Algebra`). Each chapter becomes `<Course>::Ch N – <Title>` with subdecks `Theorems::Statements`, `Theorems::Proofs`, `Examples`. Links, related notes and graphs stay inside one course.

Where things live:

- **Course folders**: `<course>/` in the user's flashcards project, one `ch<N>_cards.py` per chapter plus `mynotes.md` (the user's old comments, mapped to results). If `local.md` exists beside this file, read it first: it names this user's project folder and their finished course, whose style to copy. Otherwise copy the style of [example/ch1_cards.py](example/ch1_cards.py).
- **Tooling** (this skill): `scripts/build_deck.py`, `scripts/preview.py`, `scripts/anki.py`, `scripts/share.py`, and the add-on source `addon/lecture_notes/`. Run scripts with `uv run <script>`; each one's docstring has its usage.
- **Sharing a course** with other people: `scripts/share.py <out> <course>...` writes one folder for any number of courses (per course, one .apkg of every chapter with the PDF bundled, My Notes empty, no review history; the lecture_notes add-on, and Inline Typst if installed, as `.ankiaddon` files; a README). Anki's own File → Export leaves the PDF out, because the cards name it only as text. Build it from the card files, so first carry any edits the user made in Anki back into them (`anki.py diff` lists the differences). To publish an update, attach the .apkg and .ankiaddon files to a new GitHub release (`gh release create <date> <out>/*.apkg <out>/*.ankiaddon`), not to a commit, so the large files stay out of git history.
- **Rendered formulas**: `~/.cache/lecture-flashcards/typst/`, shared by all courses.

**On claude.ai** the course folders, Anki and AnkiConnect are out of reach (they live on the user's computer). Work from the files the user uploads: the lecture-notes PDF, plus any `ch<N>_cards.py` and `mynotes.md` to extend. Install with `pip install genanki pymupdf typst` and run the scripts with `python`; `build_deck.py` uses the typst package when there is no `typst` CLI. Skip `anki.py` and the Anki step: hand the user each chapter's .apkg, the card files (to copy into their course folder), `chapter.html` from `preview.py`, and `lecture_notes.ankiaddon` (`share.package_addon`) if the add-on changed.

## Steps

1. **Survey.** Extract the PDF's text and table of contents with pymupdf into the scratchpad. List every numbered item per chapter, every proof left as an exercise ("exercise", "check", "left to the reader", "similarly") and every apparent erratum. Export the user's old cards for the course with `anki.py export-old`, look at their images, and write `mynotes.md`: each comment the user typed themselves, matched to the result it belongs to by content (old card numbering may be stale). Done when every chapter's items are listed and every typed comment has a home or a reason to drop it (e.g. a card from another subject).
2. **Write the card files**, one chapter at a time, by [reference/card-format.md](reference/card-format.md) and [reference/style.md](reference/style.md). Solve every exercise proof in full. Done when every numbered item of the chapter has a card and every `mynotes.md` entry for it is placed.
3. **Build** each chapter: `uv run scripts/build_deck.py <course>/ch<N>_cards.py <pdf>`. A Typst error names the formula; fix it by [reference/typst.md](reference/typst.md).
4. **Preview** every chapter: `uv run scripts/preview.py <course> <N> <scratch>/prev`, serve the folder and scroll the whole of `chapter.html` in the browser pane. Look for the traps in [reference/typst.md](reference/typst.md) (symbols that render as other symbols, subscripts that swallow arguments) and for false "uses" edges. Done when preview reports no unresolved refs and every chapter has been looked at top to bottom.
5. **Anki**, by [reference/anki.md](reference/anki.md): install the add-on if it changed, import new chapters, `diff --apply` chapters already in Anki, check the card counts against the build output, then check a card, a pop-up, the notes view and the graph in Anki itself.
6. **Report**: card counts, errata found in the notes, cards dropped and why, and anything the user must do (restart Anki, choose Lecture order, delete old decks).

## Lessons

When the user corrects a card or the tooling, record the rule in the one reference file it belongs to (style, Typst, Anki or card format), phrased as what to do, then apply it to every chapter, not just the one they pointed at. A change to the add-on or scripts goes into the skill copy; the add-on then needs `anki.py install-addon` and an Anki restart.
