// Source of notes.pdf, the lecture notes the example cards are made from.
// typst compile example/notes.typ example/notes.pdf
#set page(paper: "a5", margin: 2cm, numbering: "1")
#set text(size: 10pt)
#set heading(numbering: "1.1")
#let item(label, body) = block(above: 1.2em)[*#label.* #body]

#align(center, text(16pt)[Metric Spaces: a two-page example])

= Metrics and open sets
== Metrics

#item[Definition 1.1][A _metric_ on a set $X$ is a map $d : X times X -> [0, infinity)$ such that for all $x, y, z in X$: $d(x, y) = 0$ if and only if $x = y$; $d(x, y) = d(y, x)$; and $d(x, z) <= d(x, y) + d(y, z)$.]

#item[Example 1.2][On any set $X$ put $d(x, y) = 1$ if $x != y$ and $d(x, x) = 0$. This is a metric, called the discrete metric. (Exercise.)]

#pagebreak()
== Open sets

#item[Definition 1.3][The _open ball_ of radius $r > 0$ at $x$ is $B_r (x) = {y in X : d(x, y) < r}$. A set $U subset.eq X$ is _open_ if every $x in U$ has some $r > 0$ with $B_r (x) subset.eq U$.]

#item[Proposition 1.4][Every open ball is open.]
_Proof._ Let $y in B_r (x)$ and $s = r - d(x, y) > 0$. If $z in B_s (y)$ then $d(x, z) <= d(x, y) + d(y, z) < r$. #h(1fr) $square$

#item[Theorem 1.5][Any union of open sets is open, and any finite intersection of open sets is open.]
_Proof._ Unions are immediate. For $x in U_1 inter dots inter U_n$ take $r_i$ with $B_(r_i) (x) subset.eq U_i$ and use $r = min r_i$. #h(1fr) $square$

#item[Remark 1.6][Infinite intersections can fail: $inter.big_n (-1\/n, 1\/n) = {0}$ is not open in $RR$.]
