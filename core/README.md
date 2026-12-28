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

Target space (what 8th Wall Studio shows, not the 3:4 tracking crop): the
origin is the CENTRE OF THE WHOLE SQUARE STICKER SHEET and the sheet is 1.0
wide, so 1 unit = the sheet width (1920 px). Y up, Z toward the camera. The
printed photo panel is therefore ~0.63 wide and sits ~0.153 right of the origin.

Blender: `core/blender/gardenia-automata.blend` keeps the sticker sheet
(`STICKER_ART_ref`, centred on the world origin) and everything is modelled
against it; the `background` box has the outline of the photo panel. Never
export by hand: run

    blender.exe -b core/blender/gardenia-automata.blend --python core/blender/export_garden.py
    ... -- ranunculus            # one job only; `-- --out DIR` writes elsewhere

It multiplies every export by 1 / sheet size (about the origin), exports +Y up,
applies modifiers (`export_apply`: the `background` Bevel = rounded corners and
the Smooth-by-Angle shading) and makes `background` unlit black
(KHR_materials_unlit, no shading). Jobs and output paths are listed at the top
of the script: `background` -> `core/assets/background.glb`, `hider` ->
`core/assets/hider.glb`, one plant job per garden ->
`gardens/<slug>/src/assets/plants/<slug>.glb`. (The weekly models of a garden with
a `clump` in `scripts/plant_stages.py` ignore that file.) The scene objects all sit at
position 0 / scale 1 in Studio, so whatever is exported lands where modelled.
The 3:4 crop in the target json (`add_image_target.py --crop`) only decides what
is tracked; it does not move the origin. `sticker_plate.py` is the older
crop-centred helper and does not match this layout.

`hider.glb` is the `.blend` `hider` object exported with its faces RECALCULATED
OUTWARD (`faces_outward` in the jobs table; only the exported copy is touched).
The Studio `hider` material is a MeshBasicMaterial with `colorWrite=false` and
front-side culling, so only front faces write depth and hide what is behind
them. The shell is modelled with inward normals for Blender (like the board),
and exported as-is it occludes nothing — the black board's outer walls then show
from an angle. The object is a shell around the `background` board: a front ring
whose hole follows the board's mouth outline (rounded corners), side/top/bottom
walls and a back wall.

Per-garden files (never synced — edit in the garden):
`src/app.js`, `src/growth-config.json`, `src/fx-config.json`, `src/index.html`,
`src/targets.js`, `src/.expanse.json`, `src/assets/`, `image-targets/`,
`package.json`, `tsconfig.json`, `.gitattributes`.
