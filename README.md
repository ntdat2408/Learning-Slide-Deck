# Learning-Slide-Deck

Skill `learning-slide-deck`: turns a book chapter, curriculum module or lesson notes into a
single-file interactive HTML teaching deck, then tests it, checks it against the source and
scores it. A deck has:

1. **one running case** carried from concept to concept (illustrative numbers, labelled);
2. **interactive charts** that recompute the source's formulas (sliders, presets for the
   source's worked examples, A|B pair charts);
3. **formula cards** with coloured symbols, a meaning for each symbol, "In plain words",
   the source's worked example, Remember / exam trap;
4. **the source's exercises** with all options, answer and solution, and Practice → / Review →
   links both ways;
5. a **mock check**, an optional **Formula Guide** (or glossary) and **comparison tables**;
6. **theory before exercises** in every block, never interrupted;
7. a **teaching script** for every slide (key N in the deck, or a Markdown file).

`check_deck.py` reports these seven points as a parity checklist, so a new deck can be
compared with the reference decks the patterns came from.

## Quick start for teachers (no code needed)

1. **Install the skill in Claude** (once):
   - Claude app (claude.ai or desktop): download this repository as a ZIP, open
     *Settings → Capabilities → Skills*, upload the folder `skills/learning-slide-deck`
     (zipped), and turn it on (menu names can differ between app versions).
   - Claude Code: copy `skills/learning-slide-deck` into `~/.claude/skills/` (all projects)
     or `.claude/skills/` in a project.
2. **Give Claude the source:** attach the PDF or text of one chapter/module.
3. **Ask**, for example:
   > Use the learning-slide-deck skill to build a teaching deck for Learning Module 3 of the
   > attached book. Running case: a Vietnamese bank and a fund. Language: English slides,
   > Vietnamese report. Include the teaching script.
4. Claude follows `skills/learning-slide-deck/reference/source-to-spec.md`: extracts the
   outcomes, terms, formulas, examples and questions; plans the case and the charts; writes
   the spec; builds, tests, verifies every quote and figure against the book; screenshots
   every slide; scores the deck; and sends you the deck, the script and the score table.
5. Open the HTML file in a browser. Keys: arrows, O overview, N teaching script, G guide,
   B blackout.

## For developers

```
S=skills/learning-slide-deck
python3 $S/scripts/build_deck.py $S/examples/sample_spec.json deck.html --script script.md
python3 $S/scripts/check_deck.py deck.html --browser
python3 $S/scripts/verify_source.py spec.json source.txt
python3 $S/scripts/score_deck.py deck.html --browser --review $S/examples/sample_review.json
python3 -m pytest $S/tests -q
```

`--browser` needs `pip install playwright` and either `python3 -m playwright install chromium`
or `CHROME_PATH=/path/to/chrome`; without it the browser checks are skipped.

- How to use the skill: `skills/learning-slide-deck/SKILL.md`
- Book → spec procedure: `reference/source-to-spec.md`
- Slide patterns and the chart cookbook: `reference/slide-patterns.md`
- Spec fields: `reference/deck-structure.md`
- Review criteria: `reference/review-rubric.md`; design and motion: `reference/motion-system.md`
- Examples: `examples/sample_spec.json` (formulas, English), `examples/sample_no_formula_vi.json`
  (no formulas, Vietnamese, 4-option and true/false questions, glossary instead of formulas)

## Notes before you use or share it

- **Scores are a self-assessment.** The automated part checks structure, links, numbers,
  the parity checklist and (with `--source`) that quoted text and figures occur in the
  source. Ease of understanding and accuracy also need a manual review with evidence. The
  sample review is the author's own scoring of the sample deck, not an independent review.
- **A spec is trusted input.** Text fields are inserted into the deck as HTML, so only build
  specs you wrote or have read. Checks, calculators and charts use a small arithmetic
  language (`scripts/expr.py`) and cannot run code.
- **Source material.** Use only material you have the right to use, and do not commit
  copyrighted course text, questions or exhibits to a shared copy of this repository.
  All sample content here is original and uses made-up numbers.

## License

MIT, see `LICENSE`.
