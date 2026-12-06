"""Check a spec against its source text: every quoted definition, question and figure.

Usage: python3 verify_source.py spec.json source.txt [--json]

Works for any subject, with or without formulas. In the spec, put the exact words from
the source in a `quote` field:
  - a key term:   {"term": "...", "def": "...", "quote": "exact sentence from the source"}
  - a question:   {"stem": ..., "quote": "a distinctive phrase from the source question"}
  - a formula card, an example, a case or a table: "quote": "..."
  - a number:     "figures": ["1,792.13", "4,950"] on any object; each figure must occur in the source.
The match ignores case, spacing, line breaks, hyphenation at line ends, curly quotes and
dash styles, and HTML tags in the spec. Every key term must have a quote.

Exit code 0 when every quote and figure is found. Keep source.txt out of a shared repo
when the source is copyrighted.
"""
import json
import re
import sys
import unicodedata

_DASH = dict.fromkeys(map(ord, "‐‑‒–—−"), "-")
_QUOTE = {ord("‘"): "'", ord("’"): "'", ord("“"): '"', ord("”"): '"', ord(" "): " "}


def norm(s, html=True):
    """Normalise for matching. html=True strips tags (spec text); never for the source,
    where '<' and '>' are ordinary characters (e.g. r < 0)."""
    s = str(s)
    if html:
        s = re.sub(r"<[^>]+>", "", s)
    s = unicodedata.normalize("NFKC", s)
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\u00ad]", "", s)  # PDF hyphenation marks, soft hyphens
    s = s.translate(_DASH).translate(_QUOTE)
    s = re.sub(r"-\s*\n\s*", "", s)          # hyphenation at line ends
    s = s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&nbsp;", " ")
    return re.sub(r"\s+", " ", s).strip().lower()


def _walk(x, path):
    if isinstance(x, dict):
        yield path, x
        for k, v in x.items():
            yield from _walk(v, f"{path}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _walk(v, f"{path}[{i}]")


def verify(spec, source):
    src = norm(source, html=False)
    src_nospace = src.replace(" ", "")
    quotes, figures, missing, terms_without_quote = 0, 0, [], []
    for path, obj in _walk(spec, "spec"):
        if "quote" in obj:
            quotes += 1
            q = norm(obj["quote"])
            if not q or (q not in src and q.replace(" ", "") not in src_nospace):
                missing.append(dict(where=path, kind="quote", text=str(obj["quote"])[:120]))
        for f in obj.get("figures", []) if isinstance(obj.get("figures"), list) else []:
            figures += 1
            if norm(f) not in src:
                missing.append(dict(where=path, kind="figure", text=str(f)))
        if "term" in obj and "def" in obj and "quote" not in obj:
            terms_without_quote.append(f"{path} ({re.sub('<[^>]+>', '', str(obj['term']))})")
    for s in spec.get("slides", []):
        for t in s.get("terms", []):
            if isinstance(t, list) and len(t) < 3:
                terms_without_quote.append(f"{s['id']}: {re.sub('<[^>]+>', '', str(t[0]))}")
            elif isinstance(t, list):
                quotes += 1
                if norm(t[2]) not in src:
                    missing.append(dict(where=s["id"], kind="quote", text=str(t[2])[:120]))
    total = quotes + figures
    found = total - len(missing)
    return dict(quotes=quotes, figures=figures, found=found, total=total, missing=missing,
                terms_without_quote=terms_without_quote,
                ratio=(found / total if total else 0.0),
                ok=total > 0 and not missing and not terms_without_quote)


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    spec = json.load(open(argv[1], encoding="utf-8"))
    res = verify(spec, open(argv[2], encoding="utf-8", errors="replace").read())
    if "--json" in argv:
        print(json.dumps(res, indent=1, ensure_ascii=False))
    else:
        for m in res["missing"]:
            print(f"NOT FOUND  {m['kind']:6} {m['where']}: {m['text']}")
        for t in res["terms_without_quote"]:
            print(f"NO QUOTE   term   {t}")
        print(f"{res['found']}/{res['total']} quotes and figures found in the source; "
              f"{len(res['terms_without_quote'])} key term(s) without a quote")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
