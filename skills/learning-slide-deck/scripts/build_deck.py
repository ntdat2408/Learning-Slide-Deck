"""Build a single-file interactive study deck from a JSON spec.

Usage: python3 build_deck.py spec.json out.html [--script script.md]

Slides refer to each other by id; the builder turns ids into slide numbers, so links,
counters, the roadmap, the overview and the guide stay correct when slides move.
The build stops on a broken reference, a bad answer key, a failed numeric check, a chart
whose numbers do not match the expected values, or a formula whose symbols are not explained.
--script also writes the teaching script (every slide's `say`) as Markdown.

Slide types: hero, concept, case, pair, summary, exercises, mock, guide.
See reference/deck-structure.md for every field and reference/slide-patterns.md for when to
use which pattern.

Security: text fields in the spec are inserted as HTML on purpose, so a spec is trusted
input, like source code. Only build specs you wrote or have read. Expressions in checks,
calculators and charts are restricted to arithmetic on their own names (scripts/expr.py).
"""
import html
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from expr import ExprError, check_browser_expr, check_name, evaluate  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TYPES = {"hero", "concept", "case", "pair", "summary", "exercises", "mock", "guide"}
THEORY = {"concept", "case", "pair", "summary"}
LETTERS = "ABCDE"
COLORS = set("abcdefg")
LOCALES = {"en": "en-US", "vi": "vi-VN"}
E = html.escape


class SpecError(ValueError):
    pass


def safe_eval(expr, names=None):
    """Kept for compatibility: arithmetic only (see scripts/expr.py)."""
    return evaluate(expr, names)


def labels_for(spec):
    base = json.load(open(os.path.join(HERE, "labels.json"), encoding="utf-8"))
    lang = str(spec.get("lang", "en")).split("-")[0]
    lab = dict(base["en"])
    lab.update(base.get(lang, {}))
    lab.update(spec.get("labels", {}))
    return lab


# ---------------------------------------------------------------- validation
_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_JS_TOKEN = re.compile(r"\s*(Math\.[a-z0-9]+|[A-Za-z_][A-Za-z0-9_]*|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|\*\*|[-+*/%(),.])")
_JS_MATH = {"Math.pow", "Math.sqrt", "Math.exp", "Math.log", "Math.log10", "Math.abs", "Math.max",
            "Math.min", "Math.round", "Math.floor", "Math.ceil", "Math.E", "Math.PI"}


def _check_calc(c, where):
    """Legacy calculator: expr runs in the browser, so allow only arithmetic on its own inputs."""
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
    """Recompute one number shown on a slide. `vars` may name inputs used in `expr`."""
    try:
        got = evaluate(chk["expr"], chk.get("vars"))
    except Exception as e:  # noqa: BLE001
        raise SpecError(f"check '{chk.get('label', chk['expr'])}': cannot evaluate ({e})")
    tol = chk.get("tol", 0.005)
    if abs(got - chk["expect"]) > tol:
        raise SpecError(f"check '{chk.get('label', chk['expr'])}': expected {chk['expect']}, got {got:.6f}")
    return got


def _chart_values(c, where, overrides=None):
    vals = {}
    for p in c.get("params", []):
        vals[p["name"]] = float(p["value"])
    vals.update(overrides or {})
    return vals


