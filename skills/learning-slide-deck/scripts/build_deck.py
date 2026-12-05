"""Build a single-file interactive study deck from a JSON spec.

Usage: python3 build_deck.py spec.json out.html

Slides refer to each other by id; the builder turns ids into slide numbers, so links,
counters, roadmap buttons and the Formula Guide stay correct when slides move.
The build stops on a broken reference, a bad answer key or a failed numeric check.

Security: text fields in the spec (title, body, stem, options, explain, formula...) are
inserted as HTML on purpose, so a spec is trusted input, like source code. Only build
specs you wrote or have read. Numeric checks and calculator expressions are restricted to
arithmetic, so they cannot run code.
"""
import ast
import html
import json
import math
import operator
import re
import sys

TYPES = {"hero", "concept", "summary", "exercises", "mock", "guide"}


class SpecError(ValueError):
    pass


# ---------------------------------------------------------------- validation
_BINOPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
           ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod}
_UNOPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_FUNCS = {"abs": abs, "max": max, "min": min}
_MATH = {k: getattr(math, k) for k in ("sqrt", "exp", "log", "log10", "pow", "floor", "ceil", "e", "pi")}


def safe_eval(expr):
    """Evaluate arithmetic only: numbers, + - * / ** %, abs/max/min and math.<fn>.
    No names, attributes or calls beyond that list, so a spec cannot run code."""
    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _BINOPS:
            l, r = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and abs(r) > 1000:
                raise ValueError("exponent too large")
            return _BINOPS[type(n.op)](l, r)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _UNOPS:
            return _UNOPS[type(n.op)](ev(n.operand))
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "math" and n.attr in _MATH:
            return _MATH[n.attr]
        if isinstance(n, ast.Call) and not n.keywords:
            f = n.func
            if isinstance(f, ast.Name) and f.id in _FUNCS:
                fn = _FUNCS[f.id]
            elif isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "math" and f.attr in _MATH:
                fn = _MATH[f.attr]
            else:
                raise ValueError("function not allowed")
            return fn(*[ev(a) for a in n.args])
        raise ValueError(f"not allowed: {type(n).__name__}")
    return ev(ast.parse(str(expr), mode="eval"))


_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_JS_TOKEN = re.compile(r"\s*(Math\.[a-z0-9]+|[A-Za-z_][A-Za-z0-9_]*|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|\*\*|[-+*/%(),.])")
_JS_MATH = {"Math.pow", "Math.sqrt", "Math.exp", "Math.log", "Math.log10", "Math.abs", "Math.max",
            "Math.min", "Math.round", "Math.floor", "Math.ceil", "Math.E", "Math.PI"}


def _check_calc(c, where):
    """A calculator's expr runs in the browser, so allow only arithmetic on its own inputs."""
    names = [str(i.get("name", "")) for i in c.get("inputs", [])]
    for nm in names:
        if not _IDENT.match(nm) or nm.startswith("Math"):
            raise SpecError(f"{where}: calculator input name '{nm}' must be a plain identifier")
    for i in c["inputs"]:
        try:
            float(i.get("value"))
        except (TypeError, ValueError):
            raise SpecError(f"{where}: calculator input '{i.get('name')}' needs a numeric value")
    expr, k = str(c.get("expr", "")), 0
    while k < len(expr.rstrip()):
        m = _JS_TOKEN.match(expr, k)
        if not m:
            raise SpecError(f"{where}: calculator expr has a character that is not allowed at position {k}")
        tok = m.group(1)
        if tok.startswith("Math.") and tok not in _JS_MATH:
            raise SpecError(f"{where}: calculator expr uses {tok}, which is not allowed")
        if _IDENT.match(tok) and not tok.startswith("Math") and tok not in names:
            raise SpecError(f"{where}: calculator expr uses '{tok}', which is not one of its inputs")
        k = m.end()
    if not isinstance(c.get("dp", 2), int):
        raise SpecError(f"{where}: calculator dp must be an integer")


