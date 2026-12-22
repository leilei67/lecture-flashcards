# /// script
# requires-python = ">=3.11"
# dependencies = ["genanki", "pymupdf", "typst"]
# ///
"""Build an Anki .apkg from a chapter card file (Typst maths, lecture-note layout).

Usage:  uv run build_deck.py <course>/ch4_cards.py "/path/to/lecture notes.pdf" [out.apkg]
        (default out: <course>/build/<Course>_Ch<N>.apkg)
Needs:  uv. Formulas compile with the `typst` CLI if it is on PATH, else with the typst Python package.

Typst snippets are rendered exactly as the Inline Typst add-on does (same preamble, same
"typst-<sha256>.png" file names, same <anki-typst> markup), so every formula is click-to-edit.
"""
from __future__ import annotations

import concurrent.futures as cf
import hashlib
import html
import importlib.util
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unicodedata
import warnings
from pathlib import Path

import genanki
import pymupdf

warnings.filterwarnings("ignore", message="Field contained the following invalid HTML tags")

SKILL = Path(__file__).resolve().parent.parent
WEB = SKILL / "addon" / "lecture_notes" / "web"
# Rendered formulas, shared by every course (file names are content hashes).
CACHE = Path(os.environ.get("LECTURE_FLASHCARDS_CACHE", Path.home() / ".cache" / "lecture-flashcards" / "typst"))

# --- must match addons21/inline_typst/compiler.py and editor.js -------------------------------
PREAMBLE = """#set page(width: auto, height: auto, margin: 2pt, fill: none)
#set text(size: 18pt, fill: black, top-edge: "bounds", bottom-edge: "bounds")
"""
THEME = ("anki-typst>img.typst-transparent{filter:none}.nightMode anki-typst>img.typst-transparent,"
         ".night_mode anki-typst>img.typst-transparent,.night-mode anki-typst>img.typst-transparent"
         "{filter:invert(1)}")


def anki_base() -> Path:
    """Anki's data folder (add-ons and profiles); set ANKI_BASE if yours is elsewhere."""
    if os.environ.get("ANKI_BASE"):
        return Path(os.environ["ANKI_BASE"])
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/Anki2"
    if sys.platform == "win32":
        return Path(os.environ["APPDATA"]) / "Anki2"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "Anki2"


def snippet_name(source: str) -> str:
    return "typst-" + hashlib.sha256((PREAMBLE + source).encode()).hexdigest() + ".png"


def compile_snippet(source: str) -> str | None:
    """Compile into the cache; return an error message or None."""
    out = CACHE / snippet_name(source)
    if out.exists():
        return None
    with tempfile.TemporaryDirectory(prefix="anki-typst-") as d:
        src, png = Path(d) / "snippet.typ", Path(d) / "snippet.png"
        src.write_text(PREAMBLE + source, encoding="utf-8")
        if shutil.which("typst"):
            r = subprocess.run(["typst", "compile", "--root", d, "--format", "png", "--ppi", "192",
                                str(src), str(png)], capture_output=True, timeout=30)
            err = r.stderr.decode(errors="replace") if r.returncode else None
        else:  # no CLI: the typst Python package
            import typst
            try:
                typst.compile(str(src), output=str(png), root=d, format="png", ppi=192)
                err = None
            except Exception as e:  # typst.TypstError carries the compiler's message
                err = str(e)
        if err or not png.exists():
            return err or "typst wrote no image"
        out.write_bytes(png.read_bytes())
    return None


def png_size(path: Path) -> tuple[float, float]:
    w, h = struct.unpack(">II", path.read_bytes()[16:24])
    return w / 2, h / 2


def atom(source: str) -> str:
    name = snippet_name(source)
    w, h = png_size(CACHE / name)
    s = html.escape(source, quote=True)
    return (f'<anki-typst data-source="{s}" contenteditable="false" style="display: inline-block; '
            f'vertical-align: middle; cursor: pointer;" data-render="transparent-v2" title="Click to edit Typst">'
            f'<style data-typst-theme="">{THEME}</style><img src="{name}" alt="[typst]{s}[/typst]" '
            f'class="typst-transparent" width="{w:g}" height="{h:g}" style="width: {w / 24:g}em; '
            f'height: {h / 24:g}em; max-width: 100%; object-fit: contain; vertical-align: middle;"></anki-typst>')