def _check_chart(c, where):
    """Validate a chart and evaluate it once at its default values (and at each preset)."""
    kind = c.get("kind")
    if kind not in ("fn", "bars", "flows"):
        raise SpecError(f"{where}: chart kind must be fn, bars or flows")
    params = c.get("params", [])
    pn = []
    try:
        for p in params:
            check_name(p.get("name"), where)
            pn.append(p["name"])
            for k in ("min", "max", "step", "value"):
                float(p[k])
            if not float(p["min"]) <= float(p["value"]) <= float(p["max"]):
                raise SpecError(f"{where}: parameter '{p['name']}' value is outside min..max")
        if len(set(pn)) != len(pn):
            raise SpecError(f"{where}: duplicate parameter names")
        if c.get("cursor") is not None and c["cursor"] not in pn:
            raise SpecError(f"{where}: cursor '{c['cursor']}' is not a parameter")
        xname = []
        if kind == "fn":
            x = c.get("x") or {}
            check_name(x.get("name"), where + " x")
            if x["name"] in pn:
                raise SpecError(f"{where}: x name '{x['name']}' clashes with a parameter")
            xname = [x["name"]]
            for k in ("min", "max"):
                check_browser_expr(str(x.get(k, "")), pn, f"{where} x.{k}")
            if not c.get("series"):
                raise SpecError(f"{where}: an fn chart needs at least one series")
            for s in c["series"]:
                check_browser_expr(s.get("expr", ""), pn + xname, f"{where} series '{s.get('label')}'")
                if not str(s.get("label", "")).strip():
                    raise SpecError(f"{where}: every series needs a label")
        if kind == "bars":
            if not c.get("bars"):
                raise SpecError(f"{where}: a bars chart needs bars")
            for b in c["bars"]:
                check_browser_expr(b.get("expr", ""), pn, f"{where} bar '{b.get('label')}'")
        if kind == "flows":
            f = c.get("flows") or {}
            check_browser_expr(f.get("n", ""), pn, f"{where} flows.n")
            check_browser_expr(f.get("value", ""), pn + ["t"], f"{where} flows.value")
            if f.get("t0") is not None:
                check_browser_expr(f["t0"], pn, f"{where} flows.t0")
        for mk in c.get("markers", []):
            for k in ("x", "y"):
                if mk.get(k) is not None:
                    check_browser_expr(str(mk[k]), pn, f"{where} marker '{mk.get('label')}'")
        for r in c.get("readout", []):
            check_browser_expr(r.get("expr", ""), pn, f"{where} readout '{r.get('label')}'")
    except ExprError as e:
        raise SpecError(str(e))
    except (KeyError, TypeError, ValueError) as e:
        if isinstance(e, SpecError):
            raise
        raise SpecError(f"{where}: chart field missing or not a number ({e})")
    # evaluate: defaults first, then every preset
    runs = [("defaults", {})] + [(f"preset '{pr.get('label')}'", pr.get("values", {})) for pr in c.get("presets", [])]
    for pr in c.get("presets", []):
        bad = [k for k in pr.get("values", {}) if k not in pn]
        if bad:
            raise SpecError(f"{where}: preset '{pr.get('label')}' sets unknown parameter(s) {bad}")
    for tag, ov in runs:
        v = _chart_values(c, where, ov)
        _eval_chart(c, v, f"{where} ({tag})")
    for r in c.get("readout", []):
        if "expect" in r:
            got = evaluate(r["expr"], _chart_values(c, where))
            tol = r.get("tol", 0.5 * 10 ** -int(r.get("dp", 2)) + 1e-12)
            if abs(got - float(r["expect"])) > tol:
                raise SpecError(f"{where}: readout '{r['label']}' shows {got:.6f} at the default values, "
                                f"but the source says {r['expect']}")
        for pr in c.get("presets", []):
            exp = (pr.get("expect") or {}).get(r.get("label"))
            if exp is not None:
                got = evaluate(r["expr"], _chart_values(c, where, pr.get("values", {})))
                tol = r.get("tol", 0.5 * 10 ** -int(r.get("dp", 2)) + 1e-12)
                if abs(got - float(exp)) > tol:
                    raise SpecError(f"{where}: preset '{pr.get('label')}' readout '{r['label']}' gives {got:.6f}, expected {exp}")


def _finite(fn):
    try:
        y = fn()
        return isinstance(y, (int, float)) and math.isfinite(y)
    except (ZeroDivisionError, OverflowError, ValueError):
        return False


def _eval_chart(c, v, where):
    if c["kind"] == "fn":
        x0, x1 = evaluate(str(c["x"]["min"]), v), evaluate(str(c["x"]["max"]), v)
        if not x1 > x0:
            raise SpecError(f"{where}: x.max must be greater than x.min")
        for s in c["series"]:
            ok = sum(_finite(lambda x=x0 + (x1 - x0) * k / 20: evaluate(s["expr"], {**v, c["x"]["name"]: x})) for k in range(21))
            if ok == 0:
                raise SpecError(f"{where}: series '{s['label']}' has no finite value on the x range")
    elif c["kind"] == "bars":
        for b in c["bars"]:
            if not _finite(lambda: evaluate(b["expr"], v)):
                raise SpecError(f"{where}: bar '{b.get('label')}' is not a finite number")
    else:
        n = evaluate(c["flows"]["n"], v)
        if not 1 <= round(n) <= 60:
            raise SpecError(f"{where}: flows.n must be between 1 and 60")
        for t in range(1, int(round(n)) + 1):
            if not _finite(lambda: evaluate(c["flows"]["value"], {**v, "t": t})):
                raise SpecError(f"{where}: cash flow at t={t} is not a finite number")
    for r in c.get("readout", []):
        if not _finite(lambda: evaluate(r["expr"], v)):
            raise SpecError(f"{where}: readout '{r.get('label')}' is not a finite number")


