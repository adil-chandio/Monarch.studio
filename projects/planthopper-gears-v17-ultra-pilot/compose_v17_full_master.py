#!/usr/bin/env python3
"""
Monarch Studio V17.1 — Full-Length 76.60s (2,298 Frames @ 30 fps) Clean-Screen Master Compositor
================================================================================================
1. Unifies Act I (`0..551` in `/tmp/v17_pilot_build/frames_3d`) + Acts II-IV (`552..2297` in
   `/tmp/v17_full_build/frames_3d`) into a seamless `2,298`-frame `1080x1920` vertical master.
2. Keeps the 3D screen 100% CLEAN (zero top HUD telemetry boxes, zero dark subtitle pills).
3. Renders ONLY next-level Word-Synced Karaoke-Spring Kinetic Typography (`76` micro-cards
   across `210` exact VO words from `voice-lock-planthopper-v15.json`).
4. Applies Zack-D whip-zooms, optical match-cut flashes, Villeneuve Vacuum breath dip, subtle
   cinema vignette + 35mm Kodak 250D luma grain, and seamless Mobius loop continuity (`f=2297 -> f=0000`).
5. Muxes `/tmp/v17_full_build/v17_full_asmr_master_76_6s.wav` (`-14.0 LUFS / -1.01 dBTP` Velvet ASMR)
   into `media/planthopper-gears-v17-ultra-full-film.mp4` (`H.264 High@L4.2 BT.709`).
"""
import json
import math
import multiprocessing as mp
import os
import sys
import time
import numpy as np
from PIL import Image, ImageFilter

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "sdk"))

from monarch_blender_v16.imax_compositor import (
    build_vignette,
    encode_broadcast_mp4,
)
from monarch_blender_v16.retention_compositor import (
    apply_optical_flash_pulse,
    apply_radial_whip_zoom,
    build_viral_kinetic_cards,
    composite_viral_kinetic_captions,
)

PILOT_RAW_DIR = "/tmp/v17_pilot_build/frames_3d"
FULL_RAW_DIR = "/tmp/v17_full_build/frames_3d"
FINAL_FRAME_DIR = "/tmp/v17_full_build/frames_1080p"
AUDIO_MASTER = "/tmp/v17_full_build/v17_full_asmr_master_76_6s.wav"
VOICE_LOCK_JSON = os.path.join(REPO_ROOT, "projects", "planthopper-gears-v15", "voice-lock-planthopper-v15.json")
OUT_MP4 = os.path.join(REPO_ROOT, "media", "planthopper-gears-v17-ultra-full-film.mp4")

W, H = 1080, 1920
FPS = 30
TOTAL_FRAMES = 2298  # Exact 76.600s