MATH_RE = re.compile(r"\$\$(.+?)\$\$|\$(.+?)\$", re.S)


def math_sources(text: str) -> list[str]:
    return [f"$ {m.group(1).strip()} $" if m.group(1) is not None else f"${m.group(2)}$"
            for m in MATH_RE.finditer(text)]


def typstify(text: str) -> str:
    def sub(m: re.Match) -> str:
        if m.group(1) is not None:
            return f'<div class="ln-dm">{atom(f"$ {m.group(1).strip()} $")}</div>'
        return atom(f"${m.group(2)}$")
    return MATH_RE.sub(sub, text.strip())


# --- links from defined terms to their definitions -------------------------------------------
PROTECTED = re.compile(r"\$\$.+?\$\$|\$.+?\$|\[\[.+?\]\]|<b>.*?</b>|<[^>]+>", re.S)


def link_terms(card: dict, terms: dict[str, str]) -> dict:
    """Link the first use of each defined term on a card to its definition (not inside maths,
    existing links or bold definitional text; never to the card itself or to a later result)."""
    own = f"{card['kind'][:3].lower()} {card['num']}"
    key_of = lambda s: tuple(int(x) for x in re.findall(r"\d+", s)[:2])
    done: set[str] = set()
    card = dict(card)
    for key in ("stmt", "proof", "remarks"):
        text = card.get(key, "")
        for term in sorted(terms, key=len, reverse=True):
            target = terms[term]
            if target in done or re.sub(r"^thm", "the", target.lower()) == own or key_of(target) > key_of(card["num"]):
                continue
            pat = re.compile(r"\b" + re.escape(term) + r"\b", re.I)
            pos, out, hit = 0, [], False
            for m in list(PROTECTED.finditer(text)) + [None]:
                end = m.start() if m else len(text)
                chunk = text[pos:end]
                if not hit:
                    chunk, n = pat.subn(lambda mm: f"[[{mm.group(0)}|{target}]]", chunk, count=1)
                    hit = n > 0
                out.append(chunk)
                if m:
                    out.append(m.group(0))
                    pos = m.end()
            if hit:
                text = "".join(out)
                done.add(target)
        card[key] = text
    return card


# Kinds: Definition, Proposition, Lemma, Theorem, Corollary, Example, Remark (numbered) and Note
# (an unnumbered remark; its Number only places it in lecture order and is not shown).

# --- note type ---------------------------------------------------------------------------------
MODEL_ID = 1796800000502
FIELDS = ["Number", "Kind", "Name", "Prompt", "Statement", "Proof", "Remarks", "My Notes",
          "Section", "Page", "PDF"]
LABEL = ('<div class="ln-label"><b>{{Kind}}<span class="ln-num"> {{Number}}</span></b>'
         '{{#Name}} ({{Name}}){{/Name}}</div>')
HEAD = ('<span class="ln-hd"><b>{{Kind}}<span class="ln-num"> {{Number}}</span></b>'
        '{{#Name}} ({{Name}}){{/Name}}<b>.</b></span>')
MYNOTES = ('{{#My Notes}}<div class="ln-mynotes"><div class="ln-mynotes-h">My notes</div>'
           '{{My Notes}}</div>{{/My Notes}}')
FOOTER = ('<div class="ln-src">§{{Section}}{{#PDF}} · <a class="ln-pdf" href="#" data-pdf="{{text:PDF}}">'
          'lecture notes p.{{Page}} ↗</a>{{/PDF}} · <a class="ln-open" href="#">chapter view</a>'
          ' · <a class="ln-related" href="#">related</a> · <a class="ln-graph" href="#">graph</a></div>')

