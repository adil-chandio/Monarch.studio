"""8-second pilot: hand picks the beetle up, mouth opens, beetle goes in.

This exists to answer one question before more time is spent: does the human
read? Three shots, eight seconds, 1080x1920:

    P1 HAND     f 0- 63   beetle on a wet counter, fingers close on it, lift
    P2 MOUTH    f64-127   macro: jaw drops, breath on the beetle, lips near it
    P3 GULP     f128-191  the beetle tips into the mouth, jaw closes, gulp

All shot geometry is authored in HEAD UNITS -- the head has radius 1.0, so an
eye is 0.2 and the mouth is 0.6 wide, which are numbers that can be reasoned
about. `unit()` converts to world using the head's own scale, so the camera,
the beetle and the hand cannot drift apart the way they did when half the
values were metres and half were head radii.

    LD_LIBRARY_PATH=/tmp/bpy_shims .venv/bin/python3 \
        projects/bombardier-beetle/pilot_handoff.py --mode stills --shots P2
    LD_LIBRARY_PATH=/tmp/bpy_shims .venv/bin/python3 \
        projects/bombardier-beetle/pilot_handoff.py --mode render --spp 4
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

import asset_kit as A  # noqa: E402
import human_kit as H  # noqa: E402
import wetleaf_engine as W  # noqa: E402

FPS = 24
OUT = Path("/tmp/pilot_human")
HEAD_SCALE = 0.105          # world size of one head radius (10.5 cm = a head)

# All values in head units. target/cam are in the head's own frame.
BEATS = {
    "P1": dict(start=0, end=63, lens=(48.0, 52.0), fstop=7.1,
               cam=dict(r=(0.31, 0.26), az=(-34.0, -24.0), el=(30.0, 26.0),
                        roll=(0.0, -4.0), ease="out"),
               target=(0.0, -0.004, 0.020), res="486x864", sample=3),
    "P2": dict(start=64, end=127, lens=(62.0, 70.0), fstop=8.0,
               cam=dict(r=(0.60, 0.52), az=(-20.0, -8.0), el=(0.0, 5.0),
                        roll=(0.0, 3.0), ease="in"),
               target=(0.0, -0.112, -0.048), res="486x864", sample=3),
    "P3": dict(start=128, end=191, lens=(58.0, 66.0), fstop=8.0,
               cam=dict(r=(0.62, 0.52), az=(26.0, 16.0), el=(3.0, 7.0),
                        roll=(0.0, 5.0), ease="out"),
               target=(0.0, -0.112, -0.048), res="486x864", sample=3),
}


# ------------------------------------------------------------------- easing
def ease(kind, t):
    t = max(0.0, min(1.0, t))
    if kind == "in":
        return t ** 1.8
    if kind == "out":
        return 1.0 - (1.0 - t) ** 1.8
    return t * t * (3 - 2 * t)


def lerp(a, b, k):
    return a + (b - a) * k


def smoothstep(a, b, x):
    if b <= a:
        return 1.0 if x >= b else 0.0
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------- camera
def unit(v, scale, origin=(0.0, 0.0, 0.0)):
    return Vector(origin) + Vector(v) * scale


def place_camera(cam, cfg, k, origin=Vector((0, 0, 0)), scale=1.0):
    c = cfg["cam"]
    r = lerp(c["r"][0], c["r"][1], k)
    az = math.radians(lerp(c["az"][0], c["az"][1], k))
    el = math.radians(lerp(c["el"][0], c["el"][1], k))
    roll = math.radians(lerp(c["roll"][0], c["roll"][1], k))
    tgt = unit(cfg["target"], scale, origin)
    loc = tgt + Vector((math.cos(el) * math.sin(az) * r,
                        -math.cos(el) * math.cos(az) * r,
                        math.sin(el) * r))
    cam.location = loc
    # roll has to happen about the camera's own view axis. Adding to
    # rotation_euler.z rotates about WORLD z, which yaws the shot and pushes
    # the subject off-centre -- that is what put the mouth at 0.63/0.38 of frame.
    q = (tgt - loc).to_track_quat("-Z", "Y") @ Quaternion(Vector((0.0, 0.0, 1.0)), roll)
    cam.rotation_euler = q.to_euler()
    return tgt


def animate_camera(cam, cfg, frames, origin, scale):
    for i, f in enumerate(frames):
        k = ease(cfg["cam"]["ease"], i / max(1, len(frames) - 1))
        place_camera(cam, cfg, k, origin, scale)
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_euler", frame=f)
        cam.data.lens = lerp(cfg["lens"][0], cfg["lens"][1], k)
        cam.data.keyframe_insert("lens", frame=f)


# -------------------------------------------------------------------- props
def counter_world():
    """A wet dark counter with a shallow puddle; the beetle lies on it."""
    slab_m = H.material("Slab", (0.030, 0.028, 0.026), rough=0.22, spec=0.55)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, -0.012))
    slab = bpy.context.object
    slab.name = "Counter"
    slab.scale = (2.2, 2.2, 0.024)
    slab.data.materials.append(slab_m)
    # a shallow puddle: its reflection is what says "wet stone" and it doubles
    # as a rim light on the beetle's underside
    wet = H.sphere("Spill", r=0.055, loc=(0.012, -0.008, 0.0006),
                   scale=(1.0, 0.85, 0.02), segs=40, rings=12,
                   mat=H.material("Spill", (0.020, 0.024, 0.026), rough=0.02,
                                  spec=0.95, coat=1.0))
    return dict(slab=slab, wet=wet)


BEETLE_MESH_LEN = 14.46   # metres of beetle at scale 1.0 (measured from the mesh)


def beetle_len(length_m=0.080, fat=0.72, loc=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0)):
    """A beetle `length_m` long.

    Sizing by scale factor is how the first pass ended up with a 48 cm insect
    that swallowed the camera, so length is the input and scale is derived. The
    length axis is also squashed: a bug in a hand is a fat handful, not a
    specimen on a pin.
    """
    scale = length_m / BEETLE_MESH_LEN / fat
    rig = A.beetle_rig(scale=scale)
    rig["rig"].scale = (scale, scale * fat, scale)
    rig["rig"].location = loc
    rig["rig"].rotation_euler = rot
    rig["scale"] = scale
    rig["base_scale"] = (scale, scale * fat, scale)
    return rig


def hand(side="R", r=0.92, loc=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0)):
    h = H.make_hand(name=f"Hand{side}", r=r * HEAD_SCALE, side=side)
    h["root"].location = loc
    h["root"].rotation_euler = rot
    h["r"] = r
    return h


# --------------------------------------------------------------------- shots
def build_P1(scene):
    """Counter, top-down three-quarter: the fingers close and the bug lifts."""
    world = counter_world()
    bug = beetle_len(0.085, loc=(0.0, 0.0, 0.020), rot=(0.0, 0.0, math.radians(-28.0)))
    hnd = hand(loc=(0.075, -0.020, 0.062),
               rot=(math.radians(52.0), math.radians(14.0), math.radians(-34.0)))
    return dict(world=world, beetle=bug, hand=hnd, head=None, origin=Vector((0, 0, 0.024)))


def build_P2(scene):
    head = H.make_head()
    ob = head["obj"]
    ob.scale = (HEAD_SCALE,) * 3
    # the bug hovers at the lips, head-local: just in front of the mouth
    # in front of the lips, body across the mouth line so the legs dangle
    bug = beetle_len(0.070, loc=(0.052, -0.122, -0.056),
                     rot=(math.radians(6.0), 0.0, math.radians(64.0)))
    return dict(world=None, beetle=bug, hand=None, head=head, origin=Vector((0, 0, 0)))


def build_P3(scene):
    head = H.make_head()
    head["obj"].scale = (HEAD_SCALE,) * 3
    hnd = hand(loc=(-0.135, -0.135, -0.090),
               rot=(math.radians(74.0), math.radians(10.0), math.radians(-52.0)))
    bug = beetle_len(0.072, loc=(-0.052, -0.118, -0.052),
                     rot=(math.radians(5.0), 0.0, math.radians(96.0)))
    return dict(world=None, beetle=bug, hand=hnd, head=head, origin=Vector((0, 0, 0)))


BUILDERS = {"P1": build_P1, "P2": build_P2, "P3": build_P3}


# ---------------------------------------------------------------- animation
def animate_subject(world, cfg, frames):
    head, hnd, bug = world["head"], world["hand"], world["beetle"]
    n = len(frames)

    if hnd:
        for i, f in enumerate(frames):
            k = i / max(1, n - 1)
            if cfg["shot"] == "P1":
                close = smoothstep(0.06, 0.42, k)
                lift = smoothstep(0.48, 0.92, k)
                dz = 0.030 * lift
                hnd["root"].location = (0.075 - 0.026 * close - 0.012 * lift,
                                        -0.020 - 0.008 * close,
                                        0.062 - dz)
                hnd["root"].rotation_euler = (math.radians(66.0 - 6.0 * close),
                                              math.radians(10.0),
                                              math.radians(-18.0 + 10.0 * lift))
            else:
                # P3: the hand brings the bug to the lips and stays, then drops
                close = smoothstep(0.0, 0.35, k)
                away = smoothstep(0.55, 0.95, k)
                hnd["root"].location = (-0.135 - 0.045 * away,
                                        -0.135 + 0.010 * close - 0.090 * away,
                                        -0.090 + 0.010 * close - 0.070 * away)
                hnd["root"].rotation_euler = (math.radians(84.0 - 10.0 * away),
                                              math.radians(-14.0),
                                              math.radians(42.0))
            hnd["root"].keyframe_insert("location", frame=f)
            hnd["root"].keyframe_insert("rotation_euler", frame=f)
            for chain in hnd["fingers"]:
                for j, piv in enumerate(chain):
                    curl = math.radians(-15.0 - 26.0 * j)
                    piv.rotation_euler = (curl, 0.0, 0.0)
                    piv.keyframe_insert("rotation_euler", frame=f)
            for j, piv in enumerate(hnd["thumb"]):
                piv.rotation_euler = (math.radians(-22.0), 0.0, math.radians(-30.0))
                piv.keyframe_insert("rotation_euler", frame=f)

    if head:
        for i, f in enumerate(frames):
            k = i / max(1, n - 1)
            if cfg["shot"] == "P2":
                # jaw drops over the first third, holds, then snaps half shut
                op = smoothstep(0.05, 0.34, k) * (1.0 - 0.45 * smoothstep(0.78, 1.0, k))
            else:
                # P3: open while the bug is at the lips, then shut on a swallow
                op = 0.85 * smoothstep(0.04, 0.26, k) * (1.0 - smoothstep(0.52, 0.66, k))
                op += 0.25 * smoothstep(0.80, 0.90, k) * (1.0 - smoothstep(0.92, 1.0, k))
            # two keys: jawOpen drops the chin, mouthOpen separates the lips.
            # Driving only the jaw leaves the mouth shut -- the lips are part of
            # the skull now, so the opening has to be its own key.
            H.key_shape(head, "jawOpen", f, op * 0.55)
            H.key_shape(head, "mouthOpen", f, min(0.72, op * 0.85))
            H.key_shape(head, "smile", f, 0.10 + 0.10 * math.sin(k * 6.0))
            if cfg["shot"] == "P2" and abs(k - 0.60) < 0.011:
                H.blink(head, f)

    if bug:
        for i, f in enumerate(frames):
            k = i / max(1, n - 1)
            if cfg["shot"] == "P1":
                # sits, then rises with the hand: the lift starts at 0.48
                lift = smoothstep(0.50, 0.95, k)
                bug["rig"].location = (0.0 - 0.010 * lift, 0.0,
                                       0.024 + 0.075 * lift)
                bug["rig"].rotation_euler = (math.radians(-6.0 * lift), 0.0,
                                             math.radians(-24.0 - 12.0 * lift))
            elif cfg["shot"] == "P2":
                # wriggle against the lips: 2 mm and a few degrees is a live bug
                bug["rig"].location = (0.052 + 0.003 * math.sin(k * 19.0), -0.122,
                                       -0.056 + 0.004 * math.sin(k * 12.0))
                bug["rig"].rotation_euler = (math.radians(6.0 + 3.0 * math.sin(k * 15.0)),
                                             0.0, math.radians(64.0 + 7.0 * math.sin(k * 9.0)))
            else:
                # tips in, then is gone past the teeth
                gone = smoothstep(0.46, 0.62, k)
                bug["rig"].location = (-0.052 * (1.0 - gone), -0.118 + 0.080 * gone,
                                       -0.052 + 0.014 * gone)
                bug["rig"].rotation_euler = (math.radians(-8.0 * gone), 0.0,
                                             math.radians(86.0))
                s = 1.0 - 0.85 * gone
                b = bug["base_scale"]
                bug["rig"].scale = (b[0] * s, b[1] * s, b[2] * s)
            bug["rig"].keyframe_insert("location", frame=f)
            bug["rig"].keyframe_insert("rotation_euler", frame=f)
            bug["rig"].keyframe_insert("scale", frame=f)


# --------------------------------------------------------------------- build
def setup(scene, cfg, spp):
    W.setup(scene, dict(cfg, set="leaf", optics=(0.30, 1.05)), spp)
    scene.render.resolution_x = 486
    scene.render.resolution_y = 864
    scene.render.film_transparent = False
    scene.view_settings.exposure = 0.15 if cfg["shot"] != "P1" else 0.30
    scene.render.use_motion_blur = False
    scene.render.motion_blur_shutter = 0.25


def _aim(loc, target):
    return (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def _area(loc, target, energy, size, color, cam=None):
    bpy.ops.object.light_add(type="AREA", location=loc)
    lamp = bpy.context.object
    lamp.data.energy = energy
    lamp.data.size = size
    lamp.data.color = color
    lamp.rotation_euler = _aim(loc, target)
    if cam is not None:
        # a shot that pushes in must not walk out of its own key light; the rig
        # is built in the camera's frame, so it is parented to the camera
        lamp.parent = cam
        lamp.matrix_parent_inverse = cam.matrix_world.inverted()
        lamp.location = loc
        lamp.rotation_euler = _aim(loc, target)
    return lamp


def light_shot(cfg, cam, tgt):
    """Fixed head-local rig -- the one measured on the head board.

    Two attempts to move the rig with the camera failed for reasons worth
    remembering: world-fixed lights with a wide camera azimuth put the key
    behind the head, and parenting to the camera double-transformed it. The
    rig that produced lookdev/human/head_sheet_v9 works as long as the camera
    stays within about 35 degrees of the front, so the shots do that instead.
    """
    tgt = Vector(tgt)

    if cfg["shot"] == "P1":
        # product light on an 8 cm subject: near, small, and weak
        _area((-0.075, -0.085, 0.075), (0.0, 0.0, 0.02), 0.30, 0.035, (1.0, 0.92, 0.82))
        _area((0.085, -0.060, 0.045), (0.0, 0.0, 0.02), 0.10, 0.06, (0.72, 0.84, 1.0))
        _area((0.015, 0.070, 0.045), (0.0, 0.0, 0.02), 0.26, 0.030, (1.0, 0.78, 0.54))
        return

    # In P3 the hand enters from camera-left, so the key lives camera-right:
    # with the key on the hand's side the palm shadowed the entire face.
    sgn = 1.0 if cfg["shot"] == "P3" else -1.0
    _area((sgn * 0.30, -0.34, 0.20), tgt, 0.95, 0.16, (1.0, 0.87, 0.76))
    _area((-sgn * 0.36, -0.30, 0.01), tgt, 0.26, 0.40, (0.66, 0.78, 1.0))
    _area((-sgn * 0.20, 0.26, 0.14), (sgn * 0.05, 0.0, 0.02), 1.30, 0.06,
          (1.0, 0.70, 0.44))
    _area((sgn * 0.02, -0.16, -0.20), (0.0, -0.06, -0.05), 0.10, 0.10,
          (1.0, 0.58, 0.42))


def build(cfg):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    world = BUILDERS[cfg["shot"]](scene)
    origin = world["origin"]

    bpy.ops.object.camera_add(location=(0.0, -3.0, 0.0))
    cam = bpy.context.object
    cam.name = "PilotCam"
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_width = 36.0
    cam.data.lens = cfg["lens"][0]
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = cfg["fstop"]
    scene.camera = cam

    frames = list(range(cfg["start"], cfg["end"] + 1))
    animate_subject(world, cfg, frames)
    animate_camera(cam, cfg, frames, origin, 1.0)
    tgt = place_camera(cam, cfg, 0.0, origin, 1.0)
    cam.data.dof.focus_distance = max(0.05, (tgt - cam.location).length)
    light_shot(cfg, cam, tgt)
    setup(scene, cfg, cfg["sample"])
    return scene, cam


def render_frame(path):
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["stills", "render"], default="stills")
    ap.add_argument("--shots", default="P1,P2,P3")
    ap.add_argument("--spp", type=int, default=4)
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for sid in [s.strip() for s in args.shots.split(",") if s.strip()]:
        cfg = dict(BEATS[sid], shot=sid)
        frames = list(range(cfg["start"], cfg["end"] + 1))
        if args.mode == "stills":
            picks = [frames[len(frames) // 4], frames[len(frames) // 2],
                     frames[int(len(frames) * 0.8)]]
        else:
            picks = frames
        cfg["sample"] = args.spp
        print(f"[pilot] {sid} {len(picks)} frames, spp {cfg['sample']}", flush=True)
        for f in picks:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            scene, cam = build(cfg)
            scene.frame_set(f)
            name = f"{sid}_{f:05d}.png"
            render_frame(out / name)
            print(f"[pilot] wrote {name}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
