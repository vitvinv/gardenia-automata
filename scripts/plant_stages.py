#!/usr/bin/env python3
"""Build the seven weekly stage models of every coded garden.

    python scripts/plant_stages.py                    # all gardens in STAGES
    python scripts/plant_stages.py ranunculus         # one garden
    python scripts/plant_stages.py ranunculus --heights
        # writes nothing: prints how tall the plant is at different ages,
        # to pick the "days" of a new flower

Monday = garden_stage_01.glb (sprout) ... Sunday = 07 (full bloom), written to
gardens/<slug>/src/assets/gardens/. These files are the only copy: the AR app
(core/src/growth.js) and the plant page (scripts/site/plant-view.js) both load
them. growth-config.json and the scene get ?v=<hash of the files>, so phones
drop an old stage after a rebuild.

Each stage is grown by the PlantStudio core, then halved by core/decimate.py
(looks the same, half the triangles for weak phones). In the file:
  * one primitive and one material per PlantStudio colour (metallic 0,
    roughness 0.6, doubleSided), the look of the Blender export;
  * shared points are stored once and there are NO normals: by the glTF spec the
    viewer then shades every triangle flat. Averaged smooth normals went dark on
    thin petals, and stored flat ones double the file;
  * the nodes repeat the transforms of the garden's assets/plants/<slug>.glb
    (the Blender export), so black-eyed Susan stays a clump of three.
"""
import argparse
import hashlib
import json
import struct
from pathlib import Path

import numpy as np

from plant_glb import (DATA_DIR, ROOT, SpeciesLibrary, TdoLibrary, grow_mesh,
                       simplify_mesh, to_gltf_vertices)

RATIO = 0.5  # 0.2 is visibly rougher

# The ages match the AR plants in the .blend: buttercup_5957 is the buttercup at
# day 57 and black-eyed_Susan_4118 is the Wildflowers-library 'black-eyed Susan'
# (lowercase b, NOT the orange-flowered 'Black-eyed Susan' of the other .pla
# files) at day 58. The last day is always the AR plant. Monday has to read as a
# sprout on a phone: day 3-8 plants are only 5-14 % of the full height and vanish
# on the dark sticker, so the week starts at about 28 % (see --heights).
STAGES = {
    "ranunculus": {"species": "buttercup", "seed": 5957, "days": [16, 23, 30, 37, 44, 51, 57]},
    "rudbeckia-hirta": {"species": "black-eyed Susan", "seed": 4118, "days": [12, 20, 28, 35, 42, 50, 58]},
}


def garden_src(slug):
    return ROOT / "gardens" / slug / "src"


def libraries():
    return (SpeciesLibrary(str(DATA_DIR)),
            TdoLibrary.from_file(str(DATA_DIR / "3D object library.tdo")))


def grow(slug, day, libs):
    cfg = STAGES[slug]
    lib, tdo_lib = libs
    return grow_mesh(lib.get(cfg["species"]), day, cfg["seed"], tdo_lib)


def read_glb(path):
    """(json, binary chunk) of a GLB."""
    raw = Path(path).read_bytes()
    length = struct.unpack("<I", raw[12:16])[0]
    return json.loads(raw[20:20 + length]), raw[28 + length:]


def ar_nodes(slug):
    """Names and transforms of the plants in the garden's Blender export."""
    doc, _ = read_glb(garden_src(slug) / "assets" / "plants" / f"{slug}.glb")
    keep = ("name", "translation", "rotation", "scale")
    return [{k: n[k] for k in keep if k in n} for n in doc["nodes"] if "mesh" in n]


