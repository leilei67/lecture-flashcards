"""Example chapter: every item of notes.pdf as a card. The format is reference/card-format.md."""

CHAPTER = "1"
DECK = "Metric Spaces (example)::Ch 1 – Metrics and open sets"
PDF = "_Metric Spaces example.pdf"
TERMS = {"metric": "Def 1.1", "open ball": "Def 1.3", "open": "Def 1.3"}
SECTIONS = {"1.1": "1.1 Metrics", "1.2": "1.2 Open sets"}

CARDS = [
    dict(num="1.1", kind="Definition", name="Metric", sec="1.1", page=1,
         stmt=r"""$d : X times X -> [0, infinity)$ is a <b>metric</b> on $X$ ⇔ ∀ $x, y, z in X$:
<ol><li>$d(x, y) = 0$ ⇔ $x = y$</li><li>$d(x, y) = d(y, x)$</li>
<li>$d(x, z) <= d(x, y) + d(y, z)$ (triangle inequality)</li></ol>"""),
    dict(num="1.2", kind="Example", name="Discrete metric", sec="1.1", page=1,
         prompt=r"""$d(x, y) = 1$ if $x != y$, $d(x, x) = 0$. Prove $d$ is a metric.""",
         stmt=r"""The first two axioms of a metric are immediate. Triangle inequality: if $x = z$, the LHS is 0. If $x != z$, then
$y != x$ or $y != z$, ∴ RHS $>= 1 =$ LHS.""",
         remarks=r"""(Exercise in the notes; proof written here.)"""),
    dict(num="1.3", kind="Definition", name="Open ball, open set", sec="1.2", page=2,
         stmt=r"""<b>Open ball</b>: $B_r (x) := \{y in X : d(x, y) < r\}$, $r > 0$.<br>
$U subset.eq X$ is <b>open</b> ⇔ ∀ $x in U$ ∃ $r > 0$ s.t. $B_r (x) subset.eq U$."""),
    dict(num="1.4", kind="Proposition", name="Balls are open", sec="1.2", page=2,
         prompt=r"""Is $B_r (x)$ always open?""",
         stmt=r"""Yes: every open ball is open.""",
         proof=r"""Let $y in B_r (x)$, $s := r - d(x, y) > 0$. For $z in B_s (y)$, by the [[triangle inequality|Def 1.1]]
$$d(x, z) <= d(x, y) + d(y, z) < d(x, y) + s = r$$
∴ $B_s (y) subset.eq B_r (x)$."""),
    dict(num="1.5", kind="Theorem", name="Unions and intersections", sec="1.2", page=2,
         prompt=r"""Which unions and intersections of open sets are open?""",
         stmt=r"""Any union, and any <b>finite</b> intersection.""",
         proof=r"""<b>Union:</b> $x in union.big_i U_i$ ⇒ $x in U_j$ for some $j$, $U_j$ [[open|Def 1.3]] ⇒ ∃ $r > 0$ s.t. $B_r (x) subset.eq U_j subset.eq union.big_i U_i$.<br>
<b>Intersection:</b> $x in U_1 inter dots.c inter U_n$ ⇒ ∃ $r_i > 0$ s.t. $B_(r_i) (x) subset.eq U_i$. Take
$r = min_i r_i > 0$ (finitely many) ⇒ $B_r (x) subset.eq U_i$ ∀ $i$."""),
    dict(num="1.6", kind="Remark", name="Infinite intersections", sec="1.2", page=2,
         prompt=r"""An infinite intersection of open sets that is not open?""",
         stmt=r"""In $RR$: $inter.big_(n >= 1) (-1\/n, 1\/n) = \{0\}$. No $B_r (0) subset.eq \{0\}$. [[Thm 1.5]] fails because
$min$ becomes $inf_n 1\/n = 0$."""),
]
