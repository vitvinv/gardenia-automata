# scripts

## Site pages (garden.v-e-v.org)

`build_site.py` assembles the published `site/` folder from `scripts/site/` and
the built gardens. The deploy workflow runs `npm run build` in every garden,
copies `gardens/<dir>/dist/` to `site/<slug>/`, then calls the script:

    python scripts/build_site.py --site site
    python scripts/build_site.py --preview tmp/site-preview   # local, no npm build

It renames `site/<slug>/index.html` (the built AR app) to `app.html` and writes
the intro page to `index.html`; placeholders `{{TITLE}} {{SLUG}} {{MODE}}
{{COUNT}} {{ASSET}}` come from `gardens.json` + the garden's
`growth-config.json`. Page map:

- `/` — cards page: code field + one card per coded garden + 10 "planting
  soon" placeholders.
- `/<slug>/` — sticker instruction page (`welcome-weekly.html`), laid out as a
  mobile poster: `⚘` mark → big hero line → "blooms on Sunday…" line → the
  "Open the camera" chip with a camera icon (same chip recipe as the top row,
  48px full width on phones) → fine print about the camera permission; below a
  rule the quiet zone: `<details>` "About this plant" (Wikipedia blurb + link
  from `plants.json`, filled by garden.js via `#plant-data`) and the line
  about the code on garden.v-e-v.org. The top-left chip is "Gardenia Automata"
  → `/`; no footer and no link to `plant.html` (the plant card opens only from
  the cards page). "Open the camera" pre-warms the cache (8th Wall engine,
  runtime, sticker target, today's stage), then goes to `app.html` (`?age=N` is forwarded).
- `/<slug>/plant.html` — the card's page: Wikipedia description + the plant's
  state for today (3D, on a white panel) + "Print the sticker". No
  sticker instructions here (they live on `/<slug>/`).
- `/<slug>/print.html` — printable sticker (print stylesheet keeps only the
  100 × 100 mm art).
- `/thesunkenblimp/` — legacy intro (`welcome.html`, `"welcome": true`).

Design system: `scripts/site/garden.css` copies v-e-v.org's styles.css —
ink `#1f1f1f` / text `#2f2f2f` / muted `#4f4f4f`, hairline `rgba(33,33,33,.14)`,
8px radius; chips are the site's `.tab` / `.detail-back` recipe: 11px/500
Inter, letter-spacing .02em, padding 6px 9px (28px tall), `rgba(255,255,255,.5)`
fill + `blur(18px)`, hover `.85`, pressed `#c2c2c2·.85`. `.btn--lg` is the same
chip with a little more padding (12px). Column: `--measure: 34rem` (cards page
42rem). Always white, whatever the system theme (no `prefers-color-scheme`
rules); only a darkening browser add-on changes that.

Top row (`<header class="site-head">`, sticky, transparent, pointer-events
only on the children): two chips, no bar — the author's name left
(`a.credit` → https://v-e-v.org/, chip with uppercase 11px label, text
"Valentin Vitvinskii") and a round globe chip right (`.lang-globe`, 32px
circle) that toggles EN ⇄ RU. No footer on the root page; subpages keep only
the "← All gardens" / "← Back to the plant" footer link.

- `scripts/site/garden.js` — plain script: EN/RU switch driven by the globe
  button (`window.GARDEN_I18N`, remembered in `localStorage.garden_lang`),
  `data-i18n` / `-href` / `-aria` / `-alt` filling, sticker-code unlock
  (PBKDF2 via `crypto.subtle`), the code mask (the dash is part of the field:
  typing the 4th digit appends `-` and the caret hops over it, pasting
  `6682 5488` works too), card faces showing the plant's stage for today
  (`/cards/<slug>-plant-<1..7>.webp`, `?age=0..6` overrides the weekday), the
  plant block + `paintDay` (week legend `is-today`), print button.
- `scripts/site/plant-view.js` — ES module, loaded by `import('/plant-view.js')`
  only on `plant.html`: shows ONE stage — the flower's state for the day the
  visitor came (Monday = stage 1 sprout ... Sunday = stage 7 full bloom), a
  still frame, no animation, no pointer interaction. It loads today's stage
  plus the full-bloom stage (only to frame the whole week: the sprout stays a
  small figure at the bottom of the same frame). The canvas is transparent
  and sits on `.grow3d__stage` (`--stage-bg`).
  The models are the AR app's own files (`/<slug>/assets/gardens/`), so the
  page and the sticker always show the same plant.
  Under the panel the week is written out as a legend: `Day 1 — … — Day 6 —
  Full Bloom • Come back tomorrow`, today's label underlined (`is-today`,
  `aria-current`).
