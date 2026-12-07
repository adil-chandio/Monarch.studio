#!/usr/bin/env python3
"""Look-dev still gate — judge a single frame before it becomes 2 000 frames.

    python3 still_gate.py media_tmp/finish_test_f030.png [--json out.json]

Measures what a look-dev still can be judged on objectively: black floor, grain, saturation,
contrast, and how much of the frame carries detail. It cannot judge composition or taste —
that is the point. A still that fails here will fail on the timeline, and no amount of
grading afterwards puts information back into a crushed toe.

Thresholds are the Wet Leaf delivery's. Change them here; nothing else needs to know.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

REQ = {"black_floor_max": 8.0,      # out of 255, after grade: a floor, not a void
       "black_floor_min": 1.0,      # a true 0 floor means the toe is crushed flat
       "grain_sigma": (8.0, 60.0),
       "mean_saturation": (0.10, 0.75),
       "luma_std": (0.08, 0.40),    # contrast: flat frames and blown frames both fail
       "detail_share": (0.02, 0.95)}  # fraction of pixels with gradient above noise


def measure(path: Path) -> dict:
    im = Image.open(path).convert("RGB")
    rgb = np.asarray(im, np.float32) / 255.0
    gray = rgb.mean(axis=2)
    smooth = np.asarray(im.convert("L").filter(ImageFilter.GaussianBlur(2)), np.float32) / 255.0
    residual = gray - smooth
    mx, mn = rgb.max(axis=2), rgb.min(axis=2)
    sat = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0.0)
    gy, gx = np.gradient(smooth)
    grad = np.hypot(gx, gy)
    return {"size": list(im.size),
            "black_floor": float(gray.min() * 255),
            "grain_sigma": float(np.std(residual) * 255),
            "mean_saturation": float(sat.mean()),
            "luma_std": float(gray.std()),
            "detail_share": float((grad > 0.004).mean())}


def verdict(m: dict) -> list[tuple[str, float, str, bool]]:
    rows = []

    def add(name, value, req, ok, shown):
        rows.append((name, value, shown, ok))

    add("black floor /255", round(m["black_floor"], 2),
        REQ["black_floor_max"],
        REQ["black_floor_min"] <= m["black_floor"] <= REQ["black_floor_max"],
        f'{REQ["black_floor_min"]}..{REQ["black_floor_max"]}')
    lo, hi = REQ["grain_sigma"]
    add("grain sigma", round(m["grain_sigma"], 2), (lo, hi), lo <= m["grain_sigma"] <= hi, f"{lo}..{hi}")
    lo, hi = REQ["mean_saturation"]
    add("mean saturation", round(m["mean_saturation"], 3), (lo, hi),
        lo <= m["mean_saturation"] <= hi, f"{lo}..{hi}")
    lo, hi = REQ["luma_std"]
    add("luma std (contrast)", round(m["luma_std"], 3), (lo, hi), lo <= m["luma_std"] <= hi, f"{lo}..{hi}")
    lo, hi = REQ["detail_share"]
    add("detail share", round(m["detail_share"], 3), (lo, hi),
        lo <= m["detail_share"] <= hi, f"{lo}..{hi}")
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("still")
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    path = Path(a.still)
    m = measure(path)
    rows = verdict(m)
    print(f"{path.name}  {m['size'][0]}x{m['size'][1]}")
    print(f"{'measure':22}{'value':>10}  requirement")
    ok = True
    for name, value, shown, good in rows:
        ok &= good
        print(f"{name:22}{value:>10}  {str(shown):16} {'ok' if good else 'FAIL'}")
    print(f"\n{'PASS' if ok else 'FAIL'} — {path.name}")
    if a.json:
        Path(a.json).write_text(json.dumps({**m, "passed": ok}, indent=2) + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