_MARK = re.compile(r"\[\[([a-g]):(.+?)\]\]")


def _check_formula(f, where):
    """An annotated formula: every coloured symbol has a meaning, and every meaning is shown."""
    if isinstance(f, str):
        return  # legacy plain formula; check_deck reports it as not annotated
    if not str(f.get("expr", "")).strip():
        raise SpecError(f"{where}: formula needs 'expr'")
    marks = _MARK.findall(f["expr"])
    legend = f.get("legend", [])
    if not legend:
        raise SpecError(f"{where}: formula needs a 'legend' explaining each symbol")
    for row in legend:
        if len(row) != 3 or row[0] not in COLORS:
            raise SpecError(f"{where}: legend rows are [colour a-g, symbol, meaning]")
    shown = {(c, s) for c, s in marks}
    for c, sym, meaning in legend:
        if (c, sym) not in shown:
            raise SpecError(f"{where}: legend symbol '{sym}' (colour {c}) is not marked in the formula as [[{c}:{sym}]]")
        if not str(meaning).strip():
            raise SpecError(f"{where}: legend symbol '{sym}' has no meaning")
    explained = {(c, s) for c, s, _ in legend}
    for c, s in shown:
        if (c, s) not in explained:
            raise SpecError(f"{where}: [[{c}:{s}]] is coloured in the formula but missing from the legend")
    if not str(f.get("plain", "")).strip():
        raise SpecError(f"{where}: formula needs a plain-words reading ('plain')")


def _check_question(q, where, ids, need_review):
    opts = q.get("options", [])
    if not 2 <= len(opts) <= 5 or not all(str(o).strip() for o in opts):
        raise SpecError(f"{where}: a question needs 2 to 5 non-empty options")
    if q.get("answer") not in LETTERS[:len(opts)]:
        raise SpecError(f"{where}: answer must be one of {', '.join(LETTERS[:len(opts)])}")
    if not str(q.get("explain", "")).strip():
        raise SpecError(f"{where}: missing explanation")
    if not str(q.get("stem", "")).strip():
        raise SpecError(f"{where}: missing stem")
    if need_review and q.get("review") not in ids:
        raise SpecError(f"{where}: review '{q.get('review')}' is not a slide id")
    if q.get("review") is not None and q["review"] not in ids:
        raise SpecError(f"{where}: review '{q.get('review')}' is not a slide id")