- `scripts/site/plants.json` — EN/RU name, description, Wikipedia link per
  coded garden, and an optional `turn` (radians) of the plant on its page.
- `scripts/site/cards/<slug>.webp` — the author's card art (640 px);
  `<slug>-plant-1..7.webp` — the opened face per weekday: still renders of the
  day's growth stage (`scripts/render_card.html`, dark ground; 3–43 KB
  each) so cards stay cheap on phones and show the plant as it is today. All
  seven days are shot from one camera framed on the full-bloom stage (the
  same page does it) — no per-day zoom, the sprout stays small at
  the bottom, matching the plant page.
- `scripts/plant_stages.py` — grows the seven stages of a garden and writes
  `gardens/<slug>/src/assets/gardens/garden_stage_01..07.glb`, the only copy:
  the AR app and the plant page both load it. Species, seed and ages are in
  `STAGES` at the top: ranunculus = 'buttercup' seed 5957, days
  [16,23,30,37,44,51,57]; rudbeckia-hirta = the Wildflowers-library
  `'black-eyed Susan'` (lowercase b — the `'Black-eyed Susan'` entries in the
  other .pla files are another, orange-flowered plant), days
  [12,20,28,35,42,50,58], a clump of eleven plants grown from six seeds. Its
  places, turns and sizes are the `clump` list; a garden without one takes them
  from the Blender export in `assets/plants/`. The week
  starts at a visible young plant (28 % of the full height): days 3–8 vanish on
  the dark AR sticker. `--heights` prints the height at each age, to pick the
  days of a new flower. The models are halved with `core/decimate.py` and hold
  no normals, so the viewer shades them flat; the full-bloom buttercup is 61 KB,
  the Susan clump 115 KB (each seed is stored once).
- `scripts/test_plant_stages.py` — fails when a new core would change a flower
  that is already on stickers.
- `scripts/site/print/<slug>.webp` — 1200 px sticker art for the print page.
- Weekly growth is `growth-config.json` `"mode": "weekly"`, `"count": 7` plus
  the scene object `garden_stage_07.glb` (the one stage object the scene
  keeps; `growth.js` swaps its asset per weekday at boot: Monday 01 …
  Sunday 07) — no cron job needed. `?age=0..6` forces a day for testing, the
  pill ("days until bloom: N", on Sunday "blooming") is created by core
  `growth.js`.
