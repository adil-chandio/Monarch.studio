#!/usr/bin/env python3
"""
Trap-jaw ant — pilot engine (season 'small-machines', episode 2)
===============================================================
Builds the scene from `trapjaw_scene.py`, drives the jaw from `trapjaw_physics.py`
(calibrated to the published 0.13 ms strike), and renders frames with native Cycles
3D shutter motion blur + OIDN.

  # one look-dev still per shot, to judge composition before spending render time
  LD_LIBRARY_PATH=/tmp/bpy_shims .venv/bin/python3 projects/trapjaw-latch-pilot/blender_trapjaw_engine.py \
      --mode lookdev --shots S01,S02,S03 --out /tmp/trapjaw_build/lookdev

  # the pilot: 360 frames (S01..S03)
  HYP=... engine.py --mode render --shots S01,S02,S03 --frames-dir /tmp/trapjaw_build/frames_3d

Units: 1 BU = 1 mm. Camera f-stop follows the millimetre-scene law (0.48-0.65).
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

import trapjaw_scene as S  # noqa: E402
import trapjaw_physics as P  # noqa: E402
from monarch_blender_v16.render_backend import configure  # noqa: E402

FPS = 30

# shot -> (start, end, camera position, look-at, lens, f-stop, shutter, motion)
SHOTS = {
    "S01": dict(start=0, end=119, cam=(9.1, 5.9, 2.9), look=(0.0, 0.70, -0.12),
                lens=55.0, fstop=0.50, shutter=0.22, motion="tremble"),
    "S02": dict(start=120, end=239, cam=(3.60, 5.00, 1.75), look=(0.05, 1.70, 0.10),
                lens=85.0, fstop=0.48, shutter=0.25, motion="trigger"),
    "S03": dict(start=240, end=359, cam=(10.4, 4.30, 1.60), look=(0.0, 0.90, -0.18),
                lens=55.0, fstop=0.55, shutter=0.38, motion="strike"),
    "S04": dict(start=360, end=499, cam=(9.2, 6.6, 3.1), look=(0.0, 1.30, -0.15),
                lens=80.0, fstop=0.58, shutter=0.30, motion="aftermath"),
    "S05": dict(start=500, end=649, cam=(0.2, -4.6, 2.2), look=(0.0, 0.0, 0.0),
                lens=85.0, fstop=0.55, shutter=0.22, motion="crosssection"),
    "S06": dict(start=650, end=799, cam=(0.9, -2.0, 1.5), look=(0.0, 0.62, 0.34),
                lens=90.0, fstop=0.50, shutter=0.20, motion="gauge"),
    "S07": dict(start=800, end=959, cam=(2.4, -3.0, 1.7), look=(0.0, 0.2, -0.2),
                lens=80.0, fstop=0.55, shutter=0.22, motion="windup"),
    "S08": dict(start=960, end=1099, cam=(3.4, 1.2, 1.2), look=(0.0, 0.7, 0.25),
                lens=70.0, fstop=0.58, shutter=0.25, motion="latch"),
    "S09": dict(start=1100, end=1199, cam=(3.8, -1.0, 2.0), look=(0.0, 0.5, 0.1),
                lens=85.0, fstop=0.55, shutter=0.22, motion="cycle"),
    "S10": dict(start=1200, end=1339, cam=(5.0, 2.4, 0.9), look=(0.0, 0.9, -0.6),
                lens=60.0, fstop=0.60, shutter=0.40, motion="groundstrike"),
    "S11": dict(start=1340, end=1459, cam=(6.5, 4.0, 2.4), look=(0.0, 2.0, -0.4),
                lens=50.0, fstop=0.62, shutter=0.35, motion="launch"),
    "S12": dict(start=1460, end=1559, cam=(7.5, 5.5, 3.6), look=(0.0, 3.0, 0.2),
                lens=45.0, fstop=0.62, shutter=0.30, motion="airborne"),
    "S13": dict(start=1560, end=1709, cam=(4.2, -1.6, 2.6), look=(0.0, 1.1, -0.2),
                lens=70.0, fstop=0.55, shutter=0.25, motion="land"),
    "S14": dict(start=1710, end=1859, cam=(2.9, -3.9, 1.55), look=(0.0, 0.95, 0.05),
                lens=70.0, fstop=0.55, shutter=0.22, motion="loop"),
}


def materials():
    return {
        "head": S.chitin_material("Head_Chitin", base=(0.26, 0.105, 0.038)),
        "eye": S.chitin_material("Eye_Chitin", base=(0.03, 0.025, 0.02), rough=0.12, sss=0.0),
        "mandible": S.chitin_material("Mandible_Chitin", base=(0.30, 0.12, 0.045), rough=0.22),
        "hair": S.chitin_material("Trigger_Hair", base=(0.55, 0.24, 0.08), rough=0.35, sss=0.3),
        "antenna": S.chitin_material("Antenna", base=(0.30, 0.14, 0.05), rough=0.4),
        "latch": S.chitin_material("Latch_Lip", base=(0.62, 0.52, 0.30), rough=0.2),
        "amber": S.amber_material("Amber_Resilin"),
        "brass": S.brass_material(),
        "leaf": S.leaf_material(),
        "velvet": S.velvet_material(),
        "mote": S.mote_material(),
    }


def build_world(scene, shot_name):
    """Scene dressing per shot. The bench is the season's identity, the leaf is the film's."""
    cfg = SHOTS[shot_name]
    mats = materials()
    ant = S.build_ant(mats)
    S.build_lighting(scene)
    if cfg["motion"] in ("groundstrike", "launch", "airborne", "land"):
        S.build_leaf(mats["leaf"])
    else:
        bpy.ops.mesh.primitive_plane_add(size=40.0, location=(0, 0, -1.25))
        bench = bpy.context.object
        bench.name = "Bench"
        bench.data.materials.append(mats["velvet"])
    if cfg["motion"] in ("crosssection", "windup", "cycle"):
        S.build_spring(mats["amber"])
    S.build_motes(mats["mote"])
    return ant, mats, cfg


def animate(ant, cfg, shot_name):
    """Jaw motion comes from the physics; hair motion is the latch being tripped."""
    frame_start, frame_end = cfg["start"], cfg["end"]
    n = frame_end - frame_start + 1
    jaw = ant["mandibles"]["R"]
    jaw_l = ant["mandibles"]["L"]
    # Open pose: the jaws are cocked outward under the latch. Rotation about Z sends a
    # +Y-pointing jaw toward -X, so the RIGHT jaw opens with a negative angle.
    OPEN = 0.85
    jaw.rotation_euler.z = -OPEN
    jaw_l.rotation_euler.z = OPEN
    base = -OPEN

    if cfg["motion"] == "tremble":
        for i, f in enumerate(range(frame_start, frame_end + 1)):
            t = i / max(n - 1, 1)
            a = 0.006 * math.sin(2 * math.pi * 3.1 * t) + 0.002 * math.sin(2 * math.pi * 7.7 * t)
            jaw.rotation_euler.z = base + a
            jaw_l.rotation_euler.z = -base - a
            jaw.keyframe_insert("rotation_euler", index=2, frame=f)
            jaw_l.keyframe_insert("rotation_euler", index=2, frame=f)
    elif cfg["motion"] == "trigger":
        hair = ant["hairs"][2]
        rest = hair.rotation_euler.x
        for i, f in enumerate(range(frame_start, frame_end + 1)):
            t = i / max(n - 1, 1)
            bend = math.radians(-26.0) * min(1.0, max(0.0, (t - 0.25) / 0.5))
            hair.rotation_euler.x = rest + bend
            hair.keyframe_insert("rotation_euler", index=0, frame=f)
    elif cfg["motion"] in ("strike", "groundstrike"):
        theta = P.jaw_curve(n, FPS, slow_motion=12000.0 if cfg["motion"] == "strike" else 4000.0)
        frac = theta / math.pi          # 1.0 = fully cocked, 0.0 = closed
        for i, f in enumerate(range(frame_start, frame_end + 1)):
            jaw.rotation_euler.z = -OPEN * frac[i]
            jaw_l.rotation_euler.z = OPEN * frac[i]
            jaw.keyframe_insert("rotation_euler", index=2, frame=f)
            jaw_l.keyframe_insert("rotation_euler", index=2, frame=f)
    elif cfg["motion"] in ("aftermath", "loop"):
        # jaw open, heavy and still; the smear is gone, the leaf remembers
        jaw.rotation_euler.z = base
        jaw_l.rotation_euler.z = -base


RES = {"x": 540, "y": 960}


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
    ap.add_argument("--shots", default="S01,S02,S03")
    ap.add_argument("--out", default="/tmp/trapjaw_build/lookdev")
    ap.add_argument("--frames-dir", default="/tmp/trapjaw_build/frames_3d")
    ap.add_argument("--spp", type=int, default=10)
    ap.add_argument("--frame-step", type=int, default=1)
    ap.add_argument("--max-frames", type=int, default=0)
    ap.add_argument("--res", default="540x960", help="resolution, e.g. 400x711 for fast looks")
    args = ap.parse_args()

    shots = [s.strip() for s in args.shots.split(",") if s.strip()]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.mode == "render":
        Path(args.frames_dir).mkdir(parents=True, exist_ok=True)

    total = 0
    for shot in shots:
        if shot not in SHOTS:
            print(f"unknown shot {shot}")
            return 2
        scene = S.reset_scene()
        rw, rh = (int(v) for v in args.res.lower().split("x"))
        RES["x"], RES["y"] = rw, rh
        cfg = SHOTS[shot]
        if args.res != "540x960":
            cfg = dict(cfg)
            cfg["cam"] = tuple(c * 1.22 for c in cfg["cam"])
        ant, mats, cfg = build_world(scene, shot)
        cam = S.build_camera(scene, cfg["cam"], cfg["look"], lens=cfg["lens"],
                             fstop=cfg["fstop"])
        animate(ant, cfg, shot)
        setup_render(scene, cfg, args.spp, motion_blur=cfg["shutter"] > 0.0)

        frames = list(range(cfg["start"], cfg["end"] + 1, args.frame_step))
        if args.mode == "lookdev":
            frames = [frames[len(frames) // 2]]
        if args.max_frames:
            frames = frames[:args.max_frames]
        for f in frames:
            scene.frame_set(f)
            if args.mode == "lookdev":
                path = out / f"{shot}_f{f:04d}.png"
            else:
                path = Path(args.frames_dir) / f"frame_{f:04d}.png"
                if path.exists():
                    continue
            render_frame(path)
            total += 1
            print(f"[{shot}] frame {f} -> {path}", flush=True)
    print(f"done: {total} frame(s)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
