"""The small expression language shared by numeric checks, calculators and charts.

One expression is written once in the spec and evaluated twice: here in Python (to check
it against the source's numbers at build time) and in the browser (to redraw a chart when a
slider moves). Both sides accept the same safe subset:

  numbers, names of the chart's own parameters, + - * / ** %, parentheses, commas,
  comparisons < > <= >=, and the functions max min abs sqrt exp log pow iff(cond, a, b).

No attribute access, no other names, no other calls, so a spec cannot run code.
Old specs may still use math.<fn> in `checks`; that stays accepted for compatibility.
"""
import ast
import math
import operator
import re

FUNCS = {"max": max, "min": min, "abs": abs, "sqrt": math.sqrt, "exp": math.exp, "log": math.log,
         "pow": math.pow, "iff": lambda c, a, b: a if c else b}
_MATH = {k: getattr(math, k) for k in ("sqrt", "exp", "log", "log10", "pow", "floor", "ceil", "e", "pi")}
_BIN = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod}
_UN = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_CMP = {ast.Lt: operator.lt, ast.Gt: operator.gt, ast.LtE: operator.le, ast.GtE: operator.ge}
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
RESERVED = set(FUNCS) | {"math", "Math", "Function", "constructor", "window", "document", "this"}


class ExprError(ValueError):
    pass


def evaluate(expr, names=None):
    """Evaluate `expr` with the variables in `names` (a dict)."""
    names = names or {}

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return n.value
        if isinstance(n, ast.Name):
            if n.id in names:
                return names[n.id]
            raise ExprError(f"unknown name '{n.id}'")
        if isinstance(n, ast.BinOp) and type(n.op) in _BIN:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and abs(b) > 1000:
                raise ExprError("exponent too large")
            return _BIN[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _UN:
            if isinstance(n.operand, ast.BinOp) and isinstance(n.operand.op, ast.Pow):
                raise ExprError("write -(a**b) with brackets: browsers reject -a**b")
            return _UN[type(n.op)](ev(n.operand))
        if isinstance(n, ast.Compare) and len(n.ops) == 1 and type(n.ops[0]) in _CMP:
            return float(_CMP[type(n.ops[0])](ev(n.left), ev(n.comparators[0])))
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "math" and n.attr in _MATH:
            return _MATH[n.attr]
        if isinstance(n, ast.Call) and not n.keywords:
            f = n.func
            if isinstance(f, ast.Name) and f.id in FUNCS:
                fn = FUNCS[f.id]
            elif isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "math" and f.attr in _MATH:
                fn = _MATH[f.attr]
            else:
                raise ExprError("function not allowed")
            return fn(*[ev(a) for a in n.args])
        raise ExprError(f"not allowed: {type(n).__name__}")

    try:
        tree = ast.parse(str(expr), mode="eval")
    except SyntaxError as e:
        raise ExprError(f"syntax error in '{expr}'") from e
    return ev(tree)


_TOK = re.compile(r"\s*([A-Za-z_][A-Za-z0-9_]*|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|\*\*|<=|>=|[-+*/%(),<>])")


def check_browser_expr(expr, names, where):
    """Reject anything the browser should not run: only the shared subset, only known names."""
    expr = str(expr)
    if not expr.strip():
        raise ExprError(f"{where}: empty expression")
    k = 0
    while k < len(expr.rstrip()):
        m = _TOK.match(expr, k)
        if not m:
            raise ExprError(f"{where}: character not allowed at position {k} in '{expr}'")
        tok = m.group(1)
        if IDENT.match(tok) and tok not in FUNCS and tok not in names:
            raise ExprError(f"{where}: '{tok}' is not one of this chart's names {sorted(names)}")
        k = m.end()
    # Python parse doubles as a syntax check and catches -a**b
    try:
        evaluate(expr, {n: 1.0 for n in names})
    except ZeroDivisionError:
        pass
    except ExprError as e:
        if "unknown name" in str(e):
            raise
        if "brackets" in str(e) or "not allowed" in str(e) or "syntax" in str(e):
            raise ExprError(f"{where}: {e}")


def check_name(nm, where):
    if not IDENT.match(str(nm)) or nm in RESERVED:
        raise ExprError(f"{where}: '{nm}' must be a plain name (letters, digits, _), not a reserved word")
