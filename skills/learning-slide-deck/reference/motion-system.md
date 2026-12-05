# Design and motion system

One set of rules for how every slide looks and moves, so that slides with the same job behave
the same way from the first slide to the last. Animation exists to guide attention in reading
order, never to decorate.

It ships in two forms:

| Where | For | How it is applied |
|---|---|---|
| `scripts/build_deck.py` (CSS and JS inside the builder) | decks built from a spec with this skill | automatically, on every build |
| `html-design-system/` | existing single-file Tailwind decks (`#deck-viewport > .slide`, `.active` / `.prev-out`, global `goToSlide`) | `python3 html-design-system/apply_design_system.py deck.html [--tw html-design-system/tw-fallback.css]` |

Both use the same tokens and rules.

## Tokens

| Token | Value | Use |
|---|---|---|
| ease-out | `cubic-bezier(0.22, 1, 0.36, 1)` | slide change, block entrance |
| ease-in-out | `cubic-bezier(0.65, 0, 0.35, 1)` | state changes (blackout) |
| fast | 160 ms | hover, button press |
| base | 320 ms | answer reveal, emphasis |
| slide | 450 ms | slide-to-slide transition |
| enter | 480 ms | content block entrance |
| stagger | starts at 60 ms, +80 ms per block, at most 6 steps (0.54 s) | sequential reveal |
| travel | 24 px horizontal (slide), 12 px vertical (block) | |

Colours: espresso `#0B3B2E` (titles, counters, table heads), forward/blue `#1B365D` (Review links),
futures/green `#00704A` (Practice links), gold `#C89B3C` (key figures, focus ring, progress),
canvas `#F5F7F6`, ink `#10201C`, red `#B91C1C` only for exam traps. Type at the 1280x720
stage: eyebrow 13 px upper case, title 26 to 28 px serif or bold, body 13 to 15 px, nothing
below 13 px in the builder (the checker enforces it). Panels 16 px radius, cards 12 px.

## Rules

1. **Slide change**: fade plus a 24 px slide in the direction of travel (forward from the right,
   back from the left). No scaling: scaled text blurs on projectors.
2. **Content entrance**: blocks appear in reading order: header, then each column of a
   two-column grid, then the cards of a column stack. Same timing on every slide.
3. **Jumps** (Formula Guide key, overview, Home/End, links further than one slide) show the
   target at once, with no cascade to wait for.
4. **Revisits** replay the entrance; nothing stays half-visible.
5. **Answers and feedback** fade in over 320 ms when shown.
6. **Looping effects** must stop: a pulse runs at most three times; flow lines pause when
   their slide is hidden.
7. **Hidden slides are inert**: Tab never lands on a button of another slide.
8. **Reduced motion** (`prefers-reduced-motion`): no travel, 120 ms fades, no loops.
9. **Scroll panels** show a thin scrollbar and a fading bottom edge while more is below.
10. **Big grids of questions** (mock check) enter as one block, not ten steps.

## Presenter keys

Right / Space / PageDown: next. Left / PageUp: previous. Home / End. G: Formula Guide.
B or `.`: black screen; the next key only removes it. Keys typed in an input or select, and
Space or Enter on a focused button, belong to that control and never change the slide.

## Notes for `html-design-system/`

- The script is idempotent: everything it adds sits between `<!-- DS:...:BEGIN/END -->`
  markers and is replaced on every run. Run it again after any rebuild of the deck.
- `--tw tw-fallback.css` embeds a compiled Tailwind stylesheet that is used only when
  `cdn.tailwindcss.com` fails to load, so the deck still lays out offline. The bundled file
  was compiled for one pair of decks; for another deck recompile it with Tailwind v3
  (`content` = the deck file) so that every class it uses is included.
- Fonts and Font Awesome still come from their CDNs; offline they fall back to system fonts
  and icons are missing.
