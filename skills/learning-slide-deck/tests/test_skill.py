"""Tests for the learning-slide-deck skill: build, check, verify against a source, score.

Run from the repo root:  python3 -m pytest skills/learning-slide-deck/tests -q
"""
import copy
import json
import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import build_deck  # noqa: E402
import check_deck  # noqa: E402
import score_deck  # noqa: E402
import verify_source  # noqa: E402

SPEC = os.path.join(ROOT, "examples", "sample_spec.json")
SPEC_VI = os.path.join(ROOT, "examples", "sample_no_formula_vi.json")
REVIEW = os.path.join(ROOT, "examples", "sample_review.json")


@pytest.fixture
def spec():
    with open(SPEC, encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture
def review():
    with open(REVIEW, encoding="utf-8") as f:
        return json.load(f)


def _slide(spec, sid):
    return next(s for s in spec["slides"] if s["id"] == sid)


CALC = {"inputs": [{"name": "pv", "label": "PV", "value": 1000}, {"name": "r", "label": "r (%)", "value": 6}],
        "expr": "pv*Math.pow(1+r/100,2)", "output": "FV", "dp": 2}


def _with_calc(spec):
    _slide(spec, "price")["calc"] = copy.deepcopy(CALC)
    return spec


# ---------- build ----------

def test_example_builds_and_checks_clean(spec):
    doc = build_deck.render(spec)
    res = check_deck.check_html(doc)
    assert res["errors"] == []
    assert res["warnings"] == []
    m = res["metrics"]
    assert m["slides"] == len(spec["slides"])
    assert m["mcq_full"] == m["mcq_total"] > 0
    assert m["gotos_ok"] == m["gotos"]
    assert m["mock_questions"] >= 10


def test_built_deck_is_self_contained(spec):
    doc = build_deck.render(spec)
    assert not re.search(r'<(script|link)[^>]+(src|href)="https?://', doc)


def test_reference_example_is_up_to_date(spec):
    with open(os.path.join(ROOT, "reference", "example.html"), encoding="utf-8") as f:
        assert f.read() == build_deck.render(spec), "rebuild reference/example.html from examples/sample_spec.json"


def test_cli_build(tmp_path):
    out = tmp_path / "deck.html"
    assert build_deck.main(["build_deck.py", SPEC, str(out)]) == 0
    assert out.read_text(encoding="utf-8").lower().startswith("<!doctype html>")


def test_missing_option_rejected(spec):
    _slide(spec, "ex1")["questions"][0]["options"] = ["only one"]
    with pytest.raises(build_deck.SpecError, match="option"):
        build_deck.render(spec)


def test_answer_outside_options_rejected(spec):
    _slide(spec, "ex1")["questions"][0]["answer"] = "D"  # the question has three options
    with pytest.raises(build_deck.SpecError):
        build_deck.render(spec)


def test_missing_explanation_rejected(spec):
    _slide(spec, "ex1")["questions"][0]["explain"] = ""
    with pytest.raises(build_deck.SpecError):
        build_deck.render(spec)


def test_bad_practice_reference_rejected(spec):
    _slide(spec, "price")["practice"] = "nope"
    with pytest.raises(build_deck.SpecError, match="practice"):
        build_deck.render(spec)


def test_bad_mock_review_reference_rejected(spec):
    _slide(spec, "mock")["questions"][0]["review"] = "nope"
    with pytest.raises(build_deck.SpecError, match="review"):
        build_deck.render(spec)


def test_duplicate_id_rejected(spec):
    _slide(spec, "curve")["id"] = "price"
    with pytest.raises(build_deck.SpecError):
        build_deck.render(spec)


def test_failed_numeric_check_rejected(spec):
    spec["checks"][0]["expect"] = 1234.0
    with pytest.raises(build_deck.SpecError, match="price at 6%"):
        build_deck.render(spec)


def test_unsafe_check_expression_rejected(spec):
    spec["checks"][0]["expr"] = "__import__('os').system('echo hi')"
    with pytest.raises(build_deck.SpecError):
        build_deck.render(spec)


def test_exercise_before_its_concept_rejected(spec):
    slides = spec["slides"]
    ex = slides.pop(next(i for i, s in enumerate(slides) if s["id"] == "ex1"))
    slides.insert(1, ex)
    with pytest.raises(build_deck.SpecError):
        build_deck.render(spec)


def test_hero_and_guide_positions_enforced(spec):
    bad = copy.deepcopy(spec)
    bad["slides"].append(bad["slides"].pop(0))
    with pytest.raises(build_deck.SpecError):
        build_deck.render(bad)
    bad = copy.deepcopy(spec)
    bad["slides"].insert(1, bad["slides"].pop())  # guide not last
    with pytest.raises(build_deck.SpecError, match="guide"):
        build_deck.render(bad)


def test_links_follow_slide_ids_after_insert(spec):
    """Adding a slide must renumber every cross-link (the bug this builder exists to prevent)."""
    extra = copy.deepcopy(_slide(spec, "curve"))
    extra.update(id="curve2", title="Price and yield, second look")
    spec["slides"].insert(3, extra)
    res = check_deck.check_html(build_deck.render(spec))
    assert res["errors"] == []
    assert res["metrics"]["slides"] == len(spec["slides"])


def test_cli_build_failure_returns_1(tmp_path, spec):
    spec["checks"][0]["expect"] = 1.0
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(spec), encoding="utf-8")
    assert build_deck.main(["build_deck.py", str(bad), str(tmp_path / "x.html")]) == 1


