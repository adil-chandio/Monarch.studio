"""Print the actual layout of each shot: object world bboxes and projected screen rects.

Rendering to find out where things are costs 15 s a guess. Projecting costs nothing.
"""
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402


def report(shot_id):
    shot = next(s for s in engine.SHOTS if s["id"] == shot_id)
    objs = engine.build_shot(shot)
    sc = bpy.context.scene
    sc.frame_set(shot["at"])
    bpy.context.view_layer.update()
    cam = sc.camera
    print(f"\n=== {shot_id}  cam {tuple(round(v, 2) for v in cam.location)}  "
          f"lens {shot['lens']} f/{shot['fstop']}  target {shot['target']}")
    rows = []
    for ob in bpy.data.objects:
        if ob.type not in {"MESH", "FONT"}:
            continue
        if ob.name in {"Deck", "Backdrop", "Haze", "Pool"}:
            continue
        pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        vs = [world_to_camera_view(sc, cam, p) for p in pts]
        xs = [v.x for v in vs]
        ys = [v.y for v in vs]
        on = any(0 <= v.x <= 1 and 0 <= v.y <= 1 and v.z > 0 for v in vs)
        rows.append((ob.name, min(xs), max(xs), min(ys), max(ys), on))
    rows.sort(key=lambda r: (r[3], r[1]))
    for name, x0, x1, y0, y1, on in rows:
        print(f"  {name:<12} x {x0:6.3f}..{x1:6.3f}   y {y0:6.3f}..{y1:6.3f}"
              f"  {'IN' if on else '--'}")
    print(f"  objects: {len(rows)}")


if __name__ == "__main__":
    ids = sys.argv[1:] or [s["id"] for s in engine.SHOTS]
    for i in ids:
        report(i)
