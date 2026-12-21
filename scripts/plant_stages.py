#!/usr/bin/env python3
"""Regenerate the 7 day stages (GLB) the plant page shows in three.js.

    python scripts/plant_stages.py            # all gardens in STAGES
    python scripts/plant_stages.py ranunculus # one garden

Each stage is the plant grown with the PlantStudio core (scripts/plant_glb.py,
no Draco, no decimation) at a given age in days, written to
scripts/site/growth/<slug>/<n>.glb (n = 1..7, Monday..Sunday).

The ages below are the ones that match the AR plants in the .blend:
buttercup_5957 is the buttercup at day 57 (5131 v) and black-eyed_Susan_4118 is
the Wildflowers-library 'black-eyed Susan' (lowercase b — NOT the 'Black-eyed
Susan' entries of the other .pla files, those are a different, orange-flowered
plant) at day 58 (1507 v / 1908 f, exactly the AR counts and palette). The AR
scene holds three copies of the Susan, placed with the node transforms of the
garden's plant.glb — the page viewer re-applies those. The last day is always
the AR plant; the earlier days are spread so the week reads as sprout -> full
bloom and Monday's sprout is still big enough to see in AR.

Generated GLBs carry vertex colours and no material: the page viewer sets
metalness 0 / DoubleSide, otherwise the glTF default (metalness 1) renders
them dark.
"""
import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "scripts" / "site" / "growth"
BASE_DATE = dt.date(2026, 12, 14)   # only the differences between days matter

STAGES = {
    # Monday stage 1 has to read as a sprout on a phone in AR (no zoom there):
    # day 3-8 plants are only 5-14 % of the full-bloom height and vanish on
    # the dark sticker, so the week starts at a visible young plant instead.
    # Days picked from tmp/sample_days.py height curve (28 % … 100 %).
    "ranunculus": {"species": "buttercup", "seed": 5957, "days": [16, 23, 30, 37, 44, 51, 57]},
    "rudbeckia-hirta": {"species": "black-eyed Susan", "seed": 4118, "days": [12, 20, 28, 35, 42, 50, 58]},
}


def build(slug):
    cfg = STAGES[slug]
    tmp = ROOT / "tmp" / "stages" / slug
    tmp.mkdir(parents=True, exist_ok=True)
    (tmp / f"{slug}.json").write_text(json.dumps({
        "plant_id": slug,
        "species": cfg["species"],
        "seed": cfg["seed"],
        "planted_date": BASE_DATE.isoformat(),
    }) + "\n", encoding="utf-8")

    out_dir = OUT / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    for n, day in enumerate(cfg["days"], start=1):
        day_str = (BASE_DATE + dt.timedelta(days=day)).isoformat()
        r = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "plant_glb.py"),
             "--plants-dir", str(tmp), "--day", day_str,
             "--no-compress", "--no-decimate"],
            cwd=ROOT, capture_output=True, text=True,
        )
        line = next((l for l in r.stdout.splitlines() if f"[{slug}]" in l), "")
        glb = tmp / f"{slug}.glb"
        if r.returncode != 0 or not glb.is_file():
            raise SystemExit(f"plant_stages: {slug} stage {n} (day {day}) failed:\n{r.stdout}\n{r.stderr}")
        dst = out_dir / f"{n}.glb"
        shutil.copyfile(glb, dst)
        print(f"{slug} stage {n} (day {day}): {dst.stat().st_size // 1024} KB  {line.strip()}")


def main():
    wanted = sys.argv[1:] or list(STAGES)
    for slug in wanted:
        if slug not in STAGES:
            raise SystemExit(f"plant_stages: unknown garden {slug!r} (have: {', '.join(STAGES)})")
        build(slug)


if __name__ == "__main__":
    main()