"""Fit the relaxed eyelids and raised resting brows without changing full blinks."""
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

output = Path(sys.argv[-1]).resolve()
assert output.suffix == '.blend' and output != Path(bpy.data.filepath).resolve()
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")

objects = bpy.data.objects
head = objects['頭部｜原画0201'].data
surface = BVHTree.FromPolygons([v.co for v in head.vertices], [p.vertices[:] for p in head.polygons])

def coordinates(points):
    xyz = np.empty(3 * len(points), dtype=np.float32)
    points.foreach_get('co', xyz)
    return xyz.reshape(-1, 3)

def fit(points, xyz):
    for vertex in xyz:
        hit, *_ = surface.ray_cast((1, vertex[1], vertex[2]), (-1, 0, 0))
        if hit is not None:
            vertex[0] = hit.x + .005
    points.foreach_set('co', xyz.ravel())

for side in ('L', 'R'):
    eye = objects['目のメッシュ.' + side].data
    keys = eye.shape_keys.key_blocks
    resting = coordinates(keys[0].data)
    relaxed = coordinates(keys['Squint ' + side].data)
    upper = np.clip((resting[:, 2] - .770) / .100, 0, 1)
    lid_delta = (relaxed[:, 2] - resting[:, 2]) * (.11 + .53 * upper)
    for key in keys:
        xyz = coordinates(key.data)
        if not key.name.startswith(("Blink ", "Wide ")):
            xyz[:, 2] += lid_delta * (.35 if key.name.startswith("Squint ") else 1.)
        fit(key.data, xyz)
    eye.vertices.foreach_set('co', coordinates(keys[0].data).ravel())
    eye.update()

    brow = objects['眉のメッシュ.' + side].data
    keys = brow.shape_keys.key_blocks
    for key in keys:
        xyz = coordinates(key.data)
        xyz[:, 2] += .014
        fit(key.data, xyz)
    brow.vertices.foreach_set('co', coordinates(keys[0].data).ravel())
    brow.update()

bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(output))