def _tools(s):
    """Every chart/calculator/formula on a slide, with a label for messages."""
    out = []
    if s.get("chart"):
        out.append(("chart", s["chart"], s["id"]))
    for k, p in enumerate(s.get("panels", []), 1):
        if p.get("chart"):
            out.append(("chart", p["chart"], f"{s['id']} panel {k}"))
        if p.get("calc"):
            out.append(("calc", p["calc"], f"{s['id']} panel {k}"))
        if p.get("formula"):
            out.append(("formula", p["formula"], f"{s['id']} panel {k}"))
    if s.get("calc"):
        out.append(("calc", s["calc"], s["id"]))
    if s.get("formula"):
        out.append(("formula", s["formula"], s["id"]))
    for k, f in enumerate(s.get("formulas", []), 1):
        out.append(("formula", f, f"{s['id']} formula {k}"))
    return out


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
    if types[0] != "hero":
        raise SpecError("first slide must be 'hero'")
    if types.count("guide") > 1:
        raise SpecError("at most one guide slide")
    if "guide" in types and types[-1] != "guide":
        raise SpecError("the guide, when there is one, must be the last slide")
    by_id = {s["id"]: s for s in slides}
    for s in slides:
        t, sid = s["type"], s["id"]
        if not str(s.get("title", "")).strip():
            raise SpecError(f"{sid}: missing title")
        for kind, obj, where in _tools(s):
            if kind == "calc":
                _check_calc(obj, where)
            elif kind == "chart":
                _check_chart(obj, where)
            else:
                _check_formula(obj, where)
        if t in ("concept", "case", "pair") and s.get("practice") is not None:
            p = s["practice"]
            if p not in by_id or by_id[p]["type"] != "exercises":
                raise SpecError(f"{sid}: 'practice' must name an exercises slide")
        if t == "case":
            if not str(s.get("setup", "")).strip():
                raise SpecError(f"{sid}: a case slide needs 'setup' (the case line with its illustrative numbers)")
            ap = s.get("applies", [])
            if not ap or any(a not in by_id or by_id[a]["type"] not in ("concept", "pair") for a in ap):
                raise SpecError(f"{sid}: 'applies' must list the concept slides this case applies")
        if t in ("case", "pair"):
            if not 1 <= len(s.get("panels", [])) <= 2:
                raise SpecError(f"{sid}: {t} slides need one or two panels")
        if t == "exercises":
            rv = s.get("review", [])
            if not rv or any(r not in by_id or by_id[r]["type"] not in ("concept", "case", "pair") for r in rv):
                raise SpecError(f"{sid}: 'review' must list concept, case or pair slide ids")
            if not s.get("questions"):
                raise SpecError(f"{sid}: no questions")
            for k, q in enumerate(s["questions"], 1):
                _check_question(q, f"{sid} Q{k}", by_id, False)
        if t == "mock":
            if not s.get("questions"):
                raise SpecError(f"{sid}: no questions")
            for k, q in enumerate(s["questions"], 1):
                _check_question(q, f"{sid} Q{k}", by_id, True)
        if t == "summary" and not s.get("columns"):
            raise SpecError(f"{sid}: summary needs columns and rows")
        if t == "guide":
            entries = s.get("formulas", []) + s.get("entries", [])
            if not entries:
                raise SpecError(f"{sid}: the guide is empty; leave it out if the subject has no formulas or terms to collect")
            for f in entries:
                if f.get("slide") not in by_id:
                    raise SpecError(f"guide entry '{f.get('name')}': slide '{f.get('slide')}' is not a slide id")
    pos = {sid: i for i, sid in enumerate(ids)}
    # order: exercises come after what they review; blocks are contiguous; in a block, theory ends before exercises
    for s in slides:
        if s["type"] == "exercises":
            for r in s["review"]:
                if pos[r] > pos[s["id"]]:
                    raise SpecError(f"{s['id']}: reviews '{r}', which comes later in the deck")
        if s["type"] == "case":
            for a in s["applies"]:
                if pos[a] > pos[s["id"]]:
                    raise SpecError(f"{s['id']}: applies '{a}', which comes later in the deck")
    seen, last = [], None
    for s in slides:
        b = s.get("block")
        if b is None or s["type"] in ("hero", "mock", "guide"):
            continue
        if b != last and b in seen:
            raise SpecError(f"block '{b}' is split: slide '{s['id']}' comes after another block started")
        if b != last:
            seen.append(b)
        last = b
    for b in seen:
        members = [s for s in slides if s.get("block") == b]
        first_ex = next((i for i, s in enumerate(members) if s["type"] == "exercises"), None)
        if first_ex is not None:
            late = [s["id"] for s in members[first_ex:] if s["type"] in ("concept", "case", "pair")]
            if late:
                raise SpecError(f"block '{b}': theory slide(s) {late} come after the block's exercises; "
                                "finish the theory first, or start a new block")
    for chk in spec.get("checks", []):
        _num_check(chk)
    return pos


# ---------------------------------------------------------------- rendering
def _fx(expr):
    return _MARK.sub(lambda m: f'<span class="v v{m.group(1)}">{m.group(2)}</span>', expr)


def _formula(f, L):
    if isinstance(f, str):
        return f'<div class="formula">{f}</div>'
    leg = "".join(f'<div><b class="v{c}">{sym}</b> {meaning}</div>' for c, sym, meaning in f["legend"])
    h = (f'<div class="fcard" data-legend="{len(f["legend"])}" data-plain="1" data-example="{1 if f.get("example") else 0}">'
         f'<div class="ft">{f.get("title", "")}<span>{f.get("side", "")}</span></div>'
         f'<div class="fx">{_fx(f["expr"])}</div><div class="legend">{leg}</div>'
         f'<div class="plain"><b>{L["plain"]}:</b> {f["plain"]}</div>')
    if f.get("example"):
        h += f'<div class="exbox"><b>{f.get("example_label", L["book_example"])}:</b> {f["example"]}</div>'
    if f.get("remember"):
        h += f'<div class="remember"><b>{L["remember"]}:</b> {f["remember"]}</div>'
    if f.get("trap"):
        h += f'<div class="trap">⚠ {L["trap"]}: {f["trap"]}</div>'
    return h + "</div>"


