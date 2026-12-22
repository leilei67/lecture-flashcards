# /// script
# requires-python = ">=3.11"
# dependencies = ["genanki", "pymupdf", "typst"]
# ///
"""Courses packaged for other people: one .apkg per course (every chapter, the lecture-notes PDF
bundled, My Notes left empty, no review history), plus the lecture_notes add-on and, if installed,
the Inline Typst add-on (Vim mode off) as .ankiaddon files, and a README with install steps.

Usage:  uv run share.py <out folder> <course folder>...
        Each course's PDF is <course folder>/<the card files' PDF name>, else Anki's own copy.
"""
from __future__ import annotations

import json
import re
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_deck as b  # noqa: E402

ADDON = HERE.parent / "addon" / "lecture_notes"
TYPST_ADDON = b.anki_base() / "addons21" / "inline_typst"

README = """Lecture-notes flashcards
========================

1. Install the add-ons: in Anki, Tools > Add-ons > Install from file..., choose
   lecture_notes.ankiaddon{typst}, then restart Anki.
2. Double-click each deck you want (or File > Import):
{decks}
The cards work anywhere, phones included (the maths are images). On desktop Anki the Lecture Notes
add-on also makes theorem references clickable and adds a chapter view, a graph of how results
depend on each other, and a jump to the right page of the lecture notes (the PDF comes with each
deck).{typst_note}
"""

TYPST_NOTE = """

Inline Typst is only for editing: click a formula in the card editor to change its Typst source,
or use the Typst button to add one. It needs the Typst CLI (https://github.com/typst/typst#installation,
or `brew install typst`). Reviewing cards works without it."""


def package_addon(src: Path, out: Path, overrides: dict[str, str]) -> None:
    """src as an .ankiaddon; overrides replaces or adds files (path in the add-on -> text)."""
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in overrides.items():
            z.writestr(name, text)
        for p in sorted(src.rglob("*")):
            name = p.relative_to(src).as_posix()
            if (p.is_file() and "__pycache__" not in p.parts and name not in overrides
                    and p.name not in ("meta.json", ".DS_Store")):
                z.write(p, name)


def package_course(course: Path, out: Path) -> str:
    card_files = sorted((f for f in course.glob("ch*_cards.py") if re.fullmatch(r"ch\d+_cards\.py", f.name)),
                        key=lambda f: int(re.search(r"\d+", f.name).group()))
    pdf_names = {re.search(r'^PDF = "([^"]+)"', f.read_text(encoding="utf-8"), re.M).group(1) for f in card_files}
    if len(pdf_names) != 1:
        sys.exit(f"{course.name}: chapters point at different PDFs: {pdf_names}")
    pdf_name = pdf_names.pop()
    places = [course / pdf_name, *b.anki_base().glob(f"*/collection.media/{pdf_name}")]
    pdf_path = next((str(p) for p in places if p.exists()), None)
    if pdf_path is None:
        sys.exit(f"{course.name}: no {pdf_name} in the course folder or in Anki's media")
    decks, media, moves, n_notes = [], set(), {}, 0
    for f in card_files:
        mod, d, m, mv, _ = b.chapter(str(f), pdf_path, my_notes=False)
        decks += d
        media |= m
        moves |= mv
        n_notes += len(mod.CARDS)
    name = decks[0].name.split("::")[0]
    stem = re.sub(r"\W+", "_", name).strip("_")
    apkg = out / f"{stem}.apkg"
    b.write_package(decks, media, pdf_path, pdf_name, str(apkg), moves)
    print(f"  {apkg.name}: {len(card_files)} chapters, {n_notes} notes")
    return f"   - {apkg.name} ({name}, {len(card_files)} chapters)"


def main(out_dir: str, *course_dirs: str) -> None:
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    lines = [package_course(Path(c).resolve(), out) for c in course_dirs]
    package_addon(ADDON, out / "lecture_notes.ankiaddon",
                  {"manifest.json": json.dumps({"package": "lecture_notes", "name": "Lecture Notes"})})
    typst = TYPST_ADDON.is_dir()
    if typst:  # Vim mode needs Neovim, which friends are unlikely to have
        config = json.loads((TYPST_ADDON / "config.json").read_text(encoding="utf-8")) | {"vim_enabled": False}
        package_addon(TYPST_ADDON, out / "inline_typst.ankiaddon", {"config.json": json.dumps(config, indent=2) + "\n"})
    (out / "README.txt").write_text(README.format(
        decks="\n".join(lines) + "\n", typst=" and inline_typst.ankiaddon" if typst else "",
        typst_note=TYPST_NOTE if typst else ""), encoding="utf-8")
    print(f"wrote {out}: lecture_notes.ankiaddon, {'inline_typst.ankiaddon, ' if typst else ''}README.txt")


if __name__ == "__main__":
    main(*sys.argv[1:])
