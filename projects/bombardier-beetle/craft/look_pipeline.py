"""The three passes that turn plates into a delivered picture. Resumable.

    1. LOOK     per-plate exposure + saturation match toward the film's anchor
    2. TYPE     one ASS file, burned by libass (nobody else writes type)
    3. FINISH   optics + emulsion over the type, so the words are photographed in

Each pass skips work already on disk, so a killed run costs one pass and not one
film. Passes 1 and 3 are CPU-bound and run on all cores.

    .venv/bin/python3 projects/bombardier-beetle/craft/look_pipeline.py \
        --plates /tmp/short_bomb/frames --out /tmp/short_bomb/locked \
        --ass projects/bombardier-beetle/build/captions.ass
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[2] / "sdk"))

import imageio_ffmpeg          # noqa: E402
import look as LOOK            # noqa: E402
import look_grade as LG        # noqa: E402
from film_finish import finish as film_finish   # noqa: E402

W, H = 1080, 1920
LOOK_DIR = "light"
CAP_DIR = "cap"
OUT_DIR = "done"


def _look_one(job):
    src, dst, look = job
    if dst.exists():
        return 0
    im = Image.open(src).convert("RGB").resize((W, H), Image.LANCZOS)
    arr = LG.finish(LG.shot_match(np.asarray(im, dtype=np.uint8), look), look)
    Image.fromarray(arr).save(dst)
    return 1


def _finish_one(job):
    src, dst, idx = job
    if dst.exists():
        return 0
    im = np.asarray(Image.open(src).convert("RGB"))
    Image.fromarray(film_finish(im, idx, light_wrap=True)).save(dst, quality=95,
                                                               subsampling=0)
    return 1


def pass_look(plates: Path, out: Path, look: dict) -> int:
    d = out / LOOK_DIR
    d.mkdir(parents=True, exist_ok=True)
    todo = [(p, d / f"frame_{i:05d}.png", look) for i, p in enumerate(sorted(plates.glob("frame_*.png")))]
    return _run(todo, _look_one, "look")


def pass_type(out: Path, ass: Path, fonts: Path) -> int:
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    d = out / CAP_DIR
    d.mkdir(parents=True, exist_ok=True)
    cmd = [ff, "-y", "-v", "error", "-framerate", "24",
           "-i", str(out / LOOK_DIR / "frame_%05d.png"),
           "-vf", f"subtitles={ass}:fontsdir={fonts}",
           "-c:v", "png", "-pix_fmt", "rgb24",
           str(d / "cap_%05d.png")]
    print("[type] burning", flush=True)
    subprocess.run(cmd, check=True)
    return len(list(d.glob("cap_*.png")))


def pass_finish(out: Path) -> int:
    d = out / OUT_DIR
    d.mkdir(parents=True, exist_ok=True)
    todo = [(p, d / f"frame_{int(p.stem.split('_')[1]):05d}.jpg",
             int(p.stem.split("_")[1]))
            for p in sorted((out / CAP_DIR).glob("cap_*.png"))]
    return _run(todo, _finish_one, "finish")


def _run(jobs, fn, label: str) -> int:
    n = max(1, (os.cpu_count() or 2))
    t0 = time.time()
    done = 0
    with Pool(n) as pool:
        for i, k in enumerate(pool.imap_unordered(fn, jobs, chunksize=4)):
            done += k
            if (i + 1) % 200 == 0:
                print(f"[{label}] {i + 1}/{len(jobs)}  {time.time() - t0:.0f}s", flush=True)
    print(f"[{label}] {done} new frames in {time.time() - t0:.0f}s", flush=True)
    return done


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plates", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--ass", type=Path, required=True)
    ap.add_argument("--fonts", type=Path,
                    default=HERE.parents[2] / "sdk/monarch_blender_v16/fonts")
    a = ap.parse_args()
    look = LOOK.load()
    print(f"[look] {look['_path']}  accent={look['accent']}", flush=True)
    pass_look(a.plates, a.out, look)
    pass_type(a.out, a.ass, a.fonts)
    n = pass_finish(a.out)
    print(f"[look] {n} finished frames in {a.out / OUT_DIR}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