# ---------- check ----------

def test_tampered_counter_flagged(spec):
    n = len(spec["slides"])
    doc = build_deck.render(spec).replace(f"02 / {n}<", f"03 / {n}<", 1)
    assert doc != build_deck.render(spec)
    assert any("counter" in e.lower() for e in check_deck.check_html(doc)["errors"])


def test_out_of_range_goto_flagged(spec):
    doc = re.sub(r'data-goto="\d+"', 'data-goto="99"', build_deck.render(spec), count=1)
    assert check_deck.check_html(doc)["errors"]


def test_two_option_question_flagged(spec):
    doc = build_deck.render(spec)
    doc2 = re.sub(r'<button class="opt" data-l="C"[^>]*>.*?</button>', "", doc, count=1, flags=re.S)
    assert doc2 != doc
    assert check_deck.check_html(doc2)["errors"]


def test_small_font_flagged(spec):
    doc = build_deck.render(spec).replace("</style>", ".tiny{font-size:10px}</style>", 1)
    assert check_deck.check_html(doc)["errors"]


# ---------- score ----------

def test_example_scores_at_least_9(spec, review):
    out = score_deck.score(check_deck.check_html(build_deck.render(spec)), review)
    assert out["passed"], out
    assert out["overall"] >= 9
    assert all(v >= 9 for v in out["criteria"].values())


def test_no_review_is_incomplete(spec):
    out = score_deck.score(check_deck.check_html(build_deck.render(spec)), None)
    assert out["incomplete"] and out["overall"] is None and not out["passed"]


def test_manual_score_without_evidence_ignored(spec, review):
    review["accuracy"]["evidence"] = ""
    out = score_deck.score(check_deck.check_html(build_deck.render(spec)), review)
    assert "accuracy" in out["ignored_without_evidence"]
    assert out["incomplete"] and not out["passed"]


def test_low_manual_score_fails(spec, review):
    review["ease"]["score"] = 7
    out = score_deck.score(check_deck.check_html(build_deck.render(spec)), review)
    assert not out["passed"]


def test_errors_block_pass(spec, review):
    res = check_deck.check_html(build_deck.render(spec))
    res["errors"].append("synthetic error")
    assert not score_deck.score(res, review)["passed"]


def test_score_cli(tmp_path, spec):
    out = tmp_path / "deck.html"
    out.write_text(build_deck.render(spec), encoding="utf-8")
    assert score_deck.main(["score_deck.py", str(out), "--review", REVIEW]) == 0
    assert score_deck.main(["score_deck.py", str(out)]) == 1


# ---------- security ----------

