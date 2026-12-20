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
`growth-config.json`.

- `scripts/site/garden.css` — shared design system: tokens (ink `#111`, muted
  `#555`, hairline `rgba(33,33,33,.14)` — same as v-e-v.org), header with the
  brand mark and EN/RU switch, type scale, pill button + ghost button, text
  links, code field, card grid (2 cols → 3 cols at 640 px), plant block, print
  styles. One column width everywhere: `--measure: 34rem` (cards page: 44rem).
- `scripts/site/garden.js` — plain script: EN/RU switch (`window.GARDEN_I18N`,
  remembered in `localStorage.garden_lang`), `data-i18n` / `-href` / `-aria` /
  `-alt` filling, sticker-code unlock, plant block fill, growth-clip toggle,
  print button. Codes are checked with PBKDF2 via `crypto.subtle`.
- `scripts/site/plant-card.js` — ES module loaded by a dynamic import only when
  a card is opened: draws the garden's own `plant.glb` with three.js
  (`scripts/site/vendor/three`, copied to `/vendor/three/`), slow turntable +
  drag, pauses off-screen / hidden tab, still frame under reduced motion. If it
  fails the card keeps the name strip (`card--nogl`).
- Templates: `root-index.html` (cards page), `welcome-weekly.html` (plant
  intro), `print.html` (printable sticker), `welcome.html` (unchanged legacy
  intro for `"welcome": true` gardens — thesunkenblimp).
- `scripts/site/plants.json` — per coded garden: EN/RU name and description,
  Wikipedia link per language, growth clip + poster file names.
- `scripts/site/cards/*.webp` — card art (640 px, q78); `media/` — growth clips
  (h264, `+faststart`) and posters (`<slug>-grow-poster.webp`, 540 px);
  `print/<slug>.webp` — 1200 px sticker art for the print page.
- `scripts/site_codes.py` — sticker code → `gardens.json` `"code"` block:

      python scripts/site_codes.py ranunculus 6682-5488   # print the block, paste it
      python scripts/site_codes.py ranunculus             # re-derive from .agents/codes.local.json

  `gardens.json` stores only `{salt, hash, iter}` (8-byte salt, PBKDF2-HMAC-
  SHA256, 200000 iterations, 8 bytes); the plain code lives on the sticker and
  in the gitignored `.agents/codes.local.json`. The root page derives the same
  hash and compares; nothing is stored server-side, opened cards live in
  `localStorage.gardenia_opened`.
- A plant page accepts `?age=0..6` (0 = Monday) to override the day label and
  forwards the query string to `app.html`.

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
