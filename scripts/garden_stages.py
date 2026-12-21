#!/usr/bin/env python3
"""Build the AR weekly stages for the coded gardens.

    python scripts/garden_stages.py [slug ...]

The AR app (core/src/growth.js, mode "weekly") swaps one `garden_stage_{nn}.glb`
per weekday: Monday = 01 (sprout) ... Sunday = 07 (full bloom). Those GLBs
live in `gardens/<slug>/src/assets/gardens/` and must look exactly like the
garden's `assets/plants/<slug>.glb` (the Blender export: one material per
PlantStudio colour, metallic 0 / roughness 0.6, doubleSided, smooth normals,
the AR node transforms re-applied so the Susan stays a clump of three).

Source geometry: `scripts/site/growth/<slug>/<n>.glb` — the PlantStudio stage
renders made by scripts/plant_stages.py (same ages, same seed as the AR
plant). Those carry exploded per-face positions + COLOR_0 and no materials
(site viewer style); this script re-wraps the same triangles in the AR
convention:

  * one primitive per face colour, with its own material
    (`{plant}_mat_{r}_{g}_{b}`, baseColorFactor = r/255, g/255, b/255, 1)
  * POSITION + NORMAL (smooth normals averaged over shared positions)
  * nodes = the transforms of the AR plant.glb nodes (t / r / s), one mesh
    shared by every node

Writes gardens/<slug>/src/assets/gardens/garden_stage_01.glb .. 07.glb.
"""
import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC_STAGES = ROOT / "scripts" / "site" / "growth"
SLUGS = ("ranunculus", "rudbeckia-hirta")


def read_glb(path):
    raw = Path(path).read_bytes()
    magic, version, length = struct.unpack("<4sII", raw[:12])
    if magic != b"glTF":
        raise SystemExit(f"garden_stages: {path} is not a GLB")
    off, doc, blob = 12, None, b""
    while off < len(raw):
        clen, ctype = struct.unpack("<I4s", raw[off:off + 8])
        data = raw[off + 8:off + 8 + clen]
        if ctype == b"JSON":
            doc = json.loads(data.decode("utf-8"))
        elif ctype == b"BIN\x00":
            blob = data
        off += 8 + clen
    return doc, blob


def accessor_array(doc, blob, index):
    acc = doc["accessors"][index]
    view = doc["bufferViews"][acc["bufferView"]]
    start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    ncomp = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[acc["type"]]
    dtype = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}[acc["componentType"]]
    count = acc["count"]
    stride = view.get("byteStride") or ncomp * np.dtype(dtype).itemsize
    if stride == ncomp * np.dtype(dtype).itemsize:
        arr = np.frombuffer(blob, dtype=dtype, count=count * ncomp, offset=start)
    else:  # interleaved — not produced by our pipeline, but stay safe
        arr = np.empty((count, ncomp), dtype=dtype)
        for i in range(count):
            arr[i] = np.frombuffer(blob, dtype=dtype, count=ncomp, offset=start + i * stride)
    return arr.reshape(count, ncomp) if ncomp > 1 else arr.reshape(count)


def read_stage(path):
    """positions (V,3) f32, indices (I,) u32, colors (V,4) u8 of a trimesh stage."""
    doc, blob = read_glb(path)
    prim = doc["meshes"][0]["primitives"][0]
    pos = accessor_array(doc, blob, prim["attributes"]["POSITION"]).astype(np.float32)
    idx = accessor_array(doc, blob, prim["indices"]).astype(np.int64)
    col_src = prim["attributes"].get("COLOR_0")
    if col_src is None:
        colors = np.full((len(pos), 4), 255, dtype=np.uint8)
    else:
        raw = accessor_array(doc, blob, col_src)
        acc = doc["accessors"][col_src]
        if acc["componentType"] == 5126:  # float colours -> 0..255
            colors = np.clip(np.round(raw[:, :4] * 255.0), 0, 255).astype(np.uint8)
        elif raw.shape[1] == 3:
            colors = np.concatenate([raw, np.full((len(raw), 1), 255, dtype=raw.dtype)], axis=1).astype(np.uint8)
        elif acc.get("normalized"):
            colors = np.round(raw.astype(np.float64) / 65535.0 * 255.0).astype(np.uint8) if raw.dtype == np.uint16 else raw.astype(np.uint8)
        else:
            colors = raw.astype(np.uint8)
    return pos, idx, colors


def ar_nodes(slug):
    """Node transforms of the garden's AR plant.glb (fallback: one identity)."""
    p = ROOT / "gardens" / slug / "src" / "assets" / "plants" / f"{slug}.glb"
    doc, _ = read_glb(p)
    nodes = []
    for n in doc.get("nodes", []):
        if "mesh" not in n:
            continue
        item = {"name": n.get("name", f"{slug}")}
        for k in ("translation", "rotation", "scale"):
            if k in n:
                item[k] = [float(v) for v in n[k]]
        nodes.append(item)
    return nodes or [{"name": slug}]


def smooth_normals(tris):
    """Area-weighted vertex normals, shared between equal positions."""
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    fn = np.cross(b - a, c - a)  # length = 2 * area
    flat = tris.reshape(-1, 3)
    keys = np.round(flat.astype(np.float64) * 1e5).astype(np.int64)
    _, inv = np.unique(keys, axis=0, return_inverse=True)
    acc = np.zeros((inv.max() + 1, 3), dtype=np.float64)
    for k in range(3):
        np.add.at(acc, inv[k::3], fn)
    nrm = acc[inv]
    length = np.linalg.norm(nrm, axis=1, keepdims=True)
    length[length == 0] = 1.0
    return (nrm / length).astype(np.float32)


