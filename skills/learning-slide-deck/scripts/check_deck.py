"""Structural tests for a built deck, plus the 7-point parity checklist.

Usage: python3 check_deck.py deck.html [--browser] [--json]

Exit code 0 when no errors. --browser (needs Playwright + Chromium; set CHROME_PATH to use
an installed Chrome) also opens every slide, moves every slider and reports JS errors,
charts that draw nothing, and content that overflows its box.

The parity checklist measures what made the reference decks good (see
reference/slide-patterns.md): a running case, interactive charts, annotated formulas,
full exercises with two-way links, the closing tools, theory-before-exercises order and a
teaching script. A point that does not apply (no formulas in the subject) is "n/a".
"""
import json
import re
import sys
from html.parser import HTMLParser

LETTERS = "ABCDE"


class _P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.sections = []
        self.cur = None
        self.mcq = None
        self.in_ctr = False
        self.in_fb = False
        self.style = ""
        self.in_style = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = (a.get("class", "") or "").split()
        if tag == "style":
            self.in_style = True
        if tag == "section" and "slide" in cls:
            self.cur = dict(type=a.get("data-type"), id=a.get("data-id"), title=a.get("data-title"), block=a.get("data-block") or "",
                            ctr=None, gotos=[], chips=[], mcqs=[], charts=[], fcards=[], legacy_formula=0, calcs=0,
                            casebar=False, say=False, sources=0)
            self.sections.append(self.cur)
        if self.cur is None:
            return
        if "data-goto" in a:
            self.cur["gotos"].append(a["data-goto"])
        if "chip" in cls:
            self.cur["chips"].append(" ".join(cls))
        if "ctr" in cls:
            self.in_ctr = True
            self.cur["ctr"] = ""
        if "chart" in cls and tag == "div":
            self.cur["charts"].append(a.get("data-kind"))
        if "fcard" in cls:
            self.cur["fcards"].append(dict(legend=int(a.get("data-legend", 0)), plain=a.get("data-plain") == "1",
                                           example=a.get("data-example") == "1"))
        if "formula" in cls:
            self.cur["legacy_formula"] += 1
        if "calc" in cls:
            self.cur["calcs"] += 1
        if "casebar" in cls:
            self.cur["casebar"] = True
        if tag == "aside" and "say" in cls:
            self.cur["say"] = True
        if "mcq" in cls:
            self.mcq = dict(ans=a.get("data-ans"), opts=[], fb="", src=False)
            self.cur["mcqs"].append(self.mcq)
        if self.mcq is not None and "opt" in cls:
            self.mcq["opts"].append(a.get("data-l"))
        if self.mcq is not None and "fb" in cls:
            self.in_fb = True
        if self.mcq is not None and self.in_fb and "src" in cls:
            self.mcq["src"] = True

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


def _ok_options(q):
    n = len(q["opts"])
    return 2 <= n <= 5 and q["opts"] == list(LETTERS[:n]) and q["ans"] in LETTERS[:n]


