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
  * the plants stand where the garden's assets/plants/<slug>.glb (the Blender
    export) has them, or where "clump" in STAGES puts them.
"""
import argparse
import hashlib
import json
import math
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
#
# "clump": several plants of the species, each (seed, x, z, turn in degrees,
# scale) in sticker widths, instead of the Blender export. These eleven were
# picked and turned so that on Sunday every flower faces the viewer (seed 4118
# holds its flower flat, seen from the edge) and nothing leaves the window box.
STAGES = {
    "ranunculus": {"species": "buttercup", "seed": 5957, "days": [16, 23, 30, 37, 44, 51, 57]},
    "rudbeckia-hirta": {"species": "black-eyed Susan", "days": [12, 20, 28, 35, 42, 50, 58],
                        "clump": [(43, .167, -.44, 237.6, 2.621), (18, .072, -.40, 317.8, 2.150),
                                  (21, .263, -.41, 251.5, 2.110), (57, .138, -.34, 274.9, 2.025),
                                  (35, .168, -.32, 244.0, 1.877), (18, .039, -.28, 278.8, 1.664),
                                  (101, .283, -.28, 263.5, 1.752), (57, .155, -.24, 283.5, 1.583),
                                  (18, .088, -.20, 300.7, 1.286), (21, .235, -.18, 267.3, 1.214),
                                  (35, .097, -.13, 238.3, 1.020)]},
}
FLOOR = -0.467  # the bottom of the window box, where the clumps stand


def garden_src(slug):
    return ROOT / "gardens" / slug / "src"


def libraries():
    return (SpeciesLibrary(str(DATA_DIR)),
            TdoLibrary.from_file(str(DATA_DIR / "3D object library.tdo")))


def seeds(slug):
    """The different plants of a garden, each grown once."""
    cfg = STAGES[slug]
    return sorted({plant[0] for plant in cfg["clump"]}) if "clump" in cfg else [cfg["seed"]]


def grow(slug, day, libs, seed):
    lib, tdo_lib = libs
    return grow_mesh(lib.get(STAGES[slug]["species"]), day, seed, tdo_lib)


def halved(slug, n, libs):
    """{seed: the halved mesh of stage n}."""
    out = {}
    for seed in seeds(slug):
        full = grow(slug, STAGES[slug]["days"][n - 1], libs, seed)
        out[seed] = simplify_mesh(full["vertices"], full["faces"], full["face_colors"], RATIO)
    return out


def read_glb(path):
    """(json, binary chunk) of a GLB."""
    raw = Path(path).read_bytes()
    length = struct.unpack("<I", raw[12:16])[0]
    return json.loads(raw[20:20 + length]), raw[28 + length:]


def ar_nodes(slug):
    """Names, transforms and mesh numbers (as in seeds()) of the garden's plants."""
    cfg = STAGES[slug]
    if "clump" in cfg:
        return [{"name": f"{slug}_{seed}", "mesh": seeds(slug).index(seed), "translation": [x, FLOOR, z],
                 # rounded: the last digit of sin and cos differs between systems
                 "rotation": [0, round(math.sin(math.radians(turn) / 2), 6),
                              0, round(math.cos(math.radians(turn) / 2), 6)],
                 "scale": [scale] * 3}
                for seed, x, z, turn, scale in cfg["clump"]]
    doc, _ = read_glb(garden_src(slug) / "assets" / "plants" / f"{slug}.glb")
    keep = ("name", "translation", "rotation", "scale")
    return [{**{k: n[k] for k in keep if k in n}, "mesh": 0} for n in doc["nodes"] if "mesh" in n]


def stage_glb(slug, n, plants):
    """The GLB bytes of one stage; plants is what halved() returns."""
    views, accessors, meshes, materials, blob = [], [], [], {}, b""

    def add(array, target, **accessor):
        nonlocal blob
        raw = array.tobytes()
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(raw), "target": target})
        accessors.append({"bufferView": len(views) - 1, "count": len(array), **accessor})
        blob += raw + b"\x00" * (-len(raw) % 4)
        return len(accessors) - 1

    for seed, data in plants.items():
        points = np.asarray(to_gltf_vertices(data["vertices"]), dtype=np.float32)
        faces = np.asarray(data["faces"])
        colors, group = np.unique(np.asarray(data["face_colors"]), axis=0, return_inverse=True)
        prims = []
        for c, color in enumerate(colors.tolist()):
            used, index = np.unique(faces[group.ravel() == c], return_inverse=True)
            if len(used) > 65535:
                raise SystemExit(f"plant_stages: {slug} stage {n} has too many points for 16-bit indices")
            p = points[used]
            name = "{}_mat_{}_{}_{}".format(slug, *color)
            materials.setdefault(name, {
                "name": name,
                "doubleSided": True,
                "pbrMetallicRoughness": {"baseColorFactor": [v / 255 for v in color] + [1],
                                         "metallicFactor": 0, "roughnessFactor": 0.6},
            })
            prims.append({
                "attributes": {"POSITION": add(p, 34962, componentType=5126, type="VEC3",
                                               min=p.min(axis=0).tolist(), max=p.max(axis=0).tolist())},
                # shortcut: 16-bit indices, up to 65535 points of one colour
                "indices": add(index.ravel().astype(np.uint16), 34963, componentType=5123, type="SCALAR"),
                "material": list(materials).index(name),
            })
        meshes.append({"name": f"{slug}_stage_{n:02d}" + (f"_{seed}" if len(plants) > 1 else ""),
                       "primitives": prims})
    nodes = [{**node, "name": f"{node.get('name', slug)}_stage_{n:02d}.{i:03d}"}
             for i, node in enumerate(ar_nodes(slug))]
    doc = json.dumps({
        "asset": {"version": "2.0", "generator": "gardenia-automata plant_stages.py"},
        "scene": 0,
        "scenes": [{"nodes": list(range(len(nodes)))}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": list(materials.values()),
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
        plants = halved(slug, n, libs)
        glb = stage_glb(slug, n, plants)
        stage_file(slug, n).write_bytes(glb)
        nodes = ar_nodes(slug)
        faces = sum(len(plants[seeds(slug)[node["mesh"]]]["faces"]) for node in nodes)
        print(f"{slug} stage {n} (day {day}): {len(nodes)} plants, {faces} faces, {len(glb) / 1024:.0f} KB")
    update_refs(slug)


def print_heights(slug, libs):
    last = STAGES[slug]["days"][-1]
    heights = {day: np.ptp([v[2] for v in grow(slug, day, libs, seeds(slug)[0])["vertices"]] or [0])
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
