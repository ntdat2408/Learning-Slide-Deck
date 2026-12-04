---
name: learning-slide-deck
description: Build a single-file interactive HTML slide deck (1280x720) from learning material - concept slides with live charts, exercise slides with click-to-reveal answers, and a plain-English Formula Guide. Use when asked to turn study notes or a lesson into teaching slides.
---

# Interactive learning slide deck

## Rules
- Use only material the user has the right to use. Do not copy third-party questions or text into a deck that will be shared; write original examples.
- Never invent source figures; label made-up sample numbers as such.
- Reply in the user's language.

## Workflow
1. Read the material and list the learning goals, formulas and examples.
2. Plan slides: title -> concept slides -> exercise slide -> Formula Guide (last, key G).
3. Edit the slide definitions in `scripts/build_deck.py`, then run `python3 scripts/build_deck.py out.html`.
4. Verify: open in a browser, move every control, check printed values by hand, check for overflow and JS errors.

## Layout
Slide 1280x720, scaled to the window; minimum text size 13px. No external dependencies.

`reference/example.html` is the output of the build script.
