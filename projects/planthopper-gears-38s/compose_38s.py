"""PLANTHOPPER 38 s — recompose from the caption-free 1080p frames.

Why this exists: the delivered 76.6 s master has the original VO's kinetic captions burned
into every frame. A straight re-cut of that master puts the wrong words on screen at the
wrong time. The raw 1080x1920 frames survive in /tmp/v17_full_build/frames_1080p (2,298 of
them, captions and vignette never applied), so this compositor rebuilds the picture from
those: same grade, same grain, same caption system, but captions generated from THIS cut's
narration and timed to it.

    .venv/bin/python3 projects/planthopper-gears-38s/compose_38s.py --all
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "sdk"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from monarch_blender_v16.imax_compositor import build_vignette  # noqa: E402
from monarch_blender_v16.retention_compositor import (  # noqa: E402
    build_viral_kinetic_cards, composite_viral_kinetic_captions,
    apply_optical_flash_pulse,
)
from build_38s import BEATS, FPS, TOTAL_F, VO_PLAN, beat_table, phrase_audio  # noqa: E402

# Raw 3D only. frames_1080p in that build dir holds the COMPOSED frames (captions burned in);
# the untouched renders are split across two dirs, 540x960, 2,298 frames total.
RAW_PILOT = Path("/tmp/v17_pilot_build/frames_3d")
RAW_FULL = Path("/tmp/v17_full_build/frames_3d")
HERE = Path(__file__).resolve().parent
FRAMES_OUT = HERE / "frames_38s"
BUILD = HERE / "build"
W, H = 1080, 1920
VIGNETTE = build_vignette(W, H, strength=0.17)


def raw_frame(idx: int) -> Image.Image:
    """Caption-free render, upscaled exactly the way the master was."""
    idx = max(0, min(2297, int(idx)))
    base = RAW_PILOT if idx < 552 else RAW_FULL
    p = base / f"frame_{idx:04d}.png"
    im = Image.open(p).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
    return im.filter(ImageFilter.UnsharpMask(radius=1.15, percent=62, threshold=2))


# ------------------------------------------------------------------ captions
def caption_words():
    """Word timings for THIS cut, from the retained sentences (not the old manifest)."""
    words = []
    for stem, idx, at, text in VO_PLAN:
        dur = len(phrase_audio(stem, idx)) / 48000.0
        toks = [t for t in text.replace(",", " ").replace(".", " ").split() if t]
        weights = [max(2.0, len(t) + 1.5) for t in toks]
        total = sum(weights)
        t = at + 0.02
        for tok, wgt in zip(toks, weights):
            d = dur * wgt / total
            # a unique line_id per phrase: the card builder flushes on line change, which is
            # what stops "GEARS" from being grouped with the next sentence's "INSIDE"
            words.append(dict(w=tok.upper().strip("'"), t0=round(t, 3),
                              t1=round(t + d * 0.96, 3), line_id=f"{stem}_{idx}"))
            t += d
    words.sort(key=lambda x: x["t0"])
    return words


# -------------------------------------------------------------------- frame
def frame_map(beats):
    """out frame -> (beat, src frame). Speed ramps resample the source linearly."""
    lut = []
    for b in beats:
        n = b["frames"]
        base = b["src_in"] * FPS
        for k in range(n):
            lut.append((b, base + k * b["speed"]))
    assert len(lut) == TOTAL_F, len(lut)
    return lut


def pulses(beats):
    """Where this cut lands a hit: the 400 G snap and the 700 G snap."""
    out = []
    for i, b in enumerate(beats):
        if b["shot"] == "S08" and b["start_s"] < 20.0 < b["start_s"] + b["dur_s"]:
            out.append((b["start_f"] + int(0.62 * b["frames"]), 0.34, (185.0, 242.0, 255.0)))
        if i and beats[i - 1]["shot"] == "S12" and b["speed"] > 1.2:
            out.append((b["start_f"] + 2, 0.40, (255.0, 236.0, 170.0)))
    # four hard cuts get a two-frame exposure punch: cut strength measured 0.82 against
    # 1.65 on the full film, because every shot here is the same macro scale and tonality.
    for f, strength, tint in [(136, 0.30, (255.0, 238.0, 205.0)),
                              (313, 0.26, (215.0, 240.0, 255.0)),
                              (640, 0.30, (255.0, 232.0, 200.0)),
                              (1066, 0.24, (230.0, 246.0, 255.0))]:
        out.append((f, strength, tint))
    return out


def compose(out_jpg: Path, f: int, lut, cards, flash):
    b, src = lut[f]
    t_sec = f / FPS
    img = raw_frame(round(src))
    arr = np.asarray(img, dtype=np.float32) * VIGNETTE
    for pf, strength, tint in flash:
        if pf - 4 <= f <= pf + 30:
            arr = apply_optical_flash_pulse(
                arr, strength * math.exp(-abs(f - pf) / 2.2), tint_rgb=tint)
    # breathe down before the 700 G snap, like the original's vacuum
    if 27.9 <= t_sec <= 28.8:
        arr *= 1.0 - 0.22 * math.sin(math.pi * (t_sec - 27.9) / 0.9)
    rng = np.random.default_rng(38000 + f)
    arr = np.clip(arr + rng.normal(0.0, 1.65, size=(H, W, 1)).astype(np.float32), 0, 255)
    rgb = Image.fromarray(arr.astype(np.uint8), mode="RGB")
    cy = 1490
    if 4.30 <= t_sec <= 4.90:      # the punchline gets the centre stage stamp
        cy = 1140
    rgb = composite_viral_kinetic_captions(rgb, t_sec, cards, cy_center=cy)
    rgb.save(out_jpg, quality=96, subsampling=0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--frames", action="store_true")
    ap.add_argument("--encode", action="store_true")
    a = ap.parse_args()
    beats = beat_table()
    lut = frame_map(beats)
    if a.all or a.frames:
        if FRAMES_OUT.exists():
            shutil.rmtree(FRAMES_OUT)
        FRAMES_OUT.mkdir(parents=True)
        cards = build_viral_kinetic_cards(caption_words())
        flash = pulses(beats)
        print(f"[compose] {len(cards)} kinetic cards, {len(flash)} impact pulses, "
              f"{TOTAL_F} frames")
        t0 = time.time()
        for f in range(TOTAL_F):
            compose(FRAMES_OUT / f"frame_{f:04d}.jpg", f, lut, cards, flash)
            if f % 120 == 0:
                print(f"  {f:4d}/{TOTAL_F}  {time.time() - t0:.1f}s", flush=True)
        print(f"[compose] done in {time.time() - t0:.1f}s")
    if a.all or a.encode:
        encode()


def encode():
    try:
        import imageio_ffmpeg
        FF = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # pragma: no cover
        FF = "ffmpeg"
    mix = BUILD / "planthopper_38s_mix.wav"
    out = HERE / "planthopper-38s-1080p.mp4"
    cmd = [FF, "-y", "-framerate", str(FPS), "-i", str(FRAMES_OUT / "frame_%04d.jpg"),
           "-i", str(mix), "-map", "0:v", "-map", "1:a",
           "-c:v", "libx264", "-preset", "slow", "-crf", "19",
           "-maxrate", "9.5M", "-bufsize", "19M", "-pix_fmt", "yuv420p",
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
           "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
           "-fps_mode", "cfr", "-r", str(FPS), "-shortest",
           "-movflags", "+faststart", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-2500:])
        raise SystemExit("encode failed")
    mb = out.stat().st_size / 1048576
    print(f"[encode] {out}  {mb:.2f} MiB")


if __name__ == "__main__":
    main()
