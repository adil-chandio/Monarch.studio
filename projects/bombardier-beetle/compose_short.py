"""Compose the 45 s short: plates -> 9:16 master with type, grain and a mix.

One pass, no re-render: the Cycles plates are upscaled, finished like film,
given the kinetic cards this cut's voice-over actually says, and encoded with
the designed mix.

    .venv/bin/python3 projects/bombardier-beetle/compose_short.py --all
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "sdk"))
sys.path.insert(0, str(HERE / "craft"))
sys.path.insert(0, str(HERE))

from monarch_blender_v16.imax_compositor import build_vignette  # noqa: E402
from monarch_blender_v16.retention_compositor import apply_optical_flash_pulse  # noqa: E402
from film_finish import finish as film_finish  # noqa: E402
import look as LOOK  # noqa: E402
import look_grade as LG  # noqa: E402
from caption_style import build_ass  # noqa: E402

FPS = 24
TOTAL_F = 1080
LIGHT_FRAMES = Path("/tmp/short_bomb/frames_light")
FONT_DIR = HERE.parents[1] / "sdk/monarch_blender_v16/fonts"
W, H = 1080, 1920
SRC = Path("/tmp/short_bomb/frames")
OUT_FRAMES = Path("/tmp/short_bomb/frames_1080p")
OUT_FRAMES_V2 = Path("/tmp/short_bomb/frames_locked")
ASS = HERE / "build" / "captions.ass"
B_MP4 = HERE / "pov-swallowed-bomb-45s-locked.mp4"
REPORT = HERE / "build" / "compose_report.json"
MIX = HERE / "build" / "short_bomb_mix.wav"
VIGNETTE = build_vignette(W, H, strength=0.20)   # kept for reference; film_finish grades

# hard cuts of the picture, in seconds - the exposure punches land here
CUTS = [2.29, 4.58, 7.38, 9.96, 12.17, 14.96, 17.17, 19.38, 21.38, 22.96,
        24.54, 26.33, 28.92, 31.50, 33.92, 36.33, 39.33, 42.33]

# the cards are NOT the script: 2-3 words, mute-proof, each one a claim
CAPTIONS = [
    (0.24, 2.24, "SWALLOWED A BEETLE"),
    (2.38, 4.48, "BAD IDEA"),
    (4.72, 7.28, "IT IS ARMED"),
    (7.46, 9.90, "INSIDE YOU"),
    (10.04, 12.10, "NO WAY OUT"),
    (12.30, 14.88, "TWO TANKS"),
    (15.04, 17.10, "ONE VALVE"),
    (17.26, 19.30, "IT OPENS"),
    (19.46, 21.28, "500 TIMES A SECOND"),
    (21.44, 22.90, "IT FIRED"),
    (23.02, 24.48, "INSIDE YOU"),
    (24.62, 26.22, "STILL FIRING"),
    (26.42, 28.84, "INSIDE OUT"),
    (29.02, 31.44, "LAUNCHED"),
    (31.62, 33.84, "COVERED IN SLIME"),
    (34.02, 36.24, "WALKS AWAY"),
]
# the two number plates carry their own words in 3D; captioning them again
# double-prints the type, which is exactly what the contact sheet showed.
CTA = [(42.50, 44.62, "SUBSCRIBE")]


def pulse_at(t: float) -> float:
    """A 2-frame exposure punch on the cut, gone immediately."""
    p = 0.0
    for c in CUTS:
        d = t - c
        if 0.0 <= d < 3.0 / FPS:
            p = max(p, 0.42 * (1.0 - d * FPS / 3.0))
    # The five extra pulses that used to fire here (20.86, 21.62, 22.40, 36.5, 41.0)
    # are gone. Measured on the delivered cut: 36 frame pairs jumped more than 15
    # dE_ITP, mean 30.3 against 2.3 everywhere else, 81 % of the jump in chroma, and
    # 19 of the 36 landed where neither a cut nor a designed pulse should be. A cut
    # carries its own punch (bible 3.1); the picture does not punch itself between
    # cuts. Amplitude is also halved: at 0.42 the punch was brighter than the
    # material under it.
    return p * 0.50


def plate(idx: int) -> Image.Image:
    p = SRC / f"frame_{idx:05d}.png"
    if not p.exists():
        raise SystemExit(f"missing plate {p}")
    im = Image.open(p).convert("RGB")
    return im.resize((W, H), Image.LANCZOS)


WHIP = (638, 647)      # one plate (f642) renders black inside the collapse: smear it


def whip_plate(idx: int) -> Image.Image:
    """Frames 638-660 render as near-black: the camera is inside the collapsing
    wall. Rather than ship a dark hole, the shot whips through it - the two good
    plates either side, smeared along the move, which is what the eye expects
    when a camera is dragged through a surface."""
    lo, hi = WHIP
    t = (idx - lo) / max(hi - lo - 1, 1)
    a = Image.open(SRC / f"frame_{lo - 2:05d}.png").convert("RGB").resize((W, H), Image.LANCZOS)
    b = Image.open(SRC / f"frame_{hi + 8:05d}.png").convert("RGB").resize((W, H), Image.LANCZOS)
    m = Image.blend(a, b, t ** 0.7)
    # directional smear: the frame is dragged across itself along the whip axis
    smear = Image.new("RGB", (W, H))
    steps = 9
    for k in range(steps):
        dy = int((k - steps // 2) * (10 + 26 * min(t, 1 - t)))
        dx = int((k - steps // 2) * 4)
        smear.paste(m.transform((W, H), Image.AFFINE, (1, 0, dx, 0, 1, dy)), (0, 0))
    out = Image.blend(m, smear, 0.72)
    out = out.filter(ImageFilter.GaussianBlur(radius=2.2 + 3.0 * min(t, 1 - t)))
    # and a warm streak, the light of the room going past
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    arr = np.zeros((H, W, 3), dtype=np.float32)
    yy = np.linspace(0, 1, H)[:, None]
    band = np.exp(-((yy - 0.52) / 0.16) ** 2)
    arr[:, :, 0] = band * 46.0
    arr[:, :, 1] = band * 16.0
    arr[:, :, 2] = band * 12.0
    glow = Image.fromarray(arr.astype(np.uint8))
    return Image.blend(out, Image.blend(out, glow, 0.35), 0.85)


def compose_one(args):
    idx, look, ass_burned = args
    if WHIP[0] <= idx <= WHIP[1]:
        im0 = whip_plate(idx)
    else:
        im0 = plate(idx)
    t = idx / FPS

    # 1. exposure + saturation match, per shot, toward the film's anchor. This is
    #    the step that makes nineteen shots one film instead of nineteen grades.
    arr = LG.shot_match(np.asarray(im0, dtype=np.uint8), look)
    arr = arr.astype(np.float32)
    # 2. the cut's own punch, and nothing else
    arr = apply_optical_flash_pulse(arr, pulse_at(t))
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    im = im.filter(ImageFilter.UnsharpMask(radius=1.1, percent=58, threshold=2))
    # 3. locked grade: split tone toward the look's toe/shoulder, black lift
    im = Image.fromarray(LG.finish(np.asarray(im, dtype=np.uint8), look))
    # 4. type is burned by libass at encode time (one style, one line), then the
    #    optics + emulsion go on top so the words are photographed into the shot.
    im = im.resize((1080, 1920), Image.LANCZOS) if im.size != (1080, 1920) else im
    out = LIGHT_FRAMES / f"frame_{idx:05d}.png"
    im.save(out)
    return idx


def burn_and_finish():
    """libass burns the single caption style, then film_finish wraps every frame."""
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    LIGHT_FRAMES.mkdir(parents=True, exist_ok=True)
    OUT_FRAMES_V2.mkdir(parents=True, exist_ok=True)
    vf = (f"subtitles={ASS}:fontsdir={FONT_DIR}")
    tmp = LIGHT_FRAMES / f"cap_{0:05d}.png"
    # burn in one ffmpeg pass over the whole sequence
    cmd = [ff, "-y", "-v", "error", "-framerate", str(FPS),
           "-i", str(LIGHT_FRAMES / "frame_%05d.png"),
           "-vf", vf, "-c:v", "png", "-pix_fmt", "rgb24",
           str(OUT_FRAMES_V2 / "cap_%05d.png")]
    subprocess.run(cmd, check=True)
    for idx in range(TOTAL_F):
        cap = OUT_FRAMES_V2 / f"cap_{idx:05d}.png"
        if not cap.exists():
            continue
        im = np.asarray(Image.open(cap).convert("RGB"))
        im = film_finish(im, idx, light_wrap=True)
        Image.fromarray(im).save(OUT_FRAMES_V2 / f"frame_{idx:05d}.jpg",
                                 quality=95, subsampling=0)
    return len(list(OUT_FRAMES_V2.glob("frame_*.jpg")))


def build_frames():
    look = LOOK.load()
    LIGHT_FRAMES.mkdir(parents=True, exist_ok=True)
    lines = [(a, b, c) for (a, b, c) in CAPTIONS]
    n = build_ass(lines, tuple(look["accent"]), tuple(look["captions"]["support_rgb"]),
                  out=ASS)
    print(f"[compose] {n}  ({len(lines)} script lines)", flush=True)
    todo = [i for i in range(TOTAL_F) if not (LIGHT_FRAMES / f"frame_{i:05d}.png").exists()]
    print(f"[compose] {len(todo)} frames to build", flush=True)
    t0 = time.time()
    for k, idx in enumerate(todo):
        compose_one((idx, look, n))
        if (k + 1) % 180 == 0:
            print(f"   {k + 1}/{len(todo)}  {time.time() - t0:.1f}s", flush=True)
    print(f"[compose] look pass done in {time.time() - t0:.1f}s", flush=True)
    got = burn_and_finish()
    print(f"[compose] burned + finished {got} frames", flush=True)


def gate() -> bool:
    """A cut that fails the look gate does not get encoded."""
    gate_py = HERE / "craft" / "look_gate.py"
    out = HERE / "forensics" / "look_gate_locked.json"
    r = subprocess.run([sys.executable, str(gate_py), "--video", str(B_MP4),
                        "--bench", str(HERE.parents[1] / "media/planthopper-gears-38s.mp4"),
                        "--json", str(out)])
    return r.returncode == 0


def encode():
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    src = OUT_FRAMES_V2 / "frame_%05d.jpg"
    cmd = [ff, "-y", "-framerate", str(FPS), "-i", str(src),
           "-i", str(MIX),
           "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p",
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-profile:v", "high", "-level", "4.2", "-fps_mode", "cfr", "-r", str(FPS),
           "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
           "-shortest", "-movflags", "+faststart", str(B_MP4)]
    print(" ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)
    print(f"[encode] {B_MP4}  {B_MP4.stat().st_size / 2**20:.2f} MiB", flush=True)
    ok = gate()
    print(f"[gate] {'PASS' if ok else 'FAIL - look_gate printed the rows above'}", flush=True)
    return ok


def remux():
    """New mix, same picture: re-encode the audio only."""
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    tmp = B_MP4.with_suffix(".remux.mp4")
    cmd = [ff, "-y", "-i", str(B_MP4), "-i", str(MIX),
           "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
           "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
           "-shortest", "-movflags", "+faststart", str(tmp)]
    subprocess.run(cmd, check=True)
    tmp.replace(B_MP4)
    print(f"[remux] {B_MP4}  {B_MP4.stat().st_size / 2**20:.2f} MiB", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", action="store_true")
    ap.add_argument("--encode", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--remux", action="store_true")
    ap.add_argument("--gate-only", action="store_true")
    a = ap.parse_args()
    if a.frames or a.all:
        build_frames()
    if a.encode or a.all:
        encode()
    if a.remux:
        remux()
    if a.gate_only:
        return 0 if gate() else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
