"""Look gate: the numbers that told us v2 was not "Zack D. level".

Derived from films we already own, so the thresholds are measured, not invented:

    bench = media/planthopper-gears-38s.mp4     the bar the user names
    bad   = media/pov-swallowed-bomb-45s.mp4    the cut the user rejected

Measured over each whole film at 4 fps on 270x480 proxies:

    metric                bad(v2)  bench   what it means
    --------------------  -------  -----   ------------------------------------
    luma_mean              0.234   0.341   the scene is lit, not underlit
    dark_share             0.249   0.029   no dead black holes in the frame
    sat_mean               0.283   0.437   colour carries the theme
    key_fill               0.893   0.465   luma_std/luma_mean: contrast is a
                                           ratio, not a flat frame
    detail_share           0.306   0.456   how much of the frame resolves
    sat_sd_over_mean       0.772   0.194   one palette per film, not one per
                                           shot (v15 0.182, v17 0.184)
    hue_circ_sd_deg         36.6    13.8   the palette has a hue, not a rainbow
                                           (v15 11.0; v2 swings 47 deg between
                                           shots, min sat 0.046 to max 0.800)
    flash_density           0.100   0.000  share of frame pairs above dE_ITP 15.
                                           At a real cut the benchmark still only
                                           reaches ~6 dE because the palette holds;
                                           v2 jumps up to 38 and 83% of those jumps
                                           are colour, not brightness. These are
                                           the "glitches" and 19 of the 36 land
                                           where no cut or pulse was designed.
    caption_ink            0.0128   0.0030  near-white type coverage of the lower
                                           half of the real 1080x1920 frame
    caption_band_px         568      140    height of the glyph band. v2 prints two
                                           lines per card with a per-word spring
                                           pop; the benchmark holds one line.

dE_ITP is ITU-R BT.2124 (720-scaled, 1.0 = one just-noticeable difference), so
"flash_density" is a perceptual statement and not a pixel-difference threshol
dressed up as one.

What this gate deliberately does NOT claim: a graded plate cannot add a face, a
hand, a set or a motivated light. It measures whether the *environment* is
filmable. The character gate is separate and is still the harder one.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

try:
    import imageio_ffmpeg
    FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:                                   # pragma: no cover
    FFMPEG = "ffmpeg"

# bands: (low, high). A None side is unbounded.
BANDS = {
    "luma_mean":         (0.28, 0.42),
    "dark_share":        (0.00, 0.08),
    "sat_mean":          (0.34, 0.56),
    "key_fill":          (0.35, 0.68),
    "detail_share":      (0.36, 0.62),
    "sat_sd_over_mean":  (0.00, 0.30),
    "hue_circ_sd_deg":   (0.00, 25.0),
    "glitch_density":    (0.00, 0.02),
    "cut_contrast":      (0.0, 40.0),
    "caption_ink":       (0.0000, 0.0060),
    "caption_band_px":   (0, 200),
}


# ------------------------------------------------------------------ decoding

def _decode(path: Path, w: int, h: int, fps: float | None = None) -> np.ndarray:
    vf = f"scale={w}:{h}:flags=area"
    if fps:
        vf = f"fps={fps}," + vf
    p = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-vf", vf,
                        "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"],
                       capture_output=True)
    a = np.frombuffer(p.stdout, dtype=np.uint8)
    n = len(a) // (w * h * 3)
    if n == 0:
        raise SystemExit(f"could not decode {path} ({p.stderr[:200]!r})")
    return a[: n * w * h * 3].reshape(n, h, w, 3).astype(np.float32) / 255.0


def _luma(fr: np.ndarray) -> np.ndarray:
    return fr[..., 0] * 0.2126 + fr[..., 1] * 0.7152 + fr[..., 2] * 0.0722


# ------------------------------------------------------------------ metrics

def to_itp(fr: np.ndarray) -> np.ndarray:
    """sRGB display values -> ITP (BT.2100 ICtCp with T = 0.5*CT), 100 nit white."""
    lin = np.where(fr <= 0.04045, fr / 12.92, ((fr + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.3592, 0.6974, -0.0566],
                  [-0.1922, 1.1004, 0.0918],
                  [0.0070, 0.0748, 0.9182]], dtype=np.float32)
    lms = lin @ M.T
    m1, c1, c2, c3 = 2610 / 16384, 3424 / 4096, 2413 / 4096, 2392 / 4096
    v = np.maximum(lms * 100.0 / 10000.0, 0.0) ** m1
    v = (c1 + c2 * v) / (1.0 + c3 * v)
    l_, m_, s_ = v[..., 0], v[..., 1], v[..., 2]
    I = 0.5 * l_ + 0.5 * m_
    CT = 0.5 * (6610 * l_ - 13613 * m_ + 7003 * s_) / 4096
    CP = (17933 * l_ - 17390 * m_ - 543 * s_) / 4096
    return np.stack([I, CT, CP], -1)


def delta_e_itp(a: np.ndarray, b: np.ndarray) -> float:
    """BT.2124 perceptual difference, 720-scaled so 1.0 is one JND."""
    d = 720.0 * np.sqrt(((to_itp(a) - to_itp(b)) ** 2).sum(-1))
    return float(d.mean())


def detail_share(fr: np.ndarray) -> float:
    """Fraction of the frame whose local structure is above a fixed threshold.

    Gradient magnitude at the analysis size, box-averaged, then thresholded. It is
    the same idea compare_craft.py uses for "how much of the frame carries
    detail", re-derived here so the gate has no import from a script.
    """
    g = _luma(fr)
    gy = np.abs(np.diff(g, axis=0))[:, :-1]
    gx = np.abs(np.diff(g, axis=1))[:-1, :]
    m = gx + gy
    k = 5
    pad = np.pad(m, k // 2, mode="edge")
    acc = np.zeros_like(m)
    for dy in range(k):
        for dx in range(k):
            acc += pad[dy:dy + m.shape[0], dx:dx + m.shape[1]]
    acc /= k * k
    return float((acc > 0.010).mean())


def palette_stats(prox: np.ndarray) -> dict:
    """One palette per film: how much saturation and hue wander shot to shot."""
    sats, hues, cover = [], [], []
    for f in prox:
        mx, mn = f.max(-1), f.min(-1)
        d = mx - mn
        sat = np.where(mx > 1e-4, d / np.maximum(mx, 1e-4), 0.0)
        sats.append(float(sat.mean()))
        ok = d > 0.10
        if ok.mean() < 0.02:
            continue
        r, g, b = f[..., 0][ok], f[..., 1][ok], f[..., 2][ok]
        dd, mm = d[ok], mx[ok]
        h = np.zeros_like(r)
        i = mm == r
        h[i] = ((g[i] - b[i]) / dd[i]) % 6
        i = mm == g
        h[i] = ((b[i] - r[i]) / dd[i]) + 2
        i = mm == b
        h[i] = ((r[i] - g[i]) / dd[i]) + 4
        h = np.deg2rad(h * 60.0)
        w = dd
        hues.append(np.arctan2((np.sin(h) * w).sum(), (np.cos(h) * w).sum()))
        cover.append(float(ok.mean()))
    sats = np.asarray(sats)
    hue = np.asarray(hues)
    R = float(np.hypot(np.cos(hue).mean(), np.sin(hue).mean()))
    return {
        "sat_sd_over_mean": float(sats.std() / max(sats.mean(), 1e-6)),
        "hue_circ_sd_deg": float(np.rad2deg(np.sqrt(-2.0 * np.log(max(R, 1e-6))))),
        "chroma_coverage": float(np.mean(cover)),
    }


def flash_stats(prox: np.ndarray, cut_frames: list[int] | None = None,
                fps: float = 4.0, src_fps: float = 24.0) -> dict:
    """Separate a designed cut from a glitch.

    A hard cut *is* a large frame-to-frame difference, so a plain spike count
    measures how much the palette changes across cuts, not whether anything broke.
    With the film's cut list we can ask the only question that matters: how many
    spikes happen where no cut was designed.

    `cut_frames` are source frames at `src_fps`; this proxy is sampled at `fps`.
    """
    d = np.array([delta_e_itp(prox[i], prox[i + 1]) for i in range(len(prox) - 1)])
    # A glitch is a spike with quiet on both sides. Fast motion and a hard cut are
    # not glitches: motion has quiet(er) frames only on one side or decays slowly,
    # and a cut is *allowed* to jump -- it just has to jump the palette the film
    # has already established, which is what cut_contrast checks separately.
    left = np.concatenate([[d[0]], d[:-1]])
    right = np.concatenate([d[1:], [d[-1]]])
    hot = (d > 15.0) & (d > 2.5 * left) & (d > 2.5 * right)
    out = {"de_p95": float(np.percentile(d, 95)), "de_median": float(np.median(d))}
    if cut_frames:
        near = np.zeros(len(d), dtype=bool)
        for c in cut_frames:
            k = c / src_fps * fps
            lo, hi = max(0, int(k) - 2), min(len(d), int(k) + 3)
            near[lo:hi] = True
        out["glitch_density"] = float((hot & ~near).mean())
        out["cut_contrast"] = float(np.median(d[near])) if near.any() else 0.0
    else:
        out["glitch_density"] = float(hot.mean())      # no cut list: worst case
        out["cut_contrast"] = 0.0
    return out


def caption_block(path: Path) -> dict:
    """Measure near-white type on the real 1080x1920 frame, lower half only."""
    p = subprocess.run([FFMPEG, "-v", "error", "-i", str(path),
                        "-vf", "fps=2,scale=1080:1920:flags=area",
                        "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"],
                       capture_output=True)
    a = np.frombuffer(p.stdout, dtype=np.uint8)
    n = len(a) // (1080 * 1920 * 3)
    if n == 0:
        return {"caption_ink": None, "caption_band_px": None}
    fr = a[: n * 1080 * 1920 * 3].reshape(n, 1920, 1080, 3).astype(np.float32) / 255.0
    ink, band = [], []
    for f in fr:
        L = _luma(f)
        # a bright backdrop is not type: the glyph must also be separated from
        # what sits behind it, so compare against a dilated local minimum.
        from scipy import ndimage
        floor = ndimage.grey_erosion(L, size=(25, 25))
        m = (L > 0.86) & ((L - floor) > 0.30)
        m[: 1180] = False                  # the caption zone, not the whole lower half
        m[1700:] = False
        ink.append(float(m.mean()))
        row_px = m.sum(axis=1)
        # a text row carries at least 0.4 % of the frame width in ink; one stray
        # lit pixel in the toe of the frame must not set the top of the band
        rows = np.where(row_px > 0.012 * 1080)[0]
        band.append(int(rows[-1] - rows[0]) if len(rows) else 0)
    return {"caption_ink": float(np.mean(ink)), "caption_band_px": float(np.median(band))}


def measure(path: Path, fps: float = 4.0, cut_frames: list[int] | None = None) -> dict:
    prox = _decode(path, 270, 480, fps)
    fr_stats = []
    for f in prox:
        L = _luma(f)
        mx, mn = f.max(-1), f.min(-1)
        sat = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0.0)
        fr_stats.append((float(L.mean()), float(L.std()), float(sat.mean()),
                         float((L < 0.05).mean())))
    lum, std, sat, dark = np.array(fr_stats).T
    out = {
        "luma_mean": float(lum.mean()),
        "dark_share": float(dark.mean()),
        "sat_mean": float(sat.mean()),
        "key_fill": float(std.mean() / max(lum.mean(), 1e-6)),
        "detail_share": float(np.mean([detail_share(f) for f in prox[::2]])),
    }
    out.update(palette_stats(prox))
    out.update(flash_stats(prox, cut_frames))
    out.update(caption_block(path))
    return out


# ------------------------------------------------------------------ gate

# ------------------------------------------------------------------ bands as data

def bands_from_look(look: dict) -> dict:
    """The gate's limits, read from the film's look file.

    A film that changes its accent or its saturation target should move its own
    tests with it, or the gate will fail the film for having a look. Only the two
    colour bands are derived; everything else is structural (light in the frame,
    no dead black, no glitch frames, type load).
    """
    out = dict(BANDS)
    sat = float(look.get("sat_mean", 0.44))
    out["sat_mean"] = (round(sat - 0.10, 3), round(sat + 0.12, 3))
    out["caption_ink"] = (0.0, 0.0060)
    return out


def grade(m: dict, bands: dict | None = None) -> tuple[dict, int]:
    bands = bands or BANDS
    verdict, fails = {}, 0
    for k, (lo, hi) in bands.items():
        v = m.get(k)
        if v is None:
            verdict[k] = "skip"
            fails += 1
            continue
        ok = (lo is None or v >= lo) and (hi is None or v <= hi)
        verdict[k] = "pass" if ok else "FAIL"
        fails += 0 if ok else 1
    return verdict, fails


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", type=Path, required=True)
    ap.add_argument("--bench", type=Path, default=None,
                    help="measure the benchmark too, to print side by side")
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--look", type=Path, default=None,
                    help="films/<film>/look.json; moves the colour bands with the film")
    ap.add_argument("--film", type=Path, default=None,
                    help="films/<film>.json; its cut list is what separates a cut "
                         "from a glitch")
    a = ap.parse_args()

    bands = BANDS
    if a.look:
        import json as _json
        bands = bands_from_look(_json.loads(a.look.read_text()))
    cuts = None
    if a.film:
        import json as _json
        film = _json.loads(a.film.read_text())
        cuts = sorted(v["start"] for k, v in film["shots"].items() if v.get("start"))
        cuts = [c for c in cuts if c > 0]
        print(f"[gate] {len(cuts)} designed cuts from {a.film.name}", flush=True)

    mine = measure(a.video, cut_frames=cuts)
    other = measure(a.bench) if a.bench else None
    verdict, fails = grade(mine, bands)

    print(f"{'metric':20s} {'this cut':>10s} {'benchmark':>10s} {'band':>16s}  verdict")
    for k, (lo, hi) in bands.items():
        band = f"{'-inf' if lo is None else f'{lo:g}'}..{'inf' if hi is None else f'{hi:g}'}"
        v = mine.get(k)
        b = other.get(k) if other else None
        print(f"{k:20s} {v if v is None else f'{v:10.4f}'} "
              f"{'--' if b is None else f'{b:10.4f}'} {band:>16s}  {verdict[k]}")
    print(f"\n{'PASS' if not fails else f'{fails} metric(s) out of band'}")

    if a.json:
        a.json.parent.mkdir(parents=True, exist_ok=True)
        a.json.write_text(json.dumps({"this": mine, "benchmark": other,
                                      "bands": bands, "verdict": verdict}, indent=2))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
