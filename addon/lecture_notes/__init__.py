"""Lecture Notes: treat a deck of "Lecture Note" cards as both flashcards and readable notes.

- [[Proposition 4.10]] in any field becomes a link; clicking it pops up that result.
- Tools → Lecture notes (Ctrl+Shift+L) shows the whole deck/chapter as notes, in order.
  While reviewing, it opens at the current card.
- "lecture notes p.N ↗" opens the original PDF at that result (bundled in the media folder).
- Every result lists what it uses and what uses it (backlinks). "related" shows a result with
  everything it builds on (followed recursively) and everything that cites it; "graph" draws the
  citation graph of a note or a whole chapter.
- ☆/★ (on the card and in the notes view, or Ctrl+1 while reviewing) marks a note important, with
  Anki's red flag renamed "Important"; "copy ★" copies every important note into its course's
  deck under "Important proofs", to drill on its own schedule.
"""
from __future__ import annotations

import json
import os

from aqt import gui_hooks, mw
from aqt.qt import (QAction, QApplication, QDesktopServices, QDialog, QEvent, QKeySequence,
                    QObject, QTimer, QUrl, QVBoxLayout)
from aqt.utils import tooltip
from aqt.webview import AnkiWebView

from . import render

ADDON = mw.addonManager.addonFromModule(__name__)
mw.addonManager.setWebExports(__name__, r"web/.*\.(js|css)")
WEB = f"/_addons/{ADDON}/web/"
REQUIRED_FIELDS = {"Kind", "Number", "Statement"}
# A chapter deck may be split into these subdecks; the chapter view always shows the whole chapter.
SUBDECKS = {"theorems", "examples", "statements", "proofs"}


def chapter_of(deck: str) -> str:
    while True:
        parent, _, leaf = deck.rpartition("::")
        if not parent or leaf.strip().lower() not in SUBDECKS:
            return deck
        deck = parent


# ---------------------------------------------------------------- collection access

def lecture_notetype_ids() -> set[int]:
    ids = set()
    for nt in mw.col.models.all():
        if REQUIRED_FIELDS <= {f["name"] for f in nt["flds"]}:
            ids.add(nt["id"])
    return ids


def is_lecture_note(note) -> bool:
    return note.mid in lecture_notetype_ids()


def entry_for(note, important: set[int] | frozenset = frozenset()) -> dict:
    cids = note.card_ids()
    deck = mw.col.decks.name(mw.col.get_card(cids[0]).did) if cids else ""
    return {"nid": note.id, "deck": deck, "f": dict(note.items()), "imp": note.id in important}


def course_of(deck: str) -> str:
    """A course is a top-level deck; [[refs]], related notes and graphs stay inside one course.
    A copy deck "Important proofs::<course>" belongs to that course."""
    parts = deck.split("::")
    return parts[1] if parts[0] == COPY_DECK and len(parts) > 1 else parts[0]


def note_course(note) -> str:
    return course_of(entry_for(note)["deck"])


def context_course(context) -> str | None:
    """The course a web view is showing: set on the notes window, else the reviewed card's."""
    course = getattr(context, "_lnotes_course", None)
    if course:
        return course
    card = current_card(context)
    return course_of(mw.col.decks.name(card.odid or card.did)) if card is not None else None


def entries(deck: str | None = None) -> list[dict]:
    """Lecture notes in `deck` and its subdecks (pass a course to get the whole course)."""
    mids = lecture_notetype_ids()
    if not mids:
        return []
    search = "(" + " OR ".join(f"mid:{m}" for m in mids) + ")"
    if deck:
        search += ' "deck:' + deck.replace("\\", "\\\\").replace('"', '\\"') + '"'
    imp = important_nids(mw.col)
    return [entry_for(mw.col.get_note(nid), imp) for nid in mw.col.find_notes(search)]


# ---------------------------------------------------------------- important notes and their copies
# A note is important when any of its cards (or its copy's) carries Anki's flag FLAG. Its copy
# lives in COPY_DECK::<course>::<chapter> with the GUID original + COPY_SUFFIX, so copying again
# updates it (and files it back under its chapter).
# The star, related, graph and the notes view act on the original wherever a copy turns up.

FLAG = 1                     # red: Ctrl+1 (⌘1) while reviewing
FLAG_LABEL = "Important"
COPY_DECK = "Important proofs"
COPY_SUFFIX = "_imp"


def _note_by_guid(col, guid: str):
    nid = col.db.scalar("select id from notes where guid = ?", guid)
    return col.get_note(nid) if nid else None


