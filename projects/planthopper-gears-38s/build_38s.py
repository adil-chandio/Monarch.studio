"""PLANTHOPPER — the 38 second cut.  EDL + audio + picture, one script.

The 76.6 s film had 20 shots and 9 VO lines (83 s of speech inside 76.6 s: it overlapped
itself). This cut keeps the argument and throws away the tour:

    hook (real gears)  ->  the leap  ->  30 microseconds  ->  dead-nymph proof (400 G)
    ->  it throws the gears away  ->  700 G  ->  loop

27.6 s of speech in 38.0 s = 73 % density. 16 segments, mean 2.4 s. Nothing is slowed
except two deliberate beats in the 700 G launch (0.75x into a 1.35x snap).

Picture comes from the v17 master, so every frame is the approved render. Sound is rebuilt
from the 9 studio VO stems + the same synth toolkit the master used, re-choreographed to
this cut's timings. Nothing is copied from the old mix.

    .venv/bin/python3 projects/planthopper-gears-38s/build_38s.py --all
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

ROOT = Path(__file__).resolve().parents[2]
SDK = ROOT / "sdk"
sys.path.insert(0, str(SDK))

from monarch_blender_v16.eargasm_sfx_engine import (  # noqa: E402
    SR, add_clip, build_cinematic_tension_bed, master_v17_soundtrack, pan_stereo,
    synth_400g_ballistic_launch, synth_asmr_chitin_tooth_fracture, synth_asmr_dewdrop,
    synth_asmr_heartbeat, synth_asmr_silk_molt_peel, synth_binaural_spoke_doppler,
    synth_chitin_gear_click, synth_gearless_misfire_and_spin, synth_horology_tick,
    synth_macro_dive_whoosh, synth_matchcut_shimmer, synth_resilin_tension_riser,
    synth_tarsal_landing,
)

MASTER = ROOT / "media" / "planthopper-gears-v17-ultra-full-film.mp4"
VO = ROOT / "assets" / "vo" / "v17"
HERE = Path(__file__).resolve().parent
BUILD = HERE / "build"
OUT_MP4 = HERE / "planthopper-38s-1080p.mp4"
FPS = 30
TOTAL_F = 1140                      # 38.0 s @ 30

# ---------------------------------------------------------------- the 38 s cut
# (shot, src_in_sec, out_frames, speed, what the picture is doing)
BEATS = [
    ("S01A", 0.10,  66, 1.00, "hind leg, gears in the joint"),
    ("S02B", 6.50,  70, 1.00, "gear teeth rolling, macro"),
    ("S01B", 2.40,  69, 1.00, "the living creature"),
    ("S03A", 8.90,  39, 1.00, "resilin charge"),
    ("S03B", 10.95, 69, 1.00, "the launch"),
    ("S06",  24.00, 108, 1.00, "teeth lock: thirty microseconds"),
    ("S07",  28.45, 66, 1.00, "Cambridge lab"),
    ("S08",  35.30, 167, 1.00, "dead nymph, one tendon, 400 G"),
    ("S09",  41.60, 66, 1.00, "final molt"),
    ("S10",  44.15, 54, 1.00, "gears shed, drifting"),
    ("S11",  50.60, 54, 1.00, "broken tooth, buckle"),
    ("S12",  54.60, 48, 0.75, "friction pads close (slow)"),
    ("S12",  56.30, 66, 1.35, "700 G snap (fast)"),
    ("S15",  71.05, 72, 1.00, "dewy leaf"),
    ("S16",  74.35, 66, 1.00, "crane up"),
    ("S01A", 0.10,  60, 1.00, "loop back into the first frame"),
]

# (vo file, phrase index, start_sec, the line)
VO_PLAN = [
    ("vo_01", 0, 0.25,  "Inside this tiny insect's back legs are real interlocking gears."),
    ("vo_01", 3, 5.40,  "inside a living creature."),
    ("vo_02", 1, 7.80,  "this young planthopper launches one full meter,"),
    ("vo_03", 2, 11.15, "locking both legs within thirty microseconds."),
    ("vo_04", 0, 13.80, "To prove it in twenty thirteen,"),
    ("vo_04", 4, 16.10, "Both legs snapped together"),
    ("vo_04", 5, 17.25, "and launched it, four hundred G's in two milliseconds."),
    ("vo_05", 0, 21.55, "Wait."),
    ("vo_06", 1, 22.15, "it throws every single gear away."),
    ("vo_07", 2, 24.60, "nymphs can replace a broken tooth at their next molt,"),
    ("vo_07", 5, 27.80, "adults press friction pads together,"),
    ("vo_07", 6, 30.30, "launching even faster at seven hundred G's."),
    ("vo_09", 0, 33.60, "Which creature's hidden machine should we open next?"),
]


def beat_table():
    out, f = [], 0
    for shot, src, n, speed, note in BEATS:
        out.append(dict(shot=shot, src_in=src, frames=n, speed=speed,
                        start_f=f, start_s=f / FPS, dur_s=n / FPS,
                        src_dur=n / FPS * speed, note=note))
        f += n
    assert f == TOTAL_F, f"cut is {f} frames, needs {TOTAL_F}"
    return out


# ------------------------------------------------------------------- voice


def load_mono48(path: Path) -> np.ndarray:
    x, sr = sf.read(str(path), always_2d=True)
    m = x.mean(axis=1).astype(np.float64)
    if sr != SR:
        m = resample_poly(m, SR, sr)
    return m


def phrase_bounds(x: np.ndarray, thresh=0.0022, min_gap=0.16):
    """Split a VO stem at its real silences. Same detector used to plan the cut."""
    win = int(0.012 * SR)
    rms = np.sqrt(np.maximum(0.0, np.convolve(x * x, np.ones(win) / win, mode="same")))
    voiced = np.flatnonzero(rms > thresh)
    if not len(voiced):
        return []
    s, e = voiced[0], voiced[-1]
    sil = np.flatnonzero(rms[s:e] <= thresh)
    gaps, start = [], None
    prev = None
    for k in sil:
        if start is None:
            start = k
        elif k - prev > 1:
            gaps.append((start, prev))
            start = k
        prev = k
    if start is not None:
        gaps.append((start, prev))
    cuts = [s] + [s + (a + b) // 2 for a, b in gaps if (b - a) / SR > min_gap] + [e]
    return [(cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1) if cuts[i + 1] - cuts[i] > 0.05]


def phrase_audio(stem: str, idx: int) -> np.ndarray:
    x = load_mono48(VO / f"{stem}.wav")
    bounds = phrase_bounds(x)
    if idx >= len(bounds):
        raise SystemExit(f"{stem} has {len(bounds)} phrases, asked for {idx}")
    a, b = bounds[idx]
    pad = int(0.03 * SR)
    seg = x[max(0, a - pad):min(len(x), b + pad)].copy()
    seg *= 0.97 / max(np.max(np.abs(seg)), 1e-9)
    f = min(int(0.008 * SR), len(seg) // 4)
    seg[:f] *= np.linspace(0, 1, f)
    seg[-f:] *= np.linspace(1, 0, f)
    rms = np.sqrt(np.mean(seg[np.abs(seg) > 1e-4] ** 2) + 1e-12)
    return seg * (10 ** (-18 / 20) / rms)


# ------------------------------------------------------------------- audio


def sub_thump(freq=48.0, dur=0.5):
    t = np.arange(int(dur * SR)) / SR
    x = np.sin(2 * np.pi * freq * np.exp(-t * 1.2) * t) * np.exp(-t * 5.5)
    return pan_stereo(x / max(np.max(np.abs(x)), 1e-9), 0.0)


def scene_ambience(rng, beats, n_total):
    """A different room for every set, hard-gated to that shot and kept 30 dB under the VO.

    This is not a hiss bed: each shot gets its own band, it never crosses a cut, and it is
    quiet enough that the mechanism is what you hear.
    """
    from scipy import signal as sg
    amb = np.zeros((n_total, 2))
    bands = {"leaf": (250, 1400, 0.030), "street": (120, 800, 0.026),
             "sem": (2600, 9000, 0.013), "lab": (90, 700, 0.022)}
    kinds = {"S01A": "leaf", "S01B": "leaf", "S15": "leaf", "S16": "leaf",
             "S02B": "sem", "S06": "sem", "S11": "sem",
             "S07": "lab", "S08": "lab", "S09": "lab", "S10": "lab",
             "S12": "lab", "S03A": "street", "S03B": "street"}
    for b in beats:
        i0 = int(b["start_s"] * SR)
        i1 = min(n_total, int((b["start_s"] + b["dur_s"]) * SR))
        m = i1 - i0
        if m < 64:
            continue
        lo, hi, g = bands[kinds.get(b["shot"], "lab")]
        ny = SR / 2
        bb, aa = sg.butter(3, [max(lo, 20) / ny, min(hi, ny * 0.98) / ny], btype="band")
        x = sg.lfilter(bb, aa, rng.standard_normal(m))
        x /= max(np.max(np.abs(x)), 1e-9)
        fade = min(int(0.14 * SR), m // 3)
        env = np.ones(m)
        env[:fade] = np.linspace(0, 1, fade)
        env[-fade:] = np.linspace(1, 0, fade)
        amb[i0:i1, 0] += x * g * env
        amb[i0:i1, 1] += np.roll(x, fade // 2) * g * env
    return amb


def build_audio(beats):
    rng = np.random.default_rng(38038)
    n = int(round(TOTAL_F / FPS * SR))
    vo = np.zeros(n)
    placed = []
    for stem, idx, at, text in VO_PLAN:
        clip = phrase_audio(stem, idx)
        i = int(round(at * SR))
        m = min(len(clip), n - i)
        vo[i:i + m] += clip[:m]
        placed.append((len(clip) / SR, at))

    sfx = np.zeros((n, 2))
    b = {i: beat for i, beat in enumerate(beats)}

    # --- 1. hook: legs, then the gears themselves
    add_clip(sfx, synth_asmr_dewdrop(rng, 285.0, pan=-0.34), 0.28, gain=0.40)
    add_clip(sfx, synth_chitin_gear_click(rng, 300.0, pan=-0.18), 0.95, gain=0.46)
    add_clip(sfx, synth_chitin_gear_click(rng, 322.0, pan=+0.20), 1.55, gain=0.44)
    # --- 2. gear cascade (b2 starts 2.20)
    for i, ts in enumerate([2.42, 2.72, 3.04, 3.38, 3.74, 4.12]):
        add_clip(sfx, synth_chitin_gear_click(rng, 268.0 + i * 21.0,
                                              pan=-0.46 + 0.92 * i / 5.0), ts, gain=0.54)
    add_clip(sfx, synth_matchcut_shimmer(rng, dur=0.55), 4.36, gain=0.50)
    # --- 3. creature breath
    add_clip(sfx, synth_asmr_heartbeat(gain_scale=0.72), 4.90, gain=0.46)
    # --- 4/5. resilin charge -> launch
    add_clip(sfx, synth_resilin_tension_riser(dur=1.55, pan_start=-0.30, pan_end=-0.05),
             6.95, gain=0.66)
    add_clip(sfx, synth_asmr_heartbeat(gain_scale=0.92), 8.24, gain=0.62)
    add_clip(sfx, synth_400g_ballistic_launch(rng, intensity=0.92, pan=-0.16), 8.42, gain=0.80)
    add_clip(sfx, synth_binaural_spoke_doppler(rng, dur=1.85), 8.60, gain=0.58)
    # --- 6. thirty-microsecond lock: ten teeth, then the thud
    for i in range(10):
        ts = 10.60 + i * 0.32
        add_clip(sfx, synth_chitin_gear_click(rng, 272.0 + i * 17.0,
                                              pan=math.sin(i * 0.72) * 0.50), ts, gain=0.58)
    add_clip(sfx, synth_tarsal_landing(rng, pan=0.0), 13.92, gain=0.62)
    # --- 7. lab
    add_clip(sfx, synth_horology_tick(rng, 0.90, pan=-0.30), 14.18, gain=0.38)
    add_clip(sfx, synth_asmr_dewdrop(rng, 250.0, pan=+0.24), 15.10, gain=0.34)
    # --- 8. dead nymph proof: probe, click-click, 400 G
    add_clip(sfx, synth_resilin_tension_riser(dur=1.30, pan_start=-0.26, pan_end=0.0),
             15.30, gain=0.52)
    for i, ts in enumerate([16.45, 16.78, 17.12]):
        add_clip(sfx, synth_chitin_gear_click(rng, 296.0 + i * 22.0, pan=-0.14 + 0.12 * i),
                 ts, gain=0.54)
    add_clip(sfx, synth_asmr_heartbeat(gain_scale=0.88), 18.60, gain=0.66)
    add_clip(sfx, synth_400g_ballistic_launch(rng, intensity=1.02, pan=+0.10), 19.10, gain=0.88)
    add_clip(sfx, synth_binaural_spoke_doppler(rng, dur=1.70), 19.30, gain=0.56)
    # --- 9/10. molt, gears shed
    add_clip(sfx, synth_asmr_heartbeat(gain_scale=1.02), 21.40, gain=0.76)
    add_clip(sfx, synth_asmr_silk_molt_peel(rng, dur=1.95), 21.75, gain=0.74)
    add_clip(sfx, synth_matchcut_shimmer(rng, dur=0.70), 23.62, gain=0.56)
    for i, ts in enumerate([23.95, 24.40, 24.90]):
        add_clip(sfx, synth_asmr_dewdrop(rng, 240.0 + i * 35.0, pan=-0.40 + 0.40 * i),
                 ts, gain=0.40)
    # --- 11. broken tooth
    add_clip(sfx, synth_asmr_chitin_tooth_fracture(rng), 25.85, gain=0.80)
    add_clip(sfx, synth_gearless_misfire_and_spin(rng, spin_dur=1.30), 26.15, gain=0.52)
    # --- 12/13. slow clamp -> 700 G snap
    add_clip(sfx, synth_resilin_tension_riser(dur=1.55, pan_start=-0.18, pan_end=0.0),
             27.10, gain=0.66)
    add_clip(sfx, synth_asmr_heartbeat(gain_scale=1.10), 28.32, gain=0.80)
    add_clip(sfx, synth_400g_ballistic_launch(rng, intensity=1.26, pan=0.0), 28.74, gain=1.00)
    add_clip(sfx, synth_binaural_spoke_doppler(rng, dur=2.05), 28.92, gain=0.66)
    # --- 14/15/16. leaf, crane, loop
    add_clip(sfx, synth_asmr_dewdrop(rng, 295.0, pan=-0.36), 31.30, gain=0.42)
    add_clip(sfx, synth_asmr_dewdrop(rng, 340.0, pan=+0.32), 32.30, gain=0.40)
    add_clip(sfx, synth_resilin_tension_riser(dur=1.40, pan_start=0.20, pan_end=0.0),
             34.10, gain=0.44)
    add_clip(sfx, synth_macro_dive_whoosh(rng, dur=0.70, pan_dir=1.0), 36.30, gain=0.44)
    add_clip(sfx, synth_asmr_dewdrop(rng, 300.0, pan=+0.30), 37.10, gain=0.36)

    # --- density pass: the cut measured 3.68 onsets/s against 4.57 on the 76.6 s film.
    # Every one of these is a discrete mechanism/water event, never a noise bed.
    for ts, f0 in [(0.62, 318.0), (1.28, 336.0), (1.92, 292.0), (2.06, 352.0),
                   (2.26, 276.0), (3.20, 306.0), (3.56, 328.0), (3.92, 288.0)]:
        add_clip(sfx, synth_chitin_gear_click(rng, f0, pan=-0.3 + 0.06 * (ts % 1.0)), ts,
                 gain=0.34)
    for ts, f0 in [(4.72, 262.0), (5.02, 246.0), (6.30, 284.0), (7.02, 300.0)]:
        add_clip(sfx, synth_asmr_dewdrop(rng, f0, pan=0.24 * ((ts % 1.0) - 0.5)), ts,
                 gain=0.30)
    for i, ts in enumerate([9.05, 9.55, 10.05, 10.30, 11.10, 11.55, 12.05, 12.55,
                            13.05, 13.45, 14.55, 15.65]):
        add_clip(sfx, synth_chitin_gear_click(rng, 262.0 + (i % 5) * 18.0,
                                              pan=0.42 * math.sin(i * 1.1)), ts, gain=0.30)
    for i, ts in enumerate([17.55, 18.10, 19.60, 20.30, 20.85, 22.35, 23.10,
                            24.20, 25.10, 26.60, 27.90, 30.40, 31.75, 32.60,
                            34.60, 35.20, 36.60, 37.30]):
        add_clip(sfx, synth_asmr_dewdrop(rng, 232.0 + (i % 7) * 22.0,
                                         pan=0.38 * math.sin(i * 0.9)), ts, gain=0.26)

    # --- gap fill: after the first density pass the mix measured 3.84 onsets/s with its
    # longest holes at 24.9, 29.7, 30.6, 32.6 and 35.6 s. These sit only in those holes.
    for i, ts in enumerate([25.05, 25.30, 25.55, 25.80, 29.25, 29.50, 29.90,
                            30.15, 30.70, 30.95, 31.20, 31.90, 32.15, 32.45,
                            34.85, 35.05, 35.30, 35.55, 19.15, 19.45, 21.05,
                            21.30, 24.55, 24.75, 27.35, 27.65, 33.55, 33.85,
                            36.15, 36.45]):
        if i % 3 == 0:
            add_clip(sfx, synth_horology_tick(rng, 0.92 + 0.08 * (i % 2),
                                              pan=0.3 * math.sin(i)), ts, gain=0.34)
        elif i % 3 == 1:
            add_clip(sfx, synth_chitin_gear_click(rng, 250.0 + (i % 6) * 20.0,
                                                  pan=-0.34 + 0.11 * (i % 5)), ts, gain=0.36)
        else:
            add_clip(sfx, synth_asmr_dewdrop(rng, 236.0 + (i % 5) * 26.0,
                                             pan=0.32 * math.cos(i)), ts, gain=0.30)

    # --- second gap pass: these windows still held 0-1 onsets (measured, not guessed).
    for i, ts in enumerate([0.35, 0.90, 8.35, 8.75, 13.70, 14.20, 14.70, 15.20,
                            20.10, 20.55, 22.20, 22.70, 23.20, 24.30, 25.70,
                            26.70, 27.10, 29.10, 30.30, 32.70, 33.10, 34.70,
                            35.70, 37.10, 37.45]):
        add_clip(sfx, synth_chitin_gear_click(rng, 258.0 + (i % 7) * 21.0,
                                              pan=-0.36 + 0.12 * (i % 6)), ts, gain=0.46)
        add_clip(sfx, synth_asmr_dewdrop(rng, 228.0 + (i % 6) * 24.0,
                                         pan=0.30 * math.sin(i * 1.3)), ts + 0.09, gain=0.34)

    for i, ts in enumerate([12.85, 15.95, 17.25, 18.35, 21.95, 28.05, 31.68, 36.85]):
        add_clip(sfx, synth_tarsal_landing(rng, pan=0.34 * math.sin(i * 1.7)), ts, gain=0.30)

    # --- cut whooshes: 15 cuts, each one gets a short air movement that peaks on the cut
    for i, b in enumerate(beats[1:], start=1):
        add_clip(sfx, synth_macro_dive_whoosh(rng, dur=0.30, pan_dir=-1.0 if i % 2 else 1.0),
                 b["start_s"] - 0.12, gain=0.20)
    # --- sub reinforcement on the six structural beats (never on every cut)
    for ts, f0, g in [(0.02, 44.0, 0.55), (8.15, 52.0, 0.42), (16.24, 46.0, 0.48),
                      (21.82, 40.0, 0.44), (29.22, 38.0, 0.62), (35.98, 44.0, 0.34)]:
        add_clip(sfx, sub_thump(f0, 0.55), ts, gain=g)
    # --- tail out of the loop
    add_clip(sfx, synth_matchcut_shimmer(rng, dur=1.10), 36.55, gain=0.40)

    bed = build_cinematic_tension_bed(
        TOTAL_F / FPS,
        vacuum_windows=[(8.30, 8.72, 8.90),      # before the street launch
                        (18.90, 19.40, 19.55),    # before the dead-nymph snap
                        (28.20, 28.66, 28.82)],   # before 700 G
    )
    bed = bed + scene_ambience(rng, beats, n)

    out = BUILD / "planthopper_38s_mix.wav"
    stats = master_v17_soundtrack(
        dry_vo_mono=vo, sfx_stereo=sfx, bed_stereo=bed,
        out_wav_path=str(out), target_lufs=-14.0,
        fade_in_sec=0.04, fade_out_sec=0.28,
    )
    # peak guard: the master landed at -0.96 dBTP, the ceiling for this film is -1.0
    x, sr_read = sf.read(str(out), always_2d=True)
    pk = float(np.max(np.abs(x)))
    if pk > 0.891:                       # -1.0 dBFS
        x = x * (0.891 / pk)
        sf.write(str(out), x, sr_read, subtype="PCM_24")
        print(f"[audio] peak guard: {20*np.log10(pk):.2f} dBTP -> "
              f"{20*np.log10(np.max(np.abs(x))):.2f} dBTP")

    speech = sum(d for d, _ in placed)
    spans = sorted((at, at + d) for d, at in placed)
    gaps = [spans[i + 1][0] - spans[i][1] for i in range(len(spans) - 1)]
    gaps += [spans[0][0], 38.0 - spans[-1][1]]
    print(f"[audio] {stats}")
    print(f"[audio] speech {speech:.2f}s of 38.00s = {speech / 38.0:.0%}  "
          f"({len(placed)} lines)  max VO gap {max(gaps):.2f}s  "
          f"median gap {float(np.median(gaps)):.2f}s")
    return out, speech


# ------------------------------------------------------------------- picture


def ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # pragma: no cover
        return "ffmpeg"


def build_video(beats, mix_path: Path):
    FF = ffmpeg()
    BUILD.mkdir(parents=True, exist_ok=True)
    segs = []
    for i, b in enumerate(beats):
        seg = BUILD / f"seg_{i:02d}.mp4"
        vf = ["scale=1080:1920:flags=lanczos", "setsar=1"]
        if abs(b["speed"] - 1.0) > 1e-6:
            vf.insert(0, f"setpts=PTS/{b['speed']}")
        cmd = [FF, "-y", "-ss", f"{b['src_in']:.3f}", "-t", f"{b['src_dur']:.4f}",
               "-i", str(MASTER), "-an", "-vf", ",".join(vf), "-r", str(FPS),
               "-c:v", "libx264", "-crf", "14", "-preset", "veryfast",
               "-pix_fmt", "yuv420p", str(seg)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode:
            print(r.stderr[-1500:])
            raise SystemExit("segment failed")
        segs.append(seg)

    lst = BUILD / "concat.txt"
    lst.write_text("".join(f"file '{s.name}'\n" for s in segs))
    joined = BUILD / "joined.mp4"
    r = subprocess.run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                        "-c", "copy", str(joined)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-1500:])

    grade = ",".join([
        "eq=contrast=1.06:saturation=1.10",
        "unsharp=5:5:0.40:5:5:0.0",
        "noise=alls=3:allf=t+u",
        "vignette=angle=PI/5.6",
        "fade=t=in:st=0:d=0.12",
        "fade=t=out:st=37.55:d=0.45",
        "format=yuv420p",
    ])
    cmd = [FF, "-y", "-i", str(joined), "-i", str(mix_path),
           "-map", "0:v", "-map", "1:a", "-vf", grade, "-r", str(FPS),
           "-fps_mode", "cfr", "-c:v", "libx264", "-preset", "slow", "-crf", "15",
           "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
           "-movflags", "+faststart", "-shortest", str(OUT_MP4)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-2500:])
        raise SystemExit("final encode failed")
    print(f"[video] wrote {OUT_MP4}")
    return OUT_MP4


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--audio", action="store_true")
    ap.add_argument("--video", action="store_true")
    a = ap.parse_args()
    if not (a.all or a.audio or a.video):
        ap.error("--all / --audio / --video")
    beats = beat_table()
    BUILD.mkdir(parents=True, exist_ok=True)
    (HERE / "edl_38s.json").write_text(json.dumps(
        dict(fps=FPS, frames=TOTAL_F, duration_s=TOTAL_F / FPS,
             beats=[{k: (round(v, 3) if isinstance(v, float) else v) for k, v in b.items()}
                    for b in beats],
             vo=[dict(stem=s, phrase=i, at=t, text=x) for s, i, t, x in VO_PLAN]),
        indent=2) + "\n")
    for b in beats:
        print(f"  {b['start_s']:6.2f}  {b['shot']:5} {b['dur_s']:5.2f}s "
              f"x{b['speed']:.2f}  {b['note']}")
    mix, speech = (None, 0)
    if a.all or a.audio:
        mix, speech = build_audio(beats)
    if a.all or a.video:
        build_video(beats, mix)
    print(f"[edl] {len(beats)} segments  {TOTAL_F} frames  {TOTAL_F / FPS:.2f}s  "
          f"ASL {TOTAL_F / FPS / len(beats):.2f}s")


if __name__ == "__main__":
    main()
