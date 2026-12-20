"""Export the garden objects from gardenia-automata.blend for 8th Wall Studio.

Run headless (never saves the .blend):

  blender.exe -b core/blender/gardenia-automata.blend --python core/blender/export_garden.py
  blender.exe -b core/blender/gardenia-automata.blend --python core/blender/export_garden.py -- ranunculus
  blender.exe -b ... --python core/blender/export_garden.py -- --out C:/some/scratch/dir

Arguments after `--`: job names to run (default: all) and `--out DIR` to write
into DIR/<repo-relative path> instead of the repo.

Convention (Studio shows the whole sticker sheet, not the 3:4 tracking crop):
  * the origin is the CENTRE OF THE SQUARE STICKER SHEET and the sheet is 1.0
    wide, so 1 Studio unit = the full sheet width (1920 px);
  * Blender: STICKER_ART_ref (the sheet) sits at the world origin, everything is
    modelled against it. Its side in Blender metres is ART.dimensions.x, so every
    export is multiplied by 1 / that size (about the origin);
  * +Y up, front facing Blender -Y (glTF +Z, toward the camera).
The printed photo panel therefore ends up 0.63 wide, centred 0.153 right of the
sheet centre, and the `background` box (modelled to the panel's outline) lands
exactly on the photo.

Modifiers ARE applied on export (`export_apply=True`): the `background` box
gets its Bevel (rounded corners / rim) and the Smooth-by-Angle shading.

`background` is exported unlit (KHR_materials_unlit, plain black, no shading).

`hider` is exported with its faces RECALCULATED OUTWARD (`faces_outward`): the
Studio `hider` material is a MeshBasicMaterial with colorWrite=false and the
default FrontSide culling, so only front faces write depth and hide what is
behind them. A shell with inward normals (the way it is modelled for Blender)
occludes nothing - the black board's outer walls then show from an angle. Only
the exported copy is touched; the .blend mesh keeps its own normals.
"""
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix

ART = "STICKER_ART_ref"      # whole sticker sheet, centred on the origin

# name -> (repo-relative output, objects, options)
JOBS = {
    "background": ("core/assets/background.glb", ["background"], {"unlit": True}),
    "hider": ("core/assets/hider.glb", ["hider"], {"faces_outward": True}),
    "ranunculus": ("gardens/ranunculus/src/assets/plants/ranunculus.glb", ["buttercup_5957"], {}),
    "rudbeckia-hirta": (
        "gardens/rudbeckia-hirta/src/assets/plants/rudbeckia-hirta.glb",
        ["black-eyed_Susan_4118", "black-eyed_Susan_4118.001", "black-eyed_Susan_4118.002"],
        {},
    ),
}


def repo_root():
    here = Path(bpy.data.filepath).resolve()
    for parent in here.parents:
        if (parent / "gardens.json").is_file():
            return parent
    raise SystemExit("export_garden: gardens.json not found above the .blend")


def unlit_black(mat):
    """Copy of `mat` as plain black unlit (glTF-Blender-IO emission + transparent recipe)."""
    mat = mat.copy()
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    emis = nt.nodes.new("ShaderNodeEmission")
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    light = nt.nodes.new("ShaderNodeLightPath")
    emis.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(light.outputs["Is Camera Ray"], mix.inputs[0])
    nt.links.new(trans.outputs[0], mix.inputs[1])
    nt.links.new(emis.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return mat


def export_job(name, rel_out, names, opts, scale, out_root):
    dups = []
    for n in names:
        src = bpy.data.objects[n]
        dup = src.copy()
        if src.data is not None:
            dup.data = src.data.copy()
        bpy.context.scene.collection.objects.link(dup)
        dup.parent = None
        dup.matrix_world = Matrix.Scale(scale, 4) @ src.matrix_world
        if opts.get("unlit"):
            for slot in dup.material_slots:
                if slot.material:
                    slot.material = unlit_black(slot.material)
        if opts.get("faces_outward") and dup.type == "MESH":
            # only the exported copy: the hider material culls back faces, so
            # every face must point away from the shell (see module docstring)
            bm = bmesh.new()
            bm.from_mesh(dup.data)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
            bm.to_mesh(dup.data)
            bm.free()
            dup.data.update()
        dups.append(dup)

    bpy.ops.object.select_all(action="DESELECT")
    for d in dups:
        d.select_set(True)
    bpy.context.view_layer.objects.active = dups[0]

    path = out_root / rel_out
    path.parent.mkdir(parents=True, exist_ok=True)
    # export_apply bakes the modifiers (Bevel on `background`, Smooth by Angle)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB",
                              use_selection=True, export_yup=True, export_apply=True)
    print(f"EXPORTED {name} -> {path}")

    for d in dups:
        data = d.data
        bpy.data.objects.remove(d, do_unlink=True)
        if data is not None and data.users == 0:
            (bpy.data.meshes if isinstance(data, bpy.types.Mesh) else bpy.data.curves).remove(data)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out_root = repo_root()
    if "--out" in argv:
        i = argv.index("--out")
        out_root = Path(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    wanted = argv or list(JOBS)

    art = bpy.data.objects[ART]
    if (art.matrix_world.translation.length > 1e-6):
        raise SystemExit(f"export_garden: {ART} must sit at the world origin, found {tuple(art.matrix_world.translation)}")
    scale = 1.0 / art.dimensions.x
    print(f"[export_garden] sheet {art.dimensions.x:.4f} m -> scale {scale:.5f}")

    for name in wanted:
        rel_out, names, opts = JOBS[name]
        export_job(name, rel_out, names, opts, scale, out_root)


main()