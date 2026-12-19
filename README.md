# Gardenia Automata ⚘

An art project (work in progress). Each garden is a sticker placed in public
space. Anyone can scan the sticker with a phone camera and see a 3D garden
inside it, growing as time passes. You can walk past the sticker every day and
see the garden growing.

**Live:** https://garden.v-e-v.org/

The plants come from a rewritten 1997 PlantStudio by Cynthia F. Kurtz and Paul
D. Fernhout — updated to run headless (growth simulation + GLB export) and as a
Blender addon (plant arrangement). The AR layer is built with 8th Wall Studio.

## What it is

- **Gardens** (`gardens/<slug>/`) — each garden is a self-contained 8th Wall
  Studio project (webpack build, image tracking, PostFX) deployed at `/<slug>/`.
- **Shared engine** (`core/`) — the single source of truth for build config and
  shared runtime modules; copied into every garden by `scripts/sync_core.py`.
- **Plant GLB pipeline** — `scripts/plant_glb.py` regenerates per-day plant
  GLBs from JSON configs (`grow.yml`, currently disabled — gardens use staged
  growth instead).

## Repository layout

| Path | What |
|---|---|
| `core/` | Shared engine: webpack config, PostFX, staged growth, camera guard, new-garden template |
| `gardens/<slug>/` | One 8th Wall Studio project per garden (assets, scene, image targets) |
| `gardens.json` | Garden registry: dir → slug, title, welcome page flag |
| `scripts/` | `sync_core.py`, `new_garden.py`, plant GLB regenerator, compare/audit tooling |
| `plantstudio_blender/` | Pure-Python core + plant data used by the growth pipeline and CI tests |
| `.github/workflows/` | `deploy.yml` (Pages deploy), `grow.yml` (daily growth), `test-addon.yml` (core tests) |
| `AGENTS.md` | Commit rules for AI agents working in this repo |

## Adding a new garden

Or skip the CLI: double-click `garden.bat` in the repo root — a menu that runs
the same steps (new garden, register targets, sync core, open garden folder).

```bash
python scripts/new_garden.py rudbeckia-hirta --title "Rudbeckia hirta"
```

This copies `core/template/` into `gardens/rudbeckia-hirta/`, syncs the shared
engine, runs `npm install`, registers the garden in `gardens.json`, and prints
the Studio steps.

The sticker target is generated from the sticker image without Studio (the
official 8th Wall image-target CLI wrapped; same files Studio creates):

```bash
python scripts/add_image_target.py rudbeckia-hirta sticker.png --crop 649,152,1212
```

`--crop left,top,width` is the tracked box in the sticker's pixels — always a
3:4 box (`height = width × 4/3`); omit `--crop` for the CLI's default crop.
The target gets the name `<slug>-sticker`, which the template scene's `Garden`
object already references. Targets added in Studio instead are wired with
`python scripts/new_garden.py --register-target <slug>`. Both paths rewrite
`gardens/<slug>/src/targets.js` — the list
`XR8.XrController.configure({imageTargetData})` receives.

## Editing the shared engine

Edit `core/`, then:

```bash
python scripts/sync_core.py            # copy core/ into every garden
python scripts/sync_core.py --check    # fail if a garden copy drifted
```

Never edit the synced copies inside `gardens/<slug>/` directly
(`config/`, `src/postfx.js`, `src/postfx-init.js`, `src/growth.js`,
`src/camera-guard.js`).

## Blender → 8th Wall: units and placement

The image target's local space in Studio is a **3:4 rectangle 1.0 wide × 1.3333
tall**, centred at the origin (0,0,0), lying in the XY plane (X right, Y up,
Z toward the viewer — the camera side).

Model in the same space in Blender, so nothing needs adjusting in Studio:

- sticker reference rectangle: **1.0 × 1.3333 Blender metres**, centred at the
  world origin, standing in the XZ plane, front facing **−Y** (Blender front view);
- 1 Blender metre = the full sticker width: place and scale everything against
  that plate (a plant twice as tall as the sticker is 2.67 m tall);
- export glTF/GLB with default "+Y up" (Blender Z-up → glTF Y-up);
- in the garden scene the plant object under `Garden` (image target) has
  position 0, rotation 0, **scale 1** — the exported file lands exactly where
  you modelled it. `background.glb` / `hider.glb` are fixed furniture; don't touch them.

The template scene follows this rule: `Garden` = image target entity with
identity transform, `{{SLUG}}.glb` = plant slot with identity transform.

### Where exported files go

| What | Blender export | Put it here | Ends up in |
|---|---|---|---|
| board | `background.glb` | `core/assets/background.glb` | every garden `src/assets/` |
| hider | `hider.glb` | `core/assets/hider.glb` | every garden `src/assets/` |
| plant | `<slug>.glb` | `gardens/<slug>/src/assets/plants/<slug>.glb` | that garden only |

After replacing a shared file run `python scripts/sync_core.py` (or `garden.bat`
→ `4`) — it lands in every garden's `src/assets/` (legacy `thesunkenblimp` has
`"core_assets": false` and keeps its own furniture). Export format: glTF Binary
(`.glb`), Selection only, keep the file names — names are what the scene
objects point at.

## Growth model

- **Staged growth** — `gardens/<slug>/src/growth-config.json`:
  `mode: "stages"`, `count` stage GLBs, `window_minutes` per stage, `asset`
  template (`assets/gardens/garden_stage_{nn}.glb`), `planted_key`
  (`garden_planted_<slug>`, set by the welcome page). `mode: "none"` disables.
- **Per-plant growth** (legacy) — one config per plant with `species`, `seed`
  and strict ISO `planted_date`; `plant_glb.py` exports the plant at
  `age = today − planted_date`. `plant_id = lowercase(species)_<seed>`.

## The addon

The growth simulation comes from the
[**PlantStudio Blender addon**](https://github.com/vitvinv/plantstudio-blender)
(63 species, deterministic seeds, GLB export, animation; Blender 4.2 + 5.x).

## Development

- Sync shared engine: `python scripts/sync_core.py`
- New garden: `python scripts/new_garden.py <slug> --title "..."` (see above)
- Build one garden: `cd gardens/<slug> && npm ci && npm run build`
- GLB regeneration: `python scripts/plant_glb.py [--plants-dir DIR] [--day YYYY-MM-DD] [--no-compress]`
- Core tests: `python -m pytest plantstudio_blender/tests/`
- Garden docs: `gardens/<slug>/README.md`
