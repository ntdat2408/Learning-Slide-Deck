# Review rubric (learner's point of view)

Review the deck as a learner who studies alone from it, and as the teacher who presents it. Every finding must be backed
by the slide and the source; no speculation.

## Five criteria (0–10)

| Criterion | 9–10 means | Typical deductions |
|---|---|---|
| **1. Ease of understanding** | Every key term is defined where it is first used; each formula has coloured symbols, a legend, a plain-words reading and a worked example from the source; one running case connects the ideas; traps are flagged; every slide has a teaching script | Term used in a formula but never defined; dense slide mixing several topics; symbols not explained |
| **2. Logic and structure** | Source order kept; theory finished before its exercises; summary slide before each exercise block; every concept slide links to its practice and every exercise slide links back | A block of exercises interrupting a theory sequence; links missing or pointing to the wrong slide |
| **3. Accuracy against the source** | All definitions, formulas, numbers and answers match the source (`verify_source.py` finds every quote and figure; chart readouts match the source's examples); case numbers are labelled illustrative; outcomes fully covered | Formula or answer differs from the source; content added from memory; an outcome with no slide |
| **4. Practice and self-testing** | The source's questions are used; every multiple-choice item shows all its options (2–5) with the answer and a solution; a scored mock check at the end; links between theory and practice both ways | Answer shown as "B:" without the options; no self-test; questions not from the source |
| **5. Presentation** | No overflow or cut-off text; no JS errors; every formula slide has a working interactive chart or calculator; consistent styles; minimum 13 px text; no large empty areas | Content hidden below the fold; inconsistent trap boxes; tiny text |

Overall score = mean of the five. Target: every criterion ≥ 9.0.

`score_deck.py` computes the automated part of each criterion from `check_deck.py`
results (including the 7-point parity checklist, see `slide-patterns.md`) and, with
`--spec` and `--source`, from `verify_source.py`; it averages that with the manual score in
the review file. A manual score needs evidence of at least 40 characters naming what was
checked; without manual scores the overall result is reported as incomplete. A deck passes
only with every criterion ≥ 9, no errors and no failed parity point.

## Issue table (deliver in the user's language)

| Slide | What was reviewed | Issue found | Learner's question | Suggested fix | Priority (High/Medium/Low) |

Tag every issue as one of: **knowledge error** (differs from the source), **presentation**
(correct but hard to follow or missing), **to verify** (not found in the source yet).

After the table: scores per criterion, strengths with evidence (no generic praise),
limitations, the first fixes to make, and whether a learner can self-study from the deck.

## Lessons learned (from reviewing two finance decks)
1. Walk the deck in order as a learner before scoring logic. A theory → exercises →
   theory break (e.g. FRA, then a block of exercises, then swaps) is easy to miss when
   checking slides one by one.
2. Search the whole source before writing "not in the source". Two items flagged that
   way (an accounting term and a rate-conversion formula) were in fact in the book.
3. Do not add a "correction" from memory. A proposed note on an option bound was not in
   the source, while the slide already matched the source exactly.
4. Cite exhibit numbers only after checking them; one table was cited with the wrong
   exhibit number.
5. Check what the deck already covers before listing it as missing (several "missing"
   traps were already on other slides).
6. Exercise answers like "C: …" are useless without the options; this was the largest
   single loss of exam-applicability points.
7. Every inserted slide used to break counters, buttons and guide links; the spec-based
   builder resolves links by id to prevent this.
8. Score your own work with care: say that a self-score is not an independent review.