def original_of(note, col=None):
    """The note a copy was made from (None for a note that is not a copy)."""
    if not note.guid.endswith(COPY_SUFFIX):
        return None
    return _note_by_guid(col or mw.col, note.guid[: -len(COPY_SUFFIX)])


def canonical(note, col=None):
    return original_of(note, col) or note


def copy_of(note, col=None):
    return _note_by_guid(col or mw.col, note.guid + COPY_SUFFIX)


def important_nids(col) -> set[int]:
    mids = lecture_notetype_ids()
    if not mids:
        return set()
    search = f"flag:{FLAG} (" + " OR ".join(f"mid:{m}" for m in mids) + ")"
    return {canonical(col.get_note(n), col).id for n in col.find_notes(search)}


def toggle_important(note, card_id: int | None = None) -> tuple[int, bool]:
    """Unflag a flagged note (its copy too), or flag card_id (default: its Proof card).
    Returns (the original's note id, its new state)."""
    from aqt.operations.card import set_card_flag
    note = canonical(note)
    copy = copy_of(note)
    cids = note.card_ids() + (copy.card_ids() if copy else [])
    cards = [mw.col.get_card(c) for c in cids]
    flagged = [c.id for c in cards if c.user_flag() == FLAG]
    if flagged:
        set_card_flag(parent=mw, card_ids=flagged, flag=0).run_in_background()
        return note.id, False
    if card_id not in cids:
        own = [c for c in cards if c.nid == note.id]
        card_id = next((c.id for c in own if c.ord == 1), own[0].id)
    set_card_flag(parent=mw, card_ids=[card_id], flag=FLAG).run_in_background()
    return note.id, True


def copy_deck_for(col, note) -> str:
    """Where an original's copy goes: COPY_DECK + its chapter, e.g.
    "Important proofs::Analysis::Ch 5 – Continuity"."""
    home = col.get_card(note.card_ids()[0])
    return f"{COPY_DECK}::{chapter_of(col.decks.name(home.odid or home.did))}"


def _copy_important(col) -> tuple:
    pos = col.add_custom_undo_entry(f"Copy ★ notes to {COPY_DECK}")
    added = updated = moved = 0
    todo = [(copy_deck_for(col, n), n) for n in map(col.get_note, important_nids(col))]
    # Lecture order (course, then number), so new copies queue up chapter by chapter.
    todo.sort(key=lambda t: (course_of(t[0]), render.num_key(t[1]["Number"]), t[1].id))
    for target, note in todo:
        did = col.decks.id(target)
        copy = copy_of(note, col)
        if copy is None:
            copy = col.new_note(note.note_type())
            copy.fields = list(note.fields)
            copy.tags = list(note.tags)
            copy.guid = note.guid + COPY_SUFFIX
            col.add_note(copy, did)
            added += 1
            continue
        if copy.fields != note.fields:
            copy.fields = list(note.fields)
            col.update_note(copy)
            updated += 1
        # File copies made before chapters (or moved by hand) under their chapter; leave cards
        # that are in a filtered deck for now.
        stray = [c.id for c in map(col.get_card, copy.card_ids()) if not c.odid and c.did != did]
        if stray:
            col.set_deck(stray, did)
            moved += 1
    return col.merge_undo_entries(pos), added, updated, moved


def copy_important(parent=None) -> None:
    """Copy every important note into COPY_DECK::<course>::<chapter>; existing copies are updated."""
    from aqt.operations import CollectionOp
    if mw.col is None:
        return
    if not important_nids(mw.col):
        tooltip("No important notes yet: click ☆ on a card, or press Ctrl+1 (⌘1) while reviewing.",
                parent=parent or mw)
        return
    counts = {}

    def op(col):
        changes, counts["added"], counts["updated"], counts["moved"] = _copy_important(col)
        return changes

    def done(_) -> None:
        def n(k: int, one: str, many: str) -> str:
            return f"{k} {one if k == 1 else many}"
        msg = (f"“{COPY_DECK}”: {n(counts['added'], 'note', 'notes')} copied, "
               f"{n(counts['updated'], 'copy', 'copies')} updated")
        if counts["moved"]:
            msg += f", {counts['moved']} filed under {'its chapter' if counts['moved'] == 1 else 'their chapters'}"
        tooltip(msg + ".", parent=parent or mw)

    CollectionOp(parent or mw, op).success(done).run_in_background()


