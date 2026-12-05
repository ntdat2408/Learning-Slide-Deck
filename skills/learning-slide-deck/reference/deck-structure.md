# Deck structure and spec fields

Slide 1280×720, scaled to the window. Text ≥ 13 px (chart labels ≥ 12 px). One file, no
external requests. Text fields accept HTML (`<sub>`, `<b>`); the spec is trusted input.

## Top level

| Field | Meaning |
|---|---|
| `lang` | `en` or `vi` (UI labels and number format); other codes fall back to English labels |
| `labels` | optional overrides of any UI label (see `scripts/labels.json` for the keys) |
| `title` | page title |
| `outcomes` | list of strings, or `[{group, items}]` grouped by block |
| `case` | `{name, intro, facts[], note}`: the running case shown on the hero |
| `blocks` | `[{id, title, tag}]`: the book's sections; slides join one with `block` |
| `slides` | the slides, in order |
| `checks` | `[{label, expr, expect, tol?, vars?}]`: numbers shown on slides, recomputed at build |

## Every slide

`id` (unique), `type`, `title`, `kicker` (module / section / exhibit), `block`, `say`
(teaching script), `practice` (id of the exercises slide, for theory slides).

## Types

| Type | Purpose | Fields |
|---|---|---|
| `hero` | first slide | `body`; roadmap and case card are built automatically |
| `concept` | teach one idea | `terms` (`[{term, def, quote}]` or `[term, def]`), `body`, `chart`, `calc`, `formula`, `table`, `example`, `remember`, `trap`, `notes` |
| `case` | the running case applied | `setup`, `applies` (concept ids), `panels` (1–2), optional `badge`, `table` |
| `pair` | A\|B comparison | `panels` (1–2), optional `setup` |
| `summary` | comparison table before exercises | `columns`, `rows`, `notes` |
| `exercises` | the source's questions | `review` (theory ids), `questions`, optional `intro`, `chart`/`calc`/`table`, `mode: "reveal"` |
| `mock` | scored self-test | `questions` (each with `review`), `intro` |
| `guide` | optional, last | `formulas` (formula cards + `name`, `slide`) and/or `entries` (`{name, def, plain?, example?, slide}`) |

A panel: `{tag?, title, body?, chart?, calc?, formula?, table?, example?, remember?, trap?, notes?}`.

## Formula card

```json
{"title": "Equation 5", "side": "optional note",
 "expr": "[[a:F<sub>0</sub>(T)]] = [[[f:S<sub>0</sub>]] – [[b:PV<sub>0</sub>(I)]]](1 + [[c:r]])<sup>T</sup>",
 "legend": [["a", "F<sub>0</sub>(T)", "forward price"], ["f", "S<sub>0</sub>", "spot price"], ["b", "PV<sub>0</sub>(I)", "PV of income"], ["c", "r", "risk-free rate"]],
 "plain": "...", "example": "the source's worked example", "remember": "...", "trap": "...", "quote": "the equation as printed"}
```
`[[c:symbol]]` colours a symbol (c = a–g). The builder refuses a legend symbol that is not
marked, a marked symbol with no legend line, and a card without `plain`.

## Chart

```json
{"kind": "fn | bars | flows", "title": "...", "height": 220,
 "params": [{"name": "r", "label": "r (%)", "min": 0, "max": 10, "step": 0.1, "value": 5, "dp": 1}],
 "x": {"name": "t", "label": "years", "min": "0", "max": "T", "dp": 2},          // fn
 "series": [{"label": "...", "expr": "S0*(1 + r/100)**t", "color": "a", "dash": false}],  // fn
 "bars": [{"label": "...", "expr": "...", "color": "b"}],                       // bars
 "flows": {"n": "N", "value": "c + iff(t >= N, 100, 0)", "t0": "-P", "label": "Year"},  // flows
 "y": {"min": null, "max": null, "dp": 2, "suffix": "", "zero": false},
 "markers": [{"x": "X", "label": "X", "color": "g", "show": true}, {"y": "S0", "label": "S0"}],
 "cursor": "y",
 "readout": [{"label": "F<sub>0</sub>(T)", "expr": "...", "dp": 2, "prefix": "", "suffix": "", "expect": 50.63, "tol": 0.005}],
 "presets": [{"label": "Example 4", "values": {"r": 5}, "expect": {"F<sub>0</sub>(T)": 51.23}}],
 "note": "small print under the chart"}
```
The builder evaluates every series, bar, flow and readout at the defaults and at each
preset, and refuses the build when a readout misses its `expect`. `expect` in a preset is
keyed by the readout's label.

## Questions

`{stem, options (2–5), answer (A–E), explain, source?, review?, tag?, quote?, figures?}`.
`tag` replaces the "Q1." prefix (e.g. "PP 3."). `quote` / `figures` are checked by
`verify_source.py`.

## Conventions

- One exam trap per slide at most, one style.
- Navigation: arrows, Prev/Next, O overview, N teaching script, G guide, B blackout.
- Every number on a slide is either a chart readout with `expect` or listed in `checks`.