TEMPLATES = [
    {
        "name": "Statement",
        "qfmt": ('<div class="ln kind-{{Kind}}">' + LABEL +
                 '<div class="ln-prompt">{{#Prompt}}{{Prompt}}{{/Prompt}}{{^Prompt}}State it.{{/Prompt}}</div></div>'),
        "afmt": ('{{FrontSide}}<hr id="answer"><div class="ln kind-{{Kind}}">'
                 '<div class="ln-block">{{Statement}}</div>'
                 '{{#Remarks}}<div class="ln-remarks">{{Remarks}}</div>{{/Remarks}}' + MYNOTES + FOOTER + '</div>'),
    },
    {
        "name": "Proof",
        "qfmt": ('{{#Proof}}<div class="ln kind-{{Kind}}"><div class="ln-block">' + HEAD +
                 ' {{Statement}}</div><div class="ln-prompt"><b>Prove it.</b></div></div>{{/Proof}}'),
        "afmt": ('{{FrontSide}}<hr id="answer"><div class="ln kind-{{Kind}}"><div class="ln-proof">'
                 '<i>Proof.</i> {{Proof}}<span class="ln-qed">□</span></div>' + MYNOTES + FOOTER + '</div>'),
    },
]


def make_model() -> genanki.Model:
    css = (WEB / "blocks.css").read_text(encoding="utf-8")
    return genanki.Model(MODEL_ID, "Lecture Note", fields=[{"name": f} for f in FIELDS],
                         templates=TEMPLATES, css=css, sort_field_index=0)


SUBDECK_STATEMENTS = "Theorems::Statements"
SUBDECK_PROOFS = "Theorems::Proofs"
SUBDECK_EXAMPLES = "Examples"


LABEL_RE = re.compile(r"(Definition|Theorem|Lemma|Proposition|Corollary|Example|Remark)\s+(\d+(?:\.\d+)*)", re.I)


def pdf_targets(pdf_path: str) -> dict[tuple[str, str], str]:
    """(kind, number) -> the PDF's named destination for that label, e.g. ("lemma", "4.5") -> "theorem.4.5".
    LaTeX names targets by counters ("definition.7", "Item.52"), so match each label line to the
    nearest target on its page instead of guessing names."""
    doc = pymupdf.open(pdf_path)
    by_page: dict[int, list[tuple[float, str]]] = {}
    for name, d in doc.resolve_names().items():
        if d.get("page", -1) >= 0 and d.get("to"):
            by_page.setdefault(d["page"], []).append((doc[d["page"]].rect.height - d["to"][1], name))
    out = {}
    for pno, dests in by_page.items():
        for block in doc[pno].get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                text = unicodedata.normalize("NFKC", "".join(s["text"] for s in line["spans"]))  # "ﬁ" -> "fi"
                m = LABEL_RE.match(text.strip())
                if not m:
                    continue
                y = line["bbox"][1]
                near = [(abs(y - dy), n.startswith("Item."), n) for dy, n in dests if abs(y - dy) < 14]
                if near:
                    out.setdefault((m.group(1).lower(), m.group(2)), min(near)[2])
    return out


def move_proof_cards(apkg: str, moves: dict[int, int]) -> None:
    """Move every Proof card (template ord 1) from its note's deck to that chapter's Proofs deck
    (moves: deck id -> Proofs deck id)."""
    import shutil
    import sqlite3
    import zipfile
    with tempfile.TemporaryDirectory() as d:
        with zipfile.ZipFile(apkg) as z:
            z.extractall(d)
            names = z.namelist()
        db = sqlite3.connect(Path(d) / "collection.anki2")
        for src, dst in moves.items():
            db.execute("update cards set did = ? where ord = 1 and did = ?", (dst, src))
        db.commit()
        db.close()
        tmp = apkg + ".tmp"
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for n in names:
                z.write(Path(d) / n, n)
        shutil.move(tmp, apkg)


