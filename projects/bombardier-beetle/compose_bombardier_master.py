"""Compose the bombardier film's master from the tier-B plates.

Tier B (chosen): render 720x405 / spp 4, master at 1920x1080. The plates are
upscaled with Lanczos and given a light unsharp pass — a resize alone reads
soft on a 1080p timeline, a resize plus a 0.6-radius unsharp at 55 % reads like
a film master at normal viewing distance.

Never re-draws a frame: if a plate is missing the compose stops and names it,
because a black gap in a master is worse than a late master.

    .venv/bin/python3 projects/bombardier-beetle/compose_bombardier_master.py \
        --frames /tmp/bombardier_build/frames_3d \
        --audio /tmp/bombardier_build/master.wav \
        --out /tmp/bombardier_build/bombardier_master_1080p.mp4
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageFilter

REPO = Path(__file__).resolve().parents[2]
FILM = REPO / "films" / "eaten-alive-then-it-fired-from-inside.json"

MASTER_W, MASTER_H = 1920, 1080


def out_frame(src: Path, dst: Path) -> None:
    im = Image.open(src).convert("RGB")
    up = im.resize((MASTER_W, MASTER_H), Image.LANCZOS)
    up = up.filter(ImageFilter.UnsharpMask(radius=0.6, percent=55, threshold=2))
    up.save(dst, quality=96)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", default="/tmp/bombardier_build/frames_3d")
    ap.add_argument("--audio", default="/tmp/bombardier_build/master.wav")
    ap.add_argument("--out", default="/tmp/bombardier_build/bombardier_master_1080p.mp4")
    ap.add_argument("--upscaled", default="/tmp/bombardier_build/frames_1080p")
    ap.add_argument("--crf", default="16")
    ap.add_argument("--allow-gaps", action="store_true",
                    help="hold the previous frame instead of failing (rough cut only)")
    a = ap.parse_args()

    film = json.loads(FILM.read_text())
    total = int(film["frames"])
    fps = int(film["fps"])
    src_dir = Path(a.frames)
    up_dir = Path(a.upscaled)
    up_dir.mkdir(parents=True, exist_ok=True)

    missing = [f for f in range(total) if not (src_dir / f"frame_{f:05d}.png").exists()]
    if missing and not a.allow_gaps:
        span = f"{missing[0]}..{missing[-1]}" if missing else ""
        raise SystemExit(f"{len(missing)} plates missing (first span {span}); not composing a gapped master")
    if missing:
        print(f"warning: holding {len(missing)} frames (rough cut)", flush=True)

    last = None
    for f in range(total):
        src = src_dir / f"frame_{f:05d}.png"
        dst = up_dir / f"frame_{f:05d}.jpg"
        if not src.exists():
            if last is None:
                raise SystemExit("no frame to hold")
            dst.write_bytes(last.read_bytes())
            continue
        out_frame(src, dst)
        last = dst
        if f % 120 == 0:
            print(f"upscaled {f}/{total}", flush=True)

    ff = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ff, "-y", "-framerate", str(fps), "-i", str(up_dir / "frame_%05d.jpg"),
        "-i", a.audio,
        "-c:v", "libx264", "-preset", "medium", "-crf", a.crf,
        "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.1",
        "-c:a", "aac", "-b:a", "320k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart", str(a.out),
    ]
    print(" ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)

    size = Path(a.out).stat().st_size
    print(f"master -> {a.out}  {size / 1e6:.1f} MB  {total} frames @ {fps} fps")
    return 0


if __name__ == "__main__":
    sys.exit(main())
