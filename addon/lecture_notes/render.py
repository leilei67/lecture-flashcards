"""Pure-Python rendering of Lecture Note entries (no Anki imports, so it can be tested standalone).

An entry is a dict: {"nid": int, "deck": str, "f": {field name: html}}.
"""
from __future__ import annotations

import html
import json
import re

THEOREM_KINDS = {"theorem", "proposition", "lemma", "corollary"}
UNNUMBERED_KINDS = {"note"}

REF_RE = re.compile(r"\[\[([^\[\]|]+?)(?:\|([^\[\]]+?))?\]\]")
REF_TARGET_RE = re.compile(r"^\s*([A-Za-z]*)\.?\s*(\d+(?:\.\d+)*)\s*$")


def num_key(number: str) -> tuple:
    return tuple(int(p) if p.isdigit() else 0 for p in re.split(r"[.\s]+", number.strip()) if p)


def sort_entries(entries: list[dict]) -> list[dict]:
    return sorted(entries, key=lambda e: (num_key(e["f"].get("Number", "")), e["nid"]))


def link_refs(text: str) -> str:
    """[[Proposition 4.10]] or [[shown text|Proposition 4.10]] -> clickable link."""
    def sub(m: re.Match) -> str:
        first, second = m.group(1).strip(), (m.group(2) or "").strip()
        label, target = (first, second) if second else (first, first)
        return (f'<a class="ln-ref" href="#" data-ref="{html.escape(target, quote=True)}">'
                f"{label}</a>")
    return REF_RE.sub(sub, text)


def resolve(ref: str, entries: list[dict]) -> dict | None:
    m = REF_TARGET_RE.match(html.unescape(ref))
    if not m:
        return None
    kind, number = m.group(1).lower(), m.group(2)
    kind = {"thm": "the"}.get(kind[:3], kind)
    cands = [e for e in entries if e["f"].get("Number", "").strip() == number]
    if kind:
        cands = [e for e in cands if e["f"].get("Kind", "").lower().startswith(kind[:3])] or cands
    cands.sort(key=lambda e: (e["f"].get("Kind", "").lower() in UNNUMBERED_KINDS, e["nid"]))
    return cands[0] if cands else None


def anchor(entry: dict) -> str:
    return f"ln-{entry['nid']}"


def header(f: dict) -> str:
    kind, num, name = f.get("Kind", ""), f.get("Number", ""), f.get("Name", "")
    num_html = f'<span class="ln-num"> {num}</span>' if num else ""
    name_html = f" ({name})" if name else ""
    return f'<span class="ln-hd"><b>{kind}{num_html}</b>{name_html}<b>.</b></span>'


def kind_class(f: dict) -> str:
    return "kind-" + re.sub(r"[^A-Za-z]", "", f.get("Kind", ""))


def star(nid: int, on: bool, *, card: int | None = None, label: bool = False) -> str:
    """☆/★ toggle for an important note. On a reviewed card (card set) it floats top right and
    flags that card; elsewhere it flags the note's Proof card."""
    extra = f' data-card="{card}"' if card else ""
    extra += ' data-label="1"' if label else ""
    tip = "Important: click to unmark" if on else "Mark as important (Ctrl+1 / ⌘1 while reviewing)"
    cls = "ln-star" + (" on" if on else "") + (" ln-star-card" if card else "")
    return (f'<a class="{cls}" href="#" data-nid="{nid}"{extra} title="{tip}">'
            f'{"★" if on else "☆"}{" important" if label else ""}</a>')


def pdf_link(f: dict) -> str:
    if not f.get("PDF"):
        return ""
    page = f.get("Page", "")
    return (f'<a class="ln-pdf" href="#" data-pdf="{html.escape(f["PDF"], quote=True)}">'
            f'lecture notes{" p." + page if page else ""} ↗</a>')


# ---------------------------------------------------------------- link graph

REF_FIELDS = ("Prompt", "Statement", "Proof", "Remarks", "My Notes")
ABBR = {"definition": "Def", "proposition": "Prop", "lemma": "Lem", "theorem": "Thm",
        "corollary": "Cor", "example": "Ex", "remark": "Rem", "note": "Note"}


def short_label(f: dict) -> str:
    kind = f.get("Kind", "")
    label = f'{ABBR.get(kind.lower(), kind)} {f.get("Number", "")}'.strip()
    name = re.sub(r"<[^>]+>", "", f.get("Name", "")).strip()
    if name and kind.lower() == "example" and len(name) <= 5:
        label += f" ({name})"          # Ex 4.4 (1–3) vs Ex 4.4 (4)
    return label


def plain_title(f: dict) -> str:
    name = re.sub(r"<[^>]+>", "", f.get("Name", "")).strip()
    return f'{f.get("Kind", "")} {f.get("Number", "")}' + (f" ({name})" if name else "")


def ref_targets(entry: dict) -> list[str]:
    text = "".join(entry["f"].get(k, "") for k in REF_FIELDS)
    return [(m.group(2) or m.group(1)).strip() for m in REF_RE.finditer(text)]