def _chart(c, L, cid):
    sl = ""
    for p in c.get("params", []):
        sl += (f'<label><span><em>{p.get("label", p["name"])}</em><output></output></span>'
               f'<input type="range" name="{E(p["name"])}" min="{p["min"]}" max="{p["max"]}" step="{p["step"]}" value="{p["value"]}"></label>')
    pre = ""
    if c.get("presets"):
        pre = '<div class="pre">' + "".join(f'<button type="button">{pr["label"]}</button>' for pr in c["presets"]) + "</div>"
    ro = '<div class="ro"></div>' if c.get("readout") else ""
    data = {k: v for k, v in c.items() if k not in ("title", "note")}
    # SVG text cannot hold HTML: chart legends and marker labels are drawn as plain text
    plain = lambda t: html.unescape(re.sub(r"<[^>]+>", "", str(t)))  # noqa: E731
    data["series"] = [dict(x, label=plain(x.get("label", ""))) for x in c.get("series", [])]
    data["markers"] = [dict(x, label=plain(x.get("label", ""))) for x in c.get("markers", [])]
    data["bars"] = [dict(x, label=plain(x.get("label", ""))) for x in c.get("bars", [])]
    title = f'<div class="ct">{c["title"]}</div>' if c.get("title") else ""
    note = f'<div class="src">{c["note"]}</div>' if c.get("note") else ""
    style = f' style="--ch:{int(c["height"])}px"' if c.get("height") else ""
    return (f'<div class="chart" id="{cid}" data-kind="{c["kind"]}" data-chart="{E(json.dumps(data, ensure_ascii=False))}"{style}>'
            f'{title}<svg role="img" aria-label="{E(re.sub("<[^>]+>", "", c.get("title", "chart")))}"></svg>'
            f'{pre}<div class="sl">{sl}</div>{ro}{note}</div>')


def _calc(c):
    inputs = "".join(f'<label>{E(i["label"])}<input type="number" step="any" name="{E(i["name"])}" value="{E(str(i["value"]))}"></label>'
                     for i in c["inputs"])
    return (f'<div class="calc" data-expr="{E(c["expr"])}" data-dp="{int(c.get("dp", 2))}">{inputs}'
            f'<div>{E(c["output"])}: <span class="out"></span></div></div>')


def _terms(terms, L):
    rows = ""
    for t in terms:
        if isinstance(t, dict):
            a, b = t["term"], t["def"]
        else:
            a, b = t[0], t[1]
        rows += f"<p><b>{a}</b>: {b}</p>"
    return f'<div class="card terms"><h3>{L["key_terms"]}</h3>{rows}</div>'


def _table(tb):
    th = "".join(f"<th>{c}</th>" for c in tb.get("columns", []))
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in tb.get("rows", []))
    cap = f'<div class="cap">{tb["caption"]}</div>' if tb.get("caption") else ""
    tk = f'<div class="tk">{tb["takeaway"]}</div>' if tb.get("takeaway") else ""
    return f'<div class="card exh">{cap}<table><tr>{th}</tr>{tr}</table>{tk}</div>'