@pytest.mark.parametrize("expr", [
    "().__class__.__base__.__subclasses__()",
    "__import__('os').system('true')",
    "open('/etc/passwd').read()",
    "(lambda: 1)()",
    "10**10**10",
])
def test_numeric_check_cannot_run_code(spec, expr):
    spec["checks"] = [{"label": "evil", "expr": expr, "expect": 1}]
    with pytest.raises(build_deck.SpecError, match="cannot evaluate"):
        build_deck.render(spec)


def test_numeric_check_allows_arithmetic_and_math():
    assert abs(build_deck.safe_eval("math.log(2)/math.log(1.07)") - 10.2448) < 1e-4
    assert build_deck.safe_eval("max(1, -2) + abs(-3) * 2**3") == 25


@pytest.mark.parametrize("field,value", [
    ("expr", "alert(1)"),
    ("expr", "pv*Math.constructor"),
    ("expr", "pv;fetch('x')"),
    ("expr", "pv+`x`"),
])
def test_calculator_expr_is_arithmetic_only(spec, field, value):
    _with_calc(spec)
    _slide(spec, "price")["calc"][field] = value
    with pytest.raises(build_deck.SpecError, match="calculator"):
        build_deck.render(spec)


def test_calculator_input_name_and_value_are_checked(spec):
    bad = _with_calc(copy.deepcopy(spec))
    _slide(bad, "price")["calc"]["inputs"][0]["name"] = 'pv" onfocus="alert(1)'
    with pytest.raises(build_deck.SpecError, match="identifier"):
        build_deck.render(bad)
    bad = _with_calc(copy.deepcopy(spec))
    _slide(bad, "price")["calc"]["inputs"][0]["value"] = '1" onfocus="alert(1)'
    with pytest.raises(build_deck.SpecError, match="numeric"):
        build_deck.render(bad)


def test_lang_attribute_is_escaped(spec):
    spec["lang"] = 'en"><script>alert(1)</script>'
    doc = build_deck.render(spec)
    assert "<script>alert(1)</script>" not in doc


# ---------- browser (optional) ----------

def test_browser_no_js_errors_no_overflow(tmp_path, spec):
    pytest.importorskip("playwright")
    out = tmp_path / "deck.html"
    out.write_text(build_deck.render(spec), encoding="utf-8")
    try:
        br = check_deck.check_browser(str(out))
    except Exception as e:  # browser binary missing on this machine
        pytest.skip(f"browser not available: {e}")
    if br is None:
        pytest.skip("playwright not installed")
    assert br["js_errors"] == []
    assert br["overflow_slides"] == []
    assert br["empty_chart_slides"] == []


def _open_page(tmp_path, spec, **kw):
    pw_api = pytest.importorskip("playwright.sync_api")
    out = tmp_path / "deck.html"
    out.write_text(build_deck.render(spec), encoding="utf-8")
    pw = pw_api.sync_playwright().start()
    try:
        exe = os.environ.get("CHROME_PATH")
        b = pw.chromium.launch(executable_path=exe) if exe else pw.chromium.launch()
    except Exception as e:  # browser binary missing on this machine
        pw.stop()
        pytest.skip(f"browser not available: {e}")
    pg = b.new_page(viewport={"width": 1300, "height": 760}, **kw)
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("file://" + str(out))
    return pw, b, pg, errs


OPAC = "[...document.querySelectorAll('section.slide.on .rv')].map(e=>+getComputedStyle(e).opacity)"


