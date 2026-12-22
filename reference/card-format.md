# Card file format

A chapter is a Python file `ch<N>_cards.py` defining:

```python
CHAPTER = "4"
DECK = "Analysis::Ch 4 – Series"      # <Course>::Ch <N> – <title from the PDF>
PDF = "_Analysis 1.pdf"               # media file name; the leading _ stops Check Media deleting it
TERMS = {"summable": "Def 4.3", ...}  # defined term -> its definition (see Links)
SECTIONS = {"4.1": "4.1 Summable sequences", ...}   # sec key -> heading shown in the notes view
CARDS = [dict(...), ...]              # in lecture order
```

Use one name for the PDF across all chapters of a course.

## A card

```python
dict(num="4.5", kind="Lemma", name="", sec="4.1", page=16,
     prompt=r"""…front of the Statement card…""",
     stmt=r"""…the result…""",
     proof=r"""…""", remarks=r"""…""", notes=r"""…the user's own comments…""")
```

- **num, kind**: as printed in the PDF. Kinds: Definition, Proposition, Lemma, Theorem, Corollary, Example, Remark, and **Note** for an unnumbered remark worth a card. A Note takes the number of the item it follows (that only orders it; the number is hidden). **Mistake** is for a step the user got wrong on a problem sheet: the card tests only that step, the slip goes in remarks, and it files under Examples.
- **Notes whose counters restart per kind** (Definition 1, Theorem 1 and Example 1 all in one chapter) or that leave items unnumbered: number the cards with one counter per chapter in reading order (`5.1, 5.2, …`; Notes still take the number of the item they follow), so Lecture order is exact, and end the name with the PDF's own label ("L'Hôpital's rule · notes Thm 12"; just "notes Ex 2" when untitled).
- **Problem-sheet decks** (cards from a sheet rather than the notes): file `ch<100+N>_cards.py` for sheet N, with CHAPTER and numbers `100+N` (`107.1`, …) so they never clash with a lecture chapter. File the deck under the course whose results it links to, and state and prove there any result the notes only mention.
- **name**: the bracketed name in the PDF ("Sandwich rule"), or a part label ("1–3", "4") when one numbered example is split into several cards. Two cards with the same kind and number need different names.
- **page**: the PDF page index the PDF viewer shows (pymupdf page number + 1).
- **prompt**: the question on the front of the Statement card. Leave it out for definitions and results where "State it." is the right question. For examples it is the task ("Prove $x^2$ is continuous at $0$."). The notes view shows every prompt except a definition's in italics above the answer, so a result's prompt may carry its hypotheses ("$L$ independent, $\#L = dim V$. Then?") and the answer can be short.
- **stmt**: the answer. For examples, the solution.
- **proof**: makes a second card ("Prove it.") that goes to `Theorems::Proofs`. Every proof the PDF gives or leaves as an exercise gets one.
- **remarks**: what the PDF says after the result (consequences, counterexamples), and flags: `<b>Correction:</b> …` for an erratum in the notes, `(Exercise in the notes; proof written here.)` for a solved exercise.
- **notes**: the user's own comments from their old cards (`mynotes.md`). Shown last, under "My notes".
- **guid_kind**: only when a card's kind changes after it was imported (e.g. Remark → Note): set it to the old kind so the note keeps its identity in Anki.
- **guid_name**: the same for a name changed after import (often the user renaming a card in Anki): set it to the old name.

Changing `num`, `kind` (without guid_kind), `name` (without guid_name) or `DECK` changes the note's GUID: re-importing then creates a duplicate note instead of updating it.

## Markup

All text fields: HTML (`<b>`, `<i>`, `<br>`, `<ol><li>`), plus

- `$…$` inline Typst maths, `$$…$$` display maths. See [typst.md](typst.md).
- `[[Prop 2.3]]` a link to another result; `[[triangle inequality|Prop 2.3]]` shows the text and links the result. Abbreviations work: Def, Prop, Lem, Thm, Cor, Ex, Rem, Note.

## Links

Links make the "uses / used by" lines, the related view and the graph, so they must mean "this card relies on that result".

- In stmt and proof, cite the earlier results the PDF cites or silently uses.
- `TERMS` auto-links the first use of each defined term on a card to its definition (outside maths, links and `<b>`). It skips definitions that come later than the card, so a term used before its definition stays plain.
- A pointer to a later result ("see Ex 4.9") is fine in remarks, as a deliberate exception.
- Links resolve within the course (the top-level deck), across chapters.