class R:
    """Renders one deck; keeps the counters for unique element ids."""

    def __init__(self, spec, pos):
        self.spec, self.pos, self.L = spec, pos, labels_for(spec)
        self.n_chart = 0

    def chart(self, c):
        self.n_chart += 1
        return _chart(c, self.L, f"ch{self.n_chart}")

    def blocks(self, x, keys):
        """Render the content fields of a slide or panel in a fixed teaching order."""
        L, out = self.L, ""
        for k in keys:
            v = x.get(k)
            if not v:
                continue
            if k == "terms":
                out += _terms(v, L)
            elif k == "body":
                out += f'<div class="card">{v}</div>' if x.get("_card") else v
            elif k == "chart":
                out += f'<div class="card">{self.chart(v)}</div>' if x.get("_card") else self.chart(v)
            elif k == "calc":
                out += f'<div class="card">{_calc(v)}</div>' if x.get("_card") else _calc(v)
            elif k == "formula":
                out += _formula(v, L)
                if isinstance(v, str):  # legacy fields shown next to a plain formula
                    if x.get("plain"):
                        out += f'<p class="plain"><b>{L["plain"]}:</b> {x["plain"]}</p>'
            elif k == "table":
                out += _table(v)
            elif k == "example":
                out += f'<div class="exbox"><b>{x.get("example_label", L["example"])}:</b> {v}</div>'
            elif k == "remember":
                out += f'<div class="remember"><b>{L["remember"]}:</b> {v}</div>'
            elif k == "trap":
                out += f'<div class="trap">⚠ {L["trap"]}: {v}</div>'
            elif k == "notes":
                out += "".join(f'<p class="plain">{n}</p>' for n in v)
        return out

    def header(self, s, n, total):
        L, pos, chips = self.L, self.pos, ""
        if s.get("practice") is not None:
            p = pos[s["practice"]]
            chips += f'<button class="chip" data-goto="{p}">{L["practice"]} → {p + 1}</button>'
        if s["type"] == "exercises":
            for r in s["review"]:
                chips += f'<button class="chip rvw" data-goto="{pos[r]}">{L["review"]} → {pos[r] + 1}</button>'
        if s["type"] == "mock":
            chips += (f'<span class="q"><b>{L["score"]}: <span class="score">0</span> / '
                      f'{len(s["questions"])}</b></span><button class="chip rvw" onclick="resetQ(this)">{L["reset"]}</button>')
        return (f'<div class="hd"><div><div class="kick">{s.get("kicker", "")}</div><h2>{s["title"]}</h2></div>'
                f'<div class="chips">{chips}<span class="ctr">{n:02d} / {total}</span></div></div>')

    def mcq(self, q, k, with_review, reveal):
        L, pos = self.L, self.pos
        n = len(q["options"])
        long = any(len(re.sub("<[^>]+>", "", str(o))) > 38 for o in q["options"]) or n > 3
        opts = "".join(f'<button class="opt" data-l="{lt}" onclick="pick(this)"><b>{lt}.</b> {o}</button>'
                       for lt, o in zip(LETTERS, q["options"]))
        link = ""
        if q.get("review") and (with_review or q.get("review")):
            r = pos[q["review"]]
            link = f' <button class="chip rvw" data-goto="{r}">{L["review"]} → {r + 1}</button>'
        src = f' <span class="src">({E(q["source"])})</span>' if q.get("source") else ""
        tag = f'<b>{q["tag"]}</b> ' if q.get("tag") else f"<b>Q{k}.</b> "
        rv = f'<button class="chip" onclick="reveal(this)">{L["show_answer"]}</button>' if reveal else ""
        return (f'<div class="mcq" data-ans="{q["answer"]}" data-n="{n}"><div class="q">{tag}{q["stem"]}</div>'
                f'<div class="opts{" long" if long else ""}" style="--n:{n}">{opts}</div>{rv}'
                f'<div class="fb"><b>{L["answer"]} {q["answer"]}.</b> {q["explain"]}{src}{link}</div></div>')

    def hero(self, s, n, total):
        spec, L, slides = self.spec, self.L, self.spec["slides"]
        outs = spec.get("outcomes", [])
        if outs and isinstance(outs[0], dict):
            oh = "".join(f'<p><b>{o["group"]}</b></p><ul>' + "".join(f"<li>{i}</li>" for i in o["items"]) + "</ul>" for o in outs)
        else:
            oh = "<ul>" + "".join(f"<li>{o}</li>" for o in outs) + "</ul>"
        right = ""
        case = spec.get("case")
        if case:
            facts = "".join(f"<li>{f}</li>" for f in case.get("facts", []))
            right = (f'<div class="hcard"><h3>{L["case"]}: {case["name"]}</h3><p>{case.get("intro", "")}</p>'
                     f'<ul>{facts}</ul><p class="hint">{case.get("note", L["case_badge"])}</p></div>')
        # roadmap: one button per block (or per slide when there are no blocks)
        road, seen = "", {}
        for i, x in enumerate(slides):
            if x["type"] == "hero":
                continue
            key = x.get("block") or x["id"]
            if key in seen:
                seen[key][1] = i
                continue
            seen[key] = [i, i]
        names = {b["id"]: b for b in spec.get("blocks", [])}
        for key, (a, b) in seen.items():
            bl = names.get(key, {})
            title = bl.get("title") or slides[a]["title"]
            small = bl.get("tag") or (f'{L["slide"]} {a + 1}' + (f"–{b + 1}" if b > a else ""))
            road += f'<button data-goto="{a}"><small>{small}</small>{title}</button>'
        hint = L["nav_hint"] + (" " + L["guide_hint"].format(guide=next(x["title"] for x in slides if x["type"] == "guide"))
                                if any(x["type"] == "guide" for x in slides) else "")
        return (f'<div class="kick">{s.get("kicker", "")}</div><h1>{s["title"]}</h1><p>{s.get("body", "")}</p>'
                f'<div class="hgrid"><div class="hcard"><h3>{L["outcomes"]}</h3>{oh}</div>{right}</div>'
                f'<div class="road">{road}</div><p class="hint">{hint}</p>'
                f'<span class="ctr" style="position:absolute;top:26px;right:40px">{n:02d} / {total}</span>')

    def slide(self, s, n, total):
        t, L, pos = s["type"], self.L, self.pos
        if t == "hero":
            return self.hero(s, n, total)
        h = self.header(s, n, total)
        if t == "concept":
            left = self.blocks(dict(s, _card=True), ["terms", "body", "chart", "calc"])
            right = self.blocks(s, ["formula", "table", "example", "remember", "trap", "notes"])
            if not right:
                return h + f'<div class="cols"><div class="col">{left}</div></div>'
            return h + f'<div class="cols"><div class="col">{left}</div><div class="col">{right}</div></div>'
        if t in ("case", "pair"):
            bar = ""
            if t == "case":
                ap = " ".join(f'<button class="chip rvw" data-goto="{pos[a]}">{L["applies"]} → {pos[a] + 1}</button>' for a in s["applies"])
                bar = (f'<div class="casebar"><span><b>{L["case"]}:</b> {s["setup"]} {ap}</span>'
                       f'<span class="tag">{s.get("badge", L["case_badge"])}</span></div>')
            elif s.get("setup"):
                bar = f'<div class="casebar"><span>{s["setup"]}</span></div>'
            top = self.blocks(s, ["table"]) if s.get("table") else ""
            ps = ""
            for k, p in enumerate(s["panels"]):
                tag = p.get("tag", "AB"[k])
                ps += (f'<div class="panel"><div class="ptitle"><i>{tag}</i>{p.get("title", "")}</div>'
                       + self.blocks(p, ["body", "chart", "calc", "formula", "table", "example", "remember", "trap", "notes"]) + "</div>")
            return h + bar + top + f'<div class="panels n{len(s["panels"])}">{ps}</div>' + self.blocks(s, ["notes"])
        if t == "summary":
            th = "".join(f"<th>{c}</th>" for c in s["columns"])
            tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in s["rows"])
            notes = "".join(f'<p class="plain">{x}</p>' for x in s.get("notes", []))
            return h + f'<div class="card" style="overflow:auto;min-height:0">{"<table><tr>" + th + "</tr>" + tr + "</table>"}</div>{notes}'
        if t in ("exercises", "mock"):
            reveal = t == "exercises" and s.get("mode") == "reveal"
            qs = "".join(self.mcq(q, k, t == "mock", reveal) for k, q in enumerate(s["questions"], 1))
            intro = f'<p class="src">{s["intro"]}</p>' if s.get("intro") else ""
            tool = self.blocks(dict(s, _card=True), ["chart", "calc", "table", "example"])
            if tool:
                return h + intro + f'<div class="qwrap"><div class="col">{tool}</div><div class="qs">{qs}</div></div>'
            return h + intro + f'<div class="qs">{qs}</div>'
        # guide
        entries = s.get("formulas", []) + s.get("entries", [])
        tabs = "".join(f'<button class="{"on" if k == 0 else ""}" data-k="{k}" onclick="gsel(this)">{k + 1}. {E(re.sub("<[^>]+>", "", f["name"]))}</button>'
                       for k, f in enumerate(entries))
        fs = ""
        for k, f in enumerate(entries):
            go = pos[f["slide"]]
            if "expr" in f:
                inner = _formula(f, L)
            elif "formula" in f:  # legacy guide entry
                leg = "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in f.get("legend", []))
                inner = (f'<div class="formula">{f["formula"]}</div><p class="plain"><b>{L["plain"]}:</b> {f.get("plain", "")}</p>'
                         f'<table>{leg}</table><p><b>{L["example"]}:</b> {f.get("example", "")}</p><p class="trap">{f.get("tip", "")}</p>')
            else:  # a term, rule or date entry for subjects without formulas
                inner = f'<p style="font-size:17px"><b>{f["name"]}</b>: {f.get("def", "")}</p>'
                inner += f'<p class="plain">{f["plain"]}</p>' if f.get("plain") else ""
                inner += f'<div class="exbox">{f["example"]}</div>' if f.get("example") else ""
            fs += f'<div class="gf{" on" if k == 0 else ""}">{inner}<button class="chip" data-goto="{go}">{L["see_slide"]} {go + 1}</button></div>'
        return h + f'<div class="card" style="overflow:auto;flex:1;min-height:0"><p class="src">{L["pick"]}</p><div class="gtabs">{tabs}</div>{fs}</div>'