- `scripts/site_codes.py` — sticker code → `gardens.json` `"code"` block:

      python scripts/site_codes.py ranunculus 6682-5488   # print the block, paste it
      python scripts/site_codes.py ranunculus             # re-derive from .agents/codes.local.json

  `gardens.json` stores only `{salt, hash, iter}` (8-byte salt, PBKDF2-HMAC-
  SHA256, 200000 iterations, 8 bytes); the plain code lives on the sticker and
  in the gitignored `.agents/codes.local.json`. The root page derives the same
  hash and compares; nothing is stored server-side, opened cards live in
  `localStorage.gardenia_opened`. Accepting a code plays the card-open reveal
  (mirrors v-e-v.org's `detailReveal`): the card jumps to the centre of the
  screen (translate computed from its rect, scaled to fit ≤86% vw / ≤64% vh),
  holds its cover (the sticker photo), flips to the full-bloom render
  (`plant-7`) with a 1.9 s hold, then lands back in the grid where today's
  stage takes over. It plays under `prefers-reduced-motion: reduce` too — the
  main site's reveal is not gated on that either. `?reset=1` forgets the
  opened cards and removes itself from the URL (re-testing). Template asset
  URLs carry `?v=<md5 prefix of garden.css/js/plant-view.js>` (filled by
  build_site) so browsers never keep an old CSS/JS.
- Root page: the `About` disclosure sits right under the title
  (`<details class="about">`, text in the `aboutBody` i18n key), the `⚘` mark
  by the title is the same glyph as the "planting soon" cards
  (`&#x2698;&#xFE0E;`).
- The plant page shows the stage for the visitor's local weekday (0 = Monday
  ... 6 = Sunday = Full Bloom); `?age=0..6` overrides it for checking any day.

## Gardens tooling

- `sync_core.py` — copies the shared engine from `core/` into every garden
  (`config/`, `src/postfx.js`, `src/postfx-init.js`, `src/growth.js`,
  `src/camera-guard.js`). `--check` reports drift and exits 1.
  `python scripts/sync_core.py [slug ...] [--check]`
- `new_garden.py` — creates a new garden from `core/template/`, syncs the
  engine, runs `npm install`, registers it in `gardens.json` and prints the
  Studio steps.
  `python scripts/new_garden.py <slug> --title "Title" [--no-install]`
- `new_garden.py --register-target <slug>` — rewrites
  `gardens/<slug>/src/targets.js` from `gardens/<slug>/image-targets/*.json`
  (idempotent; warns when the scene references a target with no json).
- `update_image_target.py <garden-dir> <canonical-base> [new-base]` — folds a
  Studio-generated suffixed target set back into the canonical name.
- `strip_scene.py <garden-slug> [--dry-run] [--write]` — strips a scene down to
  its entry space tree (drops demo spaces from the Studio starter scene).
- `publish.sh` — commits changed plant GLBs and pushes (`GARDEN_SLUG`, default
  `thesunkenblimp`).

## Headless plant GLB regenerator

`plant_glb.py` grows every plant from its JSON config at `day = today − planted_date`
and writes a Draco-compressed GLB.

## Config format

One file per plant in `gardens/<slug>/src/assets/plants/`:

```json
{
  "plant_id": "daylily_280",
  "species": "Daylily",
  "seed": 280,
  "planted_date": "2026-06-08"
}
```

`planted_date` is **strict ISO `YYYY-MM-DD`** — no tolerant/ambiguous parsing.
DMY values like `2026-15-08` fail the build on purpose. Dates are authored
automatically by the Blender addon's **"export with metadata"** button
(`planted_date = today − age`), never hand-typed.

## Workflow

1. Blender → Plants list → tick the plants to include
2. Set **Age (days)** per plant in the wizard
3. **export with metadata** → writes `{plant_id}.json` per checked plant
   (`plant_id = lowercase {species}_{seed}`, e.g. `daylily_280`)
4. Commit + push → the deploy workflow regenerates GLBs (`plant_glb.py`) and
   builds the site (cache-busting appends `?v=<8-char sha>` to each plant GLB URL)

Duplicate `plant_id`s (same species+seed in two checked plants) are skipped
with a warning by the addon, and the build never overwrites silently.

## Usage

```
python scripts/plant_glb.py [--plants-dir DIR] [--day YYYY-MM-DD] [--no-compress]
```

- `--plants-dir` defaults to the garden in `gardens.json` that has
  `src/assets/plants/*.json` configs (error when ambiguous — pass it explicitly)
- `--day` overrides "today" for deterministic reproduction/CI tests
- `--no-compress` skips the Draco pass (useful when `gltf-transform` is absent)
- exits non-zero if any config fails (bad date, unknown species, empty mesh)