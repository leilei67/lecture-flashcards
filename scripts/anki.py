# /// script
# requires-python = ">=3.11"
# dependencies = ["genanki", "pymupdf"]
# ///
"""Anki side of the pipeline, through AnkiConnect (Anki must be open).

  uv run anki.py install-addon            copy addon/lecture_notes into Anki's add-ons folder
                                          (Python changes need an Anki restart; check `started`)
  uv run anki.py started                  when Anki was started vs. when the add-on was last installed
  uv run anki.py export-old <out> <deck>… text of old cards (+ their images in <out>/img) to mine for "My notes"
  uv run anki.py import <apkg>…           push the note type's CSS/templates, import, print card counts
  uv run anki.py diff <apkg> [--apply]    fields that differ between a rebuilt package and Anki;
                                          --apply writes them, never touching "My Notes"
"""
from __future__ import annotations

import base64
import html
import json
import re
import sqlite3
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_deck as b  # noqa: E402

ADDON_SRC = HERE.parent / "addon" / "lecture_notes"
ADDON_DST = b.anki_base() / "addons21" / "lecture_notes"


def ac(action: str, **params):
    req = urllib.request.Request("http://127.0.0.1:8765", json.dumps({"action": action, "version": 6, "params": params}).encode())
    r = json.load(urllib.request.urlopen(req))
    if r["error"]:
        raise SystemExit(f"AnkiConnect {action}: {r['error']}")
    return r["result"]


def install_addon() -> None:
    for src in ADDON_SRC.rglob("*"):   # changed files only, so their times say when code last changed in Anki
        dst = ADDON_DST / src.relative_to(ADDON_SRC)
        if src.is_file() and "__pycache__" not in src.parts and not (dst.exists() and dst.read_bytes() == src.read_bytes()):
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(src.read_bytes())
    print("installed to", ADDON_DST)
    started()


def started() -> None:
    import datetime as dt
    if sys.platform != "darwin":
        print("Restart Anki if it was open during the last install-addon.")
        return
    ps = subprocess.run(["ps", "-axo", "lstart=,command="], capture_output=True, text=True).stdout
    line = next((l for l in ps.splitlines() if l.rstrip().endswith("/Contents/MacOS/Anki")), None)
    installed = max(p.stat().st_mtime for p in ADDON_DST.rglob("*.py"))
    print("add-on installed:", dt.datetime.fromtimestamp(installed).strftime("%c"))
    if not line:
        print("Anki is not running.")
        return
    start = dt.datetime.strptime(" ".join(line.split()[:5]), "%a %b %d %H:%M:%S %Y")
    print("Anki started:    ", start.strftime("%c"))
    if start.timestamp() < installed:
        print("=> Anki is running the OLD add-on code: ask the user to restart Anki.")


def clean(s: str) -> str:
    s = re.sub(r'<anki-typst data-source="([^"]*)".*?</anki-typst>', lambda m: "[typst " + html.unescape(m.group(1)) + "]", s, flags=re.S)
    s = re.sub(r'<img[^>]*src="([^"]+)"[^>]*>', r"[img \1]", s)
    s = re.sub(r"<br\s*/?>|</div>|</p>|</li>", "\n", s)
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def export_old(out: str, *decks: str) -> None:
    outp = Path(out)
    (outp / "img").mkdir(parents=True, exist_ok=True)
    lines = []
    for deck in decks:
        for d in [n for n in ac("deckNames") if n == deck or n.startswith(deck + "::")]:
            nids = ac("findNotes", query=f'"deck:{d}" -"deck:{d}::*"')
            lines.append(f"#################### {d} ({len(nids)} notes)")
            for n in ac("notesInfo", notes=nids):
                lines.append(f"--- nid {n['noteId']} {n['modelName']} tags {n['tags']}")
                for k, v in n["fields"].items():
                    if v["value"].strip():
                        lines.append(f"[{k}] {clean(v['value'])}")
                    for i, im in enumerate(re.findall(r'src="([^"]+)"', v["value"])):
                        data = ac("retrieveMediaFile", filename=im)
                        if data:
                            (outp / "img" / f"{n['noteId']}_{k}_{i}{Path(im).suffix}").write_bytes(base64.b64decode(data))
    (outp / "old_cards.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {outp / 'old_cards.txt'} ({len(lines)} lines) and images in {outp / 'img'}")


def import_packages(*apkgs: str) -> None:
    m = b.make_model()
    if m.name in ac("modelNames"):
        ac("updateModelStyling", model={"name": m.name, "css": m.css})
        ac("updateModelTemplates", model={"name": m.name, "templates": {
            t["name"]: {"Front": t["qfmt"], "Back": t["afmt"]} for t in m.templates}})
    for p in apkgs:
        ac("importPackage", path=str(Path(p).resolve()))
        print("imported", p)
    counts()


def counts() -> None:
    for d in sorted(ac("deckNames")):
        if d.endswith(("::Statements", "::Proofs", "::Examples")):
            cards = ac("findCards", query=f'"deck:{d}"')
            print(f"{len(cards):4d}  {d}")


def read_package(apkg: str) -> tuple[str, list[dict]]:
    """(chapter deck name, note fields) of a package built by build_deck.py."""
    with tempfile.TemporaryDirectory() as d:
        zipfile.ZipFile(apkg).extractall(d)
        db = sqlite3.connect(Path(d) / "collection.anki2")
        rows = db.execute("select flds from notes").fetchall()
        names = [v["name"] for v in json.loads(db.execute("select decks from col").fetchone()[0]).values()]
    chapter = min((n for n in names if "::" in n), key=len).rsplit("::", 1)[0]  # parent of Examples/Theorems
    return chapter, [dict(zip(b.FIELDS, r[0].split("\x1f"))) for r in rows]


def key(f: dict) -> tuple:
    """Notes are matched on Number + Name + Kind (Number alone repeats: Remark 4.12 vs Prop 4.12)."""
    return (f["Number"], html.unescape(f["Name"]), f["Kind"])


def diff(apkg: str, *flags: str) -> None:
    chapter, notes = read_package(apkg)
    new = {key(f): f for f in notes}
    anki: dict[tuple, tuple[int, dict]] = {}
    for n in ac("notesInfo", notes=ac("findNotes", query=f'"deck:{chapter}"')):
        f = {k: v["value"] for k, v in n["fields"].items()}
        anki.setdefault(key(f), (n["noteId"], f))
    changes = 0
    for k, nf in new.items():
        if k not in anki:
            print("not in Anki:", k)
            continue
        nid, old = anki[k]
        upd = {fld: nf[fld] for fld in b.FIELDS
               if fld != "My Notes" and html.unescape(old.get(fld, "")) != html.unescape(nf[fld])}
        if upd:
            changes += 1
            print(f"{k[2]} {k[0]} {k[1]}: {', '.join(upd)}")
            if "--apply" in flags:
                ac("updateNoteFields", note={"id": nid, "fields": upd})
    print(f"{changes} notes differ in {chapter}" + (" (applied)" if "--apply" in flags and changes else ""))


if __name__ == "__main__":
    cmd, *args = sys.argv[1:]
    {"install-addon": install_addon, "started": started, "export-old": export_old,
     "import": import_packages, "diff": diff, "counts": counts}[cmd](*args)