def _num_check(chk):
    """Recompute one number shown on a slide. expr: arithmetic in Python syntax with math.<fn>."""
    try:
        got = safe_eval(chk["expr"])
    except Exception as e:  # noqa: BLE001
        raise SpecError(f"check '{chk.get('label', chk['expr'])}': cannot evaluate ({e})")
    tol = chk.get("tol", 0.005)
    if abs(got - chk["expect"]) > tol:
        raise SpecError(f"check '{chk.get('label', chk['expr'])}': expected {chk['expect']}, got {got:.6f}")
    return got


def _check_question(q, where, ids, need_review):
    opts = q.get("options", [])
    if len(opts) != 3 or not all(str(o).strip() for o in opts):
        raise SpecError(f"{where}: a question needs exactly three non-empty options")
    if q.get("answer") not in ("A", "B", "C"):
        raise SpecError(f"{where}: answer must be A, B or C")
    if not str(q.get("explain", "")).strip():
        raise SpecError(f"{where}: missing explanation")
    if not str(q.get("stem", "")).strip():
        raise SpecError(f"{where}: missing stem")
    if need_review and q.get("review") not in ids:
        raise SpecError(f"{where}: review '{q.get('review')}' is not a slide id")


def validate(spec):
    slides = spec.get("slides", [])
    if not slides:
        raise SpecError("no slides")
    ids = [s.get("id") for s in slides]
    if any(not i for i in ids) or len(set(ids)) != len(ids):
        raise SpecError("every slide needs a unique id")
    types = [s.get("type") for s in slides]
    bad = [t for t in types if t not in TYPES]
    if bad:
        raise SpecError(f"unknown slide type(s): {bad}")
    if types[0] != "hero" or types[-1] != "guide":
        raise SpecError("first slide must be 'hero' and last slide must be 'guide'")
    by_id = {s["id"]: s for s in slides}
    for s in slides:
        t, sid = s["type"], s["id"]
        if s.get("calc"):
            _check_calc(s["calc"], sid)
        if t == "concept":
            p = s.get("practice")
            if p not in by_id or by_id[p]["type"] != "exercises":
                raise SpecError(f"{sid}: 'practice' must name an exercises slide")
        if t == "exercises":
            rv = s.get("review", [])
            if not rv or any(r not in by_id or by_id[r]["type"] != "concept" for r in rv):
                raise SpecError(f"{sid}: 'review' must list concept slide ids")
            for k, q in enumerate(s.get("questions", []), 1):
                _check_question(q, f"{sid} Q{k}", by_id, False)
            if not s.get("questions"):
                raise SpecError(f"{sid}: no questions")
        if t == "mock":
            if not s.get("questions"):
                raise SpecError(f"{sid}: no questions")
            for k, q in enumerate(s["questions"], 1):
                _check_question(q, f"{sid} Q{k}", by_id, True)
        if t == "guide":
            for f in s.get("formulas", []):
                if f.get("slide") not in by_id:
                    raise SpecError(f"guide formula '{f.get('name')}': slide '{f.get('slide')}' is not a slide id")
    # order: every exercise slide comes after the concept slides it reviews
    pos = {sid: i for i, sid in enumerate(ids)}
    for s in slides:
        if s["type"] == "exercises":
            for r in s["review"]:
                if pos[r] > pos[s["id"]]:
                    raise SpecError(f"{s['id']}: reviews '{r}', which comes later in the deck")
    for chk in spec.get("checks", []):
        _num_check(chk)
    return pos