def test_browser_motion_lifecycle(tmp_path, spec):
    """Blocks re-enter on every visit, jumps skip the cascade, hidden slides are inert,
    presenter keys work and the blackout swallows the next key."""
    pw, b, pg, errs = _open_page(tmp_path, spec)
    try:
        pg.wait_for_timeout(800)
        pg.keyboard.press("PageDown")
        pg.wait_for_timeout(30)
        early = pg.evaluate(OPAC)
        assert early and max(early) < 0.5, "content should start hidden and reveal in sequence"
        pg.wait_for_timeout(1200)
        assert min(pg.evaluate(OPAC)) == 1
        pg.keyboard.press("PageUp")
        pg.wait_for_timeout(700)
        pg.keyboard.press("ArrowRight")
        pg.wait_for_timeout(30)
        assert max(pg.evaluate(OPAC)) < 0.5, "animation must reset when a slide is revisited"
        n = pg.evaluate("document.querySelectorAll('section.slide').length")
        pg.evaluate(f"goToSlide({n - 1})")
        pg.wait_for_timeout(60)
        assert min(pg.evaluate(OPAC)) == 1, "a jump shows the slide at once"
        assert pg.evaluate("document.querySelectorAll('section.slide[inert]').length") == n - 1
        pg.keyboard.press("Home")
        pg.wait_for_timeout(100)
        pg.keyboard.press("b")
        pg.keyboard.press("ArrowRight")
        pg.wait_for_timeout(100)
        assert pg.evaluate("[...document.querySelectorAll('section.slide')].findIndex(s=>s.classList.contains('on'))") == 0
        assert not pg.evaluate("document.getElementById('bk').classList.contains('on')")
        assert errs == []
    finally:
        b.close()
        pw.stop()


def test_browser_reduced_motion(tmp_path, spec):
    pw, b, pg, errs = _open_page(tmp_path, spec, reduced_motion="reduce")
    try:
        pg.wait_for_timeout(300)
        pg.keyboard.press("ArrowRight")
        pg.wait_for_timeout(250)
        assert min(pg.evaluate(OPAC)) == 1
        assert pg.evaluate("getComputedStyle(document.querySelector('section.slide.on .rv')).transform") == "none"
    finally:
        b.close()
        pw.stop()


# ---------- shared design system for existing Tailwind decks ----------

def test_html_design_system_apply_is_idempotent(tmp_path):
    ds = os.path.join(ROOT, "html-design-system")
    deck = tmp_path / "d.html"
    deck.write_text('<html><head><script src="https://cdn.tailwindcss.com"></script></head><body>'
                    '<div id="deck-viewport"><section class="slide active"><h2>T</h2></section></div>'
                    '<i class="fa-solid fa-grid-2"></i></body></html>', encoding="utf-8")
    import subprocess
    for _ in range(2):
        subprocess.run([sys.executable, os.path.join(ds, "apply_design_system.py"), str(deck),
                        "--tw", os.path.join(ds, "tw-fallback.css")], check=True, capture_output=True)
    doc = deck.read_text(encoding="utf-8")
    for name in ("CSS", "JS", "TW-FALLBACK"):
        assert doc.count(f"<!-- DS:{name}:BEGIN -->") == 1
    assert "fa-grid-2" not in doc and "<h2>T</h2>" in doc


# ---------- charts ----------

def _chart(spec, sid="price"):
    return _slide(spec, sid)["chart"]


def test_chart_readout_must_match_source(spec):
    _chart(spec)["readout"][0]["expect"] = 96.5
    with pytest.raises(build_deck.SpecError, match="source says"):
        build_deck.render(spec)


def test_chart_preset_expect_is_checked(spec):
    _chart(spec)["presets"][1]["expect"]["Price per 100 par"] = 101.0
    with pytest.raises(build_deck.SpecError, match="preset"):
        build_deck.render(spec)


def test_case_chart_presets_are_checked(spec):
    _slide(spec, "case1")["panels"][1]["chart"]["presets"][0]["expect"]["Price"] = 100.0
    with pytest.raises(build_deck.SpecError, match="case1 panel 2"):
        build_deck.render(spec)


@pytest.mark.parametrize("expr", [
    "alert(1)", "c*constructor", "c;fetch('x')", "c+`x`", "window.location", "c[0]", "-c**2",
])
def test_chart_expr_is_arithmetic_only(spec, expr):
    _chart(spec)["readout"][0]["expr"] = expr
    _chart(spec)["readout"][0].pop("expect")
    with pytest.raises(build_deck.SpecError):
        build_deck.render(spec)


def test_chart_param_value_in_range_and_name_plain(spec):
    bad = copy.deepcopy(spec)
    _chart(bad)["params"][0]["value"] = 99
    with pytest.raises(build_deck.SpecError, match="outside"):
        build_deck.render(bad)
    bad = copy.deepcopy(spec)
    _chart(bad)["params"][0]["name"] = 'c" onfocus="x'
    with pytest.raises(build_deck.SpecError, match="plain name"):
        build_deck.render(bad)


