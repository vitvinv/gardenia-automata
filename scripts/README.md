# scripts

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