class Graph:
    """Directed graph: an edge a -> b means note a cites note b (a builds on b)."""

    def __init__(self, entries: list[dict]) -> None:
        self.by = {e["nid"]: e for e in entries}
        self.out: dict[int, list[int]] = {n: [] for n in self.by}
        self.inc: dict[int, list[int]] = {n: [] for n in self.by}
        for e in entries:
            for ref in ref_targets(e):
                t = resolve(ref, entries)
                if t and t["nid"] != e["nid"] and t["nid"] not in self.out[e["nid"]]:
                    self.out[e["nid"]].append(t["nid"])
                    self.inc[t["nid"]].append(e["nid"])

    def prerequisites(self, nid: int) -> list[int]:
        seen, stack = set(), list(self.out.get(nid, []))
        while stack:
            n = stack.pop()
            if n not in seen and n != nid:
                seen.add(n)
                stack.extend(self.out.get(n, []))
        return list(seen)

    def neighbourhood(self, nid: int, depth: int) -> set[int]:
        seen, frontier = {nid}, {nid}
        for _ in range(depth):
            frontier = {m for n in frontier for m in self.out.get(n, []) + self.inc.get(n, [])} - seen
            seen |= frontier
        return seen


def nid_link(e: dict) -> str:
    return (f'<a class="ln-ref" href="#" data-nid="{e["nid"]}" title="{html.escape(plain_title(e["f"]), quote=True)}">'
            f"{html.escape(short_label(e['f']))}</a>")


LINKS_SHOWN = 8


def links_line(entry: dict, g: "Graph | None") -> str:
    if g is None:
        return ""
    uses = sort_entries([g.by[n] for n in g.out.get(entry["nid"], [])])
    used = sort_entries([g.by[n] for n in g.inc.get(entry["nid"], [])])
    if not uses and not used:
        return ""
    parts = []
    if uses:
        parts.append("uses " + ", ".join(nid_link(e) for e in uses))
    if used:
        shown = ", ".join(nid_link(e) for e in used[:LINKS_SHOWN])
        if len(used) > LINKS_SHOWN:
            shown += f', <a class="ln-related" href="#" data-nid="{entry["nid"]}">+{len(used) - LINKS_SHOWN} more</a>'
        parts.append("used by " + shown)
    return f'<div class="ln-links">{" · ".join(parts)}</div>'


# ---------------------------------------------------------------- blocks and pages

def block_html(entry: dict, *, mode: str = "chapter", graph: "Graph | None" = None) -> str:
    """mode='chapter': full block with anchor and edit link; mode='peek': for the pop-up."""
    f, nid = entry["f"], entry["nid"]
    if f.get("Kind", "").lower() != "definition" and f.get("Prompt"):
        # A prompt holds the set-up: an example's task ("Prove x² is continuous at 0") or a
        # result's hypotheses ("L independent, #L = dim V. Then?"), so the statement needs it.
        parts = [f'<div class="ln-block">{header(f)} <span class="ln-task">{f["Prompt"]}</span></div>',
                 f'<div class="ln-block ln-solution">{f.get("Statement", "")}</div>']
    else:
        parts = [f'<div class="ln-block">{header(f)} {f.get("Statement", "")}</div>']
    if f.get("Proof"):
        proof = f'<i>Proof.</i> {f["Proof"]}<span class="ln-qed">□</span>'
        if mode == "peek":
            parts.append(f'<details class="ln-proof"><summary>Proof</summary>{proof}</details>')
        else:
            parts.append(f'<div class="ln-proof">{proof}</div>')
    if f.get("Remarks"):
        parts.append(f'<div class="ln-remarks">{f["Remarks"]}</div>')
    if f.get("My Notes"):
        parts.append(f'<div class="ln-mynotes"><div class="ln-mynotes-h">My notes</div>{f["My Notes"]}</div>')
    parts.append(links_line(entry, graph))
    tools = [star(nid, entry.get("imp", False), label=True), pdf_link(f),
             f'<a class="ln-related" href="#" data-nid="{nid}">related</a>',
             f'<a class="ln-graph" href="#" data-nid="{nid}">graph</a>']
    if mode == "chapter":
        tools.append(f'<a class="ln-edit" href="#" data-nid="{nid}">edit ✎</a>')
    else:
        tools.append(f'<a class="ln-open" href="#" data-nid="{nid}">chapter view</a>')
    parts.append(f'<div class="ln-src">{" · ".join(t for t in tools if t)}</div>')
    ident = f' id="{anchor(entry)}"' if mode == "chapter" else ""
    return link_refs(f'<div class="ln {kind_class(f)} ln-entry"{ident}>{"".join(parts)}</div>')


ORDER_STYLE = """<style>
.ln-order { margin: 18px auto 0; font: 13px -apple-system, Helvetica, sans-serif; color: #888; }
.ln-order button { margin: 0 2px; padding: 4px 12px; border-radius: 999px; cursor: pointer;
  border: 1px solid #888; background: transparent; color: inherit; font: inherit; }
.ln-order button.on { background: #2a6db0; border-color: #2a6db0; color: #fff; font-weight: 600; }
</style>"""


