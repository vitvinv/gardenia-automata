"""Blender reference plate for the 8th Wall image-target space.

Run in Blender: Scripting workspace -> open this file -> Run Script.

Adds a 1.0 x 1.3333 m plane centred at the world origin, standing in the XZ
plane, front facing -Y — exactly the 8th Wall image-target local space
(3:4 box, 1.0 wide x 1.3333 tall, Z toward the camera).

Rules while modelling:
- 1 Blender metre = the full sticker width; the plate IS the sticker area.
- Place / scale the plant and every prop against this plate (Y is depth:
  negative Y = behind the sticker, positive Y = in front of it; Z is up).
- Exclude the plate from the export (delete it or untick it in the export
  selection); export the rest as GLB with default "+Y up".
- In the 8th Wall scene the GLB sits at position 0, rotation 0, scale 1 under
  the Garden (image target) entity: it lands exactly where you modelled it.
"""
import math

import bpy

WIDTH = 1.0
HEIGHT = 4.0 / 3.0

bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 0.0, 0.0),
                                 rotation=(math.radians(90.0), 0.0, 0.0))
plate = bpy.context.active_object
plate.name = "STICKER_REFERENCE_1.0x1.3333 (do not export)"
plate.scale = (WIDTH, HEIGHT, 1.0)

mat = bpy.data.materials.new("STICKER_REFERENCE_wire")
plate.data.materials.append(mat)
plate.display_type = "WIRE"
print(f"Sticker reference plate: {WIDTH} x {HEIGHT:.4f} m at origin (XZ plane, front -Y)")
