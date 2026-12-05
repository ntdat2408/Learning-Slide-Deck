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

All sample content is original and uses made-up numbers.