def test_expr_language_python_side():
    from expr import evaluate
    assert evaluate("iff(t >= N, 100, 0) + c", {"t": 5, "N": 5, "c": 5}) == 105
    assert evaluate("max(0, S - X)", {"S": 110, "X": 105}) == 5
    with pytest.raises(Exception):
        evaluate("-x**2", {"x": 2})


# ---------- formulas ----------

def test_formula_legend_must_match_marks(spec):
    bad = copy.deepcopy(spec)
    _slide(bad, "price")["formula"]["legend"].append(["g", "Z", "not in the formula"])
    with pytest.raises(build_deck.SpecError, match="not marked"):
        build_deck.render(bad)
    bad = copy.deepcopy(spec)
    _slide(bad, "price")["formula"]["legend"].pop()
    with pytest.raises(build_deck.SpecError, match="missing from the legend"):
        build_deck.render(bad)
    bad = copy.deepcopy(spec)
    _slide(bad, "price")["formula"]["plain"] = ""
    with pytest.raises(build_deck.SpecError, match="plain"):
        build_deck.render(bad)


def test_unannotated_formula_fails_parity(spec):
    _slide(spec, "price")["formula"] = "P = Σ C/(1+y)^t"
    res = check_deck.check_html(build_deck.render(spec))
    assert res["parity"]["3_formulas"]["status"] == "fail"


# ---------- order, case, blocks ----------

def test_theory_after_block_exercises_rejected(spec):
    slides = spec["slides"]
    c = slides.pop(next(i for i, s in enumerate(slides) if s["id"] == "curve"))
    slides.insert(next(i for i, s in enumerate(slides) if s["id"] == "ex1") + 1, c)
    with pytest.raises(build_deck.SpecError):
        build_deck.render(spec)


def test_split_block_rejected(spec):
    spec["blocks"].append({"id": "b2", "title": "Other"})
    _slide(spec, "curve")["block"] = "b2"
    with pytest.raises(build_deck.SpecError, match="split"):
        build_deck.render(spec)


def test_case_needs_setup_and_applies(spec):
    bad = copy.deepcopy(spec)
    _slide(bad, "case1")["setup"] = ""
    with pytest.raises(build_deck.SpecError, match="setup"):
        build_deck.render(bad)
    bad = copy.deepcopy(spec)
    _slide(bad, "case1")["applies"] = ["ex1"]
    with pytest.raises(build_deck.SpecError, match="applies"):
        build_deck.render(bad)


# ---------- other subjects: options, guide, labels ----------

@pytest.fixture
def spec_vi():
    with open(SPEC_VI, encoding="utf-8") as f:
        return json.load(f)


def test_no_formula_vietnamese_example_builds_clean(spec_vi):
    doc = build_deck.render(spec_vi)
    res = check_deck.check_html(doc)
    assert res["errors"] == [] and res["warnings"] == []
    assert res["parity"]["2_charts"]["status"] == "n/a"
    assert res["parity"]["3_formulas"]["status"] == "n/a"
    assert all(v["status"] in ("pass", "n/a") for v in res["parity"].values())
    assert 'lang="vi"' in doc and "Luyện tập →" in doc and "Ôn lại →" in doc and "Lời giảng" in doc
    assert "Practice →" not in doc


def test_two_to_five_options_allowed(spec_vi):
    qs = _slide(spec_vi, "ex")["questions"]
    assert {len(q["options"]) for q in qs} == {2, 4}
    res = check_deck.check_html(build_deck.render(spec_vi))
    assert res["metrics"]["mcq_full"] == res["metrics"]["mcq_total"]
    qs[0]["options"] = ["a", "b", "c", "d", "e", "f"]
    with pytest.raises(build_deck.SpecError, match="2 to 5"):
        build_deck.render(spec_vi)