def name_flag() -> None:
    """Call Anki's red flag "Important", unless the user has named it themselves."""
    flags = getattr(mw, "flags", None)
    if mw.col is not None and flags is not None and str(FLAG) not in (mw.col.get_config("flagLabels", {}) or {}):
        flags.rename_flag(FLAG, FLAG_LABEL)


# ---------------------------------------------------------------- chapter view window

CSS = [WEB + "blocks.css", WEB + "lnotes.css"]
JS = ["js/vendor/jquery.min.js", "js/mathjax.js", "js/vendor/mathjax/tex-chtml-full.js", WEB + "lnotes.js"]


class NotesWindow(QDialog):
    """One window, three views: a chapter, the Related page of a note, or a graph."""
    instance: "NotesWindow | None" = None

    def __init__(self) -> None:
        super().__init__(mw)
        self.mode: tuple = ("deck", "")
        self.setWindowTitle("Lecture notes")
        self.resize(960, 1000)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.web = AnkiWebView(self, title="lecture notes")
        self.web.set_bridge_command(lambda cmd: None, self)
        layout.addWidget(self.web)

    def closeEvent(self, evt) -> None:  # noqa: N802
        NotesWindow.instance = None
        super().closeEvent(evt)

    def _set(self, title: str, body: str, js: list[str] | None = None) -> None:
        self.setWindowTitle(title)
        self.web.stdHtml(body, css=CSS, js=JS + (js or []), context=self)
        self.show()
        self.raise_()
        self.activateWindow()

    def show_deck(self, deck: str, anchor: str | None = None, scroll: float | None = None) -> None:
        self.mode = ("deck", deck)
        self._lnotes_course = course_of(deck)
        if deck == COPY_DECK:   # every course's copies, one after the other
            did = mw.col.decks.id_for_name(COPY_DECK)
            subs = sorted(name for name, _ in mw.col.decks.children(did)) if did else []
            body = "".join(render.chapter_html(s, *deck_entries(s), order=order_mode(s), copy_link=COPY_DECK,
                                               course=course_of(s)) for s in subs)
        else:
            body = render.chapter_html(deck, *deck_entries(deck), order=order_mode(deck), copy_link=COPY_DECK,
                                       course=course_of(deck))
        self._set(f"Lecture notes — {deck}", body)
        if anchor:
            self.web.eval(f"setTimeout(() => window.lnotes.scrollToId({json.dumps(anchor)}), 150);")
        elif scroll:
            self.web.eval(f"setTimeout(() => window.scrollTo(0, {float(scroll)}), 50);")

    def show_related(self, nid: int, scroll: float | None = None) -> None:
        self._lnotes_course = note_course(mw.col.get_note(nid))
        graph = render.Graph(entries(self._lnotes_course))
        if nid not in graph.by:
            return
        self.mode = ("related", nid)
        self._set(f"Related — {render.plain_title(graph.by[nid]['f'])}", render.related_html(graph.by[nid], graph))
        if scroll:
            self.web.eval(f"setTimeout(() => window.scrollTo(0, {float(scroll)}), 50);")

    def show_graph(self, *, deck: str | None = None, nid: int | None = None) -> None:
        self._lnotes_course = note_course(mw.col.get_note(nid)) if nid is not None else course_of(deck or "")
        graph = render.Graph(entries(self._lnotes_course))
        if nid is not None:
            if nid not in graph.by:
                return
            self.mode = ("graph-note", nid)
            title = f"Graph — {render.plain_title(graph.by[nid]['f'])}: builds on + used by"
            data = render.graph_data(graph, focus=nid, depth=2)
        else:
            deck = chapter_of(deck or "")
            self.mode = ("graph-deck", deck)
            scope = [e["nid"] for e in deck_entries(deck)[0]]
            title = f"Graph — {deck}"
            data = render.graph_data(graph, scope=scope)
        blob = json.dumps(data).replace("</", "<\\/")
        body = render.graph_html(title) + f'<script type="application/json" id="ln-graph-data">{blob}</script>'
        self._set(title, body, js=[WEB + "lnotes-graph.js"])

    def refresh(self) -> None:
        kind, arg = self.mode
        if kind == "deck":
            self.web.evalWithCallback("window.scrollY", lambda y: self.show_deck(arg, scroll=y or 0))
        elif kind == "related":
            self.web.evalWithCallback("window.scrollY", lambda y: self.show_related(arg, scroll=y or 0))
        # graphs are not re-laid-out on every edit


