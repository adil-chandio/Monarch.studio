#!/usr/bin/env python3
"""Full craft comparison of two delivered films — picture, animation, editing, sound.

    .venv/bin/python3 scripts/compare_craft.py \
        --a media/planthopper-gears-v17-ultra-full-film.mp4 --film-a films/planthopper-gears-v17.json \
        --b media_tmp/wet-leaf-90s-audit.mp4 --film-b films/wet-leaf.json

Four families of measurement, all from the encoded files:

  VISUALS    exposure, shadow/highlight load, contrast, saturation, colour temperature,
             how much of the frame carries detail, typography-likelihood
  ANIMATION  per-shot motion, dynamic degree, how much of the movement is the camera and how
             much is the subject (phase-correlation split), flicker
  EDITING    shot count, ASL and its spread, cut rate, cut strength, and whether cuts land on
             audio events (rhythm alignment)
  SOUND      loudness/peak/LRA, onset density (SFX hits per second), spectral centroid,
             flatness (noise vs tone), band balance, stereo width, crest factor, silence

Nothing is scored out of ten. Every row is a measured number with the two films side by side,
because "better" is only arguable when the numbers are visible.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    import imageio_ffmpeg
    FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:                                       # pragma: no cover
    FFMPEG = "ffmpeg"

W, H, SR = 160, 90, 48000
BANDS = {"sub 20-60": (20, 60), "bass 60-250": (60, 250), "low-mid 250-800": (250, 800),
         "mid 800-2k": (800, 2000), "presence 2-5k": (2000, 5000),
         "air 5-12k": (5000, 12000)}


# ------------------------------------------------------------------ decoding


def probe(path: Path) -> dict:
    out = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path)],
                         capture_output=True, text=True).stderr
    w = int(import_re(r", (\d+)x\d+", out))
    h = int(import_re(r", \d+x(\d+)", out))
    fps = float(import_re(r"([\d.]+) fps", out))
    m = import_re(r"Duration: (\d+):(\d+):([\d.]+)", out, full=True)
    dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    return {"width": w, "height": h, "fps": fps, "duration": dur, "portrait": h > w}


def import_re(pattern, text, full=False):
    import re
    m = re.search(pattern, text)
    if not m:
        return None
    return m if full else m.group(1)


def frames_rgb(path: Path, portrait: bool) -> np.ndarray:
    w, h = (W, H) if not portrait else (H, W)
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-vf",
                          f"scale={w}:{h}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    n = len(raw) // (w * h * 3)
    return np.frombuffer(raw[:n * w * h * 3], np.uint8).reshape(n, h, w, 3).astype(np.float32) / 255.0


def audio(path: Path, channels: int = 2) -> np.ndarray:
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-ac", str(channels),
                          "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32)
    return a.reshape(-1, channels) if channels > 1 else a


def loudness(path: Path) -> tuple[float, float, float]:
    out = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", str(path),
                          "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    def grab(k):
        import re
        m = re.search(rf'"{k}"\s*:\s*"?(-?[\d.]+)', out)
        return float(m.group(1)) if m else float("nan")
    return grab("input_i"), grab("input_tp"), grab("input_lra")


# ------------------------------------------------------------------ visuals


def visuals(rgb: np.ndarray) -> dict:
    gray = rgb.mean(axis=3)
    mx, mn = rgb.max(axis=3), rgb.min(axis=3)
    sat = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0.0)
    smooth = np.stack([np.asarray(Image.fromarray((f * 255).astype(np.uint8))
                                  .filter(ImageFilter.GaussianBlur(2)), np.float32) / 255 for f in gray])
    gy, gx = np.gradient(smooth, axis=(1, 2))
    grad = np.hypot(gx, gy)
    block = 10
    b, hh, ww = grad.shape
    gh, gw = hh // block, ww // block
    blocks = grad[:, :gh * block, :gw * block].reshape(b, gh, block, gw, block).mean(axis=(2, 4))
    detail_share = float((blocks > 0.004).mean())
    highlight = float((gray > 0.80).mean())
    shadow = float((gray < 0.06).mean())
    warm = float(rgb[..., 0].mean() / max(rgb[..., 2].mean(), 1e-6))
    # typography proxy: bright flat glyph mass = many bright pixels with hard edges
    bright = (gray > 0.82)
    hard = grad > 0.06
    glyph = float(((bright & hard).sum(axis=(1, 2)) / (gray.shape[1] * gray.shape[2]) > 0.002).mean())
    return {
        "mean luma": round(float(gray.mean()), 3),
        "contrast (luma sd)": round(float(gray.std()), 3),
        "shadow load": round(shadow, 3),
        "highlight load": round(highlight, 3),
        "saturation": round(float(sat.mean()), 3),
        "warm/cool (R/B)": round(warm, 3),
        "detail share": round(detail_share, 3),
        "detail per frame": round(float(grad.mean()), 4),
        "typography frames": round(glyph, 3),
        "black floor /255": round(float(gray.min() * 255), 1),
        "grain sigma": round(float(np.std(gray - smooth) * 255), 2),
        "flicker (luma sd/frame)": round(float(np.std(gray.mean(axis=(1, 2)))), 4),
    }


# ---------------------------------------------------------------- animation


def global_shift(a: np.ndarray, b: np.ndarray) -> tuple[float, float]:
    """Phase correlation on a coarse luma pair -> (dy, dx) in coarse pixels."""
    fa, fb = np.fft.rfft2(a), np.fft.rfft2(b)
    cps = fa * np.conj(fb)
    cps /= np.maximum(np.abs(cps), 1e-9)
    corr = np.fft.irfft2(cps, s=a.shape)
    peak = np.unravel_index(np.argmax(corr), corr.shape)
    dy, dx = peak
    h, w = a.shape
    if dy > h // 2:
        dy -= h
    if dx > w // 2:
        dx -= w
    return float(dy), float(dx)


def animation(rgb: np.ndarray, fps: float, shots: dict) -> dict:
    gray = rgb.mean(axis=3)
    blurred = np.stack([np.asarray(Image.fromarray((f * 255).astype(np.uint8))
                                   .filter(ImageFilter.GaussianBlur(3)), np.float32) / 255 for f in gray])
    d1 = np.abs(np.diff(blurred, axis=0))
    motion = d1.mean(axis=(1, 2))
    step = max(int(fps), 1)
    dyn = []
    for i in range(0, len(gray) - step, step):
        seg = gray[i:i + step]
        dyn.append(float((np.abs(seg[-1] - seg[0]) > 0.02).mean()))
    # camera vs subject: estimate global translation on coarse frames
    coarse = blurred[:, ::3, ::3]
    shifts = np.array([global_shift(coarse[i], coarse[i + 1]) for i in range(len(coarse) - 1)])
    cam_speed = np.hypot(shifts[:, 0], shifts[:, 1]) * 3 / max(gray.shape[2], 1)
    # residual: motion that a pure translation cannot explain
    resid = []
    for i in range(0, len(coarse) - 1, max(len(coarse) // 400, 1)):
        dy, dx = shifts[i]
        a = coarse[i]
        b = np.roll(coarse[i + 1], (-int(round(dy)), -int(round(dx))), axis=(0, 1))
        resid.append(float(np.abs(a - b).mean()))
    lens = [s["end"] - s["start"] + 1 for s in shots.values()] if shots else []
    return {
        "motion per frame": round(float(motion.mean()) * 1000, 3),
        "dynamic degree": round(float(np.mean(dyn)) if dyn else 0, 4),
        "camera travel (px/s of frame)": round(float(cam_speed.mean() * fps), 4),
        "subject residual": round(float(np.mean(resid)) * 1000, 3),
        "motion variance (bursts)": round(float(motion.std() / max(motion.mean(), 1e-9)), 3),
        "longest still run (s)": round(longest_still(motion, fps), 2),
    }


def longest_still(motion: np.ndarray, fps: float) -> float:
    """Longest uninterrupted stretch where consecutive frames barely differ."""
    thr = 0.0015
    run = best = 0
    for m in motion:
        if m < thr:
            run += 1
            best = max(best, run)
        else:
            run = 0
    return best / fps


# ------------------------------------------------------------------ editing


def onsets(mono: np.ndarray) -> np.ndarray:
    hop, n = 512, 1024
    nfr = max(len(mono) // hop - 1, 1)
    window = np.hanning(n)
    flux = np.zeros(nfr)
    prev = None
    for i in range(nfr):
        seg = mono[i * hop:i * hop + n]
        if len(seg) < n:
            break
        spec = np.abs(np.fft.rfft(seg * window))
        if prev is not None:
            flux[i] = np.maximum(spec - prev, 0).mean()
        prev = spec
    if flux.max() <= 0:
        return np.array([])
    thr = flux.mean() + 1.0 * flux.std()
    peaks = [i for i in range(1, len(flux) - 1)
             if flux[i] > thr and flux[i] >= flux[i - 1] and flux[i] > flux[i + 1]]
    merged, last = [], -99
    for p in peaks:
        if p - last > 6:
            merged.append(p)
        last = p
    return np.array(merged) * hop / SR


def editing(fps: float, duration: float, shots: dict, blurred: np.ndarray,
            mono: np.ndarray) -> dict:
    lens = np.array([(s["end"] - s["start"] + 1) / fps for s in shots.values()]) if shots else np.array([0])
    cut_times = []
    if shots:
        starts = sorted(s["start"] for s in shots.values())[1:]
        cut_times = [s / fps for s in starts]
    d = np.abs(np.diff(blurred, axis=0)).mean(axis=(1, 2))
    within = [d[int(t * fps)] for t in cut_times if int(t * fps) < len(d)]
    cut_strength = float(np.mean(within)) if within else 0.0
    base = float(np.mean(d)) if len(d) else 0.0
    on = onsets(mono)
    aligned = 0
    for t in cut_times:
        if len(on) and np.min(np.abs(on - t)) < 0.12:
            aligned += 1
    return {
        "shots": len(shots),
        "ASL s": round(float(lens.mean()), 2),
        "ASL sd s": round(float(lens.std()), 2),
        "cut rate /min": round(len(cut_times) / max(duration / 60, 1e-9), 1),
        "cut strength vs average": round(cut_strength / max(base, 1e-9), 2),
        "cuts on an audio onset": f"{aligned}/{len(cut_times)}" if cut_times else "0/0",
        "onset rate /s": round(len(on) / max(duration, 1e-9), 2),
    }


# -------------------------------------------------------------------- sound


def sound(stereo: np.ndarray, duration: float) -> dict:
    lufs, tp, lra = np.nan, np.nan, np.nan
    mono = stereo.mean(axis=1)
    side = (stereo[:, 0] - stereo[:, 1]) / 2
    mid = (stereo[:, 0] + stereo[:, 1]) / 2
    width = float(np.sqrt(np.mean(side ** 2)) / max(np.sqrt(np.mean(mid ** 2)), 1e-9))
    peak = float(np.max(np.abs(stereo)))
    crest = 20 * np.log10(max(peak, 1e-9) / max(np.sqrt(np.mean(mono ** 2)), 1e-9))
    silence = float((np.abs(mono) < 1e-3).mean())
    n, hop = 2048, 1024
    win = np.hanning(n)
    cents, flats, bands = [], [], {k: 0.0 for k in BANDS}
    total_energy = 1e-12
    for i in range(0, max(len(mono) - n, 1), hop):
        seg = mono[i:i + n]
        if len(seg) < n:
            break
        spec = np.abs(np.fft.rfft(seg * win)) + 1e-12
        freqs = np.fft.rfftfreq(n, 1 / SR)
        cents.append(float((spec * freqs).sum() / spec.sum()))
        flats.append(float(np.exp(np.mean(np.log(spec))) / np.mean(spec)))
        for k, (lo, hi) in BANDS.items():
            e = float(np.sum(spec[(freqs >= lo) & (freqs < hi)] ** 2))
            bands[k] += e
            total_energy += e if k == "sub 20-60" else 0
    on = onsets(mono)
    return {
        "true peak dBFS": round(20 * np.log10(max(peak, 1e-9)), 2),
        "crest factor dB": round(crest, 2),
        "stereo width (side/mid)": round(width, 3),
        "silence share": round(silence, 4),
        "spectral centroid Hz": int(np.mean(cents)) if cents else 0,
        "spectral flatness": round(float(np.mean(flats)), 4) if flats else 0,
        "onsets /s": round(len(on) / max(duration, 1e-9), 2),
        **{f"band {k} %": round(100 * v / max(sum(bands.values()), 1e-9), 1) for k, v in bands.items()},
    }


# --------------------------------------------------------------------- main


def analyse(video: Path, film: Path | None) -> dict:
    info = probe(video)
    rgb = frames_rgb(video, info["portrait"])
    shots = {}
    if film and film.exists():
        shots = (json.loads(film.read_text()).get("shots") or {})
    stereo = audio(video, 2)
    mono = stereo.mean(axis=1)
    blurred = np.stack([np.asarray(Image.fromarray((f * 255).astype(np.uint8))
                                   .filter(ImageFilter.GaussianBlur(3)), np.float32) / 255
                        for f in rgb.mean(axis=3)])
    out = {"file": video.name, "raster": f'{info["width"]}x{info["height"]}',
           "fps": info["fps"], "duration_s": round(info["duration"], 2)}
    out.update({f"V: {k}": v for k, v in visuals(rgb).items()})
    out.update({f"A: {k}": v for k, v in animation(rgb, info["fps"], shots).items()})
    out.update({f"E: {k}": v for k, v in editing(info["fps"], info["duration"], shots, blurred, mono).items()})
    lufs, tp, lra = loudness(video)
    snd = sound(stereo, info["duration"])
    snd.update({"loudness LUFS": round(lufs, 2), "LRA LU": round(lra, 2)})
    out.update({f"S: {k}": v for k, v in snd.items()})
    return out


def timeline(rgb_a, rgb_b, aud_a, aud_b, out: Path, label_a: str, label_b: str) -> None:
    """Per-second motion (picture) and RMS (sound) for both films, stacked."""
    from PIL import Image as I, ImageDraw as D

    def strip(rgb, aud, fps, width=760, height=110):
        gray = rgb.mean(axis=3)
        step = max(int(fps), 1)
        m = [float(np.mean(np.abs(gray[i + step] - gray[i]))) for i in range(0, len(gray) - step, step)]
        rms = []
        sps = 48000
        for i in range(0, len(aud) - sps, sps):
            seg = aud[i:i + sps]
            rms.append(float(np.sqrt(np.mean(seg ** 2))))
        img = I.new("RGB", (width, height), (16, 16, 16))
        d = D.Draw(img)
        if m:
            mx = max(m) or 1
            w = width / len(m)
            for i, v in enumerate(m):
                hh = int(v / mx * (height * 0.62))
                d.rectangle([i * w, height * 0.66 - hh, i * w + max(w - 1, 1), height * 0.66],
                            fill=(90, 170, 255))
        if rms:
            mx = max(rms) or 1
            w = width / len(rms)
            for i, v in enumerate(rms):
                hh = int(v / mx * (height * 0.30))
                d.rectangle([i * w, height - 6 - hh, i * w + max(w - 1, 1), height - 6],
                            fill=(255, 170, 90))
        return img

    rows = [(label_a, strip(rgb_a, aud_a, 30)), (label_b, strip(rgb_b, aud_b, 24))]
    canvas = I.new("RGB", (780, 2 * 150 + 10), (10, 10, 10))
    d = D.Draw(canvas)
    y = 6
    for label, img in rows:
        d.text((4, y), f"{label}   blue = picture motion   orange = sound level", fill=(210, 210, 210))
        canvas.paste(img, (10, y + 14))
        y += 150
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--film-a", default="")
    ap.add_argument("--b", required=True)
    ap.add_argument("--film-b", default="")
    ap.add_argument("--json", default="")
    ap.add_argument("--timeline", default="")
    a = ap.parse_args()

    A = analyse(Path(a.a), Path(a.film_a) if a.film_a else None)
    B = analyse(Path(a.b), Path(a.film_b) if a.film_b else None)

    keys = [k for k in A if k in B and k not in {"file", "raster", "fps", "duration_s"}]
    order = {"V": 0, "A": 1, "E": 2, "S": 3}
    keys.sort(key=lambda k: (order.get(k[0], 9), list(A).index(k)))
    print("=" * 96)
    print(f"{'metric':34}{'A: ' + Path(a.a).stem[:26]:>30}{'B: ' + Path(a.b).stem[:26]:>30}")
    print("=" * 96)
    group = None
    for k in keys:
        if k[0] != group:
            group = k[0]
            print("-" * 96)
        print(f"{k:34}{str(A[k]):>30}{str(B[k]):>30}")
    print("=" * 96)

    if a.json:
        Path(a.local if False else a.json).write_text(json.dumps({"a": A, "b": B}, indent=2) + "\n")
        print(f"-> {a.json}")
    if a.timeline:
        info_a = probe(Path(a.a))
        info_b = probe(Path(a.b))
        timeline(frames_rgb(Path(a.a), info_a["portrait"]), frames_rgb(Path(a.b), info_b["portrait"]),
                 audio(Path(a.a), 1), audio(Path(a.b), 1), Path(a.timeline),
                 Path(a.a).stem, Path(a.b).stem)
        print(f"-> {a.timeline}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