def order_buttons(chapter: str, mode: str) -> str:
    """'New cards: [Lecture order] [Anki order]' (needs pycmd; see the add-on's 'order' command)."""
    def b(m: str, text: str, tip: str) -> str:
        cls = ' class="on"' if m == mode else ""
        js = html.escape(f"pycmd({json.dumps(f'lnotes:order:{m}:{chapter}')}); return false;", quote=True)
        return f'<button{cls} title="{tip}" onclick="{js}">{text}</button>'
    return ('<div class="ln-order">New cards: '
            + b("lecture", "Lecture order", "Study new cards in the order of the lecture notes")
            + b("anki", "Anki order", "Shuffle new cards, as Anki does by default")
            + "</div>")


TOGGLES = """<label><input type="checkbox" checked data-toggle="hide-proofs"> Proofs</label>
<label><input type="checkbox" checked data-toggle="hide-mynotes"> My notes</label>
<label><input type="checkbox" checked data-toggle="hide-remarks"> Remarks</label>"""


def chapter_html(title: str, entries: list[dict], graph: "Graph | None" = None,
                 order: str | None = None, copy_link: str | None = None, course: str = "") -> str:
    entries = sort_entries(entries)
    toc, body, current = [], [], None
    for e in entries:
        sec = e["f"].get("Section", "").strip()
        if sec != current:
            current = sec
            sid = "sec-" + re.sub(r"[^A-Za-z0-9]+", "-", sec)
            toc.append(f'<a href="#{sid}">{html.escape(sec)}</a>')
            body.append(f'<h2 class="ln-sec" id="{sid}">{html.escape(sec)}</h2>')
        body.append(block_html(e, graph=graph))
    n_imp = sum(1 for e in entries if e.get("imp"))
    copy = (f'<a class="ln-copy" href="#" title="Copy every ★ note into “{html.escape(copy_link)}” '
            f'(copies already there are updated)">★ {n_imp} · copy ★ to {html.escape(copy_link)}</a>'
            if copy_link else "")
    return f"""<div class="ln-chapter" data-course="{html.escape(course, quote=True)}">
<div class="ln-bar"><span class="ln-title">{html.escape(title)}</span>
<a class="ln-graph" href="#" data-deck="{html.escape(title, quote=True)}">graph</a>
{copy}
{order_buttons(title, order) if order else ""}
{TOGGLES}</div>
<nav class="ln-toc">{" ".join(toc)}</nav>
{"".join(body) if body else '<p class="ln-empty">No lecture-note cards in this deck.</p>'}
</div>"""


def related_html(center: dict, graph: Graph) -> str:
    nid = center["nid"]
    pre = sort_entries([graph.by[n] for n in graph.prerequisites(nid)])
    pre_ids = {e["nid"] for e in pre}
    used = sort_entries([graph.by[n] for n in graph.inc.get(nid, []) if n not in pre_ids])

    def section(title: str, hint: str, items: list[dict]) -> str:
        if not items:
            return f'<h2 class="ln-sec">{title}</h2><p class="ln-empty">{hint}</p>'
        return (f'<h2 class="ln-sec">{title} ({len(items)})</h2>'
                + "".join(block_html(e, graph=graph) for e in items))

    return f"""<div class="ln-chapter">
<div class="ln-bar"><span class="ln-title">Related: {html.escape(plain_title(center["f"]))}</span>
<a class="ln-graph" href="#" data-nid="{nid}">graph</a>
<a class="ln-open" href="#" data-nid="{nid}">chapter view</a>
{TOGGLES}</div>
{block_html(center, graph=graph)}
{section("Builds on", "Cites nothing in your collection.", pre)}
{section("Used by", "Nothing in your collection cites this yet.", used)}
</div>"""


def graph_data(graph: Graph, scope: list[int] | None = None, focus: int | None = None,
               depth: int = 2) -> dict:
    """Nodes/edges for the graph view: a chapter (scope + direct outside links) or a local graph."""
    if focus is not None:   # the Related set: everything it builds on + what cites it
        ids = {focus, *graph.prerequisites(focus), *graph.inc.get(focus, [])}
    else:
        ids = set(scope or graph.by)
        ids |= {m for n in list(ids) for m in graph.out.get(n, []) + graph.inc.get(n, [])}
    inside = set(scope) if scope else ids
    nodes = [{"id": n, "label": short_label(graph.by[n]["f"]), "title": plain_title(graph.by[n]["f"]),
              "kind": graph.by[n]["f"].get("Kind", "").lower(), "focus": n == focus,
              "outside": focus is None and n not in inside}
             for n in ids]
    edges = [[a, b] for a in ids for b in graph.out.get(a, []) if b in ids]
    return {"nodes": nodes, "edges": edges, "focus": focus}


def graph_html(title: str) -> str:
    legend = "".join(f'<span class="ln-key k-{k}">{k}</span>' for k in
                     ("definition", "proposition", "lemma", "theorem", "corollary", "example", "remark", "mistake"))
    return f"""<div class="ln-graphpage">
<div class="ln-bar"><span class="ln-title">{html.escape(title)}</span>{legend}
<span class="ln-hint">click: read · double-click: related · drag: move · scroll: zoom</span></div>
<svg id="ln-graph"></svg></div>"""
