# Gardenia Automata ⚘

I make stickers with digital plants inside and put them up in public places.
Find one, point your phone camera at it, open the link, and a 3D flower appears
on the sticker. It grows over a week: a sprout on Monday, full bloom on Sunday,
and on Monday it starts over.

You can come back to the sticker any day to see how it has grown. You can also
type the code from the sticker into garden.v-e-v.org, watch the plant there and
collect the others. Or print the sticker and plant that flower somewhere else.

This is a work in progress.

Live: https://garden.v-e-v.org/

The plants come from PlantStudio, a 1997 program by Cynthia F. Kurtz and Paul
D. Fernhout. I rewrote it to run headless (growth simulation and GLB export)
and as a Blender addon for arranging plants. The AR part is built with
8th Wall Studio.

## Repository layout

| Path | What |
|---|---|
| `core/` | Shared engine and the only source of build config and runtime modules: webpack config, PostFX, weekly growth, camera guard, new-garden template. `scripts/sync_core.py` copies it into every garden |
| `gardens/<slug>/` | One self-contained 8th Wall Studio project per garden (webpack build, image tracking, PostFX, assets, scene, image targets), deployed at `/<slug>/` |
| `gardens.json` | Garden registry: dir → slug, title, welcome page type, code hash |
| `scripts/` | `sync_core.py`, `new_garden.py`, `build_site.py`, `plant_stages.py` (the weekly models), plant GLB regenerator |
| `scripts/site/` | The pages of garden.v-e-v.org: cards, sticker instructions, plant and print pages |
| `plantstudio_blender/` | Pure-Python core and plant data for the growth pipeline and CI tests |
| `.github/workflows/` | `deploy.yml` (Pages deploy), `grow.yml` (daily growth, currently disabled because gardens use weekly growth), `test-addon.yml` (core tests) |
| `AGENTS.md` | Commit rules for AI agents working in this repo |

## Adding a new garden

```bash
python scripts/new_garden.py rudbeckia-hirta --title "Rudbeckia hirta"
```

This copies `core/template/` into `gardens/rudbeckia-hirta/`, syncs the shared
engine, runs `npm install`, registers the garden in `gardens.json`, and prints
the Studio steps.

If you would rather skip the CLI, double-click `garden.bat` in the repo root. Its
menu runs the same steps (new garden, register targets, sync core, open garden
folder).

The sticker target is generated from the sticker image without Studio (the
official 8th Wall image-target CLI wrapped; same files Studio creates):

```bash
python scripts/add_image_target.py rudbeckia-hirta sticker.png --crop 649,152,1212
```

`--crop left,top,width` is the tracked box in the sticker's pixels. It is always
a 3:4 box (`height = width × 4/3`); omit `--crop` for the CLI's default crop.
The target gets the name `<slug>-sticker`, which the template scene's `Garden`
object already references. Targets added in Studio instead are wired with
`python scripts/new_garden.py --register-target <slug>`. Both paths rewrite
`gardens/<slug>/src/targets.js`, the list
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

## Blender and 8th Wall: units and placement

The image target's local space in Studio is a **3:4 rectangle 1.0 wide × 1.3333
tall**, centred at the origin (0,0,0), lying in the XY plane (X right, Y up,
Z toward the viewer, which is the camera side).

Model in the same space in Blender, so nothing needs adjusting in Studio:

- sticker reference rectangle: **1.0 × 1.3333 Blender metres**, centred at the
  world origin, standing in the XZ plane, front facing **−Y** (Blender front view);
- 1 Blender metre = the full sticker width: place and scale everything against
  that plate (a plant twice as tall as the sticker is 2.67 m tall);
- export glTF/GLB with default "+Y up" (Blender Z-up → glTF Y-up);
- in the garden scene the plant object under `Garden` (image target) has
  position 0, rotation 0, **scale 1**, so the exported file lands exactly where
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
→ `4`) and it lands in every garden's `src/assets/`. Export format: glTF Binary
(`.glb`), Selection only, keep the file names, because the scene objects point
at them.

## How the plants grow

Each garden has seven stage models, one per weekday. When the page loads,
`src/growth.js` picks the one for the visitor's local day, so there is no
planting date, no wilting and no scheduled job. `python scripts/plant_stages.py`
builds the models; the plant pages of the site show the same files. Add `?age=0` (Monday) to
`?age=6` (Sunday) to the URL to see any day.

The settings are in `gardens/<slug>/src/growth-config.json`: `"mode": "weekly"`,
`"count": 7` and the `asset` name template. `"mode": "none"` turns growth off.

## The addon

The growth simulation comes from the
[PlantStudio Blender addon](https://github.com/vitvinv/plantstudio-blender)
(63 species, deterministic seeds, GLB export, animation; Blender 4.2 + 5.x).

`plantstudio_blender/` is a copy of its core and plants. Never edit it here:
change the addon, copy it over, then run `python scripts/plant_stages.py`.

## Development

- Build one garden: `cd gardens/<slug> && npm ci && npm run build`
- GLB regeneration: `python scripts/plant_glb.py [--plants-dir DIR] [--day YYYY-MM-DD] [--no-compress]`
- Tests: `python -m pytest plantstudio_blender/tests/ scripts/`
- Garden docs: `gardens/<slug>/README.md`
