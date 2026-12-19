#!/usr/bin/env python3
"""Sync the shared engine (core/) into every garden folder.

`core/` is the single source of truth for the build config and the shared
runtime modules; each `gardens/<slug>/` stays a self-contained 8th Wall Studio
project (the Desktop app opens the folder as-is). Run this after editing
anything under `core/`.

Synced:
    core/config/             -> gardens/<slug>/config/
    core/src/postfx.js       -> gardens/<slug>/src/postfx.js
    core/src/postfx-init.js  -> gardens/<slug>/src/postfx-init.js
    core/src/growth.js       -> gardens/<slug>/src/growth.js
    core/src/camera-guard.js -> gardens/<slug>/src/camera-guard.js

Usage:
    python scripts/sync_core.py                 # sync every garden in gardens.json
    python scripts/sync_core.py thesunkenblimp # sync one garden (slug)
    python scripts/sync_core.py --check         # report drift only, exit 1 on drift
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORE = ROOT / "core"
REGISTRY = ROOT / "gardens.json"

# (core-relative source, garden-relative destination)
SYNCED_FILES = [
    ("src/postfx.js", "src/postfx.js"),
    ("src/postfx-init.js", "src/postfx-init.js"),
    ("src/growth.js", "src/growth.js"),
    ("src/camera-guard.js", "src/camera-guard.js"),
]
# whole directories copied recursively
SYNCED_DIRS = ["config"]

# Shared furniture (board + hider) — the same in every garden that opts in.
# Legacy gardens opt out with "core_assets": false in gardens.json.
SHARED_ASSET_FILES = [
    ("assets/background.glb", "src/assets/background.glb"),
    ("assets/hider.glb", "src/assets/hider.glb"),
]

# template/ is scaffold material for new_garden.py — never synced into gardens
IGNORED_TOP = {"template", "README.md"}


def load_gardens():
    """Entries of gardens.json as-is (list of dicts)."""
    data = json.loads(REGISTRY.read_text(encoding="utf-8"))
    return data.get("gardens", [])


def save_gardens(data):
    REGISTRY.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def garden_dir(entry):
    return ROOT / entry["dir"]


def _rel_files(base: Path):
    return sorted(p.relative_to(base) for p in base.rglob("*") if p.is_file())


def sync_garden(garden: Path, check: bool = False, shared_assets: bool = True):
    """Copy core/ into one garden folder. Returns list of drift descriptions."""
    drift = []

    def sync_one(src: Path, dst: Path):
        rel = str(dst.relative_to(ROOT))
        if check:
            if not dst.exists() or dst.read_bytes() != src.read_bytes():
                drift.append(rel)
            return
        if dst.exists() and dst.read_bytes() == src.read_bytes():
            return
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src.read_bytes())
        drift.append(rel)

    pairs = list(SYNCED_FILES) + (SHARED_ASSET_FILES if shared_assets else [])
    for src_rel, dst_rel in pairs:
        sync_one(CORE / src_rel, garden / dst_rel)

    for dir_rel in SYNCED_DIRS:
        src_dir = CORE / dir_rel
        dst_dir = garden / dir_rel
        for rel in _rel_files(src_dir):
            sync_one(src_dir / rel, dst_dir / rel)
        if check:
            for rel in _rel_files(dst_dir):
                if not (src_dir / rel).exists():
                    drift.append(f"{dst_dir / rel} (extra file not in core/{dir_rel}/)")

    return drift


def main(argv=None):
    parser = argparse.ArgumentParser(description="Sync core/ into garden folders.")
    parser.add_argument("slugs", nargs="*", help="garden slug(s); default: all gardens in gardens.json")
    parser.add_argument("--check", action="store_true",
                        help="report drift without writing; exit 1 if anything differs")
    args = parser.parse_args(argv)

    if not CORE.is_dir():
        print(f"ERROR: core/ not found at {CORE}")
        sys.exit(1)

    gardens = load_gardens()
    wanted = set(args.slugs)
    targets = [g for g in gardens if not wanted or g.get("slug") in wanted]
    missing = wanted - {g.get("slug") for g in targets}
    if missing:
        print(f"ERROR: unknown garden slug(s): {', '.join(sorted(missing))}")
        sys.exit(1)

    total_drift = 0
    for entry in targets:
        gdir = garden_dir(entry)
        slug = entry.get("slug")
        if not gdir.is_dir():
            print(f"skip {slug}: {gdir} does not exist")
            continue
        drift = sync_garden(gdir, check=args.check, shared_assets=entry.get("core_assets", True))
        total_drift += len(drift)
        if args.check:
            if drift:
                print(f"{slug}: DRIFT")
                for d in drift:
                    print(f"  - {d}")
            else:
                print(f"{slug}: in sync")
        else:
            if drift:
                print(f"{slug}: updated {len(drift)} file(s)")
                for d in drift:
                    print(f"  - {d}")
            else:
                print(f"{slug}: already in sync")

    if args.check and total_drift:
        print(f"\n{total_drift} drifted file(s) — run `python scripts/sync_core.py`")
        sys.exit(1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
