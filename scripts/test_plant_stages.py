"""The committed stage models are what plant_stages.py makes today.

Fails when a new core or decimator would change a flower that is already on
stickers, and when the files were rebuilt without their ?v= references.
"""
import json

import numpy as np
import pytest

from plant_stages import (RATIO, STAGES, garden_src, grow, libraries, read_glb,
                          simplify_mesh, stage_file, stage_glb, stage_rev)


@pytest.fixture(scope="module")
def libs():
    return libraries()


def triangles(doc, blob):
    """{material name: its triangles as points, in one fixed order}."""
    def array(index, dtype, width):
        accessor = doc["accessors"][index]
        start = doc["bufferViews"][accessor["bufferView"]]["byteOffset"]
        return np.frombuffer(blob, dtype, accessor["count"] * width, start).reshape(-1, width)

    out = {}
    for prim in doc["meshes"][0]["primitives"]:
        points = array(prim["attributes"]["POSITION"], np.float32, 3)
        index = array(prim["indices"], np.uint16, 1).ravel()
        out[doc["materials"][prim["material"]]["name"]] = points[index]
    return out


@pytest.mark.parametrize("n", range(1, 8))
@pytest.mark.parametrize("slug", STAGES)
def test_committed_stage_is_reproducible(slug, n, libs, tmp_path):
    full = grow(slug, STAGES[slug]["days"][n - 1], libs)
    data = simplify_mesh(full["vertices"], full["faces"], full["face_colors"], RATIO)
    fresh_file = tmp_path / "fresh.glb"
    fresh_file.write_bytes(stage_glb(slug, n, data))
    fresh, committed = read_glb(fresh_file), read_glb(stage_file(slug, n))
    assert fresh[0]["nodes"] == committed[0]["nodes"]
    fresh, committed = triangles(*fresh), triangles(*committed)
    assert fresh.keys() == committed.keys()
    for color, points in fresh.items():
        assert points.shape == committed[color].shape, color
        # 0.1 mm on a 20 cm plant: rounding differs a little between systems
        assert np.allclose(points, committed[color], atol=1e-4), color


@pytest.mark.parametrize("slug", STAGES)
def test_references_name_these_files(slug):
    asset = f"?v={stage_rev(slug)}"
    config = json.loads((garden_src(slug) / "growth-config.json").read_text(encoding="utf-8"))
    assert config["asset"].endswith(asset)
    scene = (garden_src(slug) / ".expanse.json").read_text(encoding="utf-8")
    assert f"garden_stage_07.glb{asset}" in scene
