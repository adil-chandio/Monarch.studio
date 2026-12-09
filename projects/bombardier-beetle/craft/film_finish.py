"""Film finish: the optical + emulsion layer, in the right order.

Research basis, condensed
-------------------------
A render is the *scene*. A photograph is the scene seen through glass, exposed
onto emulsion, developed, printed. Every step adds something, and the order is
physical, not aesthetic:

    lens (distortion, chromatic aberration, diffusion)
      -> emulsion (grain, then halation off the base)
        -> print (contrast, black lift, tint)
          -> projection (vignette, gate weave)

The rules that matter, from the sources in docs/SOUL_CRAFT_BIBLE.md:

* halation is red-orange, thresholded on linear light (~1.5, i.e. ~3 stops over
  0.18 grey), radius ~1.2 % of frame width, added with Screen at 15-25 %;
* grain must reseed every frame and be heavier in shadow/midtone than in
  speculars, or it reads as sensor noise or a dirty screen;
* film never reaches true black - a print has a lifted toe;
* diffusion (Pro-Mist) blooms speculars without fogging midtones.

All maths happens in scene-linear; sRGB is only the container.

    python projects/bombardier-beetle/craft/film_finish.py \
        --in /tmp/wetleaf/frames/frame_00030.png \
        --out /tmp/finish/example.png --frame 30
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

SRGB_TO_LINEAR = np.array(
    [((c / 255.0 + 0.055) / 1.055) ** 2.4 if c / 255.0 > 0.04045 else (c / 255.0) / 12.92
     for c in range(256)], dtype=np.float32)


def srgb_to_linear(im: np.ndarray) -> np.ndarray:
    return SRGB_TO_LINEAR[(np.clip(im, 0, 255)).astype(np.uint8)]


def linear_to_srgb(lin: np.ndarray) -> np.ndarray:
    lin = np.clip(lin, 0.0, 1.0)
    out = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)
    return np.clip(out * 255.0, 0, 255).astype(np.uint8)


def _radial(h: int, w: int, cx=0.5, cy=0.5) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    x = (xx / (w - 1) - cx) * 2.0
    y = (yy / (h - 1) - cy) * 2.0
    return np.sqrt(x * x + y * y) / np.sqrt(2.0)


def lens_distort(lin: np.ndarray, k: float) -> np.ndarray:
    """Subtle barrel warp, sampled backwards. k ~ 0.008 at macro focal lengths."""
    if abs(k) < 1e-6:
        return lin
    h, w, _ = lin.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = (w - 1) / 2.0, (h - 1) / 2.0
    dx, dy = (xx - cx) / cx, (yy - cy) / cy
    r2 = dx * dx + dy * dy
    f = 1.0 + k * r2
    sx, sy = cx + dx * f * cx, cy + dy * f * cy
    out = np.empty_like(lin)
    for c in range(3):
        out[..., c] = ndimage.map_coordinates(lin[..., c], [sy, sx], order=1, mode="nearest")
    return out


def chromatic_aberration(lin: np.ndarray, amount: float = 0.0012) -> np.ndarray:
    """Lateral CA: the frame grows slightly for red, shrinks for blue."""
    if amount <= 0:
        return lin
    h, w, _ = lin.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = (w - 1) / 2.0, (h - 1) / 2.0
    out = np.empty_like(lin)
    for c, scale in enumerate((1.0 + amount, 1.0, 1.0 - amount)):
        sx = cx + (xx - cx) * scale
        sy = cy + (yy - cy) * scale
        out[..., c] = ndimage.map_coordinates(lin[..., c], [sy, sx], order=1, mode="nearest")
    return out


def _fast_blur(a: np.ndarray, sigma: float) -> np.ndarray:
    """Gaussian at quarter the work: glow is low-frequency by definition, so it is
    blurred on a half-size copy and brought back. Visually identical, ~4x faster —
    which on a two-core box is the difference between a 2 h and a 35 min finish."""
    if sigma < 2.0:
        return ndimage.gaussian_filter(a, sigma=(sigma, sigma, 0), truncate=2.5)
    h, w = a.shape[:2]
    small = a[::2, ::2]
    b = ndimage.gaussian_filter(small, sigma=(sigma / 2.0, sigma / 2.0, 0), truncate=2.5)
    up = ndimage.zoom(b, (h / b.shape[0], w / b.shape[1], 1), order=1)
    return up[:h, :w].astype(np.float32)


def diffusion(lin: np.ndarray, strength: float = 0.10, radius: float = 0.01) -> np.ndarray:
    """Pro-Mist: bloom speculars, leave midtones alone."""
    h, w, _ = lin.shape
    sigma = max(1.0, radius * w)
    lum = lin.mean(axis=2)
    glow = _fast_blur(lin, sigma)
    gate = np.clip((lum - 0.55) / 0.45, 0.0, 1.0)[..., None]  # only the bright side
    return lin + (glow - lin) * gate * strength


def grain(lin: np.ndarray, frame: int, strength: float = 0.011, shadow_bias: float = 0.70) -> np.ndarray:
    """Luma-weighted monochrome grain, reseeded per frame."""
    h, w, _ = lin.shape
    rng = np.random.default_rng(10_000 + frame)
    n = rng.standard_normal((h, w)).astype(np.float32)
    n = ndimage.gaussian_filter(n, 1.1) * 3.0          # clumped like crystals, not per-pixel white noise
    lum = lin.mean(axis=2, keepdims=True)
    w_tonal = shadow_bias + (1.0 - shadow_bias) * np.clip(1.0 - lum * 1.6, 0.0, 1.0)
    return np.maximum(lin + (n[..., None] * w_tonal * strength), 0.0)


def halation(lin: np.ndarray, threshold: float = 0.80, radius: float = 0.010,
             tint=(1.0, 0.28, 0.06), amount: float = 0.22) -> np.ndarray:
    """Red-orange bleed off the film base, only above the highlight threshold."""
    h, w, _ = lin.shape
    sigma = max(1.0, radius * w)
    over = np.clip(lin - threshold, 0.0, None)
    if over.max() <= 0:
        return lin
    bleed = _fast_blur(over, sigma)
    bleed *= np.array(tint, dtype=np.float32)
    return 1.0 - (1.0 - np.clip(lin, 0, 1)) * (1.0 - np.clip(bleed * amount, 0, 1))


def grade(rgb: np.ndarray, contrast: float = 0.22, lift: float = 0.012, sat: float = 1.05,
          warm: float = 0.004, pivot: float = 0.42) -> np.ndarray:
    """Print-like S-curve, applied in display space where the eye lives.

    Blending toward a smoothstep around `pivot` (0.42 ~ 18 % grey seen through a
    display transform) adds snap without crushing the toe. Then a lifted toe so
    black is never 0, then saturation and a hair of warmth.
    """
    lum = np.clip(rgb.mean(axis=2, keepdims=True), 1e-5, 1.0)
    sstep = lum * lum * (3.0 - 2.0 * lum)
    curve = lum * (1.0 - contrast) + sstep * contrast
    curve = pivot + (curve - pivot) * 1.06
    curve = np.clip(curve, 0.0, 1.0)                 # the snap must stay non-negative
    out = np.clip(rgb * (curve / np.maximum(lum, 1e-3)), 0.0, 1.0)
    out = out * (1.0 - lift) + lift
    g = out.mean(axis=2, keepdims=True)
    out = g + (out - g) * sat
    out[..., 0] *= 1.0 + warm
    out[..., 2] *= 1.0 - warm
    return np.clip(out, 0.0, 1.0)


def vignette(lin: np.ndarray, amount: float = 0.22) -> np.ndarray:
    r = _radial(*lin.shape[:2])
    return lin * (1.0 - amount * r ** 2.2)[..., None]


def gate_weave(lin: np.ndarray, frame: int, amp: float = 0.35) -> np.ndarray:
    """Sub-pixel drift of the gate: ~0.35 px, slow, never the same twice."""
    dy = amp * np.sin(frame * 0.031 + 0.7) + 0.15 * np.sin(frame * 0.11)
    dx = amp * np.sin(frame * 0.017 + 2.1) + 0.12 * np.cos(frame * 0.07)
    return np.stack([ndimage.shift(lin[..., c], (dy, dx), order=1, mode="nearest")
                     for c in range(3)], axis=2)


def finish(im: np.ndarray, frame: int = 0, strength: float = 1.0,
           light_wrap: bool = False) -> np.ndarray:
    """Full chain. Optics in linear, emulsion/print in display space.

    `light_wrap` is for plates that have already been through
    `craft/look_grade.finish()`: it keeps the optics (distortion, CA, diffusion) and
    the emulsion (grain, halation, gate weave) but skips the print grade, so the
    picture is not contrast-stretched and desaturated twice. Measured on the
    rejected cut, double-finishing cost 0.44 -> 0.33 mean saturation per shot.

    `lift` is 0.030 and not 0.012 because 8-bit delivery rounds anything under
    three levels to zero: a toe you cannot measure in the file is a toe that does
    not exist, and pure black is the most reliable tell of a digital render.

    The plate arriving here is already display-encoded (AgX out of Cycles), so
    tone decisions belong in display space; blur and highlight maths belong in
    linear, where light adds the way physics says it does.
    """
    lin = srgb_to_linear(im)
    lin = lens_distort(lin, 0.006 * strength)
    lin = chromatic_aberration(lin, 0.0010 * strength)
    # at 1080 wide a 1.4 % diffusion radius is 15 px: enough to soften type and
    # cost 0.03 of saturation per shot, so the locked look asks for less of it.
    lin = diffusion(lin, (0.014 if light_wrap else 0.07) * strength,
                    radius=(0.004 if light_wrap else 0.01))
    lin = halation(lin, 0.80, 0.010, amount=(0.13 if light_wrap else 0.22) * strength)

    disp = linear_to_srgb(lin).astype(np.float32) / 255.0
    if not light_wrap:
        disp = np.clip(disp * 1.10, 0.0, 1.0)          # a third of a stop back
    disp = grain(disp, frame, 0.010 * strength)
    if not light_wrap:
        disp = grade(disp, contrast=0.20 * strength, lift=0.030, sat=1.05)
    disp = vignette(disp, (0.05 if light_wrap else 0.18) * strength)
    disp = gate_weave(disp, frame, 0.30 * strength)
    return np.clip(disp * 255.0, 0, 255).astype(np.uint8)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--frame", type=int, default=0)
    ap.add_argument("--strength", type=float, default=1.0)
    ap.add_argument("--no-grade", action="store_true")
    a = ap.parse_args()

    im = np.asarray(Image.open(a.src).convert("RGB"))
    out = finish(im, a.frame, a.strength)
    if a.no_grade:
        out = linear_to_srgb(srgb_to_linear(im))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(out).save(a.out)
    print(f"{a.src} -> {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