# ---------------------------------------------------------------- rendering
CSS = """
:root{--ease:cubic-bezier(.22,1,.36,1);--ease-io:cubic-bezier(.65,0,.35,1);--d-fast:160ms;--d-base:320ms;--d-slide:450ms;--d-enter:480ms;--st0:60ms;--st:80ms;--sx:24px;--sy:12px}
*{box-sizing:border-box}body{margin:0;background:#071E17;overflow:hidden;font-family:system-ui,-apple-system,"Segoe UI",sans-serif;color:#10201C}
#deck{position:absolute;left:50%;top:50%;width:1280px;height:720px}
section{position:absolute;inset:0;display:flex;width:1280px;height:720px;padding:28px 40px 22px;background:#F5F7F6;border-radius:16px;overflow:hidden;flex-direction:column;
opacity:0;visibility:hidden;transform:translateX(var(--sx));transition:opacity var(--d-slide) var(--ease),transform var(--d-slide) var(--ease),visibility 0s linear var(--d-slide)}
section.past{transform:translateX(calc(-1 * var(--sx)))}
section.on{opacity:1;visibility:visible;transform:none;transition:opacity var(--d-slide) var(--ease),transform var(--d-slide) var(--ease),visibility 0s}
.hd{display:flex;justify-content:space-between;align-items:flex-start;border-bottom:1px solid #d7e0dc;padding-bottom:8px;margin-bottom:12px}
.kick{font-size:13px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:#00704A}
h1{font-size:46px;color:#0B3B2E;margin:20px 0 8px}h2{font-size:28px;color:#0B3B2E;margin:2px 0 0}
.chips{display:flex;gap:6px;align-items:center;flex-shrink:0}
.chip{font-size:13px;font-weight:700;padding:4px 10px;border-radius:999px;border:1px solid #9fd3bd;background:#e9f6f0;color:#00704A;cursor:pointer}
.chip.rv{border-color:#a9c2e6;background:#eaf1fb;color:#1B365D}
.ctr{font:700 14px ui-monospace,monospace;background:#0B3B2E;color:#E2B65C;padding:4px 12px;border-radius:999px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:14px;flex:1;min-height:0}
.card{background:#fff;border:1px solid #dde5e2;border-radius:12px;padding:12px 16px;overflow:auto;min-height:0}
.card h3{margin:0 0 6px;font-size:14px;text-transform:uppercase;letter-spacing:.05em;color:#0B3B2E}
p,li,td,th,label,.q{font-size:15px;line-height:1.5}
.terms{background:#fff7e6;border:1px solid #f0d9a6}
.formula{font:700 17px ui-monospace,monospace;background:#eef4f1;border-radius:8px;padding:8px 12px;margin:6px 0}
.plain{background:#e9f6f0;border-radius:8px;padding:6px 10px}
.trap{color:#b91c1c;font-weight:700;font-size:14px;margin-top:8px}
table{border-collapse:collapse;width:100%}th{background:#0B3B2E;color:#fff;text-align:left;padding:6px 8px}td{border-bottom:1px solid #e3e9e6;padding:6px 8px;vertical-align:top}
td:first-child{font-weight:700}
.qs{display:grid;grid-template-columns:1fr 1fr;gap:10px;overflow:auto;flex:1;min-height:0;padding-right:4px}
.mcq{background:#fff;border:1px solid #dde5e2;border-radius:10px;padding:8px 12px}
.opts{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-top:6px}
.opt{font-size:14px;text-align:left;padding:5px 8px;border:1px solid #d5dfdb;border-radius:7px;background:#fff;cursor:pointer}
.opt.ok{background:#00704A;color:#fff}.opt.no{background:#dc2626;color:#fff}
.fb{display:none;font-size:14px;margin-top:6px;color:#334155}.mcq.done .fb{display:block}
.src{font-size:13px;color:#64748b}
.calc input{width:110px;font-size:15px;padding:3px 6px;margin:0 10px 6px 4px}.calc .out{font:700 18px ui-monospace,monospace;color:#00704A}
.road{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}.road button{font-size:14px;padding:6px 12px;border-radius:10px;border:1px solid #cbd8d3;background:#fff;cursor:pointer}
.gtabs{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px}.gtabs button{font-size:13px;padding:4px 10px;border-radius:8px;border:1px solid #cbd8d3;background:#fff;cursor:pointer}.gtabs button.on{background:#0B3B2E;color:#E2B65C}
.gf{display:none}.gf.on{display:block}
nav{position:fixed;bottom:10px;right:14px;display:flex;gap:6px;align-items:center}nav button{font-size:14px;padding:6px 14px;cursor:pointer}#pos{color:#fff;font:700 14px ui-monospace,monospace}
/* motion system: see reference/motion-system.md */
.rv{opacity:0;transform:translateY(var(--sy));transition:opacity var(--d-enter) var(--ease),transform var(--d-enter) var(--ease)}
section.on .rv{opacity:1;transform:none;transition-delay:calc(var(--st0) + var(--i,0) * var(--st))}
#deck.jump section,#deck.jump .rv{transition-duration:0s!important;transition-delay:0s!important}
@keyframes fbin{from{opacity:0;transform:translateY(-4px)}to{opacity:1;transform:none}}
.mcq.done .fb,.gf.on{animation:fbin var(--d-base) var(--ease) both}
button{transition:transform var(--d-fast) var(--ease),background-color var(--d-fast) var(--ease)}button:active{transform:scale(.97)}
button:focus-visible,input:focus-visible{outline:2px solid #C89B3C;outline-offset:2px}
.card,.qs{scrollbar-width:thin}.more{-webkit-mask-image:linear-gradient(#000 calc(100% - 32px),transparent);mask-image:linear-gradient(#000 calc(100% - 32px),transparent)}
#bk{position:fixed;inset:0;background:#000;opacity:0;pointer-events:none;transition:opacity var(--d-base) var(--ease-io);z-index:9}#bk.on{opacity:1;pointer-events:auto}
@media (prefers-reduced-motion:reduce){section,section.past,.rv{transform:none!important}section,.rv{transition-duration:120ms!important;transition-delay:0s!important}.mcq.done .fb,.gf.on{animation:none}button:active{transform:none}}
"""

