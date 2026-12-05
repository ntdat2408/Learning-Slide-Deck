# Deck structure and conventions

Slide 1280×720, scaled to the window. Text ≥ 13 px. One file, no external requests.

| Type | Purpose | Required content |
|---|---|---|
| `hero` | First slide | Title, one-line scope, learning outcomes, roadmap buttons (built automatically from the other slides) |
| `concept` | Teach one idea | `title`, `kicker` (module / section), `body` HTML, `practice` (id of an exercise slide); optional `terms` (key terms box), `formula`, `plain` (plain-words reading), `example`, `trap`, `calc` (live calculator) |
| `summary` | Connect a block before its exercises | `columns`, `rows`; optional `notes` |
| `exercises` | Practise with source questions | `review` (ids of concept slides), `questions` (stem, three options, answer, explanation, `source`) |
| `mock` | Scored self-test in exam format | ≥ 10 questions recommended; each question names a `review` slide |
| `guide` | Formula Guide, always last | `formulas` (name, formula, plain words, legend, example, tip, `slide` id) |

Conventions
- Exam traps use one style only: the red "Exam trap" line. At most one per concept slide.
- Navigation: arrows, the Prev/Next buttons, key **G** for the Formula Guide, and the
  Practice → / Review → chips in each slide header.
- Numbers shown on slides are listed in `checks` so the builder recomputes them.
