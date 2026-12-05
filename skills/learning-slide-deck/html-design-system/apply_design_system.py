#!/usr/bin/env python3
"""Inject the shared learning-deck design system into one or more deck HTML files.

Usage:  python3 apply_design_system.py "Deck 1.html" "Deck 2.html" [--tw tw-fallback.css]

Idempotent: everything it adds sits between <!-- DS:...:BEGIN/END --> markers
and is replaced on every run. It never touches slide text, numbers or formulas;
the only HTML edits are the cosmetic fixes listed in FIXES below.
"""
import re, sys, json, pathlib

HERE = pathlib.Path(__file__).resolve().parent
CSS = (HERE / 'deck-system.css').read_text(encoding='utf-8')
JS = (HERE / 'deck-system.js').read_text(encoding='utf-8')

# Cosmetic, content-neutral fixes (old -> new), applied only if 'old' is present.
# Keep this list generic; put fixes for one particular deck in a copy of this script.
FIXES = [
    # fa-grid-2 is a Font Awesome Pro icon: it renders blank with the free CDN build.
    ('fa-solid fa-grid-2', 'fa-solid fa-table-cells-large'),
]

def block(name, body):
    return f'<!-- DS:{name}:BEGIN -->\n{body}\n<!-- DS:{name}:END -->'

def put(html, name, body, anchor, before=True):
    pat = re.compile(rf'<!-- DS:{name}:BEGIN -->.*?<!-- DS:{name}:END -->', re.S)
    b = block(name, body)
    if pat.search(html):
        return pat.sub(lambda m: b, html)
    i = html.index(anchor) if before else html.index(anchor) + len(anchor)
    return html[:i] + b + '\n' + html[i:]

def main():
    args = sys.argv[1:]
    tw = None
    if '--tw' in args:
        k = args.index('--tw'); tw = pathlib.Path(args[k + 1]).read_text(encoding='utf-8'); del args[k:k + 2]
    for f in args:
        p = pathlib.Path(f); html = p.read_text(encoding='utf-8')
        n = 0
        for old, new in FIXES:
            if isinstance(old, re.Pattern):
                html, c = old.subn(new, html); n += c
            elif old in html:
                html = html.replace(old, new); n += 1
        if tw is not None:
            # Offline fallback: only used when cdn.tailwindcss.com did not load.
            fb = ('<script>if(!window.tailwind){window.tailwind={};document.write('
                  + json.dumps('<style id="tw-offline">' + tw + '</style>').replace('</', '<\\/') + ');}</script>')
            html = put(html, 'TW-FALLBACK', fb, '<script src="https://cdn.tailwindcss.com"></script>', before=False)
        html = put(html, 'CSS', '<style id="deck-system">\n' + CSS + '\n</style>', '</head>')
        html = put(html, 'JS', '<script id="deck-system-js">\n' + JS + '\n</script>', '</body>')
        p.write_text(html, encoding='utf-8')
        print(f'{p.name}: {n} fixes, design system injected')

if __name__ == '__main__':
    main()