def chapter(card_file: str, pdf_path: str, *, my_notes: bool = True):
    """(card module, its genanki decks, media file names, Proof-card moves, formula count) of one chapter."""
    spec = importlib.util.spec_from_file_location("cards", card_file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    CACHE.mkdir(parents=True, exist_ok=True)

    text_keys = ["prompt", "stmt", "proof", "remarks", "notes", "name"]
    sources = sorted({s for c in mod.CARDS for k in text_keys for s in math_sources(c.get(k, ""))})
    with cf.ThreadPoolExecutor(8) as ex:
        errors = [(s, e) for s, e in zip(sources, ex.map(compile_snippet, sources)) if e]
    if errors:
        for s, e in errors:
            print(f"--- Typst error in {s!r}\n{e}")
        sys.exit(1)

    targets = pdf_targets(pdf_path)
    course = mod.DECK.split("::")[0]
    course_tag = re.sub(r"\W+", "_", course).strip("_")
    model = make_model()
    decks = {}

    def deck(sub: str) -> genanki.Deck:
        name = f"{mod.DECK}::{sub}"
        if name not in decks:
            decks[name] = genanki.Deck(int(hashlib.sha1(name.encode()).hexdigest()[:12], 16), name)
        return decks[name]

    # Examples -> Examples; everything else -> Theorems::Statements, and its Proof card
    # (template 2) is moved to Theorems::Proofs after packaging (genanki puts a note's cards in one deck).
    proofs_deck = deck(SUBDECK_PROOFS)

    media = {mod.PDF}
    for c in mod.CARDS:
        c = link_terms(c, getattr(mod, "TERMS", {}))
        dest = targets.get((c.get("guid_kind", c["kind"]).lower(), c["num"]))
        pdf = f"{mod.PDF}#page={c['page']}" + (f"&nameddest={dest}" if dest else "")
        fields = {
            "Number": c["num"], "Kind": c["kind"], "Name": typstify(c.get("name", "")),
            "Prompt": typstify(c.get("prompt", "")), "Statement": typstify(c["stmt"]),
            "Proof": typstify(c.get("proof", "")), "Remarks": typstify(c.get("remarks", "")),
            "My Notes": typstify(c.get("notes", "")) if my_notes else "", "Section": mod.SECTIONS[c["sec"]],
            "Page": str(c["page"]), "PDF": pdf,
        }
        media.update(re.findall(r'src="(typst-[0-9a-f]+\.png)"', "".join(fields.values())))
        deck(SUBDECK_EXAMPLES if c["kind"] in ("Example", "Mistake") else SUBDECK_STATEMENTS).add_note(genanki.Note(
            model=model, fields=[fields[f] for f in FIELDS],
            tags=[course_tag, f"Ch{mod.CHAPTER}", f"Sec{c['sec']}"],
            guid=genanki.guid_for("lecture-note", mod.DECK, c.get("guid_kind", c["kind"]), c["num"], c.get("guid_name", c.get("name", ""))),
        ))

    moves = {d.deck_id: proofs_deck.deck_id for d in decks.values() if d is not proofs_deck}
    return mod, list(decks.values()), media, moves, len(sources)


def write_package(decks: list, media: set[str], pdf_path: str, pdf_name: str, out: str, moves: dict[int, int]) -> None:
    """Write the decks to out, with the lecture-notes PDF (as pdf_name) and the formula PNGs as media."""
    with tempfile.TemporaryDirectory() as d:
        pdf_copy = Path(d) / pdf_name
        pdf_copy.write_bytes(Path(pdf_path).read_bytes())
        files = [str(pdf_copy)] + [str(CACHE / m) for m in sorted(media - {pdf_name})]
        genanki.Package(decks, media_files=files).write_to_file(out)
    move_proof_cards(out, moves)


def main(card_file: str, pdf_path: str, out: str | None = None) -> None:
    mod, decks, media, moves, n_sources = chapter(card_file, pdf_path)
    if not out:
        course_tag = re.sub(r"\W+", "_", mod.DECK.split("::")[0]).strip("_")
        (Path(card_file).resolve().parent / "build").mkdir(exist_ok=True)
        out = str(Path(card_file).resolve().parent / "build" / f"{course_tag}_Ch{mod.CHAPTER}.apkg")
    write_package(decks, media, pdf_path, mod.PDF, out, moves)
    n_cards = sum(2 if c.get("proof") else 1 for c in mod.CARDS)
    print(f"wrote {out}: {len(mod.CARDS)} notes, {n_cards} cards, {n_sources} formulas")


if __name__ == "__main__":
    main(*sys.argv[1:])