def render(spec):
    pos = validate(spec)
    r = R(spec, pos)
    L, slides = r.L, spec["slides"]
    total = len(slides)
    out, ov = [], ""
    for n, s in enumerate(slides, 1):
        body = r.slide(s, n, total)
        say = f'<aside class="say">{s["say"]}</aside>' if s.get("say") else ""
        cls = "slide hero" if s["type"] == "hero" else "slide"
        out.append(f'<section class="{cls}" data-id="{E(s["id"])}" data-type="{s["type"]}" data-block="{E(str(s.get("block", "")))}" '
                   f'data-title="{E(re.sub("<[^>]+>", "", s["title"]))}">{body}{say}</section>')
        ov += f'<button data-goto="{n - 1}"><small>{n:02d} · {E(str(s.get("block", "") or s["type"]))}</small>{E(re.sub("<[^>]+>", "", s["title"]))}</button>'
    css = open(os.path.join(HERE, "deck.css"), encoding="utf-8").read()
    js = open(os.path.join(HERE, "deck_engine.js"), encoding="utf-8").read()
    lang = str(spec.get("lang", "en"))
    loc = LOCALES.get(lang.split("-")[0], "en-US")
    gbtn = (f'<button class="gold" onclick="goToSlide(GUIDE)">{E(next(x["title"] for x in slides if x["type"] == "guide"))}</button>'
            if any(x["type"] == "guide" for x in slides) else "")
    title = re.sub("<[^>]+>", "", spec.get("title") or slides[0]["title"])
    return (f'<!doctype html><html lang="{E(lang)}" data-locale="{loc}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width"><title>{E(title)}</title>'
            f'<style>{css}</style></head><body><div id="deck">{"".join(out)}</div>'
            f'<div id="ovw">{ov}</div><div id="notes"></div>'
            f'<div id="bar"><button onclick="ovw()">{L["overview"]}</button>{gbtn}<button onclick="notes()">{L["notes"]}</button>'
            f'<span class="ttl" id="ttl"></span><span id="prog"><i></i></span><span id="pos"></span>'
            f'<button onclick="goToSlide(cur-1)">{L["prev"]}</button><button onclick="goToSlide(cur+1)">{L["next"]}</button></div>'
            f'<script>{js}</script></body></html>')


