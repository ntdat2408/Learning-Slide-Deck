"""Structural tests for a built deck.

Usage: python3 check_deck.py deck.html [--browser] [--json]

Exit code 0 when no errors. --browser (needs Playwright + Chromium) also opens every
slide and reports JS errors and content that overflows its box.
"""
import json
import re
import sys
from html.parser import HTMLParser


class _P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.sections = []      # dicts
        self.stack = []         # open tags
        self.cur = None
        self.mcq = None
        self.in_ctr = False
        self.in_fb = False
        self.style = ""
        self.in_style = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = a.get("class", "") or ""
        if tag == "style":
            self.in_style = True
        if tag == "section" and "slide" in cls.split():
            self.cur = dict(type=a.get("data-type"), id=a.get("data-id"), title=a.get("data-title"),
                            ctr=None, gotos=[], chips=[], mcqs=[], depth=0)
            self.sections.append(self.cur)
        if self.cur is None:
            return
        if tag not in ("br", "img", "input", "meta", "hr"):
            self.cur["depth"] += 1
        if "data-goto" in a:
            self.cur["gotos"].append(a["data-goto"])
        if "chip" in cls.split():
            self.cur["chips"].append(cls)
        if "ctr" in cls.split():
            self.in_ctr = True
            self.cur["ctr"] = ""
        if "mcq" in cls.split():
            self.mcq = dict(ans=a.get("data-ans"), opts=[], fb="")
            self.cur["mcqs"].append(self.mcq)
        if self.mcq is not None and "opt" in cls.split():
            self.mcq["opts"].append(a.get("data-l"))
        if self.mcq is not None and "fb" in cls.split():
            self.in_fb = True

    def handle_endtag(self, tag):
        if tag == "style":
            self.in_style = False
        if self.cur is None:
            return
        if tag == "span":
            self.in_ctr = False
        if tag == "div" and self.in_fb:
            self.in_fb = False
        if tag == "section":
            self.cur = None
            self.mcq = None

    def handle_data(self, data):
        if self.in_style:
            self.style += data
        if self.cur is None:
            return
        if self.in_ctr:
            self.cur["ctr"] += data
        if self.in_fb and self.mcq is not None:
            self.mcq["fb"] += data


def check_html(doc):
    p = _P()
    p.feed(doc)
    S = p.sections
    n = len(S)
    errors, warnings = [], []
    m = dict(slides=n, mcq_total=0, mcq_full=0, mcq_explained=0, concept=0, concept_linked=0,
             exercises=0, exercises_linked=0, mock_questions=0, gotos=0, gotos_ok=0,
             counters_ok=0, summary_before_exercises=False, guide_last=False, min_font_px=None,
             hero_first=False)
    if n == 0:
        return dict(errors=["no slides found"], warnings=[], metrics=m)
    types = [s["type"] for s in S]
    m["hero_first"] = types[0] == "hero"
    m["guide_last"] = types[-1] == "guide"
    if not m["hero_first"]:
        errors.append("first slide is not the hero slide")
    if not m["guide_last"]:
        errors.append("the Formula Guide is not the last slide")
    if "mock" not in types:
        errors.append("no mock check slide")
    if "exercises" in types:
        first_ex = types.index("exercises")
        m["summary_before_exercises"] = "summary" in types[:first_ex]
        if not m["summary_before_exercises"]:
            warnings.append("no summary slide before the first exercise slide")
    titles = [s["title"] for s in S]
    dup = {t for t in titles if titles.count(t) > 1}
    if dup:
        errors.append(f"duplicate slide titles: {sorted(dup)}")
    for i, s in enumerate(S, 1):
        exp = f"{i:02d} / {n}"
        if (s["ctr"] or "").strip() == exp:
            m["counters_ok"] += 1
        else:
            errors.append(f"slide {i}: counter shows '{(s['ctr'] or '').strip()}', expected '{exp}'")
        for g in s["gotos"]:
            m["gotos"] += 1
            if g.isdigit() and 0 <= int(g) < n:
                m["gotos_ok"] += 1
            else:
                errors.append(f"slide {i}: link to slide index {g} is out of range")
        if s["type"] == "concept":
            m["concept"] += 1
            if any("chip" in c and "rv" not in c for c in s["chips"]):
                m["concept_linked"] += 1
            else:
                errors.append(f"slide {i} ({s['title']}): no Practice link")
        if s["type"] == "exercises":
            m["exercises"] += 1
            if any("rv" in c for c in s["chips"]):
                m["exercises_linked"] += 1
            else:
                errors.append(f"slide {i} ({s['title']}): no Review link")
        if s["type"] == "mock":
            m["mock_questions"] += len(s["mcqs"])
        for k, q in enumerate(s["mcqs"], 1):
            m["mcq_total"] += 1
            if q["opts"] == ["A", "B", "C"] and q["ans"] in ("A", "B", "C"):
                m["mcq_full"] += 1
            else:
                errors.append(f"slide {i} Q{k}: options {q['opts']} / answer {q['ans']} (need A, B, C)")
            if len(q["fb"].strip()) > 12:
                m["mcq_explained"] += 1
            else:
                errors.append(f"slide {i} Q{k}: missing explanation")
    if m["mock_questions"] and m["mock_questions"] < 10:
        warnings.append(f"mock check has {m['mock_questions']} questions (10 or more recommended)")
    sizes = [float(x) for x in re.findall(r"font(?:-size)?:[^;}]*?(\d+(?:\.\d+)?)px", p.style)]
    if sizes:
        m["min_font_px"] = min(sizes)
        if m["min_font_px"] < 13:
            errors.append(f"CSS uses a font size of {m['min_font_px']}px (minimum 13px)")
    if re.search(r'<(script|link)[^>]+(src|href)="https?://', doc):
        warnings.append("the deck loads external resources; it will not work offline")
    return dict(errors=errors, warnings=warnings, metrics=m)


