---
name: learning-slide-deck
description: Turn a book chapter, curriculum module or lesson notes into a single-file interactive HTML teaching deck - running case, interactive charts that recompute the source's formulas, annotated formula cards, the source's exercises with two-way links, mock check, optional formula guide and a teaching script - then test it, verify it against the source and score it (target 9/10). Use when asked to make teaching slides from a book or PDF, or to review or improve such a deck. Works for subjects with or without formulas, in English or Vietnamese.
---

# Interactive teaching deck from a source

A deck is built from a JSON **spec**, never by hand-editing HTML. The builder turns slide ids
into numbers (links, counters, roadmap, guide never break), draws the charts, refuses a
build whose numbers do not match the source, and applies the design and motion system.

## Rules
- Use only the source the user provides. Every definition, formula, figure and answer must
  be traceable to it. If something is not in the source, leave it out or list it as "to
  verify"; never fill the gap from memory. Search the whole source before saying something
  is missing.
- Numbers are either the source's (checked with `expect` / `checks` / `figures`) or the
  case's illustrative numbers (labelled on the slide). Never mix them in one figure.
- Use only material the user has the right to use. Do not commit a copyrighted source, or
  a spec quoting it, to a shared repository.
- Reply in the user's language. Keep technical terms in the source's language.
- The spec is code: its text fields become HTML. Do not build a spec from an untrusted source
  without reading it.
- Back up an existing deck before changing it; ask before editing a deck the user only asked
  you to review.

## Workflow (details: `reference/source-to-spec.md`)
1. **Text.** Convert the source to text (one module per file). Stop if it is unreadable.
2. **Inventory.** Outcomes, section headings, key terms with exact quotes, formulas with the
   meaning of every symbol, worked examples, exhibits, questions with answers, traps.
3. **Plan.** Blocks = the source's sections, in order: concepts → case → summary →
   exercises; then mock and (if the subject has formulas or terms to collect) a guide.
   Choose one running case for the whole deck. Choose a chart for each formula
   (`reference/slide-patterns.md`, chart cookbook) with the source's examples as presets.
4. **Spec.** Copy `examples/sample_spec.json` (formulas) or
   `examples/sample_no_formula_vi.json` (no formulas, Vietnamese). Fields:
   `reference/deck-structure.md`. Every slide gets a `say` (teaching script).
5. **Build:** `python3 scripts/build_deck.py spec.json deck.html --script script.md`
6. **Test:** `python3 scripts/check_deck.py deck.html --browser` (set `CHROME_PATH` to use an
   installed Chrome). Fix every error; read the 7-point parity checklist.
7. **Verify against the source:** `python3 scripts/verify_source.py spec.json source.txt`.
   Every key term needs a `quote`; questions and examples should carry `quote` or `figures`.
8. **Look at it.** Screenshot every slide; fix overflow, empty space, unreadable charts.
9. **Review and score** with `reference/review-rubric.md`: fill a review file (evidence of
   at least 40 characters per criterion), then
   `python3 scripts/score_deck.py deck.html --browser --review review.json --spec spec.json --source source.txt`.
   Target ≥ 9.0 on every criterion, no errors, every applicable parity point passed.
10. **Report** in the user's language: score table, parity checklist, source check, issues
    left, and that a self-review is not an independent review. Attach the deck and the
    teaching script.

## Files
- `scripts/build_deck.py` – spec → single-file HTML (+ teaching script); validation.
- `scripts/deck_engine.js`, `scripts/deck.css`, `scripts/labels.json` – runtime, chart
  engine (fn / bars / flows), styles, UI labels (en, vi).
- `scripts/expr.py` – the safe expression language shared by Python checks and the browser.
- `scripts/check_deck.py` – structure, links, questions, fonts, browser run, parity checklist.
- `scripts/verify_source.py` – quotes and figures found in the source text.
- `scripts/score_deck.py` – five-criterion score from the checks, the source check and the
  manual review.
- `reference/source-to-spec.md` – the book-to-spec procedure.
- `reference/slide-patterns.md` – the slide patterns and the chart cookbook.
- `reference/deck-structure.md` – every spec field.
- `reference/review-rubric.md`, `reference/motion-system.md` – review criteria; design and motion.
- `html-design-system/` – the same system as drop-in CSS/JS for older hand-made decks.
- `examples/` – original sample specs and a sample review; `tests/` – `python3 -m pytest`.