def parity(S, m):
    """The 7-point checklist. Each point: dict(status=pass|fail|n/a, detail=...)."""
    P = {}
    types = [s["type"] for s in S]
    theory = [s for s in S if s["type"] in ("concept", "case", "pair")]
    formula_slides = [s for s in S if s["type"] in ("concept", "case", "pair") and (s["fcards"] or s["legacy_formula"])]
    cases = [s for s in S if s["type"] == "case"]
    # 1 running case
    ok = bool(cases) and all(s["casebar"] for s in cases)
    P["1_story"] = dict(status="pass" if ok else "fail",
                        detail=f"{len(cases)} case slide(s) with labelled illustrative numbers" if cases else "no case slide: add a running case that applies the concepts")
    # 2 interactive charts
    if not formula_slides:
        P["2_charts"] = dict(status="n/a", detail="no formula slides")
    else:
        live = [s for s in formula_slides if s["charts"] or s["calcs"]]
        charts = sum(len(s["charts"]) for s in S)
        pairs = sum(1 for s in S if s["type"] in ("case", "pair") and len(s["charts"]) >= 2)
        ok = charts >= 1 and len(live) / len(formula_slides) >= 0.8
        P["2_charts"] = dict(status="pass" if ok else "fail",
                             detail=f"{charts} chart(s), {pairs} A|B pair slide(s); {len(live)}/{len(formula_slides)} formula slides are interactive")
    # 3 annotated formulas
    cards = [f for s in S for f in s["fcards"]]
    legacy = sum(s["legacy_formula"] for s in S if s["type"] != "guide")
    if not cards and not legacy:
        P["3_formulas"] = dict(status="n/a", detail="no formulas")
    else:
        full = [f for f in cards if f["legend"] and f["plain"] and f["example"]]
        ok = legacy == 0 and len(full) == len(cards)
        P["3_formulas"] = dict(status="pass" if ok else "fail",
                               detail=f"{len(full)}/{len(cards)} formula cards with legend, plain words and a worked example; {legacy} unannotated formula(s)")
    # 4 exercises from the source, full options, answer, solution, two-way links
    qs = [q for s in S for q in s["mcqs"]]
    ex_q = [q for s in S if s["type"] == "exercises" for q in s["mcqs"]]
    ok = (m["exercises"] > 0 and m["mcq_total"] == m["mcq_full"] == m["mcq_explained"]
          and m["concept_linked"] == m["concept"] and m["exercises_linked"] == m["exercises"]
          and all(q["src"] for q in ex_q))
    P["4_exercises"] = dict(status="pass" if ok else "fail",
                            detail=f"{m['exercises']} exercise slide(s), {len(qs)} questions, {sum(q['src'] for q in ex_q)}/{len(ex_q)} exercise questions cite the source; "
                                   f"links: {m['concept_linked']}/{m['concept']} practice, {m['exercises_linked']}/{m['exercises']} review")
    # 5 closing tools: mock, guide (when there are formulas), comparison table
    need_guide = bool(formula_slides)
    has = dict(mock=m["mock_questions"] >= 10, guide="guide" in types, summary="summary" in types)
    ok = has["mock"] and has["summary"] and (has["guide"] or not need_guide)
    P["5_tools"] = dict(status="pass" if ok else "fail",
                        detail=f"mock {m['mock_questions']} q, guide {'yes' if has['guide'] else 'no'}{' (needed: deck has formulas)' if need_guide and not has['guide'] else ''}, comparison table {'yes' if has['summary'] else 'no'}")
    # 6 order: blocks contiguous, theory before exercises in each block
    P["6_order"] = dict(status="pass" if not m["order_errors"] else "fail",
                        detail="theory then exercises in every block" if not m["order_errors"] else "; ".join(m["order_errors"]))
    # 7 teaching script
    said = sum(1 for s in S if s["say"])
    P["7_script"] = dict(status="pass" if said == len(S) else "fail", detail=f"{said}/{len(S)} slides have a teaching script")
    return P


def check_html(doc):
    p = _P()
    p.feed(doc)
    S = p.sections
    n = len(S)
    errors, warnings = [], []
    m = dict(slides=n, mcq_total=0, mcq_full=0, mcq_explained=0, concept=0, concept_linked=0,
             exercises=0, exercises_linked=0, mock_questions=0, gotos=0, gotos_ok=0,
             counters_ok=0, summary_before_exercises=False, guide_last=True, min_font_px=None,
             hero_first=False, order_errors=[], charts=0)
    if n == 0:
        return dict(errors=["no slides found"], warnings=[], metrics=m, parity={})
    types = [s["type"] for s in S]
    m["hero_first"] = types[0] == "hero"
    m["guide_last"] = "guide" not in types or types[-1] == "guide"
    if not m["hero_first"]:
        errors.append("first slide is not the hero slide")
    if not m["guide_last"]:
        errors.append("the guide slide is not the last slide")
    if "mock" not in types:
        warnings.append("no mock check slide")
    if "exercises" in types:
        first_ex = types.index("exercises")
        m["summary_before_exercises"] = "summary" in types[:first_ex]
        if not m["summary_before_exercises"]:
            warnings.append("no summary slide before the first exercise slide")
    else:
        m["summary_before_exercises"] = "summary" in types
    titles = [s["title"] for s in S]
    dup = {t for t in titles if titles.count(t) > 1}
    if dup:
        errors.append(f"duplicate slide titles: {sorted(dup)}")
    # order across blocks
    seen, last = [], None
    for s in S:
        b = s["block"]
        if not b or s["type"] in ("hero", "mock", "guide"):
            continue
        if b != last and b in seen:
            m["order_errors"].append(f"block '{b}' is split")
        if b != last:
            seen.append(b)
        last = b
    for b in seen:
        mem = [s for s in S if s["block"] == b]
        fe = next((i for i, s in enumerate(mem) if s["type"] == "exercises"), None)
        if fe is not None and any(s["type"] in ("concept", "case", "pair") for s in mem[fe:]):
            m["order_errors"].append(f"block '{b}': theory after its exercises")
    errors += m["order_errors"]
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
        m["charts"] += len(s["charts"])
        if s["type"] in ("concept", "case", "pair"):
            m["concept"] += 1
            if any("chip" in c and "rvw" not in c for c in s["chips"]):
                m["concept_linked"] += 1
            elif "exercises" in types:
                warnings.append(f"slide {i} ({s['title']}): no Practice link")
        if s["type"] == "exercises":
            m["exercises"] += 1
            if any("rvw" in c for c in s["chips"]):
                m["exercises_linked"] += 1
            else:
                errors.append(f"slide {i} ({s['title']}): no Review link")
        if s["type"] == "mock":
            m["mock_questions"] += len(s["mcqs"])
        for k, q in enumerate(s["mcqs"], 1):
            m["mcq_total"] += 1
            if _ok_options(q):
                m["mcq_full"] += 1
            else:
                errors.append(f"slide {i} Q{k}: options {q['opts']} / answer {q['ans']} (need 2-5 options A.. and an answer among them)")
            if len(q["fb"].strip()) > 12:
                m["mcq_explained"] += 1
            else:
                errors.append(f"slide {i} Q{k}: missing explanation")
    if m["mock_questions"] and m["mock_questions"] < 10:
        warnings.append(f"mock check has {m['mock_questions']} questions (10 or more recommended)")
    sizes = [float(x) for x in re.findall(r"font(?:-size)?:[^;}]*?(\d+(?:\.\d+)?)px", p.style)]
    svg_sizes = [float(x) for x in re.findall(r'font-size="(\d+(?:\.\d+)?)"', doc)]
    if sizes:
        m["min_font_px"] = min(sizes)
        if m["min_font_px"] < 13:
            errors.append(f"CSS uses a font size of {m['min_font_px']}px (minimum 13px)")
    if svg_sizes and min(svg_sizes) < 12:
        errors.append(f"a chart label uses {min(svg_sizes)}px (minimum 12px)")
    if re.search(r'<(script|link)[^>]+(src|href)="https?://', doc):
        warnings.append("the deck loads external resources; it will not work offline")
    par = parity(S, m)
    for k, v in par.items():
        if v["status"] == "fail":
            warnings.append(f"parity {k}: {v['detail']}")
    return dict(errors=errors, warnings=warnings, metrics=m, parity=par)


