"""Compose Wet Leaf: plates -> 1080p master with a film finish.

Grain and vignette are applied here rather than in Blender, because they are a
per-frame 2D operation and Cycles would charge render time for them.

    .venv/bin/python3 projects/bombardier-beetle/compose_wetleaf.py \
        --frames /tmp/wetleaf/frames --audio /tmp/wetleaf/mix.wav --out media/wet-leaf-c2.mp4
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageFilter

W, H = 1920, 1080


def finish(im: Image.Image, vignette=0.34, grain=3.2, seed=0) -> Image.Image:
    up = im.convert("RGB").resize((W, H), Image.LANCZOS)
    up = up.filter(ImageFilter.UnsharpMask(radius=0.6, percent=52, threshold=2))
    arr = np.asarray(up, dtype=np.float32)

    # vignette: cos falloff from the centre, squared for a soft corner
    yy, xx = np.mgrid[0:H, 0:W]
    cx, cy = W / 2.0, H / 2.0
    r = np.sqrt(((xx - cx) / cx) ** 2 + ((yy - cy) / cy) ** 2) / np.sqrt(2.0)
    mask = 1.0 - vignette * (r ** 2.2)
    arr *= mask[..., None]

    # grain: luminance noise, monochrome, so it reads as film not as chroma noise
    rng = np.random.default_rng(seed)
    noise = rng.normal(0.0, grain, (H, W, 1)).astype(np.float32)
    arr += noise * (0.35 + 0.65 * (arr.mean(axis=2, keepdims=True) / 255.0))

    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", default="/tmp/wetleaf/frames")
    ap.add_argument("--audio", default=None)
    ap.add_argument("--out", default="media/wet-leaf.mp4")
    ap.add_argument("--upscaled", default="/tmp/wetleaf/frames_1080p")
    ap.add_argument("--crf", default="16")
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--allow-gaps", action="store_true")
    a = ap.parse_args()

    src = Path(a.frames)
    up = Path(a.upscaled)
    up.mkdir(parents=True, exist_ok=True)
    plates = sorted(src.glob("frame_*.png"))
    if not plates:
        raise SystemExit(f"no plates in {src}")

    first = int(plates[0].stem.split("_")[1])
    last = int(plates[-1].stem.split("_")[1])
    missing = [f for f in range(first, last + 1) if not (src / f"frame_{f:05d}.png").exists()]
    if missing and not a.allow_gaps:
        raise SystemExit(f"{len(missing)} plates missing between {first} and {last}")

    last_img = None
    for f in range(first, last + 1):
        p = src / f"frame_{f:05d}.png"
        out = up / f"frame_{f - first:05d}.jpg"
        if not p.exists():
            if last_img is None:
                raise SystemExit("nothing to hold")
            out.write_bytes(last_img.read_bytes())
            continue
        im = Image.open(p)
        finish(im, seed=f).save(out, quality=95)
        last_img = out
        if (f - first) % 60 == 0:
            print(f"finish {f - first}/{last - first}", flush=True)

    ff = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [ff, "-y", "-framerate", str(a.fps), "-i", str(up / "frame_%05d.jpg")]
    if a.audio:
        cmd += ["-i", a.audio]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", a.crf,
            "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.1"]
    if a.audio:
        cmd += ["-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-shortest"]
    cmd += ["-movflags", "+faststart", a.out]
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    print(" ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)
    print(f"master -> {a.out}  {Path(a.out).stat().st_size / 1e6:.1f} MB  "
          f"{(last - first + 1)} frames")
    return 0


if __name__ == "__main__":
    sys.exit(main())
