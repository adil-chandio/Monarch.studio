"""Compose Wet Leaf: plates -> 1080p master with a film finish.

Grain and vignette are applied here rather than in Blender, because they are a
per-frame 2D operation and Cycles would charge render time for them.

    .venv/bin/python3 projects/bombardier-beetle/compose_wetleaf.py \
        --frames /tmp/wetleaf/frames --audio /tmp/wetleaf/mix.wav --out media/wet-leaf-c2.mp4
"""
from __future__ import annotations

import argparse
import os
from multiprocessing import Pool
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).parent / "craft"))
from film_finish import finish as film_finish  # noqa: E402

W, H = 1920, 1080


def finish(im: Image.Image, frame: int = 0) -> Image.Image:
    """Upscale, then run the optical/emulsion chain at delivery resolution.

    Grain is applied after the resize on purpose: grain belongs to the final
    medium, so scaling it up after the fact would make it softer than the image.
    """
    up = im.convert("RGB").resize((W, H), Image.LANCZOS)
    up = up.filter(ImageFilter.UnsharpMask(radius=0.6, percent=42, threshold=2))
    return Image.fromarray(film_finish(np.asarray(up), frame))


def _finish_job(job) -> tuple[int, bool]:
    """Module-level so it survives the trip to a worker process."""
    f, first, src, up = job
    p = src / f"frame_{f:05d}.png"
    out = up / f"frame_{f - first:05d}.jpg"
    if not p.exists():
        return f, False
    finish(Image.open(p), f - first).save(out, quality=95)
    return f, True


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

    todo = [(f, first, src, up) for f in range(first, last + 1)
            if not (up / f"frame_{f - first:05d}.jpg").exists()]
    print(f"{len(todo)} plates to finish", flush=True)

    workers = min(4, max(1, os.cpu_count() or 1))
    done = 0
    with Pool(workers) as pool:
        for f, ok in pool.imap_unordered(_finish_job, todo, chunksize=4):
            done += 1
            if done % 60 == 0:
                print(f"finish {done}/{len(todo)}", flush=True)

    # any plate we could not read: hold the previous finished frame
    for f in range(first, last + 1):
        out = up / f"frame_{f - first:05d}.jpg"
        if not out.exists():
            prev = max((g for g in range(f, first - 1, -1)
                        if (up / f"frame_{g - first:05d}.jpg").exists()), default=None)
            if prev is None:
                raise SystemExit(f"nothing to hold at {f}")
            out.write_bytes((up / f"frame_{prev - first:05d}.jpg").read_bytes())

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
