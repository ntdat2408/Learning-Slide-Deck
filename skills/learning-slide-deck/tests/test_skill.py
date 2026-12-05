"""Tests for the learning-slide-deck skill: build, check, score.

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

SPEC = os.path.join(ROOT, "examples", "sample_spec.json")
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
    _slide(spec, "ex1")["questions"][0]["options"].pop()
    with pytest.raises(build_deck.SpecError, match="option"):
        build_deck.render(spec)


def test_answer_outside_options_rejected(spec):
    _slide(spec, "ex1")["questions"][0]["answer"] = "D"
    with pytest.raises(build_deck.SpecError):
        build_deck.render(spec)


def test_missing_explanation_rejected(spec):
    _slide(spec, "ex1")["questions"][0]["explain"] = ""
    with pytest.raises(build_deck.SpecError):
        build_deck.render(spec)


def test_bad_practice_reference_rejected(spec):
    _slide(spec, "fv")["practice"] = "nope"
    with pytest.raises(build_deck.SpecError, match="practice"):
        build_deck.render(spec)


def test_bad_mock_review_reference_rejected(spec):
    _slide(spec, "mock")["questions"][0]["review"] = "nope"
    with pytest.raises(build_deck.SpecError, match="review"):
        build_deck.render(spec)


def test_duplicate_id_rejected(spec):
    _slide(spec, "pv")["id"] = "fv"
    with pytest.raises(build_deck.SpecError):
        build_deck.render(spec)


def test_failed_numeric_check_rejected(spec):
    spec["checks"][0]["expect"] = 1234.0
    with pytest.raises(build_deck.SpecError, match="FV example"):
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
    spec["slides"].append(spec["slides"].pop(0))
    with pytest.raises(build_deck.SpecError):
        build_deck.render(spec)


def test_links_follow_slide_ids_after_insert(spec):
    """Adding a slide must renumber every cross-link (the bug this builder exists to prevent)."""
    extra = copy.deepcopy(_slide(spec, "pv"))
    extra.update(id="pv2", title="Present value, second look")
    spec["slides"].insert(3, extra)
    res = check_deck.check_html(build_deck.render(spec))
    assert res["errors"] == []
    assert res["metrics"]["slides"] == 9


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
    _slide(spec, "fv")["calc"][field] = value
    with pytest.raises(build_deck.SpecError, match="calculator"):
        build_deck.render(spec)


def test_calculator_input_name_and_value_are_checked(spec):
    bad = copy.deepcopy(spec)
    _slide(bad, "fv")["calc"]["inputs"][0]["name"] = 'pv" onfocus="alert(1)'
    with pytest.raises(build_deck.SpecError, match="identifier"):
        build_deck.render(bad)
    bad = copy.deepcopy(spec)
    _slide(bad, "fv")["calc"]["inputs"][0]["value"] = '1" onfocus="alert(1)'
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
