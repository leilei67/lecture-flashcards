/* Lecture Notes add-on: clickable [[references]], PDF links and chapter-view behaviour.
   Runs in the reviewer, the card previewer and the chapter view. */
(function () {
  if (window.lnotes) return;

  function send(cmd, cb) {
    if (typeof pycmd === "function") pycmd(cmd, cb);
  }

  // Pop-ups are small windows. A link clicked inside a pop-up opens another one on top and keeps
  // the first; a link clicked anywhere else replaces them all. Drag a pop-up by its top bar,
  // close it with × (Esc closes the top one; clicking outside closes them all).
  const pops = [];
  let zTop = 9999;

  function report() { send("lnotes:pops:" + pops.length); }

  function closePop(p) {
    const before = pops.length;
    if (p) {
      const i = pops.indexOf(p);
      if (i >= 0) pops.splice(i, 1);
      p.remove();
    } else {
      while (pops.length) pops.pop().remove();
    }
    if (pops.length !== before) report();
  }

  function closeTop() {
    if (!pops.length) return false;
    closePop(pops[pops.length - 1]);
    return true;
  }

  function raise(p) {
    p.style.zIndex = ++zTop;
    const i = pops.indexOf(p);
    if (i >= 0) { pops.splice(i, 1); pops.push(p); }
  }

  function place(p, anchorEl) {
    const r = anchorEl.getBoundingClientRect();
    const w = p.offsetWidth, h = p.offsetHeight;
    const left = Math.max(8, Math.min(r.left + window.scrollX, window.scrollX + window.innerWidth - w - 8));
    let top = r.bottom + window.scrollY + 6;
    if (r.bottom + h + 12 > window.innerHeight) {
      top = r.top > h + 12 ? r.top + window.scrollY - h - 6
                           : window.scrollY + Math.max(8, window.innerHeight - h - 8);
    }
    p.style.left = left + "px";
    p.style.top = top + "px";
  }

  function showPop(anchorEl, html, opts) {
    const o = opts || {};
    if (!o.stack) closePop();
    const same = o.key && pops.find((p) => p.dataset.key === o.key);
    if (same) { raise(same); flash(same); return same; }
    const p = document.createElement("div");
    p.className = "ln-pop";
    if (o.key) p.dataset.key = o.key;
    if (o.course) p.dataset.course = o.course;
    p.innerHTML = '<div class="ln-pop-bar"><span class="ln-pop-title"></span>' +
                  '<a class="ln-pop-x" href="#" title="Close (Esc)">×</a></div><div class="ln-pop-body"></div>';
    p.querySelector(".ln-pop-title").textContent = o.title || "";
    p.querySelector(".ln-pop-body").innerHTML = html;
    document.body.appendChild(p);
    pops.push(p);
    report();
    raise(p);
    place(p, anchorEl);
    if (window.MathJax && MathJax.typesetPromise) MathJax.typesetPromise([p]).catch(() => {});
    return p;
  }

  // Drag pop-ups by their bar; bring a pop-up to the front when it is clicked.
  let drag = null;
  document.addEventListener("mousedown", (ev) => {
    const t = ev.target;
    if (!(t instanceof Element)) return;
    const p = t.closest(".ln-pop");
    if (!p) return;
    raise(p);
    if (t.closest(".ln-pop-bar") && !t.closest(".ln-pop-x")) {
      drag = { p, x: ev.pageX - p.offsetLeft, y: ev.pageY - p.offsetTop };
      ev.preventDefault();
    }
  }, true);
  document.addEventListener("mousemove", (ev) => {
    if (!drag) return;
    drag.p.style.left = ev.pageX - drag.x + "px";
    drag.p.style.top = Math.max(window.scrollY, ev.pageY - drag.y) + "px";
  });
  document.addEventListener("mouseup", () => { drag = null; });

  function flash(el) {
    el.classList.add("ln-flash");
    setTimeout(() => el.classList.remove("ln-flash"), 1600);
  }

  function scrollToId(id) {
    const el = document.getElementById(id);
    if (!el) return false;
    el.scrollIntoView({ block: "start" });
    flash(el);
    return true;
  }

  // The course a link belongs to, where a page shows several (the "Important proofs" notes view).
  function courseOf(el) {
    const host = el.closest("[data-course]");
    return host ? host.dataset.course : "";
  }

  function onRef(a) {
    const nid = a.getAttribute("data-nid");
    const ref = nid ? a.textContent : a.getAttribute("data-ref");
    const stack = !!a.closest(".ln-pop");
    const course = courseOf(a);
    send((nid ? "lnotes:peeknid:" + nid : "lnotes:peek:" + ref) + "|" + course, (raw) => {
      const d = typeof raw === "string" ? JSON.parse(raw) : raw;
      if (!d || !d.found) {
        showPop(a, "<i>" + ref.replace(/</g, "&lt;") + " isn't in your Anki collection yet.</i>", { stack });
        return;
      }
      const inChapter = document.querySelector(".ln-chapter");
      if (!stack && inChapter && scrollToId(d.anchor)) return;
      showPop(a, d.html, { stack, key: d.anchor, title: d.title || ref, course });
    });
  }

  document.addEventListener("click", (ev) => {
    const t = ev.target;
    if (!(t instanceof Element)) return;
    const x = t.closest("a.ln-pop-x");
    if (x) {
      ev.preventDefault();
      ev.stopPropagation();
      closePop(x.closest(".ln-pop"));
      return;
    }
    const a = t.closest("a.ln-ref, a.ln-pdf, a.ln-edit, a.ln-open, a.ln-related, a.ln-graph, a.ln-star, a.ln-copy");
    if (!a) {
      if (pops.length && !t.closest(".ln-pop") && !t.closest("#ln-graph")) closePop();
      return;
    }
    ev.preventDefault();
    ev.stopPropagation();
    if (a.classList.contains("ln-ref")) onRef(a);
    else if (a.classList.contains("ln-star")) onStar(a);
    else if (a.classList.contains("ln-copy")) send("lnotes:copy:");
    else if (a.classList.contains("ln-pdf")) send("lnotes:pdf:" + a.getAttribute("data-pdf"));
    else if (a.classList.contains("ln-edit")) send("lnotes:edit:" + a.getAttribute("data-nid"));
    else if (a.classList.contains("ln-open") || a.classList.contains("ln-related") ||
             a.classList.contains("ln-graph")) {
      const what = a.classList.contains("ln-open") ? "open" : a.classList.contains("ln-related") ? "related" : "graph";
      const deck = a.getAttribute("data-deck");
      send(deck ? "lnotes:graphdeck:" + deck : "lnotes:" + what + ":" + (a.getAttribute("data-nid") || "current"));
      closePop();
    }
  }, true);

  // ☆/★: every star of the same note on the page follows the new state.
  function onStar(a) {
    const card = a.getAttribute("data-card");
    send("lnotes:star:" + a.getAttribute("data-nid") + (card ? ":" + card : ""), (raw) => {
      const d = typeof raw === "string" ? JSON.parse(raw) : raw;
      if (!d) return;
      document.querySelectorAll('.ln-star[data-nid="' + d.nid + '"]').forEach((s) => {
        s.classList.toggle("on", d.on);
        s.textContent = (d.on ? "★" : "☆") + (s.dataset.label ? " important" : "");
      });
    });
  }

  document.addEventListener("keydown", (ev) => {
    const cmdW = (ev.metaKey || ev.ctrlKey) && (ev.key === "w" || ev.key === "W");
    if ((ev.key === "Escape" || cmdW) && closeTop()) { ev.preventDefault(); ev.stopPropagation(); }
  }, true);

  document.addEventListener("change", (ev) => {
    const box = ev.target;
    if (box instanceof HTMLInputElement && box.dataset.toggle) {
      document.body.classList.toggle(box.dataset.toggle, !box.checked);
    }
  });

  // The reviewer swaps cards without reloading the page: drop any open pop-up.
  if (Array.isArray(window.onUpdateHook)) window.onUpdateHook.push(() => closePop());

  // Used by the graph view: show a note in a pop-up next to a point on screen.
  function peekNid(nid, x, y) {
    send("lnotes:peeknid:" + nid, (raw) => {
      const d = typeof raw === "string" ? JSON.parse(raw) : raw;
      if (!d || !d.found) return;
      const fake = { getBoundingClientRect: () => ({ left: x, right: x, top: y, bottom: y }) };
      showPop(fake, d.html, { key: d.anchor, title: d.title });
    });
  }

  window.lnotes = { scrollToId, closePop, closeTop, peekNid, send };
})();
