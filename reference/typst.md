# Typst in cards

Formulas compile with Typst exactly as the Inline Typst add-on does (fixed preamble, no custom macros), so the user can click any formula in Anki and edit it. Inline `$…$`, display `$$…$$`.

## Notation that works

| Want | Write |
|---|---|
| ℝ ℕ ℚ ℂ | `RR NN QQ CC` |
| ε δ λ | `epsilon delta lambda` |
| \|x\| | `abs(x)` (always; bare bars break fractions) |
| ‖f‖_D | `norm(f)_D` |
| a/b as a slash, not a fraction | `a\/b` |
| { x : … } | `\{x : …\}` |
| ∉, ∘, ±, ⋃ | `in.not`, `circle.small`, `plus.minus`, `union.big` |
| ↛ | `arrow.r.not` |
| piecewise | `cases(1 "if" x >= 0, 0 "otherwise")` |
| text inside maths | `"if"`, `"for all"` |
| Re z, Im z | `op("Re") z`, `op("Im") z` |
| rank, nullity, span, im, … | `op("rank") A`; Typst knows `dim ker det deg sin cos lim sup inf max min` |
| bold vector **v** | `bold(v)`; zero vector `bold(0)` |
| matrix, column vector | `mat(1, 2; 3, 4)`, `vec(a_1, a_2, dots.v, a_n)` |
| ⋯ ⋮ ⋱ | `dots.c dots.v dots.down` |
| ⟨f⟩ (average, inner product) | `chevron.l f chevron.r` (Typst 0.15 dropped `angle.l`) |
| ẋ (time derivative) | `dot(x)`; plain `dot` is the multiplication dot |
| implies / iff in maths | `=>`, `<=>`; in running text use the characters ⇒ ⇔ |

## Traps (look for these in the preview)

- **Words become symbols.** `Re` renders ℜ and `Im` renders ℑ: write `op("Re")`. Any multi-letter run is looked up as a symbol or variable; quote it or use `op(…)`.
- **Subscripts swallow a following call.** `f_n(z)` renders f with subscript n(z). Write `f_n (z)`, `K_r (0)`.
- **Fractions grab the nearest group.** `1/2n` is ½·n; write `1/(2n)`.
- **Piecewise and stacked formulas shrink inline.** Put `cases(…)` and multi-line identities in display maths (`$$…$$`, one per line with `\`), and word the sentence so the display ends it rather than starting a line with "," or ".".
- **Card names are plain text.** `^` and `_` show literally: use Unicode (x¹ᐟˣ, eⁱⁿˣ) or words ("∫ F over (p, ∞)").
- A formula that fails to compile stops the build and prints the Typst error with its source.
