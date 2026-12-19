# core — shared engine, gardens are thin

`core/` is the single source of truth for everything the gardens share.
Garden folders (`gardens/<slug>/`) are 8th Wall Studio projects: self-contained
folders the Desktop app opens and `npm run build` compiles.

## What is synced into every garden

`python scripts/sync_core.py` copies these files from `core/` into each
`gardens/<slug>/`:

| From `core/` | To garden | What |
|---|---|---|
| `config/` | `config/` | webpack config + plugins (entry, dev8, asset loader, cache-bust) |
| `src/postfx.js` | `src/postfx.js` | PostFX library (bloom, pixelation, tone map) |
| `src/postfx-init.js` | `src/postfx-init.js` | PostFX bootstrap (`setupPostFX`) |
| `src/growth.js` | `src/growth.js` | staged growth (`setupGrowth`) |
| `src/camera-guard.js` | `src/camera-guard.js` | camera-error overlay (`addCameraErrorGuard`) |
| `assets/background.glb` | `src/assets/background.glb` | shared board fixture (same in every garden) |
| `assets/hider.glb` | `src/assets/hider.glb` | shared hider fixture (scene entity uses material `hider`) |

Legacy gardens keep their own furniture: `"core_assets": false` in `gardens.json`
(`thesunkenblimp`).

Rules:
- Edit the **core** copy, never the garden copy — the next `sync_core.py` overwrites it.
- `python scripts/sync_core.py --check` exits non-zero if any garden copy drifted.
- The synced copies are committed (Studio and CI need them without running sync first).

## template/ — what a new garden starts from

`scripts/new_garden.py` copies `core/template/` to `gardens/<slug>/` and applies
`sync_core.py` on top. Template scene = the full reference scene from Digital
Garden (with its `background.glb` + `hider.glb`), `{{SLUG}}` placeholders:

    Space "Garden"
    ├─ Camera (world/AR, world tracking disabled)
    ├─ Directional Light
    ├─ Ambient Light
    └─ Garden — image target "{{SLUG}}-sticker" (identity transform: pos 0, scale 1)
       └─ Card
          ├─ background.glb (assets/background.glb, synced from core/assets/) — fixture
          │  └─ hider.glb (assets/hider.glb, material: hider, synced) — fixture
          └─ {{SLUG}}.glb — plant slot, identity transform (assets/plants/{{SLUG}}.glb)

All three objects have identity transforms (pos 0, scale 1): whatever is
exported from Blender in the sticker space below lands in place with no tweaks.

Target space = 3:4 box, 1.0 wide x 1.3333 tall, origin at its centre, Y up,
Z toward the camera. Blender: model against a 1.0 x 1.3333 m plate on XZ at
the origin, front facing -Y; 1 m = sticker width; export +Y up -> object at
scale 1, position 0 lands exactly as modelled.
Helper `core/blender/sticker_plate.py` (Blender Scripting -> Run Script) adds
that plate AND the sticker art plane, aligned via the target json's crop
(`GARDEN`/`TARGET` constants at the top) — the tracked area lies exactly under
the plate; use it to fit the hider to the printed artwork.

Working Blender file: `core/blender/gardenia-automata.blend` (sticker art +
plate refs, `background`, `hider`, `black-eyed_Susan_4118(.001/.002)`).
Exports: `background` -> `core/assets/background.glb`, `hider` ->
`core/assets/hider.glb`, all three Susan objects -> `gardens/rudbeckia-hirta/
src/assets/plants/rudbeckia-hirta.glb` (Selection only, glTF Binary, +Y up).

Per-garden files (never synced — edit in the garden):
`src/app.js`, `src/growth-config.json`, `src/fx-config.json`, `src/index.html`,
`src/targets.js`, `src/.expanse.json`, `src/assets/`, `image-targets/`,
`package.json`, `tsconfig.json`, `.gitattributes`.
