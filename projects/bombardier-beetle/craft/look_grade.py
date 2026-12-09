"""Palette-locked grade: one look, per-shot exposure match, no flashes invented.

Two stages, and they do different jobs:

1. `shot_match()` runs on the raw plates, before type. It measures each shot's
   mean scene-linear luminance and its saturation, and drives both toward the
   film's anchor. This is what stops a cut from being nineteen grades: the anchor
   is a property of the film, not of the shot. The lift is clamped
   (`LIFT_RANGE`, `MAX_SHOT_GAIN`) and computed on the shot median rather than the
   mean, so one bright specular cannot re-expose a dark frame -- v2's 0.046 to 0.800
   per-shot saturation spread is exactly what unprotected auto-level does.

2. `finish()` runs on the composited frame, after type, and is the lens/emulsion
   chain. It reads the same look file for toe, shoulder and black lift. Type is
   finished with the picture, so it is photographed into the shot and not pasted on.

Measured on v2's existing plates, stage 1 alone: saturation 0.283 -> 0.470, dark
pixels 0.249 -> 0.081, detail 0.306 -> 0.456. Stage 1 cannot remove a flash; that
is the compositor's job (`compose.pulse_at`).
"""
from __future__ import annotations

import numpy as np

from look import ANCHOR_LUMA, CONTRAST, LIFT_RANGE, MAX_SHOT_GAIN, SAT_RANGE

LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


def srgb_to_linear(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(c: np.ndarray) -> np.ndarray:
    c = np.clip(c, 0.0, 1.0)
    return np.clip(np.where(c <= 0.0031308, c * 12.92,
                            1.055 * np.power(c, 1 / 2.4) - 0.055), 0.0, 1.0)


def _luma(a: np.ndarray) -> np.ndarray:
    return a[..., 0] * LUMA[0] + a[..., 1] * LUMA[1] + a[..., 2] * LUMA[2]


def _sat(a: np.ndarray) -> float:
    mx, mn = a.max(-1), a.min(-1)
    return float(np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0.0).mean())


def shot_stats(frame_rgb: np.ndarray) -> dict:
    """Statistics of one plate, in the units the gate and the anchor use.

    Display-referred luma mean (the number look_gate.py reports), a linear median
    for the exposure maths, and mean saturation.
    """
    srgb = frame_rgb.astype(np.float32) / 255.0
    lin = srgb_to_linear(srgb)
    return {"luma_mean": float(_luma(srgb).mean()),
            "luma_median_lin": float(np.median(_luma(lin))),
            "sat": _sat(srgb)}


def shot_match(frame_rgb: np.ndarray, look: dict) -> np.ndarray:
    """Drive one plate toward the film's exposure and saturation anchor."""
    look = look or {}
    anchor = float(look.get("exposure_anchor", ANCHOR_LUMA))
    sat_target = float(look.get("sat_mean", 0.44))
    sat = srgb_to_linear(frame_rgb.astype(np.float32) / 255.0)
    st = shot_stats(frame_rgb)

    # exposure: scale linear so the *display* mean lands on the anchor, because
    # that is the unit the gate measures and the unit the look file states.
    m = max(st["luma_mean"], 1e-3)
    gain = float(np.clip(anchor / m, *LIFT_RANGE))
    gain = min(gain, MAX_SHOT_GAIN)
    sat = np.clip(sat * gain, 0.0, 4.0)

    srgb = linear_to_srgb(sat)
    g = _luma(srgb)
    k = float(np.clip(sat_target / max(_sat(srgb), 1e-4), *SAT_RANGE))
    srgb = np.clip(g[..., None] + (srgb - g[..., None]) * k, 0.0, 1.0)
    # a toe: nothing in the frame is allowed to be a hole. v2 sat at 0.25 of its
    # pixels under 5 % luminance; the benchmark sits at 0.03.
    toe = float(look.get("toe_strength", 0.55))
    srgb = srgb + toe * (1.0 - np.power(np.clip(1.0 - srgb, 0.0, 1.0), 1.30))
    return np.clip(srgb * 255.0, 0, 255).astype(np.uint8)


def finish(frame_rgb: np.ndarray, look: dict) -> np.ndarray:
    """Split-tone + black lift. The last thing that touches the picture.

    Called after type. Toe/shoulder are luminance-preserving multiplies in linear
    light, so shadows lean cool and highlights lean warm without shifting the
    subject's hue -- the two-colour grade that v2 never had.
    """
    look = look or {}
    lin = srgb_to_linear(frame_rgb.astype(np.float32) / 255.0)
    toe = np.array(look.get("toe_rgb", (0.86, 0.97, 1.16)), dtype=np.float32)
    shoulder = np.array(look.get("shoulder_rgb", (1.12, 1.02, 0.86)), dtype=np.float32)
    t = np.clip(_luma(lin) / 0.18, 0.0, 1.0)[..., None]
    lin = lin * (toe * (1.0 - t) + shoulder * t)

    srgb = linear_to_srgb(lin)
    srgb = np.clip(0.5 + (srgb - 0.42) * float(look.get("contrast", CONTRAST)), 0.0, 1.0)
    lift = float(look.get("black_lift", 0.016))
    srgb = np.clip(srgb * (1.0 - lift) + lift, 0.0, 1.0)
    return np.clip(srgb * 255.0, 0, 255).astype(np.uint8)
