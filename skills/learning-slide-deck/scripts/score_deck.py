"""Score a deck on the five review criteria (see reference/review-rubric.md).

Usage: python3 score_deck.py deck.html [--review review.json] [--browser] [--json]

Each criterion = mean of its automated part (from check_deck) and the reviewer's manual
score (from the review file). Ease of understanding and accuracy cannot be judged by a
script alone: without a manual score for them the overall result is "incomplete".
A manual score must come with evidence, or it is ignored.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_deck import check_browser, check_html  # noqa: E402

CRITERIA = ["ease", "logic", "accuracy", "exam", "presentation"]
NAMES = {"ease": "Ease of understanding", "logic": "Logic and structure", "accuracy": "Accuracy against the source",
         "exam": "Exam applicability", "presentation": "Presentation"}
TARGET = 9.0


def _ratio(a, b):
    return 1.0 if b == 0 else a / b


def automated(res):
    m = res["metrics"]
    auto = {}
    # logic: order rules and two-way links
    parts = [m["hero_first"], m["guide_last"], m["summary_before_exercises"],
             _ratio(m["concept_linked"], m["concept"]), _ratio(m["exercises_linked"], m["exercises"]),
             _ratio(m["gotos_ok"], m["gotos"])]
    auto["logic"] = 10 * sum(float(x) for x in parts) / len(parts)
    # exam: full options, explanations, mock size
    parts = [_ratio(m["mcq_full"], m["mcq_total"]), _ratio(m["mcq_explained"], m["mcq_total"]),
             min(1.0, m["mock_questions"] / 10)]
    auto["exam"] = 10 * sum(parts) / len(parts)
    # presentation: counters, font size, browser results
    parts = [_ratio(m["counters_ok"], m["slides"]), 1.0 if (m["min_font_px"] or 13) >= 13 else 0.0]
    if "js_errors" in m:
        parts.append(1.0 if m["js_errors"] == 0 else 0.0)
        parts.append(1.0 - len(m["overflow_slides"]) / max(1, m["slides"]))
    auto["presentation"] = 10 * sum(parts) / len(parts)
    return auto


def score(res, review=None):
    auto = automated(res)
    manual, evidence_missing = {}, []
    for c in CRITERIA:
        item = (review or {}).get(c)
        if item is None:
            continue
        if not item.get("evidence"):
            evidence_missing.append(c)
            continue
        manual[c] = float(item["score"])
    final, incomplete = {}, False
    for c in CRITERIA:
        vals = [v for v in (auto.get(c), manual.get(c)) if v is not None]
        if not vals:
            final[c] = None
            incomplete = True
        else:
            final[c] = round(sum(vals) / len(vals), 2)
    scored = [v for v in final.values() if v is not None]
    overall = round(sum(scored) / len(scored), 2) if scored and not incomplete else None
    passed = overall is not None and all(v >= TARGET for v in final.values()) and overall >= TARGET and not res["errors"]
    return dict(criteria=final, automated={k: round(v, 2) for k, v in auto.items()}, manual=manual,
                overall=overall, passed=passed, incomplete=incomplete,
                ignored_without_evidence=evidence_missing, errors=len(res["errors"]))


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    path = argv[1]
    res = check_html(open(path, encoding="utf-8").read())
    if "--browser" in argv:
        br = check_browser(path)
        if br:
            res["metrics"].update(js_errors=len(br["js_errors"]), overflow_slides=br["overflow_slides"])
            res["errors"] += br["js_errors"] + [f"overflow on slide {i}" for i in br["overflow_slides"]]
    review = None
    if "--review" in argv:
        review = json.load(open(argv[argv.index("--review") + 1], encoding="utf-8"))
    out = score(res, review)
    if "--json" in argv:
        print(json.dumps(out, indent=1))
    else:
        print(f"{'Criterion':32}{'auto':>7}{'manual':>8}{'score':>8}")
        for c in CRITERIA:
            a = out["automated"].get(c)
            mm = out["manual"].get(c)
            f = out["criteria"][c]
            print(f"{NAMES[c]:32}{'' if a is None else f'{a:.1f}':>7}{'' if mm is None else f'{mm:.1f}':>8}"
                  f"{'n/a' if f is None else f'{f:.1f}':>8}")
        print(f"{'Overall':32}{'':>15}{'incomplete' if out['overall'] is None else out['overall']:>8}")
        if out["ignored_without_evidence"]:
            print("Manual scores ignored (no evidence):", ", ".join(out["ignored_without_evidence"]))
        print("PASS (every criterion >= 9)" if out["passed"] else "NOT YET: fix the deck and review again")
    return 0 if out["passed"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
