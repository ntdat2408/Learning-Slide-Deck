---
name: learning-slide-deck
description: Build, test and review a single-file interactive HTML study deck (1280x720) from learning material - concept slides with calculators, exercise slides with full A/B/C options, a summary slide, a scored mock check and a Formula Guide - then score it on five review criteria with a target of 9/10 or more. Use when asked to turn a lesson or curriculum into teaching slides, or to review or improve such a deck.
---

# Interactive learning slide deck: build, test, review

A deck is built from a JSON **spec**, never by hand-editing HTML. The builder turns
cross-references (by slide id) into slide numbers, so adding or moving a slide cannot
break the links, counters, roadmap buttons or Formula Guide.

## Rules
- Use only the source the user provides. Every definition, formula, figure and answer
  must be traceable to it (`source` field). If something is not in the source, leave it
  out or list it as "to verify"; never fill the gap from memory.
- Before claiming that something is "not in the source", search the whole source for it.
- Use only material the user has the right to use. For a deck that will be shared,
  summarize and condense rather than copying long passages of third-party text.
- Never invent figures. Made-up sample numbers must be labelled as illustrative.
- Reply in the user's language. Keep technical terms in the source's language.
- Treat the spec as code: its text fields become HTML. Do not build a spec from an
  untrusted source without reading it.
- Back up an existing deck before changing it, and ask before editing a deck the user
  only asked you to review.

## Workflow
1. **Extract.** From the source, list learning outcomes, key terms with definitions,
   formulas, worked examples and the practice questions with their answers.
2. **Plan the order** (see `reference/deck-structure.md`):
   hero with outcomes → concept slides in the source's order → one summary slide per
   block → exercise slides → mock check → Formula Guide (last; key G).
   Theory for a topic must be finished before its exercises; never interrupt a
   sequence (e.g. rate forwards → swaps) with exercises from another block.
3. **Write the spec** (`examples/sample_spec.json` shows every field). Every concept slide
   names the exercise slide it is practised on (`practice`); every exercise slide names
   the concept slides it reviews (`review`). Every multiple-choice question has
   exactly three options, an answer and a one-line explanation. Add `checks` for every
   number shown on a slide so the builder recomputes it.
4. **Build:** `python3 scripts/build_deck.py spec.json out.html`
   The builder refuses to build on a broken reference, a bad answer key or a failed
   numeric check.
   The builder applies the design and motion system (`reference/motion-system.md`) on its
   own. To bring an existing hand-made Tailwind deck in line with it, run
   `python3 html-design-system/apply_design_system.py deck.html` (back the deck up first).
5. **Test:** `python3 scripts/check_deck.py out.html` (add `--browser` when Playwright
   is installed, to catch JS errors and slide overflow). Fix every error.
6. **Review and score** with `reference/review-rubric.md`. Fill in a review file like
   `examples/sample_review.json` (manual scores need evidence), then run
   `python3 scripts/score_deck.py out.html --review review.json`.
   The target is 9.0 or more on every criterion and overall. If a criterion is below
   9, fix the deck and repeat steps 4–6; do not raise a manual score without new
   evidence.
7. **Report:** the score table, the issues left (with priority), and what was checked
   against the source. Say plainly that a self-review is not an independent review.

## Files
- `scripts/build_deck.py` – spec → single-file HTML (no external dependencies).
- `scripts/check_deck.py` – structural tests on the HTML (counters, links, MCQ format,
  required slides, font size; optional browser run).
- `scripts/score_deck.py` – five-criterion score from the checks plus the manual review.
- `reference/review-rubric.md` – criteria, scoring anchors, issue table, lessons learned.
- `reference/deck-structure.md` – slide types and layout conventions.
- `reference/motion-system.md` – design tokens, motion rules and presenter keys.
- `html-design-system/` – the same system as drop-in CSS/JS for existing Tailwind decks.
- `examples/` – an original sample spec and review; `reference/example.html` is its build.
- `tests/` – `python3 -m pytest skills/learning-slide-deck/tests`.
