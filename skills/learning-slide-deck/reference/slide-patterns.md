# Slide patterns and chart cookbook

These patterns were taken from two reviewed teaching decks (a forward-commitments deck and
a contingent-claims deck, 45 slides, taught in class). What made them work is listed here as
rules the builder and `check_deck.py` can enforce. The 7 points are the parity checklist.

| # | What the reference decks did | Pattern / field | Checked by |
|---|---|---|---|
| 1 | One running case (an issuer and an investor) carried from concept to concept, numbers labelled illustrative | `case` (top level) + `case` slides with `setup`, `applies` | parity `1_story` |
| 2 | Interactive charts that recompute the book's formula (sliders, presets for the book's examples), incl. A\|B pair charts | `chart` on concept slides; two charts on a `case`/`pair` slide | parity `2_charts`, `expect` in the builder |
| 3 | Formula card: coloured symbols, a legend line per symbol, "In plain words", the book's worked example, Remember / exam trap | `formula: {expr, legend, plain, example, remember, trap}` | builder (legend ↔ marks), parity `3_formulas` |
| 4 | Book questions with all options, answer, solution; Practice → / Review → links both ways | `exercises` + `practice` / `review` | builder, parity `4_exercises` |
| 5 | Mock check, Formula Guide, a side-by-side comparison table | `mock`, `guide`, `summary` | parity `5_tools` |
| 6 | Theory then its exercises, never interrupted | `block` on slides | builder, parity `6_order` |
| 7 | A teaching script for each slide | `say` (+ `--script script.md`) | parity `7_script` |

## Slide patterns

**Hero.** Title, one-line scope, outcomes grouped by block, the case card with its facts,
a roadmap with one button per block. Keys: arrows, O overview, N script, G guide.

**Concept (theory).** Left column: Key terms box → chart (or calculator) → body.
Right column: formula card → exhibit table (`table` with `caption` and `takeaway`) →
example → remember → trap. One idea per slide; if the right column needs scrolling, split.

**Case.** Yellow case bar (setup + "Applies → n" buttons + the illustrative badge), then one
or two panels A/B, each with its own chart and a one-line note. Use it after the concepts it
applies, before the block's summary.

**Pair (A|B).** Same layout without the case bar: two positions or two instruments side by
side (long vs short, call vs put, forward vs futures, fixed vs floating). Give both panels
the same chart kind and axis so the difference is visible.

**Summary.** A comparison table across the block's concepts (rows: question, formula,
direction of effect, book example, slide). One "common thread" note.

**Exercises.** Left: a chart or calculator to work the questions (often the exhibit's
numbers as presets); right: the book's questions. `mode: "reveal"` hides options' feedback
behind "Show / hide answer" for class discussion.

**Mock.** Ten or more questions in exam format, scored, each linked to the teaching slide.

**Guide (optional).** Formula cards (formulas subject) or term entries (`entries`, any
subject). Leave it out when there is nothing to collect.

## Chart cookbook: which chart for which formula

All charts use one expression language (`scripts/expr.py`): numbers, parameter names,
`+ - * / ** %`, comparisons, `max min abs sqrt exp log pow iff(cond, a, b)`.
Percent sliders are easier to read: divide by 100 inside the expression.

| Formula shape (examples) | Kind | Set up |
|---|---|---|
| Payoff / profit at maturity: max(0, S<sub>T</sub> − X) − c<sub>0</sub> | `fn` | x = S<sub>T</sub>; series payoff and profit (dashed); markers x = X, x = breakeven; `y.zero: true` |
| Growth over time: S<sub>0</sub>(1 + r)<sup>t</sup>, carry, FX forward e<sup>(r<sub>f</sub> − r<sub>d</sub>)t</sup> | `fn` | x = time 0..T; a second dashed series for the simpler formula; marker y = S<sub>0</sub> |
| Price–yield, PV vs rate, any "value vs one input" | `fn` | x = the input; `cursor` = the slider of that input, so a dot shows the current point |
| Sensitivity / comparative statics (what drives option value) | `fn` | x = the factor; one series per setting, or a slider for the other factors |
| One value per item: zero rates vs forward rates, mispricing per maturity, cost components | `bars` | one bar per item; `markers: [{y: ...}]` for a reference line (e.g. the swap rate) |
| Cash flows of an instrument: coupons, swap legs, loan payments | `flows` | `n` = number of periods, `value` uses `t`; optional `t0` for the price paid today |
| Two positions / two maturities | two charts on a `case` or `pair` slide | same x range on both |
| A rule without a curve (bounds, parity identities) | `bars` or a `calc` | bars for each side of the identity; readout shows the difference |

Every chart should have:
- `readout` lines for the numbers the slide talks about, with `expect` = the book's answer
  at the default values;
- `presets` for each book example and one for the case, each with `expect`;
- defaults set to the first book example, so the slide opens on a number the book prints.

If none of the kinds fits (a binomial tree, a timeline of events), use a `table`, an image
the user owns, or plain HTML in `body`, and say so in the report.

## Subjects without formulas

Skip formula cards and charts (parity 2 and 3 become n/a). The case slide carries the story
with two panels (before/after, two groups, two periods). Questions may have 2–5 options,
including true/false. The guide becomes a glossary (`entries`). Accuracy is checked with
`quote` fields and `verify_source.py` instead of numeric checks.
