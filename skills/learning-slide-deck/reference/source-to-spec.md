# From a book to a spec

This is the path from a source (a PDF chapter, a text file, lecture notes) to a deck spec.
Follow it in order. Every step leaves a file, so the work can be checked and resumed.

```
source.pdf ─1─> source.txt ─2─> inventory.md ─3─> plan (case + charts + order) ─4─> spec.json
  ─5─> build ─6─> check --browser ─7─> verify_source ─8─> review + score ─9─> script.md
```

## 1. Get the text

- PDF: `pdftotext -layout chapter.pdf source.txt` (poppler), or the PDF skill. Check a few
  pages by eye: formulas in PDFs lose superscripts (`(1 + r)T` means (1 + r)<sup>T</sup>),
  minus signs become `–`, and hyphenation marks can be invisible control characters.
  `verify_source.py` ignores those differences when it matches quotes.
- A long book: cut one learning module or chapter into its own file (from its
  "Learning outcomes" heading to the next module's). One deck per module or per two short
  modules.
- If pages are missing or the scan is unreadable, stop and ask for a better copy.

## 2. Inventory the source (before writing any slide)

Read the whole section once, then fill an inventory. Keep the book's order and wording.

| Kind | What to record | Spec field it becomes |
|---|---|---|
| Learning outcomes | verbatim list | `outcomes` |
| Section headings | number and title, in order | `blocks`, slide `kicker` |
| Key terms (bold in the book) | term, definition, **exact sentence** | `terms: [{term, def, quote}]` |
| Formulas / equations | number, notation, meaning of every symbol as the book gives it | formula card `expr` + `legend` + `quote` |
| Worked examples | data, steps, answer, exhibit number | formula `example`, chart `presets` with `expect`, `checks` |
| Exhibits (tables, charts) | number, title, every figure | `table` with `caption`, chart, `takeaway` |
| Questions (practice, question sets) | stem, options, answer, solution, number | `exercises` / `mock` questions with `source`, `quote`, `figures` |
| Traps / "note that" lines | the sentence | `trap`, `remember` |

Rules: search the whole source before writing "not in the source"; never fill a gap from
memory; list anything uncertain as "to verify" in the report.

## 3. Plan the deck

**Blocks and order.** One block per section of the book. Inside a block: concept slides in
the book's order → case slide (if the block has one) → summary (comparison table) →
exercises. Never put a block's theory after its exercises, and never interrupt a theory
sequence with another block's exercises; the builder refuses both. The mock check and the
guide come last.

**The running case.** Pick one setting that can carry most concepts of the module (the
reference decks used Starbucks as issuer and a fund, Minh Phat, as investor and
counterparty). Rules:
- One case for the whole deck, introduced on the hero (`case.facts`), reused on case
  slides and as one preset in each chart, so a learner sees the same numbers move through
  the ideas.
- Case numbers are illustrative and always labelled: the case slide prints the badge, the
  hero prints `case.note`. Book figures stay book figures; never mix the two in one number.
- Where the book's own example fits the case (same formula, same kind of asset), use the
  book's numbers inside the case and say so ("curve from LM7 Example 1").
- The case should give two sides when the topic has two (buyer/seller, issuer/investor,
  pay fixed/receive fixed): that becomes an A|B pair slide.

**One interactive tool per formula slide.** Choose with `reference/slide-patterns.md`
(chart cookbook). The chart recomputes the book's formula; its default values or a preset
reproduce a book example, and `expect` makes the builder prove it.

**Exercises.** Use the book's questions. Keep the original options when there are
options. For open questions, keep the question and turn the book's solution into the
correct option; build the distractors from the book's own wrong turns (the other rows of
an exhibit, the other formula) rather than invented facts. Each exercise question cites its
source (`source`) and, when possible, a `quote` or `figures` from the book's solution.

## 4. Write the spec

Start from `examples/sample_spec.json` (formulas) or `examples/sample_no_formula_vi.json`
(no formulas, Vietnamese labels, 4-option and true/false questions). Fill one slide at a
time from the inventory. Field reference: `reference/deck-structure.md`.

Every slide gets `say`: two to five sentences the teacher says while the slide is on
screen, including what to click ("click the Example 8 preset") and the question to ask the
class. The builder exports them with `--script`.

## 5–9. Build, test, verify, review

```
S=skills/learning-slide-deck/scripts
python3 $S/build_deck.py spec.json deck.html --script script.md   # refuses on any broken rule or number
python3 $S/check_deck.py deck.html --browser                      # links, counters, overflow, JS errors, charts, parity
python3 $S/verify_source.py spec.json source.txt                  # every quote and figure found in the book
python3 $S/score_deck.py deck.html --browser --review review.json --spec spec.json --source source.txt
```

Look at every slide (screenshots) before scoring presentation. Fix and rebuild until the
score passes; report what is left. A self-score is not an independent review.

Keep `source.txt` and book-derived specs out of any shared repository when the book is
copyrighted.
