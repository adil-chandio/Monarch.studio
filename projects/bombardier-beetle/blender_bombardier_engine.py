#!/usr/bin/env python3
"""
Bombardier beetle — render engine (Act I first)
===============================================
Builds the scene from `bombardier_scene.py` and renders with Cycles + OIDN.
Act I is five beats of the compiled film (`films/eaten-alive-then-it-fired-from-inside.json`):
the toad, the tongue, the beat of black, the pop inside, and the promise.

  # look-dev: one still per shot, small and fast, to judge framing before render time
  LD_LIBRARY_PATH=/tmp/bpy_shims .venv/bin/python3 \
      projects/bombardier-beetle/blender_bombardier_engine.py \
      --mode lookdev --shots S01,S04 --res 480x270

  # Act I: 1,200 frames (S01..S05)
  LD_LIBRARY_PATH=/tmp/bpy_shims .venv/bin/python3 \
      projects/bombardier-beetle/blender_bombardier_engine.py \
      --mode render --shots S01,S02,S03,S04,S05 --spp 6 --frames-dir /tmp/bombardier_build/frames_3d

Units: 1 BU = 1 mm. A 14 mm beetle is seen from 120-220 mm; at that working distance the
millimetre-scene f-stop law of the pilot (0.48-0.65 at 10-13 mm) does not apply — the
subject is 10x further away and the aperture has to be closed to keep a whole beetle in
focus. Measured in lookdev, not assumed.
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

import bombardier_scene as S  # noqa: E402
from monarch_blender_v16.render_backend import configure
from monarch_blender_v16 import motion_kit as MK  # noqa: E402

FPS = 24

# shot -> timing, camera, optics, and what the shot is for
SHOTS = {
    # lookdev-only: the beetle alone, to check the build before it takes screen time
    "S00": dict(start=0, end=23, cam=(19, 27, 19), look=(0, 1.0, 3.0), beetle=(0, 0, 0),
                hide_toad=True,
                lens=100.0, fstop=11.0, shutter=0.2, push=0.03, drift=0.012),
    "S01": dict(beetle=(0, 30, 0), start=0, end=239, cam=(24, 47, 13), look=(0, 30, 2.4),
                lens=85.0, fstop=5.6, shutter=0.25, push=0.05, drift=0.016),
    "S02": dict(beetle=(0, 30, 0), start=240, end=479, cam=(46, 104, 34), look=(0, 30, 10),
                lens=85.0, fstop=16.0, shutter=0.35, push=0.10, drift=0.024),
    "S03": dict(beetle=(0, 26, 0), start=480, end=719, cam=(26, 78, 20), look=(0, 26, 12),
                lens=70.0, fstop=8.0, shutter=0.22, push=0.05, drift=0.030),
    "S04": dict(beetle=(0, 26, 0), start=720, end=959, cam=(64, 78, 30), look=(0, 18, 12),
                lens=60.0, fstop=8.0, shutter=0.30, push=0.07, drift=0.022),
    "S05": dict(beetle=(0, 26, 0), start=960, end=1199, cam=(98, 162, 86), look=(0, 20, 12),
                lens=50.0, fstop=16.0, shutter=0.18, push=0.05, drift=0.018),
}

RES = {"x": 960, "y": 540}


def materials():
    return S.materials()


def build_world(scene, shot_name):
    cfg = SHOTS[shot_name]
    mats = materials()
    S.build_world(scene)
    S.build_ground(mats)
    S.build_litter(mats)
    toad = None if cfg.get("hide_toad") else S.build_toad(mats)
    beetle = S.build_beetle(mats)
    S.build_motes(mats)
    S.build_lighting(scene, key_strength=2.6, rim_strength=3.6, fill_strength=0.24)

    # the pop: an emissive core inside the toad, dark until it fires
    glow = S._sphere("PopCore", (0, 6, 14), (2.6, 2.6, 2.2), mats["glow"], segments=24, rings=12)
    glow.data.materials.clear()
    glow.data.materials.append(mats["glow"])
    glow.visible_shadow = False

    for ob in glow.modifiers:
        pass
    return toad, beetle, glow, cfg, mats


def place_beetle(beetle, loc):
    for key, ob in beetle.items():
        if isinstance(ob, list):
            for o in ob:
                o.location = (o.location.x + loc[0], o.location.y + loc[1], o.location.z + loc[2])
        elif ob is not None:
            ob.location = (ob.location.x + loc[0], ob.location.y + loc[1], ob.location.z + loc[2])


def animate_camera(cam, cfg):
    """Three setups per shot, each with its own orbit — same grammar as Act II."""
    start, end = cfg["start"], cfg["end"]
    frames = list(range(start, end + 1))
    target, az, el, r = MK.tracks_from_cam(cfg["cam"], cfg["look"])
    rnd = __import__("random").Random(sum(ord(c) for c in str(cfg.get("scene", ""))) % 13)
    library = [(0.0, 0.0, 1.0, 1.0), (30.0, 8.0, 0.70, 1.30), (-24.0, -6.0, 0.86, 0.85)]
    rnd.shuffle(library)
    edges = [0, len(frames) // 3, 2 * len(frames) // 3, len(frames)]
    for i in range(3):
        seg = frames[edges[i]:edges[i + 1]]
        if not seg:
            continue
        daz, del_, dr, dl = library[i]
        sign = 1.0 if (i + len(seg)) % 2 else -1.0
        MK.kinetic_camera(
            cam, target, seg,
            az=(az + daz, az + daz + rnd.uniform(12.1, 19.0) * sign),
            el=(el + del_, el + del_ + rnd.uniform(-3.0, 5.0)),
            radius=(r * dr, r * dr * rnd.uniform(0.80, 0.90)),
            roll=(0.0, rnd.uniform(0.8, 2.0) * sign),
            shake=0.0020,
            focus=(r * dr, r * dr * 0.85) if cam.data.dof.use_dof else None,
            lens=(cfg["lens"] * dl, cfg["lens"] * dl * rnd.uniform(0.97, 1.04)),
            seed=float(i * 4.3 + 1.0),
        )


def animate_toad(toad, cfg):
    """Breathing, the tongue snap, and the recoil: the toad is never a prop."""
    if toad is None:
        return
    start, end = cfg["start"], cfg["end"]
    n = end - start + 1
    body = toad["body"]
    head = toad["head"]
    tongue = toad["tongue"]
    for i, f in enumerate(range(start, end + 1)):
        t = i / max(n - 1, 1)
        breath = 1.0 + 0.012 * math.sin(2 * math.pi * (0.55 * t) + 0.4)
        body.scale = (16 * breath, 21 * breath, 12 * breath)
        body.keyframe_insert("scale", frame=f)
        head.keyframe_insert("location", index=2, frame=f)

        # tongue: fires at t=0.38 and retracts by 0.52 (this shot only)
        if cfg["start"] == 240:
            if 0.34 <= t <= 0.52:
                k = (t - 0.34) / 0.18
                ext = math.sin(math.pi * min(1.0, k)) ** 0.7
            else:
                ext = 0.0
            tongue.scale = (1.0 + 0.35 * ext, 1.0 + 26.0 * ext, 1.0 + 0.35 * ext)
            tongue.keyframe_insert("scale", frame=f)
            tongue.location = (0.0, 25.0 + 22.0 * ext, 8.0)
            tongue.keyframe_insert("location", frame=f)


def animate_glow(glow, cfg):
    """The pop inside the body: one burst, then a low ember."""
    start, end = cfg["start"], cfg["end"]
    n = end - start + 1
    mat = glow.data.materials[0]
    nt = mat.node_tree
    bsdf = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    for i, f in enumerate(range(start, end + 1)):
        t = i / max(n - 1, 1)
        if cfg["start"] == 720:                       # the pop shot
            strength = 0.0 if t < 0.45 else 26.0 * math.exp(-(t - 0.45) / 0.10)
        elif cfg["start"] == 960:                     # the promise: a settled ember
            strength = 1.6 + 0.5 * math.sin(2 * math.pi * 0.8 * t)
        elif cfg["start"] == 480:                     # the black beat: barely there
            strength = 0.20
        else:
            strength = 0.0
        bump = bsdf.inputs["Emission Strength"]
        bump.default_value = strength
        bump.keyframe_insert("default_value", frame=f)
        glow.scale = (1.0 + 0.35 * (strength / 26.0),) * 3
        glow.keyframe_insert("scale", frame=f)


def setup_render(scene, cfg, samples, motion_blur=True):
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO"
    scene.cycles.denoising_prefilter = "FAST"
    scene.render.resolution_x = RES["x"]
    scene.render.resolution_y = RES["y"]
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.render.use_motion_blur = motion_blur
    scene.render.motion_blur_shutter = cfg["shutter"]
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.42
    configure(scene, device="CPU", seed=11)
    scene.cycles.use_adaptive_sampling = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"


def render_frame(path):
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["lookdev", "render"], default="lookdev")
    ap.add_argument("--shots", default="S01")
    ap.add_argument("--out", default="/tmp/bombardier_build/lookdev")
    ap.add_argument("--frames-dir", default="/tmp/bombardier_build/frames_3d")
    ap.add_argument("--spp", type=int, default=8)
    ap.add_argument("--res", default="960x540")
    ap.add_argument("--max-frames", type=int, default=0)
    ap.add_argument("--frame-step", type=int, default=1)
    ap.add_argument("--look-frame", type=float, default=0.55, help="fraction into the shot")
    ap.add_argument("--range", default=None,
                    help="absolute frame range for a shard worker, e.g. 120-240")
    a = ap.parse_args()

    RES["x"], RES["y"] = (int(v) for v in a.res.lower().split("x"))
    wanted = [s.strip().upper() for s in a.shots.split(",") if s.strip()]

    scene = S.reset_scene()
    out_dir = Path(a.out if a.mode == "lookdev" else a.frames_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    total = 0
    for name in wanted:
        cfg = SHOTS[name]
        toad, beetle, glow, cfg, mats = build_world(scene, name)
        place_beetle(beetle, cfg.get("beetle", (0, 26, 0)))
        cam = S.build_camera(scene, cfg["cam"], cfg["look"], cfg["lens"], cfg["fstop"])
        animate_camera(cam, cfg)
        animate_toad(toad, cfg)
        animate_glow(glow, cfg)
        setup_render(scene, cfg, a.spp)

        if a.mode == "lookdev":
            f = cfg["start"] + int((cfg["end"] - cfg["start"]) * a.look_frame)
            scene.frame_set(f)
            render_frame(out_dir / f"{name}_f{f:04d}.png")
            total += 1
            print(f"[{name}] lookdev frame {f} -> {out_dir}")
        else:
            frames = list(range(cfg["start"], cfg["end"] + 1, a.frame_step))
            if a.range:
                lo, _, hi = a.range.partition("-")
                lo, hi = int(lo), int(hi or lo)
                frames = [f for f in frames if lo <= f <= hi]
            if a.max_frames:
                frames = frames[:a.max_frames]
            for f in frames:
                target = out_dir / f"frame_{f:05d}.png"
                if target.exists():
                    continue
                scene.frame_set(f)
                render_frame(target)
                total += 1
                if total % 10 == 0:
                    print(f"[{name}] {f} ({total})", flush=True)
        if name != wanted[-1]:
            scene = S.reset_scene()
    print(f"done {total} frames")
    return 0


if __name__ == "__main__":
    sys.exit(main())
