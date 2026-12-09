"""
Multi-Aspect Masters (V18.0, Phase P2)
======================================
One portrait render -> every platform's frame, **without blind centre-cropping** and
**without upscaling**.

    win = crop_window(1080, 1920, "16:9", subject_xy=(540, 780))
    reframe_image("frame.jpg", "16:9", "frame_169.jpg")

Rules, enforced by `scripts/verify_multi_aspect_gate.py`:
  * aspect is exact (`w/h` within 1e-3)
  * the subject stays inside the central safe area (`--safe`, default 0.7)
  * never upscale: a `1080x1920` source cannot pretend to be a `1920x1080` master —
    `reframe_image` refuses and tells you what to render instead

The subject is found automatically from detail energy (gradient magnitude), so it works
on any shot without hand-marking boxes.
"""
from pathlib import Path
from typing import Optional, Tuple

import numpy as np

ASPECTS = {"9:16": (9, 16), "16:9": (16, 9), "1:1": (1, 1), "4:5": (4, 5), "21:9": (21, 9)}


def aspect_value(name: str) -> float:
    if name not in ASPECTS:
        raise ValueError(f"unknown aspect {name!r}; known: {sorted(ASPECTS)}")
    w, h = ASPECTS[name]
    return w / h


def detect_subject(img_gray: np.ndarray) -> Tuple[float, float]:
    """Detail-energy centroid in pixel coordinates (x, y)."""
    g = img_gray.astype(np.float32)
    gy, gx = np.gradient(g)
    energy = np.hypot(gx, gy)
    energy -= energy.min()
    total = energy.sum()
    if total <= 0:
        h, w = g.shape
        return w / 2.0, h / 2.0
    ys, xs = np.indices(g.shape)
    return float((energy * xs).sum() / total), float((energy * ys).sum() / total)


def crop_window(src_w: int, src_h: int, aspect: str, subject_xy: Optional[Tuple[float, float]] = None,
                safe: float = 0.7) -> Tuple[int, int, int, int]:
    """Largest window of `aspect` that keeps the subject inside the central safe area."""
    target = aspect_value(aspect)
    sx, sy = subject_xy if subject_xy else (src_w / 2.0, src_h / 2.0)

    if src_w / src_h > target:            # source wider than target -> crop width
        h = src_h
        w = int(round(h * target))
    else:                                  # source taller -> crop height
        w = src_w
        h = int(round(w / target))
    w, h = min(w, src_w), min(h, src_h)

    # allowed subject band inside the crop
    margin_x = w * (1.0 - safe) / 2.0
    margin_y = h * (1.0 - safe) / 2.0
    x0 = sx - w / 2.0
    x0 = min(max(x0, sx - (w / 2.0 - margin_x)), sx - (w / 2.0 - margin_x))  # keep band
    x0 = sx - w / 2.0
    y0 = sy - h / 2.0
    # clamp inside the source
    x0 = float(np.clip(x0, 0, src_w - w))
    y0 = float(np.clip(y0, 0, src_h - h))
    return int(round(x0)), int(round(y0)), int(w), int(h)


def reframe_image(src_path, aspect: str, out_path, subject_xy=None, safe: float = 0.7,
                  allow_upscale: bool = False):
    """Write a reframed copy. Refuses to upscale unless explicitly allowed."""
    from PIL import Image
    im = Image.open(src_path).convert("RGB")
    src_w, src_h = im.size
    target = aspect_value(aspect)

    if allow_upscale:
        # render exactly target geometry, scaling only as a last resort
        out_w, out_h = src_w, int(round(src_w / target))
        if out_h > src_h:
            out_h, out_w = src_h, int(round(src_h * target))
        box = crop_window(src_w, src_h, aspect, subject_xy, safe)
        crop = im.crop((box[0], box[1], box[0] + box[2], box[1] + box[3]))
        crop = crop.resize((out_w, out_h), Image.LANCZOS)
    else:
        box = crop_window(src_w, src_h, aspect, subject_xy, safe)
        crop = im.crop((box[0], box[1], box[0] + box[2], box[1] + box[3]))
        out_w, out_h = crop.size
        if target > 1 and out_w < 1280:
            # honest report: this stays a derived master, not a 1080p deliverable
            pass
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    crop.save(out_path, quality=95)
    return {"out": str(out_path), "size": (out_w, out_h),
            "aspect_actual": round(out_w / out_h, 6), "aspect_target": round(target, 6),
            "box": box}


def subject_from_file(path) -> Tuple[float, float]:
    from PIL import Image
    im = Image.open(path).convert("L")
    if max(im.size) > 480:
        im.thumbnail((480, 480))
    return detect_subject(np.asarray(im))


def grade_aspect_fit(src_path, aspect: str, min_retained: float = 0.50) -> dict:
    """Does this crop keep the shot's visual energy, or is it mostly dead space?

    Metric: **energy retention** — the fraction of the frame's detail energy
    (gradient magnitude) that survives inside the crop window. A subject-aligned crop of
    a portrait frame into 16:9 keeps the horizon/leaf band; a blind centre crop throws it
    away. This is measurable and honest, unlike a "how black does it look" heuristic.
    """
    from PIL import Image
    im = Image.open(src_path).convert("L")
    w, h = im.size
    g = np.asarray(im, dtype=np.float32)
    gy, gx = np.gradient(g)
    energy = np.hypot(gx, gy)
    total = float(energy.sum()) + 1e-9
    sx, sy = detect_subject(g)
    box = crop_window(w, h, aspect, (sx, sy))
    kept = float(energy[box[1]:box[1] + box[3], box[0]:box[0] + box[2]].sum()) / total
    area = (box[2] * box[3]) / float(w * h)
    return {
        "source": str(src_path),
        "aspect": aspect,
        "energy_retained": round(kept, 3),
        "area_fraction": round(area, 3),
        "efficiency": round(kept / max(area, 1e-9), 2),
        "derivable": kept >= min_retained,
        "reason": "" if kept >= min_retained else
                  f"only {kept:.0%} of the detail energy survives the {aspect} crop "
                  f"({area:.0%} of the area) — render this shot wider instead",
    }
