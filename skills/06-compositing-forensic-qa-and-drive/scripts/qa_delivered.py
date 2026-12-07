#!/usr/bin/env python3
"""Forensic QA on a delivered file — the numbers a film has to show before it ships.

    python3 qa_delivered.py media_tmp/wet-leaf-90s.mp4

Reads the file, not the render logs: container/raster facts via ffmpeg, integrated loudness
and true peak via EBU R128, black floor and grain from decoded frames, and a per-second
static check using the calibrated gap-invariance metric.

Exit 1 if any hard requirement fails. Thresholds are the ones the Wet Leaf delivery was
held to; change them here, in one place, and the gate changes everywhere.
"""
from __future__ import annotations

import argparse
import math
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

try:
    import imageio_ffmpeg
    FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:                                    # pragma: no cover
    FFMPEG = "ffmpeg"

REQ = {"width": 1920, "height": 1080, "fps": 24.0, "lufs": (-15.5, -13.0),
       "true_peak_max": -1.0, "lra_max": 6.0, "black_floor_max": 8.0,
       "grain_sigma_min": 8.0, "grain_sigma_max": 60.0, "static_share_max": 0.10}


def probe(path: Path) -> dict:
    out = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path)], capture_output=True, text=True).stderr
    def grab(pat, cast=float, default=0):
        m = re.search(pat, out)
        return cast(m.group(1)) if m else default
    fps = grab(r"([\d.]+) fps")
    return {"width": int(grab(r", (\d{2,5})x\d{2,5}", int)),
            "height": int(grab(r", \d{2,5}x(\d{2,5})", int)),
            "fps": fps,
            "duration_s": grab(r"Duration: (\d+):(\d+):([\d.]+)", default=0)}


def duration(path: Path) -> float:
    out = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path)], capture_output=True, text=True).stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0


def loudness(path: Path) -> tuple[float, float, float]:
    """Integrated loudness, true peak and loudness range from EBU R128."""
    out = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", str(path),
                          "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    def grab(key):
        m = re.search(rf'"{key}"\s*:\s*"?(-?[\d.]+)', out)
        return float(m.group(1)) if m else float("nan")
    return grab("input_i"), grab("input_tp"), grab("input_lra")


def frames(path: Path, w=160, h=90) -> np.ndarray:
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-vf", f"scale={w}:{h}:flags=area",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    n = len(raw) // (w * h)
    return np.frombuffer(raw[:n * w * h], np.uint8).reshape(n, h, w).astype(np.float32) / 255.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    path = Path(a.video)

    info = probe(path)
    info["duration_s"] = round(duration(path), 3)
    lufs, peak, lra = loudness(path)
    g = frames(path)
    floor = float(g.min() * 255)
    # grain: high-frequency residual of a mid-tone frame, away from edges
    mid = g[len(g) // 2]
    hp = mid - np.array([[0, 0, 0], [0, 0, 0], [0, 0, 0]], dtype=np.float32).sum()
    from PIL import Image, ImageFilter
    smooth = np.asarray(Image.fromarray((mid * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2)),
                        np.float32) / 255.0
    sigma = float(np.std(mid - smooth) * 255)
    step = 24
    windows = [g[i:i + step] for i in range(0, len(g) - step, step)]
    static = sum(1 for w in windows
                 if np.mean(np.abs(w[-1] - w[0])) < 0.008
                 and np.mean(np.abs(w[8:] - w[:-8])) / max(np.mean(np.abs(np.diff(w, axis=0))), 1e-9) < 1.6)
    static_share = static / max(len(windows), 1)

    checks = [
        ("width", info["width"], REQ["width"], "=="),
        ("height", info["height"], REQ["height"], "=="),
        ("fps", info["fps"], REQ["fps"], "=="),
        ("lufs", round(lufs, 2), REQ["lufs"], "in"),
        ("true peak dBFS", round(peak, 2), REQ["true_peak_max"], "<="),
        ("lra LU", round(lra, 2), REQ["lra_max"], "<="),
        ("black floor /255", round(floor, 1), REQ["black_floor_max"], "<="),
        ("grain sigma", round(sigma, 2), (REQ["grain_sigma_min"], REQ["grain_sigma_max"]), "in"),
        ("static share", round(static_share, 3), REQ["static_share_max"], "<="),
    ]
    print(f"{'measure':16}{'value':>12}  requirement")
    ok = True
    for name, val, req, op in checks:
        if op == "==":
            good = val == req
            shown = f"== {req}"
        elif op == "<=":
            good = val <= req
            shown = f"<= {req}"
        elif op == "in" and isinstance(req, tuple):
            good = req[0] <= val <= req[1]
            shown = f"{req[0]}..{req[1]}"
        else:
            good = True
            shown = str(req)
        ok &= bool(good)
        print(f"{name:16}{val:>12}  {shown}   {'ok' if good else 'FAIL'}")
    print(f"\n{path.name}: {info['duration_s']} s, {len(g)} frames, "
          f"{'PASS' if ok else 'FAIL'}")

    if a.json:
        Path(a.json).write_text(__import__("json").dumps(
            {**info, "lufs": lufs, "true_peak": peak, "lra": lra, "black_floor": floor,
             "grain_sigma": sigma, "static_share": static_share, "passed": ok}, indent=2) + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