def check_browser(path):
    """Open every slide in Chromium; return (errors, metrics)."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None
    import os
    errs, over = [], []
    with sync_playwright() as pw:
        exe = os.environ.get("CHROME_PATH")
        b = pw.chromium.launch(executable_path=exe) if exe else pw.chromium.launch()
        pg = b.new_page(viewport={"width": 1300, "height": 760}, reduced_motion="reduce")  # measure settled layout, not mid-animation
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto("file://" + os.path.abspath(path))
        n = pg.evaluate("document.querySelectorAll('section.slide').length")
        for i in range(n):
            pg.evaluate(f"goToSlide({i})")
            pg.wait_for_timeout(150)
            bad = pg.evaluate("""() => {const s=document.querySelector('section.slide.on');const r=s.getBoundingClientRect();const out=[];
              s.querySelectorAll('*').forEach(e=>{const q=e.getBoundingClientRect();if(q.width&&q.height&&(q.bottom>r.bottom+1||q.right>r.right+1)){
              let p=e.parentElement,clipped=false;while(p&&p!==s){const cs=getComputedStyle(p);if(/auto|scroll|hidden/.test(cs.overflowY)&&p!==s){clipped=true;break}p=p.parentElement}
              if(!clipped)out.push(e.tagName)}});return out.length}""")
            if bad:
                over.append(i + 1)
        # exercise one quiz click on each quiz slide
        pg.evaluate("document.querySelectorAll('.mcq .opt').forEach((o,i)=>{if(i%3===0)o.click()})")
        b.close()
    return dict(js_errors=errs, overflow_slides=over)


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    path = argv[1]
    res = check_html(open(path, encoding="utf-8").read())
    if "--browser" in argv:
        br = check_browser(path)
        if br is None:
            res["warnings"].append("--browser skipped: Playwright is not installed")
        else:
            res["metrics"].update(js_errors=len(br["js_errors"]), overflow_slides=br["overflow_slides"])
            res["errors"] += [f"JS error: {e}" for e in br["js_errors"]]
            res["errors"] += [f"slide {i}: content overflows the slide" for i in br["overflow_slides"]]
    if "--json" in argv:
        print(json.dumps(res, indent=1))
    else:
        for e in res["errors"]:
            print("ERROR  ", e)
        for w in res["warnings"]:
            print("WARNING", w)
        mm = res["metrics"]
        print(f"{mm['slides']} slides, {mm['mcq_full']}/{mm['mcq_total']} questions with full options, "
              f"{mm['gotos_ok']}/{mm['gotos']} links valid, {len(res['errors'])} error(s), {len(res['warnings'])} warning(s)")
    return 1 if res["errors"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
