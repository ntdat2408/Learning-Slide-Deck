# Learning-Slide-Deck

Skill `learning-slide-deck`: turns study material into a single-file interactive HTML slide deck (concept slides with formulas and calculators, a summary before the exercises, exercises and a mock check with three-option questions and explanations, a formula guide), then checks it and scores it on five review criteria. Target: every criterion ≥ 9/10.

## Workflow

```
S=skills/learning-slide-deck
# 1. Build from a JSON spec (cross-links by slide id, numeric checks recomputed)
python3 $S/scripts/build_deck.py $S/examples/sample_spec.json deck.html
# 2. Check structure, links, questions, font size (add --browser for JS errors and overflow)
python3 $S/scripts/check_deck.py deck.html --browser
# 3. Score on the 5 criteria with a manual review file (evidence required)
python3 $S/scripts/score_deck.py deck.html --browser --review $S/examples/sample_review.json
# 4. Run the tests
python3 -m pytest $S/tests -q
```

`--browser` needs `pip install playwright && python3 -m playwright install chromium`; without it the browser checks are skipped.

- How to use the skill: `skills/learning-slide-deck/SKILL.md`
- Spec format and slide types: `reference/deck-structure.md`
- Review criteria, issue table and lessons learned: `reference/review-rubric.md`
- Design tokens, motion rules and presenter keys: `reference/motion-system.md`
- Apply the same system to an existing Tailwind deck: `html-design-system/apply_design_system.py`

## Notes before you use or share it

- **Scores are a self-assessment.** The automatic part of `score_deck.py` checks structure only
  (links, counters, question format, font size, browser errors). Ease of understanding and
  accuracy come from a manual review file written by whoever built the deck. The sample
  review is the author's own scoring of the sample deck, not an independent review.
- **A spec is trusted input.** Text fields are inserted into the deck as HTML, so only build
  specs you wrote or have read. Numeric checks and calculator formulas are limited to
  arithmetic and cannot run code.
- **Source material.** Use only material you have the right to use, and do not commit
  copyrighted course text, questions or exhibits to a shared copy of this repository.
  All sample content here is original and uses made-up numbers.

## License

MIT, see `LICENSE`.
