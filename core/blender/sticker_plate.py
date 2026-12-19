"""Blender reference: sticker art + 3:4 target plate for a garden.

Run in Blender: Scripting workspace -> Open -> this file -> Run Script.

Adds two reference objects (do NOT export them):
  STICKER_ART_ref    full sticker sheet on a textured plane
  STICKER_PLATE_ref  1.0 x 1.3333 m wire plate = the tracked 3:4 box

They are aligned using the target json's crop
(gardens/<GARDEN>/image-targets/<TARGET>.json — the same crop the 8th Wall
engine tracks), so the art region that gets tracked lies EXACTLY under the
plate:

  plate = 1.0 m wide x 1.3333 m tall, centred at the world origin, standing in
  the XZ plane, front facing -Y (Blender front view); 1 m = crop width.
  Everything outside the plate is printed art that 8th Wall does not track.

Use it to model: put the rounded flower panel under the plate, build the hider
mesh along its rounded edges, place the plant. To see the art switch the
viewport to Material Preview (or Solid -> color: Texture). Delete both *_ref
objects (or untick them) before exporting the GLB.

Change GARDEN / TARGET below for another garden.
"""
import json
import math
from pathlib import Path

import bpy

GARDEN = "rudbeckia-hirta"
TARGET = "rudbeckia-hirta-sticker"

# The repo root is found by walking up from this script; if the script was
# copied elsewhere (e.g. into a .blend folder), this fallback is used.
REPO_ROOT_FALLBACK = Path(r"C:\Users\vitvin_v\dev\gardenia-automata")


def _resolve_root():
    here = Path(globals().get("__file__") or "").resolve()
    for parent in (here.parent, *here.parents):
        if (parent / "gardens" / GARDEN / "image-targets").is_dir():
            return parent
    if REPO_ROOT_FALLBACK.is_dir():
        return REPO_ROOT_FALLBACK
    raise SystemExit(
        f"sticker_plate: cannot find the gardenia-automata repo "
        f"(no gardens/{GARDEN}/image-targets found upwards from {here})")


ROOT = _resolve_root()
TARGETS_DIR = ROOT / "gardens" / GARDEN / "image-targets"
print(f"[sticker_plate] repo root: {ROOT}")

meta = json.loads((TARGETS_DIR / f"{TARGET}.json").read_text(encoding="utf-8"))
props = meta["properties"]
if props.get("isRotated"):
    raise SystemExit("rotated (4:3) targets are not supported by this reference script")

left, top = props["left"], props["top"]
width, height = props["width"], props["height"]
orig_w, orig_h = props["originalWidth"], props["originalHeight"]

s = 1.0 / width                       # metres per pixel: crop width -> 1.0 m
plate_w, plate_h = 1.0, height * s    # 1.3333 m for a 3:4 crop

# crop centre relative to the original image centre (pixels, image y-down)
cx = (left + width / 2.0) - orig_w / 2.0
cy = (top + height / 2.0) - orig_h / 2.0
img_x = -cx * s                       # image plane centre: opposite the crop offset
img_z = cy * s                        # image y-down -> world -Z
img_path = TARGETS_DIR / meta["resources"]["originalImage"]

# re-run safe: drop previous reference objects
for name in ("STICKER_ART_ref", "STICKER_PLATE_ref"):
    ob = bpy.data.objects.get(name)
    if ob:
        bpy.data.objects.remove(ob, do_unlink=True)

# 1. sticker art on a textured plane (full sheet)
mat = bpy.data.materials.get("STICKER_ART_ref") or bpy.data.materials.new("STICKER_ART_ref")
mat.use_nodes = True
nt = mat.node_tree
bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
if bsdf is None:
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None) or nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
tex = nt.nodes.get("Sticker Image") or nt.nodes.new("ShaderNodeTexImage")
tex.name = "Sticker Image"
tex.image = bpy.data.images.load(str(img_path), check_existing=True)
nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
if "Roughness" in bsdf.inputs:
    bsdf.inputs["Roughness"].default_value = 1.0

bpy.ops.mesh.primitive_plane_add(size=1.0, location=(img_x, 0.002, img_z),
                                 rotation=(math.radians(90.0), 0.0, 0.0))
art = bpy.context.active_object
art.name = "STICKER_ART_ref"
art.scale = (orig_w * s, orig_h * s, 1.0)
art.data.materials.append(mat)

# 2. tracked 3:4 box — wire plate at the origin
bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 0.0, 0.0),
                                 rotation=(math.radians(90.0), 0.0, 0.0))
plate = bpy.context.active_object
plate.name = "STICKER_PLATE_ref"
plate.scale = (plate_w, plate_h, 1.0)
plate.display_type = "WIRE"
plate_mat = bpy.data.materials.get("STICKER_REFERENCE_wire") or bpy.data.materials.new("STICKER_REFERENCE_wire")
plate.data.materials.append(plate_mat)

print(f"[sticker_plate] {GARDEN}/{TARGET}: crop {width}x{height} px of {orig_w}x{orig_h}")
print(f"[sticker_plate] plate {plate_w:.3f} x {plate_h:.3f} m at origin; "
      f"art plane {orig_w * s:.3f} x {orig_h * s:.3f} m at x={img_x:.3f} z={img_z:.3f}")
print(f"[sticker_plate] tracked area = the part of the art under the plate "
      f"(crop x {left}..{left + width}, y {top}..{top + height} px)")