JS = r"""
const S=[...document.querySelectorAll('section.slide')],$=i=>document.getElementById(i);let cur=0;
S.forEach(s=>{const u=[];[...s.children].forEach(c=>{if(c.classList.contains('grid2'))u.push(...c.children);else u.push(c)});u.forEach((e,k)=>{e.classList.add('rv');e.style.setProperty('--i',Math.min(k,6))})});
function more(){S[cur].querySelectorAll('.card,.qs').forEach(p=>p.classList.toggle('more',p.scrollHeight-p.clientHeight-p.scrollTop>6))}
function goToSlide(i){if(i<0||i>=S.length)return;const D=$('deck'),jump=Math.abs(i-cur)>1;if(jump)D.classList.add('jump');cur=i;
S.forEach((s,k)=>{s.classList.toggle('on',k===cur);s.classList.toggle('past',k<cur);s.inert=k!==cur});$('pos').textContent=(cur+1)+' / '+S.length;more();
if(jump){void D.offsetWidth;requestAnimationFrame(()=>requestAnimationFrame(()=>D.classList.remove('jump')))}}
const bk=document.createElement('div');bk.id='bk';document.body.appendChild(bk);bk.onclick=()=>bk.classList.remove('on');
addEventListener('scroll',more,true);
function fit(){$('deck').style.transform='translate(-50%,-50%) scale('+Math.min(innerWidth/1300,innerHeight/760)+')'}
document.addEventListener('click',e=>{const g=e.target.closest('[data-goto]');if(g){goToSlide(+g.dataset.goto)}});
addEventListener('keydown',e=>{const t=e.target.tagName;if(/INPUT|TEXTAREA|SELECT/.test(t))return;if(t==='BUTTON'&&(e.key===' '||e.key==='Enter'))return;
if(bk.classList.contains('on')&&!/^[bB.]$/.test(e.key)){e.preventDefault();bk.classList.remove('on');return}
const k=e.key;if(k==='ArrowRight'||k==='PageDown'||k===' '){e.preventDefault();goToSlide(cur+1)}else if(k==='ArrowLeft'||k==='PageUp'){e.preventDefault();goToSlide(cur-1)}
else if(k==='Home')goToSlide(0);else if(k==='End')goToSlide(S.length-1);else if(k==='g'||k==='G')goToSlide(S.length-1);else if(/^[bB.]$/.test(k))bk.classList.toggle('on')});
function pick(b){const q=b.closest('.mcq');if(q.classList.contains('done'))return;q.classList.add('done');const ok=b.dataset.l===q.dataset.ans;
b.classList.add(ok?'ok':'no');if(!ok)q.querySelector('[data-l="'+q.dataset.ans+'"]').classList.add('ok');q.dataset.ok=ok?'1':'0';
const s=q.closest('section'),sc=s.querySelector('.score');if(sc)sc.textContent=s.querySelectorAll('.mcq[data-ok="1"]').length}
function resetQ(b){const s=b.closest('section');s.querySelectorAll('.mcq').forEach(q=>{q.classList.remove('done');delete q.dataset.ok;q.querySelectorAll('.opt').forEach(o=>o.classList.remove('ok','no'))});const sc=s.querySelector('.score');if(sc)sc.textContent='0'}
function calc(c){const v={};c.querySelectorAll('input').forEach(i=>v[i.name]=parseFloat(i.value));let r;try{r=Function(...Object.keys(v),'return ('+c.dataset.expr+')')(...Object.values(v))}catch(e){r=NaN}
c.querySelector('.out').textContent=isFinite(r)?r.toLocaleString('en-US',{maximumFractionDigits:+c.dataset.dp}):'—'}
document.querySelectorAll('.calc').forEach(c=>{c.addEventListener('input',()=>calc(c));calc(c)});
function gsel(b){const s=b.closest('section');s.querySelectorAll('.gtabs button').forEach(x=>x.classList.toggle('on',x===b));s.querySelectorAll('.gf').forEach((f,k)=>f.classList.toggle('on',k===+b.dataset.k))}
addEventListener('resize',fit);fit();goToSlide(0);
"""