def test_guide_is_optional(spec_vi):
    spec_vi["slides"] = [s for s in spec_vi["slides"] if s["type"] != "guide"]
    doc = build_deck.render(spec_vi)
    res = check_deck.check_html(doc)
    assert res["errors"] == []
    assert "G mở" not in doc  # no guide hint when there is no guide
    assert res["parity"]["5_tools"]["status"] == "pass"  # no formulas, so no guide needed


def test_formula_deck_without_guide_fails_parity(spec):
    spec["slides"] = [s for s in spec["slides"] if s["type"] != "guide"]
    res = check_deck.check_html(build_deck.render(spec))
    assert res["parity"]["5_tools"]["status"] == "fail"


def test_empty_guide_rejected(spec_vi):
    _slide(spec_vi, "guide")["entries"] = []
    with pytest.raises(build_deck.SpecError, match="empty"):
        build_deck.render(spec_vi)


def test_label_override(spec):
    spec["labels"] = {"practice": "Try it"}
    assert "Try it →" in build_deck.render(spec)


def test_number_locale_follows_lang(spec_vi, spec):
    assert 'data-locale="vi-VN"' in build_deck.render(spec_vi)
    assert 'data-locale="en-US"' in build_deck.render(spec)


# ---------- teaching script ----------

def test_teaching_script_export_and_parity(spec, tmp_path):
    out, sc = tmp_path / "d.html", tmp_path / "s.md"
    assert build_deck.main(["build_deck.py", SPEC, str(out), "--script", str(sc)]) == 0
    md = sc.read_text(encoding="utf-8")
    assert md.count("\n## ") == len(spec["slides"])
    assert "Drag the market yield" in md
    _slide(spec, "curve").pop("say")
    res = check_deck.check_html(build_deck.render(spec))
    assert res["parity"]["7_script"]["status"] == "fail"


def test_missing_case_fails_story_parity(spec):
    spec["slides"] = [s for s in spec["slides"] if s["type"] != "case"]
    for s in spec["slides"]:
        if s["type"] == "exercises":
            s["review"] = [r for r in s["review"] if r != "case1"]
        for q in s.get("questions", []):
            if q.get("review") == "case1":
                q["review"] = "curve"
    res = check_deck.check_html(build_deck.render(spec))
    assert res["parity"]["1_story"]["status"] == "fail"
    review = json.load(open(REVIEW, encoding="utf-8"))
    assert not score_deck.score(res, review)["passed"]


# ---------- verify against the source ----------

SOURCE = """Chapter 2. A bond's yield to maturity is the single discount rate that makes the present
value of its cash flows equal to its price. Exam-
ple: a 5% bond priced at 95.79 when yields are 6%. Note that r < 0 is possible."""


def test_verify_source_finds_quotes_and_figures():
    spec = {"slides": [{"id": "a", "type": "concept", "terms": [
        {"term": "YTM", "def": "...", "quote": "the single discount rate that makes the present value of its cash flows equal to its price"}],
        "formula": {"quote": "Example: a 5% bond", "figures": ["95.79", "6%"]}}]}
    res = verify_source.verify(spec, SOURCE)
    assert res["ok"], res
    spec["slides"][0]["formula"]["figures"].append("96.00")
    spec["slides"][0]["terms"].append({"term": "Coupon", "def": "no quote"})
    res = verify_source.verify(spec, SOURCE)
    assert not res["ok"]
    assert [m["text"] for m in res["missing"]] == ["96.00"]
    assert len(res["terms_without_quote"]) == 1


def test_source_check_feeds_accuracy(spec, review):
    res = check_deck.check_html(build_deck.render(spec))
    good = dict(ratio=1.0, terms_without_quote=[], found=1, total=1, missing=[])
    bad = dict(ratio=0.5, terms_without_quote=[], found=1, total=2, missing=[{}])
    assert score_deck.score(res, review, good)["automated"]["accuracy"] == 10
    assert not score_deck.score(res, review, bad)["passed"]


def test_short_evidence_ignored(spec, review):
    review["ease"]["evidence"] = "x"
    out = score_deck.score(check_deck.check_html(build_deck.render(spec)), review)
    assert "ease" in out["ignored_without_evidence"]
