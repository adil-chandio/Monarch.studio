#!/usr/bin/env python3
"""
Monarch Studio — Look Gate
==========================
A still has to earn the right to become a shot before the shot earns 3 hours of
render. This gate reads the numbers a human would squint at and rejects the four
failures that used to reach the user:

  black frame, blown frame, flat frame, mush frame.

Usage
  .venv/bin/python3 scripts/verify_look_gate.py --image /tmp/lookdev/S01.png
  .venv/bin/python3 scripts/verify_look_gate.py --burst /tmp/burst --film films/x.json
  .venv/bin/python3 scripts/verify_look_gate.py --self-test

Exit 0 = the look is shippable, 1 = it is not, and the failing measurement is named.
"""
from __future__ import annotations

import argparse
import colorsys
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[1]

DEFAULTS = {
    "mean_luma": (0.040, 0.420),       # a night macro frame, not a black frame / a day frame
    "crush_pct_max": 40.0,             # pixels at or below 3/255
    "clip_pct_max": 3.0,               # pixels at or above 252/255
    "spread_min": 45.0,                # p95 - p05 in 0..255
    "detail_min": 4.0,                 # std of the Laplacian (catches denoised mush)
    "key_hue_deg": None,               # optional colour intent
    "hue_tol_deg": 45.0,
    "hue_share_min": 0.10,
    "burst_min_diff": 0.35,            # mean |frame(t+1) - frame(t)| in 0..255
}


def luma(rgb: np.ndarray) -> np.ndarray:
    return rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722


def load(path: Path) -> np.ndarray:
    img = Image.open(path).convert("RGB")
    return np.asarray(img, dtype=np.float32)


def laplacian_std(gray: np.ndarray) -> float:
    k = np.array([[0, 1, 0], [1, -4, 1], [0, 1, 0]], dtype=np.float32)
    h, w = gray.shape
    if h < 3 or w < 3:
        return 0.0
    crop = gray[1:-1, 1:-1]
    conv = (k[0, 1] * gray[:-2, 1:-1] + k[1, 0] * gray[1:-1, :-2] + k[1, 2] * gray[1:-1, 2:]
            + k[2, 1] * gray[2:, 1:-1] + k[1, 1] * crop)
    return float(np.std(conv))


def hue_share(rgb: np.ndarray, centre_deg: float, tol_deg: float) -> float:
    """Share of the frame that is coloured and sits inside the hue window."""
    flat = rgb.reshape(-1, 3) / 255.0
    mx = flat.max(axis=1)
    mn = flat.min(axis=1)
    sat = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0.0)
    coloured = sat > 0.15
    if coloured.sum() == 0:
        return 0.0
    sel = flat[coloured]
    r, g, b = sel[:, 0], sel[:, 1], sel[:, 2]
    mx2, mn2 = sel.max(axis=1), sel.min(axis=1)
    delta = np.maximum(mx2 - mn2, 1e-6)
    hue = np.where(mx2 == r, ((g - b) / delta) % 6,
                   np.where(mx2 == g, (b - r) / delta + 2, (r - g) / delta + 4)) * 60.0
    diff = np.abs((hue - centre_deg + 180.0) % 360.0 - 180.0)
    return float((diff <= tol_deg).sum() / len(flat))


def check_image(path: Path, cfg: dict) -> dict:
    rgb = load(path)
    gray = luma(rgb)
    mean = float(gray.mean() / 255.0)
    crush = float((gray <= 3).mean() * 100)
    clip = float((gray >= 252).mean() * 100)
    p5, p95 = np.percentile(gray, [5, 95])
    spread = float(p95 - p5)
    detail = laplacian_std(gray)

    errors, warnings = [], []
    if not (cfg["mean_luma"][0] <= mean <= cfg["mean_luma"][1]):
        errors.append(f"mean luma {mean:.3f} outside {cfg['mean_luma'][0]}-{cfg['mean_luma'][1]} "
                      f"— {'black frame' if mean < cfg['mean_luma'][0] else 'day-lit frame'}")
    if crush > cfg["crush_pct_max"]:
        errors.append(f"{crush:.1f}% of pixels crushed to black (max {cfg['crush_pct_max']}%) "
                      f"— detail is being thrown away, not lit")
    if clip > cfg["clip_pct_max"]:
        errors.append(f"{clip:.1f}% of pixels clipped (max {cfg['clip_pct_max']}%)")
    if spread < cfg["spread_min"]:
        errors.append(f"tone spread {spread:.0f} < {cfg['spread_min']} — flat frame, no shape")
    if detail < cfg["detail_min"]:
        errors.append(f"edge detail {detail:.1f} < {cfg['detail_min']} — mush: denoised or "
                      f"out of focus everywhere")

    hue = None
    if cfg.get("key_hue_deg") is not None:
        hue = hue_share(rgb, float(cfg["key_hue_deg"]), float(cfg["hue_tol_deg"]))
        if hue < cfg["hue_share_min"]:
            errors.append(f"only {hue*100:.0f}% of the frame sits in the declared hue window "
                          f"({cfg['key_hue_deg']}±{cfg['hue_tol_deg']}°) — the palette drifted")

    return {"file": str(path), "mean_luma": round(mean, 4), "crush_pct": round(crush, 2),
            "clip_pct": round(clip, 2), "spread": round(spread, 1),
            "detail": round(detail, 2), "hue_share": None if hue is None else round(hue, 3),
            "errors": errors, "warnings": warnings, "passed": not errors}