E = html.escape


def _header(s, n, total, pos):
    chips = ""
    if s["type"] == "concept":
        p = pos[s["practice"]]
        chips += f'<button class="chip" data-goto="{p}">Practice → {p + 1}</button>'
    if s["type"] == "exercises":
        for r in s["review"]:
            chips += f'<button class="chip rv" data-goto="{pos[r]}">Review → {pos[r] + 1}</button>'
    if s["type"] == "mock":
        chips += ('<span class="q"><b>Score: <span class="score">0</span> / '
                  f'{len(s["questions"])}</b></span><button class="chip rv" onclick="resetQ(this)">Reset</button>')
    return (f'<div class="hd"><div><div class="kick">{s.get("kicker", "")}</div><h2>{s["title"]}</h2></div>'
            f'<div class="chips">{chips}<span class="ctr">{n:02d} / {total}</span></div></div>')


def _mcq(q, k, pos, with_review):
    opts = "".join(f'<button class="opt" data-l="{L}" onclick="pick(this)"><b>{L}.</b> {o}</button>'
                   for L, o in zip("ABC", q["options"]))
    link = ""
    if with_review and q.get("review"):
        r = pos[q["review"]]
        link = f' <button class="chip rv" data-goto="{r}">Review → {r + 1}</button>'
    src = f' <span class="src">({E(q["source"])})</span>' if q.get("source") else ""
    return (f'<div class="mcq" data-ans="{q["answer"]}"><div class="q"><b>Q{k}.</b> {q["stem"]}</div>'
            f'<div class="opts">{opts}</div><div class="fb"><b>Answer {q["answer"]}.</b> {q["explain"]}{src}{link}</div></div>')


def _calc(c):
    inputs = "".join(f'<label>{E(i["label"])}<input type="number" step="any" name="{E(i["name"])}" value="{E(str(i["value"]))}"></label>'
                     for i in c["inputs"])
    return (f'<div class="calc" data-expr="{E(c["expr"])}" data-dp="{int(c.get("dp", 2))}">{inputs}'
            f'<div>{E(c["output"])}: <span class="out"></span></div></div>')