def check_browser(path):
    """Open every slide in Chromium, move every slider; return JS errors, overflow, empty charts."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None
    import os
    errs, over, empty = [], [], []
    with sync_playwright() as pw:
        exe = os.environ.get("CHROME_PATH")
        b = pw.chromium.launch(executable_path=exe) if exe else pw.chromium.launch()
        pg = b.new_page(viewport={"width": 1300, "height": 800}, reduced_motion="reduce")
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda msg: errs.append(msg.text) if msg.type == "error" else None)
        pg.goto("file://" + os.path.abspath(path))
        n = pg.evaluate("document.querySelectorAll('section.slide').length")
        for i in range(n):
            pg.evaluate(f"goToSlide({i})")
            pg.wait_for_timeout(120)
            bad = pg.evaluate("""() => {const s=document.querySelector('section.slide.on');const r=s.getBoundingClientRect();const out=[];
              s.querySelectorAll('*').forEach(e=>{if(e.closest('.say'))return;const q=e.getBoundingClientRect();if(q.width&&q.height&&(q.bottom>r.bottom+1||q.right>r.right+1)){
              let p=e.parentElement,clipped=false;while(p&&p!==s){const cs=getComputedStyle(p);if(/auto|scroll|hidden/.test(cs.overflowY)&&p!==s){clipped=true;break}if(p.tagName==='svg'){clipped=true;break}p=p.parentElement}
              if(!clipped)out.push(e.tagName)}});return out.length}""")
            if bad:
                over.append(i + 1)
            emp = pg.evaluate("""() => {const s=document.querySelector('section.slide.on');let k=0;
              s.querySelectorAll('.chart').forEach(c=>{const ins=[...c.querySelectorAll('input[type=range]')];
                ins.forEach(x=>{const lo=+x.min,hi=+x.max;x.value=lo+(hi-lo)*0.7;x.dispatchEvent(new Event('input',{bubbles:true}))});
                c.querySelectorAll('.pre button').forEach(b=>b.click());
                if(!c.querySelector('svg path,svg rect'))k++;});return k}""")
            if emp:
                empty.append(i + 1)
        pg.evaluate("document.querySelectorAll('.mcq .opt').forEach((o,i)=>{if(i%3===0)o.click()})")
        b.close()
    return dict(js_errors=errs, overflow_slides=over, empty_chart_slides=empty)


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
            res["errors"] += [f"slide {i}: a chart draws nothing" for i in br["empty_chart_slides"]]
    if "--json" in argv:
        print(json.dumps(res, indent=1, ensure_ascii=False))
    else:
        for e in res["errors"]:
            print("ERROR  ", e)
        for w in res["warnings"]:
            print("WARNING", w)
        mm = res["metrics"]
        print("Parity checklist (reference decks):")
        for k, v in res["parity"].items():
            print(f"  {v['status']:5} {k:13} {v['detail']}")
        print(f"{mm['slides']} slides, {mm['charts']} chart(s), {mm['mcq_full']}/{mm['mcq_total']} questions with full options, "
              f"{mm['gotos_ok']}/{mm['gotos']} links valid, {len(res['errors'])} error(s), {len(res['warnings'])} warning(s)")
    return 1 if res["errors"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
