"""Head-only lookdev: three angles, neutral studio light, no props.

Keeping this separate from the shot file is deliberate. When a face and a
beetle and a hand are all in one frame it is impossible to tell which of the
three is wrong, which is exactly how four render passes got wasted. This file
renders the asset alone against a dark studio, so "does the human read" can be
answered in 90 seconds instead of 15 minutes.

    LD_LIBRARY_PATH=/tmp/bpy_shims .venv/bin/python3 \
        projects/bombardier-beetle/headlook.py --tag a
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
from mathutils import Quaternion, Vector  # noqa: E402

import human_kit as H  # noqa: E402

OUT = Path("/tmp/headlook")
SCALE = 0.105

VIEWS = {
    "front": dict(az=0.0, el=2.0, r=1.05, lens=85.0, fstop=8.0, jaw=0.0),
    "three": dict(az=-32.0, el=6.0, r=1.05, lens=85.0, fstop=8.0, jaw=0.0),
    "profile": dict(az=-88.0, el=2.0, r=1.05, lens=85.0, fstop=8.0, jaw=0.0),
    "mouth": dict(az=-16.0, el=-6.0, r=0.40, lens=100.0, fstop=11.0, jaw=0.0, mouth=0.0,
                  target=(0.0, -0.015, -0.050)),
    "open": dict(az=-16.0, el=-6.0, r=0.40, lens=100.0, fstop=11.0, jaw=0.45, mouth=0.85,
                 target=(0.0, -0.015, -0.050)),
}


def studio():
    """Dark room with one soft box: the light has to shape, not illuminate."""
    world = bpy.data.worlds.new("Studio")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.020, 0.022, 0.026, 1.0)
    bg.inputs[1].default_value = 1.0
    return world


def _area(loc, target, energy, size, color, spread=180.0):
    bpy.ops.object.light_add(type="AREA", location=loc)
    lamp = bpy.context.object
    lamp.data.energy = energy
    lamp.data.size = size
    lamp.data.color = color
    lamp.data.spread = math.radians(spread)
    lamp.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return lamp


def light_face(target=(0.0, -0.02, -0.01), gain=1.0):
    """Classic portrait rig, scaled to a 21 cm head.

    key 62 deg off-axis and high, fill low and wide at a quarter of the key,
    rim hard behind the far ear, plus 1 W of warm bounce under the jaw. The
    ratios matter more than the totals: 4:1 key-to-fill is what gives a
    stylised face shape instead of a flat mask.
    """
    _area((-0.30, -0.34, 0.20), target, 1.6 * gain, 0.16, (1.0, 0.87, 0.76))            # key
    _area((0.36, -0.30, 0.01), target, 0.40 * gain, 0.40, (0.66, 0.78, 1.0), spread=150)  # fill
    _area((0.20, 0.26, 0.14), (0.05, 0.0, 0.02), 2.2 * gain, 0.06, (1.0, 0.70, 0.44))     # rim
    _area((0.02, -0.14, -0.20), (0.0, -0.06, -0.05), 0.14 * gain, 0.10, (1.0, 0.56, 0.40))  # bounce


def place(cam, view, target=None):
    target = Vector(view.get("target", (0.0, -0.01, 0.005)))
    az = math.radians(view["az"])
    el = math.radians(view["el"])
    r = view["r"]
    loc = target + Vector((math.cos(el) * math.sin(az) * r,
                           -math.cos(el) * math.cos(az) * r,
                           math.sin(el) * r))
    cam.location = loc
    q = (target - loc).to_track_quat("-Z", "Y") @ Quaternion(Vector((0, 0, 1)), math.radians(-2.0))
    cam.rotation_euler = q.to_euler()
    cam.data.lens = view["lens"]
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = (target - loc).length
    cam.data.dof.aperture_fstop = view["fstop"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="a")
    ap.add_argument("--spp", type=int, default=48)
    ap.add_argument("--views", default="front,three,mouth")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--gain", type=float, default=1.0)
    ap.add_argument("--exposure", type=float, default=0.35)
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name in [v.strip() for v in args.views.split(",") if v.strip()]:
        view = VIEWS[name]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        studio()
        head = H.make_head()
        head["obj"].scale = (SCALE,) * 3
        H.set_shape(head, "jawOpen", view["jaw"])
        H.set_shape(head, "mouthOpen", view.get("mouth", 0.0))
        H.set_shape(head, "smile", 0.0)

        bpy.ops.object.camera_add(location=(0, -1, 0))
        cam = bpy.context.object
        cam.data.sensor_fit = "VERTICAL"
        cam.data.sensor_width = 36.0
        place(cam, view)
        scene.camera = cam
        light_face(gain=args.gain)

        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = args.spp
        scene.cycles.use_denoising = True
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
        scene.cycles.denoising_input_passes = "RGB_ALBEDO"
        scene.cycles.max_bounces = 6
        scene.cycles.use_adaptive_sampling = False
        scene.render.resolution_x = 486
        scene.render.resolution_y = 864
        scene.render.fps = 24
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
        scene.view_settings.exposure = args.exposure
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGB"
        scene.render.filepath = str(out / f"{name}_{args.tag}.png")
        bpy.ops.render.render(write_still=True)
        print(f"[headlook] {name}_{args.tag}.png", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