def check_burst(directory: Path, cfg: dict) -> dict:
    frames = sorted(Path(directory).glob("frame_*.png"))
    if len(frames) < 2:
        return {"error": f"need >= 2 frames in {directory}, found {len(frames)}"}
    diffs = []
    prev = load(frames[0])
    for f in frames[1:]:
        cur = load(f)
        if cur.shape != prev.shape:
            continue
        diffs.append(float(np.abs(cur - prev).mean()))
        prev = cur
    worst = min(diffs)
    errors = []
    if worst < cfg["burst_min_diff"]:
        errors.append(f"consecutive frames differ by only {worst:.3f} (need "
                      f">= {cfg['burst_min_diff']}) — this is a static hold")
    return {"frames": len(frames), "mean_diff": round(float(np.mean(diffs)), 3),
            "min_diff": round(worst, 3), "errors": errors, "passed": not errors}


def config_for(film: dict | None) -> dict:
    cfg = dict(DEFAULTS)
    if film:
        cfg.update((film.get("look") or {}))
    return cfg


# ------------------------------------------------------------------ self-test
def self_test() -> int:
    import tempfile
    ok = True
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)

        def save(name, arr):
            Image.fromarray(arr.astype(np.uint8)).save(d / name)
            return d / name

        rng = np.random.default_rng(4)
        # a plausible night macro still: dark ground, a lit subject, real texture
        h, w = 135, 240
        base = np.linspace(6, 26, w)[None, :].repeat(h, 0)
        good = np.stack([base * 1.05, base, base * 1.15], axis=-1)
        yy, xx = np.mgrid[0:h, 0:w]
        subject = ((xx - 120) ** 2 / (60 ** 2) + (yy - 80) ** 2 / (40 ** 2)) < 1.0
        tex = rng.normal(0, 10, (h, w))
        for c in range(3):
            good[..., c] = np.where(subject, 110 + tex * (1.6 - 0.4 * c), good[..., c])
        good = np.clip(good, 0, 255)

        cases = [
            ("a lit macro still passes", save("good.png", good), True),
            ("a black frame fails", save("black.png", np.zeros_like(good) + 2), False),
            ("a blown frame fails", save("white.png", np.full_like(good, 254)), False),
            ("a flat grey frame fails", save("flat.png", np.full_like(good, 96)), False),
            ("a mush frame fails", save("mush.png", np.clip(
                np.array(Image.fromarray(good.astype(np.uint8)).resize((60, 34))
                         .resize((w, h), Image.BICUBIC), dtype=np.float32) * 0.9 + 12, 0, 255)),
             False),
        ]
        cfg = dict(DEFAULTS)
        for label, path, want in cases:
            rep = check_image(path, cfg)
            got = rep["passed"]
            mark = "ok" if got == want else "FAIL"
            ok = ok and got == want
            print(f"  [{mark}] {label}: passed={got} (want {want})")

        # burst: identical frames must fail, moving frames must pass
        b = d / "static"
        b.mkdir()
        for i in range(4):
            Image.fromarray(good.astype(np.uint8)).save(b / f"frame_{i:05d}.png")
        rep = check_burst(b, cfg)
        print(f"  [{'ok' if not rep['passed'] else 'FAIL'}] identical burst is a static hold")
        ok = ok and not rep["passed"]

        m = d / "moving"
        m.mkdir()
        for i in range(4):
            shifted = np.roll(good, i * 2, axis=1)
            Image.fromarray(shifted.astype(np.uint8)).save(m / f"frame_{i:05d}.png")
        rep = check_burst(m, cfg)
        print(f"  [{'ok' if rep['passed'] else 'FAIL'}] a moving burst passes")
        ok = ok and rep["passed"]

    print("SELF-TEST " + ("PASSED — the look gate rejects black, blown, flat, mush and still"
                          if ok else "FAILED"))
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--image")
    ap.add_argument("--burst", help="directory of frame_*.png to test for motion")
    ap.add_argument("--film", default=None)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    if a.self_test:
        return self_test()

    film = json.loads(Path(a.film).read_text()) if a.film else None
    cfg = config_for(film)
    reports, errors = [], []
    if a.image:
        rep = check_image(Path(a.image), cfg)
        reports.append(rep)
        errors += rep["errors"]
    if a.burst:
        rep = check_burst(Path(a.burst), cfg)
        reports.append(rep)
        errors += rep.get("errors", [])
    if not reports:
        ap.error("give --image, --burst or --self-test")

    if a.json:
        print(json.dumps({"reports": reports, "errors": errors}, indent=2))
    else:
        for rep in reports:
            print(json.dumps(rep, indent=2))
        print("-" * 70)
        if errors:
            print(f"FAILED — {len(errors)} look problem(s):")
            for e in errors:
                print(f"  x {e}")
        else:
            print("PASSED — the look is shippable; this frame may spend render time")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