VIGNETTE = build_vignette(W, H, strength=0.17)
KINETIC_CARDS = None


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp01((x - e0) / max(1e-6, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def raw_frame_path(f_idx: int) -> str:
    fc = max(0, min(TOTAL_FRAMES - 1, f_idx))
    if fc < 552:
        return os.path.join(PILOT_RAW_DIR, f"frame_{fc:04d}.png")
    return os.path.join(FULL_RAW_DIR, f"frame_{fc:04d}.png")


def load_upscaled_frame(f_idx: int) -> Image.Image:
    p = raw_frame_path(f_idx)
    im = Image.open(p).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
    return im.filter(ImageFilter.UnsharpMask(radius=1.15, percent=62, threshold=2))


def _init_worker(cards):
    global KINETIC_CARDS
    KINETIC_CARDS = cards


def _process_single_frame(f: int) -> int:
    out_jpg = os.path.join(FINAL_FRAME_DIR, f"frame_{f:04d}.jpg")
    base_img = load_upscaled_frame(f)
    t_sec = f / float(FPS)

    # 1. Zack-D Radial Whip-Zoom Transitions
    if 136 <= f <= 146:
        peak = 1.0 - abs(f - 141.5) / 5.5
        if 140 <= f <= 143:
            alpha_w = (f - 139.0) / 5.0
            base_img = Image.blend(load_upscaled_frame(min(141, f)), load_upscaled_frame(max(142, f)), clamp01(alpha_w))
        base_img = apply_radial_whip_zoom(base_img, strength=0.85 * (peak ** 1.3))
    elif 549 <= f <= 556:
        peak = 1.0 - abs(f - 552.0) / 4.5
        if 550 <= f <= 553:
            alpha_w = (f - 549.5) / 4.5
            base_img = Image.blend(load_upscaled_frame(min(551, f)), load_upscaled_frame(max(552, f)), clamp01(alpha_w))
        base_img = apply_radial_whip_zoom(base_img, strength=0.68 * (peak ** 1.35))

    # 2. Optical Match-Cut & Ballistic Detonation Pulses
    flash_pulse = 0.0
    flash_tint = (255.0, 234.0, 190.0)
    if 190 <= f <= 195:
        alpha_m = clamp01((f - 189.5) / 6.0)
        base_img = Image.blend(load_upscaled_frame(min(192, f)), load_upscaled_frame(max(193, f)), alpha_m)
        flash_pulse = 0.45 * math.exp(-(((f - 192.5) / 1.8) ** 2))
        flash_tint = (195.0, 240.0, 255.0)
    elif 332 <= f <= 335:
        flash_pulse = 0.28 * math.exp(-(f - 332) / 1.4)
        flash_tint = (255.0, 232.0, 175.0)
    elif 496 <= f <= 499:
        flash_pulse = 0.25 * math.exp(-(f - 496) / 1.4)
        flash_tint = (255.0, 165.0, 130.0)
    elif 1142 <= f <= 1146:
        # Cambridge dead-nymph 400G bilateral snap!
        flash_pulse = 0.32 * math.exp(-(f - 1142) / 1.5)
        flash_tint = (185.0, 242.0, 255.0)
    elif 1540 <= f <= 1544:
        # Broken tooth fracture shear!
        flash_pulse = 0.28 * math.exp(-(f - 1540) / 1.4)
        flash_tint = (255.0, 155.0, 125.0)
    elif 1722 <= f <= 1726:
        # Adult friction-pad 700G hyper-blast!
        flash_pulse = 0.34 * math.exp(-(f - 1722) / 1.5)
        flash_tint = (255.0, 236.0, 170.0)

    arr = np.asarray(base_img, dtype=np.float32) * VIGNETTE
    if flash_pulse > 0.002:
        arr = apply_optical_flash_pulse(arr, flash_pulse, tint_rgb=flash_tint)

    # 3. Villeneuve Vacuum Optical Breath Dip (41.48s .. 41.80s right before "WAIT.")
    if 41.42 <= t_sec <= 41.82:
        dip = smoothstep(41.42, 41.60, t_sec) * (1.0 - smoothstep(41.70, 41.82, t_sec))
        arr *= (1.0 - 0.34 * dip)

    # 4. Fine deterministic 35mm cinema luma grain (prevents 8-bit bokeh banding)
    rng = np.random.default_rng(171000 + f)
    grain = rng.normal(0.0, 1.65, size=(H, W, 1)).astype(np.float32)
    arr = np.clip(arr + grain, 0.0, 255.0)

    clean_rgb = Image.fromarray(arr.astype(np.uint8), mode="RGB")

    # 5. Clean-Screen Karaoke-Spring Kinetic Typography ONLY (zero HUD boxes!)
    # Solo climax "WAIT." stamps dramatically near center-lower-mid (cy=1060); normal cards at cy=1490
    cy = 1490
    if 41.78 <= t_sec <= 42.40:
        cy = 1060
    composed = composite_viral_kinetic_captions(clean_rgb, t_sec, KINETIC_CARDS, cy_center=cy)
    composed.save(out_jpg, quality=96, subsampling=0)
    return f


def main():
    t0 = time.time()
    os.makedirs(FINAL_FRAME_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(OUT_MP4), exist_ok=True)

    missing = [
        f for f in range(TOTAL_FRAMES)
        if (not os.path.exists(raw_frame_path(f))) or os.path.getsize(raw_frame_path(f)) < 4096
    ]
    if missing:
        raise RuntimeError(f"Missing {len(missing)} raw 3D frames! First missing: {missing[:12]}")
    if not os.path.exists(AUDIO_MASTER):
        raise RuntimeError(f"Missing Velvet ASMR master WAV: {AUDIO_MASTER}")

    with open(VOICE_LOCK_JSON, "r", encoding="utf-8") as fh:
        manifest = json.load(fh)
    cards = build_viral_kinetic_cards(manifest["words"])
    print(
        f"[V17.1 Full Compositor] Loaded {len(manifest['words'])} VO words -> {len(cards)} clean-screen kinetic cards.",
        flush=True,
    )

    n_workers = max(1, min(4, mp.cpu_count()))
    done = 0
    with mp.Pool(processes=n_workers, initializer=_init_worker, initargs=(cards,)) as pool:
        for _ in pool.imap_unordered(_process_single_frame, range(TOTAL_FRAMES), chunksize=16):
            done += 1
            if done % 250 == 0 or done == TOTAL_FRAMES:
                print(f"  [V17.1 Composite] {done:04d}/{TOTAL_FRAMES:04d} frames ({time.time() - t0:.1f}s)", flush=True)

    print("[V17.1 Encode] Encoding H.264 High@L4.2 BT.709 + 48kHz AAC 256k Full Film MP4...", flush=True)
    encode_broadcast_mp4(
        frame_pattern=os.path.join(FINAL_FRAME_DIR, "frame_%04d.jpg"),
        audio_wav=AUDIO_MASTER,
        out_mp4=OUT_MP4,
        fps=FPS,
        crf=20,
        maxrate="9.5M",
        bufsize="19M",
    )
    sz_mb = os.path.getsize(OUT_MP4) / (1024 * 1024)
    print(f"[V17.1 DONE] Full Film MP4 ready: {OUT_MP4} ({sz_mb:.2f} MiB) in {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
