#!/usr/bin/env python3
"""Compare two delivered films on measurements, not on memory.

    .venv/bin/python3 scripts/compare_films.py \
        --a media/planthopper-gears-v17-ultra-full-film.mp4 --film-a films/planthopper-gears-v17.json \
        --b media_tmp/wet-leaf-90s-audit.mp4 --film-b films/wet-leaf.json \
        --sheet benchmarks/compare_planthopper_vs_wetleaf.png

Both films are decoded at the same short-side resolution, so a portrait cut and a landscape
cut are measured on the same footing. Every number here can be reproduced from the files
alone; nothing is read from render logs.

Metrics: per-shot endpoint motion and gap ratio (the calibrated "is this alive" test),
static share over one-second windows, cut rate, saturation, black floor, grain, loudness.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from craft import probes as P  # noqa: E402

try:
    import imageio_ffmpeg
    FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:                                    # pragma: no cover
    FFMPEG = "ffmpeg"

SHORT = 90


def ff(args: list[str]) -> str:
    return subprocess.run([FFMPEG, "-hide_banner", "-nostats", *args],
                          capture_output=True, text=True).stderr


def raster(path: Path) -> dict:
    out = ff(["-i", str(path)])
    w = int(re.search(r", (\d+)x\d+", out).group(1))
    h = int(re.search(r", \d+x(\d+)", out).group(1))
    fps = float(re.search(r"([\d.]+) fps", out).group(1))
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out)
    dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    return {"width": w, "height": h, "fps": fps, "duration_s": round(dur, 2),
            "duration": dur, "portrait": h > w}


def decode(path: Path, portrait: bool) -> np.ndarray:
    w, h = (SHORT, int(SHORT * 16 / 9)) if portrait else (int(SHORT * 16 / 9), SHORT)
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-vf",
                          f"scale={w}:{h}:flags=area", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    n = len(raw) // (w * h)
    arr = np.frombuffer(raw[:n * w * h], np.uint8).reshape(n, h, w).astype(np.float32) / 255.0
    return np.stack([np.asarray(Image.fromarray((f * 255).astype(np.uint8))
                                .filter(ImageFilter.GaussianBlur(3)), np.float32) / 255.0 for f in arr])


def loudness(path: Path) -> tuple[float, float, float]:
    out = ff(["-i", str(path), "-af", "loudnorm=print_format=json", "-f", "null", "-"])
    def grab(k):
        m = re.search(rf'"{k}"\s*:\s*"?(-?[\d.]+)', out)
        return float(m.group(1)) if m else float("nan")
    return grab("input_i"), grab("input_tp"), grab("input_lra")


def cuts(path: Path) -> int:
    out = ff(["-i", str(path), "-vf", "select='gt(scene,0.3)',showinfo", "-f", "null", "-"])
    return len(re.findall(r"pts_time", out))


def sat(path: Path, portrait: bool) -> tuple[float, float, float]:
    w, h = (SHORT, int(SHORT * 16 / 9)) if portrait else (int(SHORT * 16 / 9), SHORT)
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-vf", f"scale={w}:{h}:flags=area",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    n = len(raw) // (w * h * 3)
    a = np.frombuffer(raw[:n * w * h * 3], np.uint8).reshape(n, h, w, 3).astype(np.float32) / 255
    mx, mn = a.max(axis=3), a.min(axis=3)
    s = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0)
    g = a.mean(axis=3)
    smooth = np.stack([np.asarray(Image.fromarray((f * 255).astype(np.uint8))
                                  .filter(ImageFilter.GaussianBlur(2)), np.float32) / 255 for f in g])
    grain = float(np.std(g - smooth) * 255)
    return float(s.mean()), float(g.min() * 255), grain


def analyse(video: Path, film_path: Path | None) -> dict:
    info = raster(video)
    arr = decode(video, info["portrait"])
    n = len(arr)
    shots = []
    if film_path and film_path.exists():
        film = json.loads(film_path.read_text())
        for sid, sh in (film.get("shots") or {}).items():
            a, b = int(sh["start"]), min(int(sh["end"]), n - 1)
            seg = arr[a:b + 1]
            if len(seg) < 12:
                continue
            g1 = float(np.mean(np.abs(np.diff(seg, axis=0))))
            g8 = float(np.mean(np.abs(seg[8:] - seg[:-8])))
            shots.append({"id": sid, "frames": [a, b], "len": b - a + 1,
                          "endpoint": round(float(np.mean(np.abs(seg[-1] - seg[0]))), 4),
                          "ratio": round(g8 / g1, 2) if g1 > 1e-9 else 0.0})
        scenes = len({sh.get("scene") for sh in (film.get("shots") or {}).values() if sh.get("scene")})
    else:
        scenes = 0

    step = int(info["fps"])
    windows = [arr[i:i + step] for i in range(0, n - step, step)]
    static = sum(1 for w in windows
                 if np.mean(np.abs(w[-1] - w[0])) < 0.008
                 and np.mean(np.abs(w[8:] - w[:-8])) / max(np.mean(np.abs(np.diff(w, axis=0))), 1e-9) < 1.6)
    lufs, tp, lra = loudness(video)
    s_mean, floor, grain = sat(video, info["portrait"])
    c = cuts(video)
    lens = [s["len"] for s in shots] or [0]
    ends = [s["endpoint"] for s in shots] or [0]
    return {
        "file": str(video), "raster": f'{info["width"]}x{info["height"]}',
        "fps": info["fps"], "duration_s": info["duration_s"], "frames": n,
        "shots": len(shots), "scenes": scenes,
        "asl_s": round(sum(lens) / len(lens) / info["fps"], 2),
        "cuts_per_min": round((len(shots) - 1) / (info["duration_s"] / 60), 1) if shots else 0,
        "longest_s": round(max(lens) / info["fps"], 2), "shortest_s": round(min(lens) / info["fps"], 2),
        "shots_over_3s": sum(1 for x in lens if x / info["fps"] > 3.0),
        "endpoint_mean": round(float(np.mean(ends)), 4),
        "endpoint_median": round(float(np.median(ends)), 4),
        "below_floor": sum(1 for e in ends if e < 0.008),
        "ratio_mean": round(float(np.mean([s["ratio"] for s in shots] or [0])), 2),
        "scene_cuts_detected": c,
        "static_share": round(static / max(len(windows), 1), 3),
        "lufs": round(lufs, 2), "true_peak": round(tp, 2), "lra": round(lra, 2),
        "saturation": round(s_mean, 3), "black_floor": round(floor, 1), "grain": round(grain, 2),
        "per_shot": shots,
    }


def sheet(pa: Path, pb: Path, out: Path, n: int = 6) -> None:
    """One row per film, same positions in time. An image, not a video."""
    tiles = []
    for path in (pa, pb):
        info = raster(path)
        dur = info["duration"]
        w, h = (270, 480) if info["portrait"] else (480, 270)
        row = []
        for i in range(n):
            t = dur * (i + 0.5) / n
            raw = subprocess.run([FFMPEG, "-v", "error", "-ss", f"{t:.2f}", "-i", str(path),
                                  "-frames:v", "1", "-vf", f"scale={w}:{h}:flags=lanczos",
                                  "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                 capture_output=True).stdout
            if len(raw) < w * h * 3:
                continue
            row.append(Image.fromarray(np.frombuffer(raw[:w * h * 3], np.uint8)
                                       .reshape(h, w, 3)))
        tiles.append(row)
    cw = max(sum(t.width for t in row) for row in tiles if row)
    ch = sum(max(t.height for t in row) for row in tiles if row) + 60
    canvas = Image.new("RGB", (cw, ch), (12, 12, 12))
    d = ImageDraw.Draw(canvas)
    y = 10
    labels = [pa.stem, pb.stem]
    for row, label in zip(tiles, labels):
        d.text((8, y), label, fill=(220, 220, 220))
        y += 18
        x = 0
        for t in row:
            canvas.paste(t, (x, y))
            x += t.width
        y += max((t.height for t in row), default=0) + 12
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--film-a", default="")
    ap.add_argument("--b", required=True)
    ap.add_argument("--film-b", default="")
    ap.add_argument("--json", default="")
    ap.add_argument("--sheet", default="")
    a = ap.parse_args()

    A = analyse(Path(a.a), Path(a.film_a) if a.film_a else None)
    B = analyse(Path(a.b), Path(a.film_b) if a.film_b else None)

    rows = [("raster", "raster"), ("fps", "fps"), ("duration s", "duration_s"),
            ("frames", "frames"), ("shots", "shots"), ("unique scenes", "scenes"),
            ("ASL s", "asl_s"), ("cuts/min", "cuts_per_min"),
            ("longest s", "longest_s"), ("shortest s", "shortest_s"),
            ("shots over 3 s", "shots_over_3s"),
            ("endpoint mean", "endpoint_mean"), ("endpoint median", "endpoint_median"),
            ("shots below floor", "below_floor"), ("gap ratio mean", "ratio_mean"),
            ("static share", "static_share"),
            ("LUFS", "lufs"), ("true peak", "true_peak"), ("LRA", "lra"),
            ("saturation", "saturation"), ("black floor", "black_floor"), ("grain sigma", "grain")]

    print("=" * 84)
    print(f"{'metric':20}{'A: ' + Path(a.a).stem[:26]:>30}{'B: ' + Path(a.b).stem[:26]:>30}")
    print("=" * 84)
    for label, key in rows:
        print(f"{label:20}{str(A[key]):>30}{str(B[key]):>30}")
    print("=" * 84)

    if a.json:
        Path(a.json).write_text(json.dumps({"a": A, "b": B}, indent=2) + "\n")
        print(f"-> {a.json}")
    if a.sheet:
        sheet(Path(a.a), Path(a.b), Path(a.sheet))
        print(f"-> {a.sheet}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
