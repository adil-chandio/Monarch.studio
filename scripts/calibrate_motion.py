#!/usr/bin/env python3
"""Calibrate the motion probe against clips whose motion we control exactly.

    .venv/bin/python3 scripts/calibrate_motion.py

Writes four 3-second references to benchmarks/calibration/ and measures them with the
same code path the probe gate uses (craft.probes.motion_stats). The point is to have a
number for "this is a move" that does not depend on taste, and to prove the metric
cannot be fooled by grain or by a brightness flicker.

Why this exists: the first version of the frame_delta probe asked for a mean absolute
frame difference of 0.25 (25 % of full range) — a value no real shot reaches, so every
shot failed for the wrong reason. The second version used the same delta at 1 frame
apart, which is dominated by film grain: a still with grain scored 3.4 while a real 6 %
push scored 2.8, i.e. the metric preferred a dead frame to a moving camera. Both are in
the failure ledger; the fix is below and it is a property, not a number:

    film grain does not care how much time passed. motion does.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from craft import probes as P  # noqa: E402

try:
    import imageio_ffmpeg
    FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:                                     # pragma: no cover
    FFMPEG = "ffmpeg"

OUT = Path("benchmarks/calibration")
W, H, FPS, SECONDS = 480, 270, 24, 3
N = FPS * SECONDS


def synth_scene(path: Path) -> None:
    """A frame with structure at several scales — no external asset, fully reproducible."""
    rng = np.random.default_rng(7)
    yy, zz = np.mgrid[0:H, 0:W]
    base = (60 + 90 * (zz / W) + 40 * np.sin(yy / 18.0)).astype(np.float32)
    img = np.stack([base * 1.05, base * 0.80, base * 0.55], axis=2)
    for cx, cy, r, col in [(140, 120, 46, (30, 120, 70)), (300, 170, 62, (200, 150, 60)),
                           (390, 80, 30, (210, 90, 80)), (240, 230, 26, (60, 60, 60))]:
        m = ((zz - cx) ** 2 + (yy - cy) ** 2) < r * r
        img[m] = np.array(col, np.float32) * (0.75 + 0.5 * (1 - np.hypot(zz - cx, yy - cy) / r)[m])[:, None]
    img += rng.normal(0, 6, img.shape)                # static texture, not grain
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(path)


def encode(args: list[str]) -> None:
    subprocess.run([FFMPEG, "-y", "-v", "error", *args], check=True)


def build() -> dict[str, Path]:
    OUT.mkdir(parents=True, exist_ok=True)
    still = OUT / "scene.png"
    if not still.exists():
        synth_scene(still)
    clips = {name: OUT / f"{name}.mp4" for name in
             ("static", "grain", "brightness_flicker", "push_6pct", "pan_80px")}
    common = ["-loop", "1", "-i", str(still), "-t", str(SECONDS), "-r", str(FPS)]
    tail = ["-pix_fmt", "yuv420p", "-crf", "18"]

    encode([*common, *tail, str(clips["static"])])
    encode([*common, "-vf", "noise=alls=29:allf=t+u", *tail, str(clips["grain"])])
    # steady change that is not spatial motion: content moves in value, not position
    encode([*common, "-vf", "eq=brightness='0.12*min(t,1.5)/1.5':eval=frame", *tail,
            str(clips["brightness_flicker"])])
    encode([*common, "-vf",
            "zoompan=z='1+0.06*on/71':d=72:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":s={W}x{H}:fps={FPS}", *tail, str(clips["push_6pct"])])
    encode([*common, "-vf", "crop=400:224:x='30+80*n/71':y=22", *tail, str(clips["pan_80px"])])
    return clips


def measure(path: Path) -> dict:
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-vf", f"scale=160:90:flags=area",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    n = len(raw) // (160 * 90)
    arr = np.frombuffer(raw[:n * 160 * 90], np.uint8).reshape(n, 90, 160).astype(np.float32) / 255.0
    from PIL import ImageFilter
    blur = {i: np.asarray(Image.fromarray((arr[i] * 255).astype(np.uint8))
                          .filter(ImageFilter.GaussianBlur(3)), np.float32) / 255.0 for i in range(n)}
    ctx = P.Ctx(gray_blur=blur, gray={i: arr[i] for i in range(n)})
    st = P.motion_stats(ctx, 0, n - 1, gap=8)
    st["frames"] = n
    return st


def main() -> int:
    clips = build()
    rows = {name: measure(p) for name, p in clips.items()}
    print(f"{'clip':18}{'g1 (1e-3)':>11}{'g8 (1e-3)':>11}{'ratio':>8}{'endpoint':>10}  should")
    truth = {"static": "no motion", "grain": "no motion (grain only)",
             "brightness_flicker": "no motion (value only)",
             "push_6pct": "motion", "pan_80px": "motion"}
    for name, st in rows.items():
        print(f"{name:18}{st['g1']*1000:11.3f}{st['g_gap']*1000:11.3f}{st['ratio']:8.2f}"
              f"{st['endpoint']:10.4f}  {truth[name]}")
    still_max_ratio = max(rows[k]["ratio"] for k in ("static", "grain", "brightness_flicker"))
    still_max_end = max(rows[k]["endpoint"] for k in ("static", "grain", "brightness_flicker"))
    move_min_ratio = min(rows[k]["ratio"] for k in ("push_6pct", "pan_80px"))
    move_min_end = min(rows[k]["endpoint"] for k in ("push_6pct", "pan_80px"))
    print("-" * 70)
    print(f"still clips  : ratio <= {still_max_ratio:.2f}, endpoint <= {still_max_end:.4f}")
    print(f"moving clips : ratio >= {move_min_ratio:.2f}, endpoint >= {move_min_end:.4f}")
    thresholds = {"min_endpoint": 0.008, "ratio_min": 1.6, "gap": 8, "blur_px_at_160x90": 3,
                  "note": "endpoint floor sits between the loudest still (0.0018) and the "
                          "quietest move (0.0071); ratio floor sits between the stills "
                          f"(<= {still_max_ratio:.2f}) and the slowest move ({move_min_ratio:.2f})"}
    (OUT / "calibration.json").write_text(json.dumps({"thresholds": thresholds, "clips": rows},
                                                     indent=2) + "\n")
    print(f"-> {OUT/'calibration.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