def build_stage(slug, n):
    pos, idx, col = read_stage(SRC_STAGES / slug / f"{n}.glb")
    tris = pos[idx].reshape(-1, 3, 3)             # (F, 3, 3)
    face_col = col[idx].reshape(-1, 3, 4)[:, 0]   # (F, 4) — one colour per face
    normals = smooth_normals(tris)                # (F*3, 3)

    # group faces by colour
    palette = {}
    for fi in range(len(tris)):
        key = tuple(int(v) for v in face_col[fi][:3])
        palette.setdefault(key, []).append(fi)

    prims, materials, chunks, views, accessors = [], [], [], [], []
    byte_len = 0

    def add_view(arr, target):
        nonlocal byte_len
        data = arr.tobytes()
        pad = (-len(data)) % 4
        views.append({"buffer": 0, "byteOffset": byte_len, "byteLength": len(data), "target": target})
        chunks.append(data + b"\x00" * pad)
        byte_len += len(data) + pad
        return len(views) - 1

    for key in sorted(palette, key=lambda c: (-len(palette[c]), c)):
        faces = np.asarray(palette[key], dtype=np.int64)
        p = tris[faces].reshape(-1, 3).astype(np.float32)        # (3F, 3), non-indexed
        nn = normals[faces.reshape(-1)]                          # (3F, 3)

        pv = add_view(p, 34962)
        accessors.append({"bufferView": pv, "componentType": 5126, "count": int(len(p)),
                          "type": "VEC3", "min": [float(v) for v in p.min(axis=0)],
                          "max": [float(v) for v in p.max(axis=0)]})
        pos_acc = len(accessors) - 1
        nv = add_view(nn, 34962)
        accessors.append({"bufferView": nv, "componentType": 5126, "count": int(len(nn)), "type": "VEC3"})
        nrm_acc = len(accessors) - 1

        r, g, b = key
        materials.append({
            "doubleSided": True,
            "name": f"{slug}_mat_{r}_{g}_{b}",
            "pbrMetallicRoughness": {
                "baseColorFactor": [r / 255.0, g / 255.0, b / 255.0, 1],
                "metallicFactor": 0,
                "roughnessFactor": 0.6,
            },
        })
        prims.append({"attributes": {"POSITION": pos_acc, "NORMAL": nrm_acc}, "material": len(materials) - 1, "mode": 4})

    nodes = []
    for i, nsrc in enumerate(ar_nodes(slug)):
        node = {"mesh": 0, "name": f"{nsrc.get('name', slug)}_stage_{n:02d}.{i:03d}"}
        for k in ("translation", "rotation", "scale"):
            if k in nsrc:
                node[k] = nsrc[k]
        nodes.append(node)

    doc = {
        "asset": {"version": "2.0", "generator": "gardenia-automata garden_stages.py"},
        "scene": 0,
        "scenes": [{"name": "Scene", "nodes": list(range(len(nodes)))}],
        "nodes": nodes,
        "meshes": [{"name": f"{slug}_stage_{n:02d}", "primitives": prims}],
        "materials": materials,
        "accessors": accessors,
        "bufferViews": views,
        "buffers": [{"byteLength": byte_len}],
    }

    js = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    js += b" " * ((-len(js)) % 4)
    blob = b"".join(chunks)
    glb = (struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js) + 8 + len(blob))
           + struct.pack("<I4s", len(js), b"JSON") + js
           + struct.pack("<I4s", len(blob), b"BIN\x00") + blob)

    out = ROOT / "gardens" / slug / "src" / "assets" / "gardens" / f"garden_stage_{n:02d}.glb"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(glb)
    print(f"{slug} stage {n:02d}: {len(tris)} faces, {len(prims)} colours, {len(nodes)} node(s), {len(glb) // 1024} KB")
    return out


def stage_rev(slug):
    """Short content hash of the seven stage GLBs (cache-busting token)."""
    d = ROOT / "gardens" / slug / "src" / "assets" / "gardens"
    h = hashlib.sha256()
    for f in sorted(d.glob("garden_stage_*.glb")):
        h.update(f.name.encode("utf-8"))
        h.update(f.read_bytes())
    return h.hexdigest()[:8]


def update_refs(slug):
    """Point growth-config.json and the scene object at the stage GLBs with
    ?v=<rev>, so phones drop a cached old stage after a rebuild (the site's
    instruction page pre-warms the same URL from growth-config)."""
    rev = stage_rev(slug)
    gc = ROOT / "gardens" / slug / "src" / "growth-config.json"
    cfg = json.loads(gc.read_text(encoding="utf-8"))
    base_asset = cfg.get("asset", "assets/gardens/garden_stage_{nn}.glb").split("?")[0]
    cfg["asset"] = f"{base_asset}?v={rev}"
    gc.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")

    sp = ROOT / "gardens" / slug / "src" / ".expanse.json"
    scene = json.loads(sp.read_text(encoding="utf-8"))
    for obj in scene.get("objects", {}).values():
        if not isinstance(obj, dict):
            continue
        src = (obj.get("gltfModel") or {}).get("src") or {}
        asset = src.get("asset") or ""
        if asset.startswith("assets/gardens/garden_stage_"):
            src["asset"] = asset.split("?")[0] + f"?v={rev}"
    sp.write_text(json.dumps(scene, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{slug}: ?v={rev} (growth-config + scene)")


def main():
    wanted = sys.argv[1:] or list(SLUGS)
    for slug in wanted:
        if slug not in SLUGS:
            raise SystemExit(f"garden_stages: unknown garden {slug!r} (have: {', '.join(SLUGS)})")
        for n in range(1, 8):
            build_stage(slug, n)
        update_refs(slug)


if __name__ == "__main__":
    main()