def deck_entries(deck: str) -> tuple[list[dict], "render.Graph"]:
    """The notes the notes view of `deck` shows, and the graph of their course. A copy deck shows
    the originals of its copies (always current, and their links and edits are the real ones)."""
    es = entries(course_of(deck))
    graph = render.Graph(es)
    if deck.split("::")[0] != COPY_DECK:
        return [e for e in es if e["deck"] == deck or e["deck"].startswith(deck + "::")], graph
    mine = []
    for nid in mw.col.find_notes(f"{_mid_search()} {_q(deck)}"):
        orig = original_of(mw.col.get_note(nid))
        if orig is not None and orig.id in graph.by and graph.by[orig.id] not in mine:
            mine.append(graph.by[orig.id])
    return mine, graph


def window() -> NotesWindow:
    NotesWindow.instance = NotesWindow.instance or NotesWindow()
    return NotesWindow.instance


def open_notes(deck: str, anchor: str | None = None) -> None:
    window().show_deck(chapter_of(deck), anchor)


def open_for_note(note) -> None:
    """The notes view of the deck the note is studied in, at the note (a copy: at its original)."""
    open_notes(entry_for(note)["deck"], render.anchor({"nid": canonical(note).id}))


def current_card(context=None):
    for obj in (context, mw.reviewer):
        card = getattr(obj, "card", None)
        card = card() if callable(card) else card
        if card is not None:
            return card
    return None


def on_menu() -> None:
    if mw.col is None:
        return
    card = mw.reviewer.card if mw.state == "review" else None
    if card is not None and is_lecture_note(card.note()):
        open_for_note(card.note())
    else:
        open_notes(mw.col.decks.name(mw.col.decks.get_current_id()))


# ---------------------------------------------------------------- PDF viewer

class PdfWindow(QDialog):
    instance: "PdfWindow | None" = None

    def __init__(self) -> None:
        from aqt.qt import QWebEngineSettings, QWebEngineView
        super().__init__(mw)
        self.resize(900, 1100)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.view = QWebEngineView(self)
        s = self.view.settings()
        s.setAttribute(QWebEngineSettings.WebAttribute.PluginsEnabled, True)
        s.setAttribute(QWebEngineSettings.WebAttribute.PdfViewerEnabled, True)
        layout.addWidget(self.view)

    def closeEvent(self, evt) -> None:  # noqa: N802
        PdfWindow.instance = None
        super().closeEvent(evt)

    def load_pdf(self, path: str, fragment: str) -> None:
        url = QUrl.fromLocalFile(path)
        url.setFragment(fragment)
        self.setWindowTitle(f"{os.path.basename(path)} — {fragment}")
        # Load a blank page first so a new #fragment always re-positions the viewer.
        self.view.setUrl(QUrl("about:blank"))
        QTimer.singleShot(60, lambda: self.view.setUrl(url))
        self.show()
        self.raise_()
        self.activateWindow()


def open_pdf(spec: str) -> None:
    name, _, fragment = spec.partition("#")
    path = os.path.join(mw.col.media.dir(), name)
    if not os.path.exists(path):
        tooltip(f"{name} is not in your media folder.")
        return
    try:
        win = PdfWindow.instance or PdfWindow()
        PdfWindow.instance = win
        win.load_pdf(path, fragment)
    except Exception:  # Qt without a PDF viewer: fall back to the system viewer
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        tooltip(fragment.replace("nameddest=", "").replace("page=", "page "))


# ---------------------------------------------------------------- study order of new cards

PRESET_NAME = "Lecture order"
PREV_CONF_KEY = "lnotes_prev_conf"   # {deck id: options preset it had before "Lecture order"}


def _q(deck: str) -> str:
    return '"deck:' + deck.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _mid_search() -> str:
    return "(" + " OR ".join(f"mid:{m}" for m in lecture_notetype_ids()) + ")"


def order_mode(chapter: str) -> str | None:
    """'lecture' / 'anki' for a chapter with lecture-note cards, else None."""
    if mw.col is None or not lecture_notetype_ids():
        return None
    if not mw.col.find_cards(f"{_q(chapter)} {_mid_search()}"):
        return None
    did = mw.col.decks.id_for_name(chapter)
    conf = mw.col.decks.config_dict_for_deck_id(did) if did else None
    return "lecture" if conf and conf.get("name") == PRESET_NAME else "anki"


def _lecture_sorted_new_cards(col, chapter: str) -> tuple[list[int], list]:
    cards = [col.get_card(cid) for cid in col.find_cards(f"{_q(chapter)} {_mid_search()} is:new")]
    notes = {c.nid: col.get_note(c.nid) for c in cards}

    def key(c):
        n = notes[c.nid]
        return (render.num_key(n["Number"]), n["Kind"].lower() in render.UNNUMBERED_KINDS, c.nid, c.ord)
    return [c.id for c in sorted(cards, key=key)], cards


