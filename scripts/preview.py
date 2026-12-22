# /// script
# requires-python = ">=3.11"
# dependencies = ["genanki", "pymupdf"]
# ///
"""Render a course's cards as Anki will show them, for checking in a browser without Anki.

Usage:  uv run preview.py <course folder> <chapter> <out folder>
        then serve <out folder> (python3 -m http.server -d <out folder> 8799) and open
        chapter.html (notes view), cards.html (every card, both sides), graph.html.

Run build_deck.py on the chapter first: it compiles the formulas this reads from the cache.
Prints unresolved [[refs]], the edge count and isolated notes; exits 1 on unresolved refs.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "addon" / "lecture_notes")]
import build_deck as b  # noqa: E402
import render  # noqa: E402


def load_course(folder: Path) -> dict[str, object]:
    mods = {}
    for f in sorted(folder.glob("ch*_cards.py")):
        if "verbose" in f.name:
            continue
        spec = importlib.util.spec_from_file_location(f.stem, f)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        mods[m.CHAPTER] = m
    return mods


def fields(c: dict, m) -> dict:
    t = b.typstify
    return {"Number": c["num"], "Kind": c["kind"], "Name": t(c.get("name", "")), "Prompt": t(c.get("prompt", "")),
            "Statement": t(c["stmt"]), "Proof": t(c.get("proof", "")), "Remarks": t(c.get("remarks", "")),
            "My Notes": t(c.get("notes", "")), "Section": m.SECTIONS[c["sec"]], "Page": str(c["page"]),
            "PDF": "x.pdf#page=1"}


def mustache(tpl: str, f: dict) -> str:
    for _ in range(3):
        tpl = re.sub(r"\{\{#([^}]+)\}\}(.*?)\{\{/\1\}\}", lambda m: m.group(2) if f.get(m.group(1)) else "", tpl, flags=re.S)
        tpl = re.sub(r"\{\{\^([^}]+)\}\}(.*?)\{\{/\1\}\}", lambda m: "" if f.get(m.group(1)) else m.group(2), tpl, flags=re.S)
    tpl = re.sub(r"\{\{text:([^}]+)\}\}", lambda m: f.get(m.group(1), ""), tpl)
    return re.sub(r"\{\{([^}#^/]+)\}\}", lambda m: f.get(m.group(1), ""), tpl)


# Stand-in for Anki's pycmd bridge: pop-ups read peek.js, other links navigate between the pages.
MOCK = """<script src="peek.js"></script><script>function pycmd(c,cb){
const [_, cmd, arg] = c.match(/^lnotes:([a-z]+):(.*)$/s) || [];
if(cmd==="peek"||cmd==="peeknid"){const k=cmd==="peek"?arg:"nid:"+arg;setTimeout(()=>cb&&cb(JSON.stringify(window.__peek[k]||{found:false})),10);}
else if(cmd==="related") location.href="related-"+arg+".html";
else if(cmd==="graph") location.href="graph-"+arg+".html";
else if(cmd==="graphdeck") location.href="graph.html";
else if(cmd==="open") location.href="chapter.html";
else if(cmd==="star"){const nid=arg.split(":")[0];(window.__on??={})[nid]=!window.__on[nid];cb&&cb(JSON.stringify({nid:+nid,on:window.__on[nid]}));}
else if(cmd==="copy") alert("In Anki this copies every ★ note.");}</script>"""


def main(folder: str, chapter: str, out: str) -> None:
    mods, outp = load_course(Path(folder)), Path(out)
    outp.mkdir(parents=True, exist_ok=True)
    for name, target in (("media", b.CACHE), ("web", b.WEB)):
        if not (outp / name).exists():
            try:
                os.symlink(target, outp / name)
            except OSError:   # Windows without symlink rights
                shutil.copytree(target, outp / name)
    entries = []
    for m in mods.values():
        for c in m.CARDS:
            entries.append({"nid": 1000 + len(entries), "deck": m.DECK, "f": fields(b.link_terms(c, getattr(m, "TERMS", {})), m)})
    m = mods[chapter]
    mine = [e for e in entries if e["deck"] == m.DECK]
    fix = lambda h: h.replace('src="typst-', 'src="media/typst-')  # noqa: E731
    g = render.Graph(entries)

    peek = {f"nid:{e['nid']}": {"found": True, "anchor": render.anchor(e), "title": render.plain_title(e["f"]),
                                "html": fix(render.block_html(e, mode="peek", graph=g))} for e in entries}
    unresolved = set()
    for e in entries:
        for ref in re.findall(r"\[\[([^\]]+)\]\]", "".join(e["f"].values())):
            t = ref.split("|")[-1]
            r = render.resolve(t, entries)
            if r is None:
                unresolved.add(f"{render.short_label(e['f'])} -> {t}")
                peek[t] = {"found": False}
            else:
                peek[t] = peek[f"nid:{r['nid']}"]
    (outp / "peek.js").write_text("window.__peek=%s;" % json.dumps(peek), encoding="utf-8")

    head = ('<meta charset="utf-8"><link rel="stylesheet" href="web/blocks.css"><link rel="stylesheet" href="web/lnotes.css">'
            + MOCK + '<script src="web/lnotes.js"></script>')
    page = lambda name, body, extra="": (outp / name).write_text(  # noqa: E731
        f"<!DOCTYPE html><html><head>{head}{extra}</head><body>{fix(body)}</body></html>", encoding="utf-8")
    page("chapter.html", render.chapter_html(m.DECK, mine, g, order="lecture", copy_link="Important proofs"))
    cards = []
    for e in mine:
        for tpl in b.TEMPLATES:
            q = mustache(tpl["qfmt"], e["f"])
            if re.sub("<[^>]+>", "", q).strip():
                a = mustache(tpl["afmt"].replace("{{FrontSide}}", q), e["f"])
                cards.append(f'<div class="card" style="border:1px solid #ccc;margin:16px auto;padding:12px">'
                             f'<div style="font:12px sans-serif;color:#999">{e["f"]["Kind"]} {e["f"]["Number"]} — {tpl["name"]}</div>'
                             f'{render.link_refs(a)}</div>')
    page("cards.html", "".join(cards))
    graph_js = '<script src="web/lnotes-graph.js"></script>'
    data = lambda d: f'<script type="application/json" id="ln-graph-data">{json.dumps(d)}</script>'  # noqa: E731
    for e in mine:
        page(f"related-{e['nid']}.html", render.related_html(e, g))
        page(f"graph-{e['nid']}.html", render.graph_html("Graph — " + render.plain_title(e["f"]))
             + data(render.graph_data(g, focus=e["nid"], depth=2)), graph_js)
    page("graph.html", render.graph_html("Graph — " + m.DECK) + data(render.graph_data(g, scope=[e["nid"] for e in mine])), graph_js)

    isolated = [render.short_label(e["f"]) for e in mine if not g.out[e["nid"]] and not g.inc[e["nid"]]]
    print(f"{len(cards)} cards; edges (course): {sum(len(v) for v in g.out.values())}; isolated: {isolated}")
    if unresolved:
        print("UNRESOLVED refs:", sorted(unresolved))
        sys.exit(1)


if __name__ == "__main__":
    main(*sys.argv[1:])