def render(spec):
    pos = validate(spec)
    slides = spec["slides"]
    total = len(slides)
    out = []
    for n, s in enumerate(slides, 1):
        t = s["type"]
        if t == "hero":
            road = "".join(f'<button data-goto="{i}">{i + 1}. {E(x["title"])}</button>'
                           for i, x in enumerate(slides) if x["type"] in ("concept", "summary", "exercises", "mock", "guide"))
            outs = "".join(f"<li>{o}</li>" for o in spec.get("outcomes", []))
            body = (f'<div class="kick">{s.get("kicker", "")}</div><h1>{s["title"]}</h1><p>{s.get("body", "")}</p>'
                    f'<div class="card"><h3>Learning outcomes</h3><ul>{outs}</ul></div><div class="road">{road}</div>'
                    f'<p class="src">Arrow keys or Prev/Next to move; press G for the Formula Guide.</p>'
                    f'<span class="ctr" style="position:absolute;top:28px;right:40px">{n:02d} / {total}</span>')
        elif t == "concept":
            left = s.get("body", "")
            if s.get("terms"):
                left = ('<div class="card terms"><h3>Key terms</h3>' +
                        "".join(f"<p><b>{E(a)}</b>: {b}</p>" for a, b in s["terms"]) + "</div>") + left
            right = ""
            if s.get("formula"):
                right += f'<div class="formula">{s["formula"]}</div>'
            if s.get("plain"):
                right += f'<p class="plain"><b>In plain words:</b> {s["plain"]}</p>'
            if s.get("calc"):
                right += _calc(s["calc"])
            if s.get("example"):
                right += f'<p><b>Example:</b> {s["example"]}</p>'
            if s.get("trap"):
                right += f'<div class="trap">⚠ Exam trap: {s["trap"]}</div>'
            body = _header(s, n, total, pos) + f'<div class="grid2"><div class="card">{left}</div><div class="card">{right}</div></div>'
        elif t == "summary":
            th = "".join(f"<th>{E(c)}</th>" for c in s["columns"])
            tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in s["rows"])
            notes = "".join(f'<p class="plain">{x}</p>' for x in s.get("notes", []))
            body = _header(s, n, total, pos) + f'<div class="card"><table><tr>{th}</tr>{tr}</table></div>{notes}'
        elif t in ("exercises", "mock"):
            qs = "".join(_mcq(q, k, pos, t == "mock") for k, q in enumerate(s["questions"], 1))
            intro = f'<p class="src">{s["intro"]}</p>' if s.get("intro") else ""
            body = _header(s, n, total, pos) + intro + f'<div class="qs">{qs}</div>'
        else:  # guide
            tabs = "".join(f'<button class="{"on" if k == 0 else ""}" data-k="{k}" onclick="gsel(this)">{k + 1}. {E(f["name"])}</button>'
                           for k, f in enumerate(s["formulas"]))
            fs = ""
            for k, f in enumerate(s["formulas"]):
                leg = "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in f.get("legend", []))
                go = pos[f["slide"]]
                fs += (f'<div class="gf{" on" if k == 0 else ""}"><div class="formula">{f["formula"]}</div>'
                       f'<p class="plain"><b>In plain words:</b> {f["plain"]}</p><table>{leg}</table>'
                       f'<p><b>Example:</b> {f.get("example", "")}</p><p class="trap">{f.get("tip", "")}</p>'
                       f'<button class="chip" data-goto="{go}">See it on slide {go + 1}</button></div>')
            body = _header(s, n, total, pos) + f'<div class="card"><div class="gtabs">{tabs}</div>{fs}</div>'
        out.append(f'<section class="slide" data-id="{E(s["id"])}" data-type="{t}" data-title="{E(s["title"])}">{body}</section>')
    return (f'<!doctype html><html lang="{E(str(spec.get("lang", "en")))}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width"><title>{E(spec["slides"][0]["title"])}</title>'
            f'<style>{CSS}</style></head><body><div id="deck">{"".join(out)}</div>'
            '<nav><span id="pos"></span><button onclick="goToSlide(cur-1)">Prev</button>'
            f'<button onclick="goToSlide(cur+1)">Next</button></nav><script>{JS}</script></body></html>')


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    spec = json.load(open(argv[1], encoding="utf-8"))
    try:
        doc = render(spec)
    except SpecError as e:
        print(f"BUILD FAILED: {e}")
        return 1
    open(argv[2], "w", encoding="utf-8").write(doc)
    print(f"built {argv[2]}: {len(spec['slides'])} slides, {len(spec.get('checks', []))} numeric checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
