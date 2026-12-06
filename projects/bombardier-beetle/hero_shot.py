"""C1 — one hero shot, fully dressed, at pilot density.

This is the checkpoint that decides whether the next video is worth rendering:
a beetle on a wet forest floor, HDRI-lit, sculpted geometry, composited, with a
real camera move. If this frame does not look like a different project from the
long film, then nothing downstream will.

    LD_LIBRARY_PATH=/tmp/bpy_shims .venv/bin/python3 \
        projects/bombardier-beetle/hero_shot.py --frames 96 --out /tmp/hero
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "sdk"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import asset_kit as A  # noqa: E402
from monarch_blender_v16 import motion_kit as M  # noqa: E402
from monarch_blender_v16.render_backend import configure  # noqa: E402

RES = {"x": 720, "y": 405}


def build(seed=3):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    configure(scene, device="CPU", seed=seed)
    scene.cycles.samples = 4
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO"
    scene.cycles.denoising_prefilter = "FAST"
    scene.cycles.use_adaptive_sampling = False
    scene.render.resolution_x = RES["x"]
    scene.render.resolution_y = RES["y"]
    scene.render.resolution_percentage = 100
    scene.render.fps = 24
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.32
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.30
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    # --- world: real sky, not a sun lamp in a void
    A.hdri_world(strength=0.16, rot_z=1.15)

    # --- ground: displaced litter + leaf cards + dew
    litter = A.wet_leaf("Litter", tint=(0.045, 0.028, 0.014))
    A.litter_ground(litter, size=90.0, relief=0.5)
    leaf = A.wet_leaf("LeafGreen", tint=(0.022, 0.045, 0.016))
    A.leaf_litter(leaf, count=26, radius=20.0)
    dew = A.chitin("Dew", dark=(0.4, 0.45, 0.5), light=(0.9, 0.95, 1.0), sss=0.0, coat=1.0)
    A.dew_drops(dew, count=44, radius=12.0)

    # --- the beetle itself
    rig = A.beetle_rig(scale=0.55, light=(0.075, 0.045, 0.015), dark=(0.008, 0.005, 0.003))
    rig["rig"].location = (0.0, 0.0, 0.85)
    rig["rig"].rotation_euler = (0.0, 0.0, math.radians(-24))

    # --- practical lights: a cold kicker and a warm bounce, plus the sky
    bpy.ops.object.light_add(type="SUN", location=(10, 16, 14))
    key = bpy.context.object
    key.data.energy = 3.0
    key.data.color = (0.72, 0.84, 1.0)
    key.data.angle = math.radians(6.0)
    key.rotation_euler = (Vector((0, 0, 0.6)) - key.location).to_track_quat("-Z", "Y").to_euler()

    bpy.ops.object.light_add(type="SUN", location=(-16, -12, 9))
    rim = bpy.context.object
    rim.data.energy = 7.0
    rim.data.color = (1.0, 0.72, 0.42)
    rim.data.angle = math.radians(8.0)
    rim.rotation_euler = (Vector((0, 0, 0.7)) - rim.location).to_track_quat("-Z", "Y").to_euler()

    # --- optics: halation + dispersion
    A.optics(glare=0.34, threshold=0.95, dispersion=0.009)

    # --- camera: 100 mm macro at 26 cm, orbit + settle, shallow DOF
    bpy.ops.object.camera_add(location=(0, 0, 0))
    cam = bpy.context.object
    cam.data.lens = 85.0
    cam.data.sensor_width = 36.0
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = 4.0
    scene.camera = cam
    return scene, cam, rig


def animate(cam, rig, frames):
    target = Vector((0.0, -0.2, 0.85))
    M.kinetic_camera(cam, target, frames,
                     az=(116.0, 142.0), el=(18.0, 12.0), radius=(34.0, 26.0),
                     roll=(0.0, 1.6), shake=0.0018,
                     focus=(34.0, 26.0), lens=(85.0, 94.0), seed=7.0)
    # the creature breathes: legs shuffle, antennae sweep
    for i, f in enumerate(frames):
        t = i / max(len(frames) - 1, 1)
        A.pose_legs(rig, phase=t * math.pi * 4.0, amp=1.0)
        for ob in rig["parts"]:
            ob.keyframe_insert("rotation_euler", frame=f)
        rig["rig"].rotation_euler = (0.0, 0.0, math.radians(-24 + 6.0 * t))
        rig["rig"].keyframe_insert("rotation_euler", frame=f)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", type=int, default=96)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--out", default="/tmp/hero")
    ap.add_argument("--res", default="720x405")
    ap.add_argument("--spp", type=int, default=4)
    ap.add_argument("--still", type=int, default=0, help="render one still at this frame")
    a = ap.parse_args()

    RES["x"], RES["y"] = (int(v) for v in a.res.lower().split("x"))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    scene, cam, rig = build()
    scene.cycles.samples = a.spp
    frames = list(range(a.start, a.start + a.frames))
    animate(cam, rig, frames)

    if a.still:
        scene.frame_set(a.still)
        scene.render.filepath = str(out / f"hero_{a.still:05d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"still -> {scene.render.filepath}")
        return 0

    for f in frames:
        target = out / f"frame_{f:05d}.png"
        if target.exists():
            continue
        scene.frame_set(f)
        scene.render.filepath = str(target)
        bpy.ops.render.render(write_still=True)
        if f % 12 == 0:
            print(f"[hero] {f}", flush=True)
    print("done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
