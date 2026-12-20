#!/usr/bin/env python3
"""Generate 8th Wall image-target files for a garden from a sticker image.

Wraps the official 8th Wall image-target CLI (`npx @8thwall/image-target-cli`)
so it runs non-interactively, then registers the target in the garden's
src/targets.js. Result: the garden opens in 8th Wall Studio with the sticker
already in place — no manual Image Target upload needed.

Usage:
  python scripts/add_image_target.py <slug> <image> [--crop L,T,W] [--name NAME] [--force]

  slug      garden slug from gardens.json
  image     sticker artwork (PNG/JPG) — for a square sticker sheet the
            trackable region is still a 3:4 box: either pass --crop around the
            artwork, or leave it out for the CLI's centered 3:4 default
  --crop    tracking box in ORIGINAL image pixels: left,top,width
            (or left,top,width,height). 8th Wall targets are always a 3:4
            portrait (or 4:3 landscape) box: a 3-number crop gets
            height = round(width * 4 / 3); a 4-number crop is validated against
            that ratio.
  --name    target name (default "<slug>-sticker" — the name the garden
            template's Garden object references in src/.expanse.json)
  --force   overwrite an existing target with the same name

The CLI outputs <name>.json + _original/_cropped/_luminance/_thumbnail images
into gardens/<slug>/image-targets/.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import new_garden  # noqa: E402  (reuses find_entry + register_targets)
import sync_core  # noqa: E402

ROOT = sync_core.ROOT
CLI_SPEC = "@8thwall/image-target-cli@latest"


def parse_crop(text: str):
    parts = [int(p.strip()) for p in text.split(",")]
    if len(parts) == 3:
        left, top, width = parts
        height = round(width * 4 / 3)
    elif len(parts) == 4:
        left, top, width, height = parts
    else:
        raise SystemExit("ERROR: --crop accepts left,top,width[,height]")

    if height > width:
        if abs(height - round(width * 4 / 3)) > 2:
            raise SystemExit(
                f"ERROR: portrait crop must be 3:4 — with width {width} height must be "
                f"{round(width * 4 / 3)} (got {height})")
        orientation = "portrait"
    else:
        if abs(width - round(height * 4 / 3)) > 2:
            raise SystemExit(
                f"ERROR: landscape crop must be 4:3 — with height {height} width must be "
                f"{round(height * 4 / 3)} (got {width})")
        orientation = "landscape"
    return left, top, width, height, orientation


def clean_arg(value):
    """cmd.exe drag & drop wraps paths in quotes; tolerate that."""
    return None if value is None else value.strip().strip('"').strip("'")


def generate_target(slug: str, image, crop=None, name=None, force=False):
    """Generate target files for a garden and register them. Raises SystemExit on failure."""
    slug = clean_arg(slug)
    image = clean_arg(image)
    crop = clean_arg(crop)

    _, entry = new_garden.find_entry(slug)
    if not entry:
        raise SystemExit(f"ERROR: unknown garden '{slug}' (not in gardens.json)")
    garden = ROOT / entry["dir"]
    if not garden.is_dir():
        raise SystemExit(f"ERROR: garden dir not found: {garden}")

    img = Path(image).expanduser().resolve()
    if not img.is_file():
        raise SystemExit(f"ERROR: image not found: {img}")

    name = name or f"{slug}-sticker"
    targets_dir = garden / "image-targets"
    targets_dir.mkdir(parents=True, exist_ok=True)
    existing = sorted(targets_dir.glob(f"{name}.*"))
    if existing and not force:
        raise SystemExit(f"ERROR: target '{name}' already exists in {targets_dir} "
                         f"(use --force to overwrite)")

    if not shutil.which("npx"):
        raise SystemExit("ERROR: npx not found on PATH (Node.js is required for the 8th Wall target CLI)")

    # The CLI refuses to overwrite its own output, so --force clears the old files first
    # (they are tracked in git, so the previous version stays recoverable).
    for old in sorted(targets_dir.glob(f"{name}.*")) + sorted(targets_dir.glob(f"{name}_*")):
        old.unlink()

    answers = [str(img), "1"]
    if crop:
        left, top, width, height, orientation = parse_crop(crop)
        # The CLI derives the 3:4 box from `width` for portrait crops and from
        # the long side for landscape crops (see image-target-cli/interactive.js).
        answers += ["n", orientation, str(top), str(left), str(width)]
        print(f"crop: left={left} top={top} width={width} height={height} ({orientation})")
    else:
        answers += ["y"]
    answers += [str(targets_dir), name]

    payload = "\n".join(answers) + "\n"
    print(f"generating target '{name}' from {img.name} …")
    proc = subprocess.run(["npx", "--yes", CLI_SPEC], input=payload, text=True,
                          capture_output=True, cwd=str(ROOT), shell=(sys.platform == "win32"))
    if proc.returncode != 0 or not (targets_dir / f"{name}.json").exists():
        print(proc.stdout[-4000:])
        print(proc.stderr[-4000:], file=sys.stderr)
        raise SystemExit("ERROR: image-target CLI failed")

    meta = json.loads((targets_dir / f"{name}.json").read_text(encoding="utf-8"))
    props = meta.get("properties", {})
    print(f"target '{name}': {props.get('width')}x{props.get('height')} crop "
          f"at ({props.get('left')},{props.get('top')}) of "
          f"{props.get('originalWidth')}x{props.get('originalHeight')}")
    for p in sorted(targets_dir.glob(f"{name}*")):
        print("  " + p.name)

    new_garden.register_targets(slug, garden)
    print(f"\nDone. Open {garden} in 8th Wall Studio — the target is already in place.")
    return name


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate an 8th Wall image target for a garden.")
    parser.add_argument("slug", help="garden slug (from gardens.json)")
    parser.add_argument("image", help="sticker image file")
    parser.add_argument("--crop", default=None, help="left,top,width[,height] in original pixels")
    parser.add_argument("--name", default=None, help="target name (default <slug>-sticker)")
    parser.add_argument("--force", action="store_true", help="overwrite existing target files")
    args = parser.parse_args(argv)
    generate_target(args.slug, args.image, crop=args.crop, name=args.name, force=args.force)
    return 0


if __name__ == "__main__":
    sys.exit(main())