def stage_glb(slug, n, data):
    """The GLB bytes of one stage."""
    points = np.asarray(to_gltf_vertices(data["vertices"]), dtype=np.float32)
    faces = np.asarray(data["faces"])
    colors, group = np.unique(np.asarray(data["face_colors"]), axis=0, return_inverse=True)
    views, accessors, prims, materials, blob = [], [], [], [], b""

    def add(array, target, **accessor):
        nonlocal blob
        raw = array.tobytes()
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(raw), "target": target})
        accessors.append({"bufferView": len(views) - 1, "count": len(array), **accessor})
        blob += raw + b"\x00" * (-len(raw) % 4)
        return len(accessors) - 1

    for c, color in enumerate(colors.tolist()):
        used, index = np.unique(faces[group.ravel() == c], return_inverse=True)
        p = points[used]
        prims.append({
            "attributes": {"POSITION": add(p, 34962, componentType=5126, type="VEC3",
                                           min=p.min(axis=0).tolist(), max=p.max(axis=0).tolist())},
            # shortcut: 16-bit indices, up to 65535 points of one colour
            "indices": add(index.ravel().astype(np.uint16), 34963, componentType=5123, type="SCALAR"),
            "material": c,
        })
        if len(used) > 65535:
            raise SystemExit(f"plant_stages: {slug} stage {n} has too many points for 16-bit indices")
        materials.append({
            "name": "{}_mat_{}_{}_{}".format(slug, *color),
            "doubleSided": True,
            "pbrMetallicRoughness": {"baseColorFactor": [v / 255 for v in color] + [1],
                                     "metallicFactor": 0, "roughnessFactor": 0.6},
        })
    nodes = [{**node, "mesh": 0, "name": f"{node.get('name', slug)}_stage_{n:02d}.{i:03d}"}
             for i, node in enumerate(ar_nodes(slug))]
    doc = json.dumps({
        "asset": {"version": "2.0", "generator": "gardenia-automata plant_stages.py"},
        "scene": 0,
        "scenes": [{"nodes": list(range(len(nodes)))}],
        "nodes": nodes,
        "meshes": [{"name": f"{slug}_stage_{n:02d}", "primitives": prims}],
        "materials": materials,
        "accessors": accessors,
        "bufferViews": views,
        "buffers": [{"byteLength": len(blob)}],
    }, separators=(",", ":")).encode()
    doc += b" " * (-len(doc) % 4)
    return (struct.pack("<4sII", b"glTF", 2, 28 + len(doc) + len(blob))
            + struct.pack("<I4s", len(doc), b"JSON") + doc
            + struct.pack("<I4s", len(blob), b"BIN\x00") + blob)


def stage_file(slug, n):
    return garden_src(slug) / "assets" / "gardens" / f"garden_stage_{n:02d}.glb"


def stage_rev(slug):
    """Short content hash of the seven stage GLBs (cache-busting token)."""
    h = hashlib.sha256()
    for n in range(1, 8):
        h.update(stage_file(slug, n).read_bytes())
    return h.hexdigest()[:8]


def update_refs(slug):
    """Point growth-config.json and the scene object at ?v=<rev>."""
    rev = stage_rev(slug)

    def rewrite(path, change):
        data = json.loads(path.read_text(encoding="utf-8"))
        change(data)
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def config(cfg):
        cfg["asset"] = f"{cfg['asset'].split('?')[0]}?v={rev}"

    def scene(doc):
        for obj in doc["objects"].values():
            src = (obj.get("gltfModel") or {}).get("src") or {}
            if (src.get("asset") or "").startswith("assets/gardens/garden_stage_"):
                src["asset"] = f"{src['asset'].split('?')[0]}?v={rev}"

    rewrite(garden_src(slug) / "growth-config.json", config)
    rewrite(garden_src(slug) / ".expanse.json", scene)
    print(f"{slug}: ?v={rev} (growth-config + scene)")


def build(slug, libs):
    stage_file(slug, 1).parent.mkdir(parents=True, exist_ok=True)
    for n, day in enumerate(STAGES[slug]["days"], start=1):
        full = grow(slug, day, libs)
        data = simplify_mesh(full["vertices"], full["faces"], full["face_colors"], RATIO)
        glb = stage_glb(slug, n, data)
        stage_file(slug, n).write_bytes(glb)
        print(f"{slug} stage {n} (day {day}): {len(full['faces'])} -> {len(data['faces'])} faces, "
              f"{len(glb) / 1024:.0f} KB")
    update_refs(slug)


def print_heights(slug, libs):
    last = STAGES[slug]["days"][-1]
    heights = {day: np.ptp([v[2] for v in grow(slug, day, libs)["vertices"]] or [0])
               for day in [*range(4, last, 4), last]}
    print(f"{slug}, height as a share of day {last}:")
    for day, height in heights.items():
        print(f"  day {day:3d}: {height / heights[last]:4.0%}")


def main():
    parser = argparse.ArgumentParser(description="Build the weekly stage models.")
    parser.add_argument("slugs", nargs="*", metavar="slug", help=f"default: {' '.join(STAGES)}")
    parser.add_argument("--heights", action="store_true", help="print plant heights by age, write nothing")
    args = parser.parse_args()
    unknown = set(args.slugs) - set(STAGES)
    if unknown:
        parser.error(f"unknown garden {', '.join(sorted(unknown))} (have: {', '.join(STAGES)})")
    libs = libraries()
    for slug in args.slugs or STAGES:
        (print_heights if args.heights else build)(slug, libs)


if __name__ == "__main__":
    main()
