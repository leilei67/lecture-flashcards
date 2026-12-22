/* Lecture Notes add-on: Obsidian-style graph of which results cite which.
   Data: <script type="application/json" id="ln-graph-data">{nodes, edges, focus}</script>
   An edge [a, b] means a cites (builds on) b; the arrow points at b. */
(function () {
  const NS = "http://www.w3.org/2000/svg";
  const COLORS = { definition: "#3d8bd9", proposition: "#d9822b", lemma: "#9b59b6", theorem: "#c0392b",
                   corollary: "#e67e22", example: "#27ae60", remark: "#7f8c8d", note: "#7f8c8d",
                   mistake: "#e84393" };

  function el(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }

  function start() {
    const svg = document.getElementById("ln-graph");
    const src = document.getElementById("ln-graph-data");
    if (!svg || !src) return;
    const data = JSON.parse(src.textContent);
    const W = () => svg.clientWidth, H = () => svg.clientHeight;

    const byId = new Map();
    const nodes = data.nodes.map((n, i) => {
      const a = (2 * Math.PI * i) / data.nodes.length;
      const node = Object.assign({}, n, { x: Math.cos(a) * 200, y: Math.sin(a) * 200, vx: 0, vy: 0,
                                          deg: 0, nb: new Set([n.id]) });
      byId.set(n.id, node);
      return node;
    });
    const edges = data.edges.map(([a, b]) => ({ s: byId.get(a), t: byId.get(b) })).filter((e) => e.s && e.t);
    for (const e of edges) {
      e.s.deg++; e.t.deg++;
      e.s.nb.add(e.t.id); e.t.nb.add(e.s.id);
    }
    const focus = data.focus != null ? byId.get(data.focus) : null;
    if (focus) { focus.x = 0; focus.y = 0; }
    const radius = (n) => 5 + 2.2 * Math.sqrt(n.deg) + (n.focus ? 4 : 0);

    // ---------------------------------------------------------------- SVG scaffolding
    const defs = el("defs", {}, svg);
    const marker = el("marker", { id: "ln-arrow", viewBox: "0 0 10 10", refX: "10", refY: "5",
                                  markerWidth: "7", markerHeight: "7", orient: "auto-start-reverse" }, defs);
    el("path", { d: "M0,0 L10,5 L0,10 z", class: "ln-g-arrow" }, marker);
    const view = el("g", {}, svg);
    const gEdges = el("g", {}, view), gNodes = el("g", {}, view);
    for (const e of edges) e.line = el("line", { class: "ln-g-edge", "marker-end": "url(#ln-arrow)" }, gEdges);
    for (const n of nodes) {
      n.g = el("g", { class: "ln-g-node" + (n.outside ? " outside" : "") + (n.focus ? " focus" : "") }, gNodes);
      el("circle", { r: radius(n) + 7, class: "ln-g-hit" }, n.g);  // easier to click
      n.circle = el("circle", { r: radius(n), fill: COLORS[n.kind] || "#888" }, n.g);
      const label = el("text", { dy: -radius(n) - 4, "text-anchor": "middle" }, n.g);
      label.textContent = n.label;
      el("title", {}, n.g).textContent = n.title;
    }

    // ---------------------------------------------------------------- simulation
    let alpha = 1;
    function tick() {
      const k = 90;  // ideal edge length
      for (let i = 0; i < nodes.length; i++) {
        const a = nodes[i];
        for (let j = i + 1; j < nodes.length; j++) {
          const b = nodes[j];
          let dx = a.x - b.x, dy = a.y - b.y, d2 = dx * dx + dy * dy;
          if (d2 < 0.01) { dx = Math.random() - 0.5; dy = Math.random() - 0.5; d2 = 0.5; }
          const f = (k * k * 1.1) / d2, d = Math.sqrt(d2);
          a.vx += (dx / d) * f * alpha; a.vy += (dy / d) * f * alpha;
          b.vx -= (dx / d) * f * alpha; b.vy -= (dy / d) * f * alpha;
        }
      }
      for (const e of edges) {
        const dx = e.t.x - e.s.x, dy = e.t.y - e.s.y, d = Math.sqrt(dx * dx + dy * dy) || 1;
        const f = ((d - k) / d) * 0.06 * alpha;
        e.s.vx += dx * f; e.s.vy += dy * f;
        e.t.vx -= dx * f; e.t.vy -= dy * f;
      }
      for (const n of nodes) {
        n.vx -= n.x * 0.012 * alpha; n.vy -= n.y * 0.012 * alpha;  // gravity to the centre
        if (n.fixed || n === focus) { n.vx = n.vy = 0; continue; }
        n.vx *= 0.55; n.vy *= 0.55;
        const sp = Math.hypot(n.vx, n.vy);
        if (sp > 30) { n.vx *= 30 / sp; n.vy *= 30 / sp; }
        n.x += n.vx; n.y += n.vy;
      }
      alpha = Math.max(alpha * 0.985, 0.0);
    }

    // ---------------------------------------------------------------- drawing, zoom, pan
    let scale = 1, tx = 0, ty = 0;
    function draw() {
      view.setAttribute("transform", `translate(${W() / 2 + tx},${H() / 2 + ty}) scale(${scale})`);
      for (const e of edges) {
        const dx = e.t.x - e.s.x, dy = e.t.y - e.s.y, d = Math.hypot(dx, dy) || 1;
        const rt = radius(e.t) + 2;
        e.line.setAttribute("x1", e.s.x); e.line.setAttribute("y1", e.s.y);
        e.line.setAttribute("x2", e.t.x - (dx / d) * rt); e.line.setAttribute("y2", e.t.y - (dy / d) * rt);
      }
      for (const n of nodes) n.g.setAttribute("transform", `translate(${n.x},${n.y})`);
    }
    function loop() {
      if (alpha > 0.005) tick();
      draw();
      requestAnimationFrame(loop);
    }
    for (let i = 0; i < 300; i++) tick();  // settle before the first frame
    alpha = 0.15;
    // Zoom so the whole graph fills the window (labels need ~40px above each node).
    function fit() {
      if (!nodes.length) return;
      const xs = nodes.map((n) => n.x), ys = nodes.map((n) => n.y);
      const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
      scale = Math.min(2.2, (W() - 120) / Math.max(x1 - x0, 1), (H() - 90) / Math.max(y1 - y0, 1));
      tx = -((x0 + x1) / 2) * scale; ty = -((y0 + y1) / 2) * scale + 10;
    }
    fit();
    window.addEventListener("resize", fit);
    loop();

    const toGraph = (cx, cy) => {
      const r = svg.getBoundingClientRect();
      return { x: (cx - r.left - W() / 2 - tx) / scale, y: (cy - r.top - H() / 2 - ty) / scale };
    };
    svg.addEventListener("wheel", (ev) => {
      ev.preventDefault();
      const before = toGraph(ev.clientX, ev.clientY);
      scale = Math.min(4, Math.max(0.2, scale * Math.exp(-ev.deltaY * 0.0015)));
      const after = toGraph(ev.clientX, ev.clientY);
      tx += (after.x - before.x) * scale; ty += (after.y - before.y) * scale;
    }, { passive: false });

    // ---------------------------------------------------------------- hover highlight
    function highlight(n) {
      svg.classList.toggle("ln-g-hovering", !!n);
      for (const m of nodes) m.g.classList.toggle("hl", !!n && n.nb.has(m.id));
      for (const e of edges) e.line.classList.toggle("hl", !!n && (e.s === n || e.t === n));
    }

    // ---------------------------------------------------------------- pointer: drag node / pan / click
    let drag = null;
    svg.addEventListener("pointerdown", (ev) => {
      const g = ev.target.closest && ev.target.closest(".ln-g-node");
      const n = g && nodes.find((m) => m.g === g);
      drag = { n, x0: ev.clientX, y0: ev.clientY, tx0: tx, ty0: ty, moved: false };
      svg.setPointerCapture(ev.pointerId);
      if (window.lnotes) window.lnotes.closePop();
    });
    svg.addEventListener("pointermove", (ev) => {
      if (!drag) {
        const g = ev.target.closest && ev.target.closest(".ln-g-node");
        highlight(g ? nodes.find((m) => m.g === g) : null);
        return;
      }
      if (Math.hypot(ev.clientX - drag.x0, ev.clientY - drag.y0) > 4) drag.moved = true;
      if (!drag.moved) return;
      if (drag.n) {
        const p = toGraph(ev.clientX, ev.clientY);
        drag.n.x = p.x; drag.n.y = p.y; drag.n.fixed = true;
        alpha = Math.max(alpha, 0.25);
      } else {
        tx = drag.tx0 + ev.clientX - drag.x0; ty = drag.ty0 + ev.clientY - drag.y0;
      }
    });
    let lastClick = { id: null, t: 0 };
    svg.addEventListener("pointerup", (ev) => {
      const d = drag;
      drag = null;
      if (!d || !d.n) return;
      d.n.fixed = false;
      if (d.moved) return;
      const now = Date.now();
      if (lastClick.id === d.n.id && now - lastClick.t < 350) {
        if (window.lnotes) { window.lnotes.closePop(); window.lnotes.send("lnotes:related:" + d.n.id); }
        lastClick = { id: null, t: 0 };
        return;
      }
      lastClick = { id: d.n.id, t: now };
      if (window.lnotes) window.lnotes.peekNid(d.n.id, ev.clientX, ev.clientY);
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
