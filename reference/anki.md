# Getting cards into Anki

Anki must be open with AnkiConnect (port 8765). `scripts/anki.py` wraps every call below.

## Add-on

The `lecture_notes` add-on draws the links, pop-ups, notes view, graph, PDF jump and the Lecture order / Anki order buttons. Its source is this skill's `addon/lecture_notes/`.

- After changing it: `anki.py install-addon`. Web files (`web/*.js`, `*.css`) apply on the next card shown; Python files need an Anki restart.
- `anki.py started` tells whether the running Anki predates the last install. Restarting is the user's job: ask them, then run `started` again to confirm, since a restart before the install does not count.

## Important notes and the "Important proofs" deck

- ☆/★ (top right of a reviewed card, and on every note in the notes view) or Ctrl+1 / ⌘1 while reviewing marks a note important: Anki's red flag, renamed "Important" (the add-on renames it unless the user named it). A note is important when any of its cards, or its copy's, has that flag.
- Tools → "Copy ★ notes to “Important proofs”" (or "copy ★" in the notes view bar) copies every important note into `Important proofs::<course>::<chapter>` (the original's chapter deck name), with its own schedule; new copies are added in lecture order. Running it again updates the copies' fields from the originals (so edit originals, not copies) and files any copy outside its chapter deck back under it. Unmarking a note leaves its copy; delete that in the Browser.
- A copy's GUID is the original's plus `_imp`. On a copy, links resolve in its course, and the star, related and graph act on the original; the notes view and graph of a copy deck show the originals. Copies are not in the card files, so `share.py` and `anki.py diff` leave them alone.

## New chapters

`anki.py import <apkg>…` pushes the note type's CSS and templates, imports, and prints card counts per subdeck. The counts must match the build output (notes, cards). New cards arrive in Anki's order; the user picks Lecture order on the deck screen.

## Chapters already in Anki

Do not re-import a chapter the user has studied: Anki would overwrite fields they edited in Anki, including "My Notes". Rebuild, then `anki.py diff <apkg>` to see which fields changed, and `--apply` to write them. It never touches "My Notes", and it matches notes on Number + Name + Kind within that chapter's deck. A note missing from Anki is reported; import it separately if it is new.

## Old decks

The user's earlier hand-made decks stay until they say to delete them. Ask once the new decks are checked, naming each deck. Cards that belong to another subject (e.g. calculus cards filed under linear algebra) are reported, not migrated.

## Checking inside Anki

Background control of Anki works for screenshots, the Tools menu and the reviewer. In the notes view, a background click on ☆ or "copy ★" is delivered as an accessibility press and never reaches the page; test those two in the preview or with a real click. Open a deck with AnkiConnect `guiDeckOverview`, start studying, reveal the answer (do not grade cards), click a link to open a pop-up and one inside it, open the chapter view and the graph, and close them with Cmd+W. Remove any test stars and copies afterwards.