def script_md(spec):
    """The teaching script: one section per slide, in deck order."""
    lines = [f"# {re.sub('<[^>]+>', '', spec.get('title') or spec['slides'][0]['title'])}", ""]
    for n, s in enumerate(spec["slides"], 1):
        lines.append(f"## {n}. {re.sub('<[^>]+>', '', s['title'])}")
        lines.append("")
        say = s.get("say") or "_(no script for this slide)_"
        lines.append(re.sub(r"<br\s*/?>", "\n", re.sub(r"</p>\s*<p>", "\n\n", say)).replace("<p>", "").replace("</p>", ""))
        lines.append("")
    return "\n".join(lines)


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    if len(args) < 2:
        print(__doc__)
        return 2
    spec = json.load(open(args[0], encoding="utf-8"))
    try:
        doc = render(spec)
    except SpecError as e:
        print(f"BUILD FAILED: {e}")
        return 1
    open(args[1], "w", encoding="utf-8").write(doc)
    if "--script" in argv:
        sp = argv[argv.index("--script") + 1]
        open(sp, "w", encoding="utf-8").write(script_md(spec))
        print(f"teaching script written to {sp}")
    charts = doc.count('class="chart"')
    print(f"built {args[1]}: {len(spec['slides'])} slides, {charts} interactive chart(s), "
          f"{len(spec.get('checks', []))} numeric checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
