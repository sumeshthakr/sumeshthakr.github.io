# CLAUDE.md

Portfolio site for Sumesh Thakur, an AI developer in Toronto. Static files on GitHub Pages. No build step.

`claimcheck/` is a separate Python project. Its tests run with `pytest` from inside that folder.

Run it with `python3 -m http.server 8000`.

## How the map works

- `site.js` draws one canvas that stays fixed behind the hero and the four city sections.
- Each section has `data-stop`. Scroll position becomes a number: 0 is Canada, 1 Toronto, 2 Halifax, 3 Vancouver, 4 Winnipeg. Between whole numbers the camera flies.
- `COLORS` holds the sea, land and park colours for each stop. `STOPS` holds coordinates and place labels.
- `map-data.js` is `window.MAP`. City shapes are in image pixels, with `x`, `y` (Mercator degrees) and `d` (degrees per pixel) to place them.
- With reduced motion on, the map jumps between stops instead of flying.

## Writing

- Plain words, short sentences, no buzzwords.
- Keep the Trajekt text generic: no products, customers or numbers.
- Only list projects and tools that are real and public.
- Keep the OpenStreetMap credit in the footer. The licence requires it.