def _apply_order(col, chapter: str, mode: str):
    from anki.deck_config_pb2 import DeckConfig
    cids, cards = _lecture_sorted_new_cards(col, chapter)
    chapter_id = col.decks.id_for_name(chapter)
    # Decks holding these cards, and every deck between them and the chapter: their options
    # decide the order when you study them (or the chapter) directly.
    dids = set()
    for c in col.find_cards(f"{_q(chapter)} {_mid_search()}"):
        name = col.decks.name(col.get_card(c).did)
        while True:
            dids.add(col.decks.id_for_name(name))
            if name == chapter or "::" not in name:
                break
            name = name.rpartition("::")[0]
    dids.add(chapter_id)
    store = {int(k): v for k, v in (col.get_config(PREV_CONF_KEY, {}) or {}).items()}
    if mode == "lecture":
        preset = next((c for c in col.decks.all_config() if c["name"] == PRESET_NAME), None)
        if preset is None:
            base = col.decks.config_dict_for_deck_id(chapter_id)
            preset = col.decks.get_config(col.decks.add_config_returning_id(PRESET_NAME, clone_from=base))
        preset["newGatherPriority"] = DeckConfig.Config.NEW_CARD_GATHER_PRIORITY_LOWEST_POSITION
        preset["newSortOrder"] = DeckConfig.Config.NEW_CARD_SORT_ORDER_NO_SORT
        col.decks.update_config(preset)
        for did in dids:
            deck = col.decks.get(did)
            if deck and not deck.get("dyn") and deck.get("conf") != preset["id"]:
                store[did] = deck.get("conf", 1)
                deck["conf"] = preset["id"]
                col.decks.save(deck)
    else:
        for did in dids:
            deck = col.decks.get(did)
            prev = store.pop(did, None)
            if deck and prev is not None and deck.get("conf") != prev:
                deck["conf"] = prev if col.decks.get_config(prev) else 1
                col.decks.save(deck)
    col.set_config(PREV_CONF_KEY, {str(k): v for k, v in store.items()})
    start = min((c.due for c in cards), default=0)
    return col.sched.reposition_new_cards(card_ids=cids, starting_from=start, step_size=1,
                                          randomize=(mode == "anki"), shift_existing=False)


def set_order(deck: str, mode: str, parent=None) -> None:
    from aqt.operations import CollectionOp
    chapter = chapter_of(deck)
    label = "lecture-note order" if mode == "lecture" else "Anki's (shuffled) order"

    def done(out) -> None:
        tooltip(f"{out.count} new cards in {chapter} now in {label}.", parent=parent or mw)
        if NotesWindow.instance is not None and NotesWindow.instance.mode[0] == "deck":
            NotesWindow.instance.refresh()

    CollectionOp(parent or mw, lambda col: _apply_order(col, chapter, mode)).success(done).run_in_background()


def on_overview_content(overview, content) -> None:
    chapter = chapter_of(mw.col.decks.current()["name"])
    mode = order_mode(chapter)
    if mode:
        content.table += render.ORDER_STYLE + render.order_buttons(chapter, mode)


# ---------------------------------------------------------------- Cmd+W closes pop-ups first

class CloseKeyFilter(QObject):
    """Anki turns Cmd+W into "close the active window" before the page sees it. If the active
    window shows pop-ups, close the top pop-up instead; otherwise let Anki close the window."""

    def eventFilter(self, src, evt) -> bool:  # noqa: N802
        if evt.type() != QEvent.Type.KeyPress or evt.isAutoRepeat():
            return False
        seq = QKeySequence(evt.modifiers().value | evt.key())
        if not any(seq == b for b in QKeySequence.keyBindings(QKeySequence.StandardKey.Close)):
            return False
        win = QApplication.activeModalWidget() or QApplication.activeWindow()
        if win is mw:
            holder, web = (mw.reviewer, mw.web) if mw.state == "review" else (None, None)
        else:
            holder, web = win, getattr(win, "web", None) or getattr(win, "_web", None)
        if holder is None or web is None or getattr(holder, "_lnotes_pops", 0) <= 0:
            return False
        holder._lnotes_pops -= 1
        web.eval("window.lnotes && window.lnotes.closeTop()")
        return True


close_filter = CloseKeyFilter(mw)
mw.app.installEventFilter(close_filter)


# ---------------------------------------------------------------- hooks

def on_js_message(handled, message: str, context):
    if not message.startswith("lnotes:"):
        return handled
    _, cmd, arg = message.split(":", 2)
    if cmd == "pops":   # the page reports how many pop-ups it has open (for Cmd+W)
        if context is not None:
            context._lnotes_pops = int(arg)
        return (True, None)
    if cmd in ("peek", "peeknid"):
        arg, _, course = arg.partition("|")
        all_entries = entries(course or context_course(context))
        graph = render.Graph(all_entries)
        e = graph.by.get(int(arg)) if cmd == "peeknid" else render.resolve(arg, all_entries)
        if e is None:
            return (True, json.dumps({"found": False}))
        return (True, json.dumps({"found": True, "anchor": render.anchor(e), "title": render.plain_title(e["f"]),
                                  "html": render.block_html(e, mode="peek", graph=graph)}))
    if cmd in ("open", "related", "graph"):
        if arg == "current":
            card = current_card(context)
            if card is None:
                return (True, None)
            note = card.note()
        else:
            note = mw.col.get_note(int(arg))
        if cmd == "open":
            open_for_note(note)
        elif cmd == "related":
            window().show_related(canonical(note).id)
        else:
            window().show_graph(nid=canonical(note).id)
        return (True, None)
    if cmd == "star":   # "<nid>" or "<nid>:<card id>" (the card being reviewed gets the flag)
        nid, _, cid = arg.partition(":")
        nid, on = toggle_important(mw.col.get_note(int(nid)), int(cid) if cid else None)
        return (True, json.dumps({"nid": nid, "on": on}))
    if cmd == "copy":
        copy_important(parent=context if isinstance(context, QDialog) else mw)
        return (True, None)
    if cmd == "order":
        mode, _, deck = arg.partition(":")
        set_order(deck or mw.col.decks.current()["name"], mode, parent=context if isinstance(context, QDialog) else mw)
        return (True, None)
    if cmd == "graphdeck":
        window().show_graph(deck=arg)
        return (True, None)
    if cmd == "pdf":
        open_pdf(arg)
        return (True, None)
    if cmd == "edit":
        import aqt
        aqt.dialogs.open("Browser", mw, search=(f"nid:{int(arg)}",))
        return (True, None)
    return (True, None)


def on_webview_content(web_content, context) -> None:
    from aqt.browser.previewer import Previewer
    from aqt.reviewer import Reviewer
    if isinstance(context, (Reviewer, Previewer)):
        web_content.css.append(WEB + "lnotes.css")
        web_content.js.append(WEB + "lnotes.js")


def on_card_will_show(text: str, card, kind: str) -> str:
    note = card.note()
    if not is_lecture_note(note):
        return text
    if "[[" in text:
        text = render.link_refs(text)
    if kind.startswith("review"):
        orig = canonical(note)
        on = orig.id in important_nids(mw.col)
        text += render.star(orig.id, on, card=card.id)
    return text


def on_operation(changes, handler) -> None:
    win = NotesWindow.instance
    if win is not None and (changes.note_text or changes.note):
        win.refresh()


def setup_menu() -> None:
    action = QAction("Lecture notes (view as notes)", mw)
    action.setShortcut(QKeySequence("Ctrl+Shift+L"))
    action.triggered.connect(on_menu)
    mw.form.menuTools.addAction(action)
    copy = QAction(f"Copy ★ notes to “{COPY_DECK}”", mw)
    copy.triggered.connect(lambda: copy_important())
    mw.form.menuTools.addAction(copy)


def on_reviewer_menu(reviewer, menu) -> None:
    card = reviewer.card
    if card is not None and is_lecture_note(card.note()):
        menu.addAction("Show in lecture notes", lambda: open_for_note(card.note()))
        menu.addAction("Related notes", lambda: window().show_related(canonical(card.note()).id))
        menu.addAction("Graph around this note", lambda: window().show_graph(nid=canonical(card.note()).id))


gui_hooks.webview_did_receive_js_message.append(on_js_message)
gui_hooks.webview_will_set_content.append(on_webview_content)
gui_hooks.card_will_show.append(on_card_will_show)
gui_hooks.operation_did_execute.append(on_operation)
gui_hooks.reviewer_will_show_context_menu.append(on_reviewer_menu)
gui_hooks.overview_will_render_content.append(on_overview_content)
gui_hooks.profile_did_open.append(name_flag)
setup_menu()
name_flag()
