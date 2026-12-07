"""Sound design for the 45 s vertical short.

The picture is 8 hand-cut beats; this file does not lay a bed under them, it
dresses each beat with its own events: the swallow, the dive, the landing, the
heartbeat of the cavity, the fill of two tanks, the silence, the three pulses,
the evert, the relief, and two numbers that hit on the frame.

    .venv/bin/python3 projects/bombardier-beetle/short_bomb_audio.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal as sg

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "sdk"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

from monarch_blender_v16 import eargasm_sfx_engine as FX  # noqa: E402
from monarch_blender_v16.eargasm_sfx_engine import (  # noqa: E402
    SR, add_clip, bpf_sos, hpf_sos, lpf_sos, pan_stereo, synth_asmr_heartbeat,
    synth_macro_dive_whoosh, synth_matchcut_shimmer, synth_chitin_gear_click,
    synth_tarsal_landing, synth_asmr_dewdrop, synth_resilin_tension_riser,
    synth_400g_ballistic_launch, synth_binaural_spoke_doppler,
    master_v17_soundtrack,
)

DUR = 45.0
N = int(round(DUR * SR))
VO = HERE / "build" / "vo"
OUT = HERE / "build" / "short_bomb_mix.wav"

# frames of the cut -> seconds (24 fps)
CUTS = [0.0, 4.5, 12.0, 20.5, 25.5, 32.5, 36.5, 41.0, 45.0]

# line : (file, anchor_sec, text). The anchor is where the line WANTS to start -
# the cut or the event it belongs to. Placement is then forced forward if the
# previous line is still speaking, so nothing overlaps and nothing is padded.
VO_ANCHORS = [
    ("L1", 0.28, "POV: you just swallowed a beetle."),
    ("L2", 3.05, "Bad idea. Really bad idea."),
    ("L3", 4.90, "Not a normal beetle. A bombardier. And inside your stomach, it is armed."),
    ("L4", 12.20, "Two tanks. Peroxide and hydroquinone. A chamber lined with enzymes. One valve."),
    ("L5", 19.60, "It fires. A boiling explosion, five hundred times a second. Inside your body."),
    ("L6", 25.95, "Your stomach turns inside out, and launches it back into the world. Alive."),
    ("L7", 33.10, "Forty three percent of the time. One survived five hundred and sixty two days."),
    ("L8", 40.55, "Full story this week. Subscribe."),
]
MIN_GAP = 0.10
SIDE_GAIN = 2.35
SFX_GAIN = float(__import__("os").environ.get("SB_SFX_GAIN", "2.4"))   # events must sit above a 93 %-speech read
SPEECH_BUDGET = 41.6          # of 45.0 s: 92 %, the density the brief asks for
STRETCH = 1.0                 # set by fit_vo(), applied by build_vo()


def fit_vo():
    """Measure the read once, then decide one global tempo factor for the film."""
    global STRETCH
    total = 0.0
    for name, _, _ in VO_ANCHORS:
        p = VO / f"sb_{name}.wav"
        x, sr = sf.read(str(p), always_2d=True)
        m = x.mean(axis=1).astype(np.float64)
        win = max(8, int(0.010 * sr))
        e = np.sqrt(np.convolve(m * m, np.ones(win) / win, mode="same"))
        idx = np.flatnonzero(e > 0.004)
        if len(idx):
            a = max(0, idx[0] - int(0.02 * sr))
            b = min(len(m), idx[-1] + int(0.02 * sr))
            m = m[a:b]
        total += len(m) / sr
    k = min(1.28, max(1.0, total / SPEECH_BUDGET))
    STRETCH = k
    print(f"[vo] read is {total:.2f}s; fitting to {SPEECH_BUDGET:.1f}s "
          f"(atempo {k:.3f}x, pitch kept)")
    return k


def trim_silence(m, thresh=0.004, pad=0.02):
    """TTS pads both ends. Left in, that padding is the silence the brief bans."""
    win = int(0.010 * SR)
    e = np.sqrt(np.convolve(m * m, np.ones(win) / win, mode="same"))
    idx = np.flatnonzero(e > thresh)
    if not len(idx):
        return m
    a = max(0, idx[0] - int(pad * SR))
    b = min(len(m), idx[-1] + int(pad * SR))
    return m[a:b]


# ------------------------------------------------------------------ helpers
def t_axis(dur):
    return np.arange(int(dur * SR)) / SR


def env(n, a=0.004, d=0.6, sr=SR):
    at = max(1, int(a * sr))
    e = np.ones(n)
    e[:at] = np.linspace(0, 1, at)
    tail = np.exp(-np.linspace(0, 1, n) * (6.0 / max(d, 1e-3)))
    return e * tail


def noise(rng, dur, lo=None, hi=None):
    x = rng.standard_normal(int(dur * SR))
    if lo and hi:
        x = bpf_sos(x, lo, hi)
    elif lo:
        x = hpf_sos(x, lo)
    elif hi:
        x = lpf_sos(x, hi)
    return x / max(np.max(np.abs(x)), 1e-9)


def sub_drop(f0=78.0, f1=32.0, dur=0.9):
    t = t_axis(dur)
    f = f0 * (f1 / f0) ** (t / dur)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(t), 0.006, dur * 0.55)
    return pan_stereo(x / max(np.max(np.abs(x)), 1e-9), 0.0)


def muffled_pop(rng, dur=0.55, cut=900.0, punch=1.0):
    """The eargasm: the hit happens inside a body, so the top is gone before it
    reaches you. Lowpassed impact + a body resonance + a sub underneath."""
    t = t_axis(dur)
    body = noise(rng, dur, hi=cut) * env(len(t), 0.003, 0.13)
    tone = (np.sin(2 * np.pi * 96 * t) + 0.6 * np.sin(2 * np.pi * 143 * t)) * \
        env(len(t), 0.004, 0.18)
    thump = np.sin(2 * np.pi * 46 * t) * env(len(t), 0.006, 0.30) * 1.3
    wet = lpf_sos(noise(rng, dur, lo=300, hi=2200) * env(len(t), 0.002, 0.07), 2600)
    x = body * 0.9 + tone * 0.55 + thump * punch + wet * 0.25
    x /= max(np.max(np.abs(x)), 1e-9)
    return pan_stereo(x, float(rng.uniform(-0.18, 0.18)))


def gulp(rng, dur=0.75):
    """Swallowed: a reverse-sucked pop with a wet tail."""
    t = t_axis(dur)
    n = len(t)
    base = noise(rng, dur, lo=120, hi=1400)
    sweep = sg.lfilter(*sg.butter(2, 0.08), base)
    envl = np.exp(-((t - dur * 0.72) / (dur * 0.16)) ** 2)
    plop = np.sin(2 * np.pi * np.cumsum(140 * (2.4 ** (t / dur))) / SR) * envl * 0.6
    x = sweep / max(np.max(np.abs(sweep)), 1e-9) * envl + plop
    fade = int(0.02 * SR)
    x[:fade] *= np.linspace(0, 1, fade)
    x[-fade:] *= np.linspace(1, 0, fade)
    return pan_stereo(x / max(np.max(np.abs(x)), 1e-9), 0.0)


def gurgle(rng, dur=1.4, f0=90.0):
    """A stomach is a wet resonant box: gated noise through a moving band."""
    t = t_axis(dur)
    n = len(t)
    out = np.zeros(n)
    for k in range(7):
        f = f0 * rng.uniform(0.7, 2.3)
        seg = int(rng.uniform(0.10, 0.30) * SR)
        i = int(rng.uniform(0, max(1, n - seg)))
        x = rng.standard_normal(seg) * np.hanning(seg)
        out[i:i + seg] += x * math.sin(f) ** 2
    out = bpf_sos(out, 70.0, 900.0)
    out /= max(np.max(np.abs(out)), 1e-9)
    return pan_stereo(out * 0.9, float(rng.uniform(-0.3, 0.3)))


def chord(dur=2.2, root=110.0):
    """The relief: a warm open fifth, slow attack, no cymbals, no triumph."""
    t = t_axis(dur)
    x = np.zeros(len(t))
    for mul, g in ((1.0, 1.0), (1.5, 0.7), (2.0, 0.45), (3.0, 0.22), (4.0, 0.10)):
        x += g * np.sin(2 * np.pi * root * mul * t + mul)
    a = int(0.28 * SR)
    e = np.ones(len(t))
    e[:a] = np.linspace(0, 1, a) ** 1.6
    e[-int(0.7 * SR):] = np.linspace(1, 0, int(0.7 * SR)) ** 1.4
    x = lpf_sos(x * e, 2600)
    return pan_stereo(x / max(np.max(np.abs(x)), 1e-9), 0.0)


def sweep_rise(rng, dur=4.0, f0=180.0, f1=2600.0):
    t = t_axis(dur)
    f = f0 * (f1 / f0) ** (t / dur)
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.5
    air = noise(rng, dur, lo=400, hi=6000) * 0.5
    e = np.linspace(0.05, 1.0, len(t)) ** 2.2
    x = (tone + air) * e
    return pan_stereo(x / max(np.max(np.abs(x)), 1e-9), 0.0)


def scan_sweep(dur=1.1):
    t = t_axis(dur)
    f = 3400 * np.exp(-t * 2.2) + 240
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(t), 0.01, 0.35)
    return pan_stereo(x / max(np.max(np.abs(x)), 1e-9), -0.35)


# --------------------------------------------------------------- build buses
def ambience(rng):
    """Per-set room tone, hard-gated to its shot, 30 dB under the voice."""
    amb = np.zeros((N, 2))
    sets = [(0.0, 4.5, (70, 500), 0.050),      # throat: air and low darkness
            (4.5, 12.0, (60, 380), 0.042),     # cavity: wet mud
            (12.0, 20.5, (110, 900), 0.030),   # bench: instrument hum
            (20.5, 25.5, (90, 700), 0.026),
            (25.5, 32.5, (55, 340), 0.040),    # evert
            (32.5, 36.5, (240, 1600), 0.028),  # leaf, after rain
            (36.5, 45.0, (100, 700), 0.020)]   # cards
    for t0, t1, (lo, hi), g in sets:
        i0, i1 = int(t0 * SR), int(t1 * SR)
        m = i1 - i0
        x = bpf_sos(rng.standard_normal(m), lo, hi)
        x /= max(np.max(np.abs(x)), 1e-9)
        fade = int(0.12 * SR)
        e = np.ones(m)
        e[:fade] = np.linspace(0, 1, fade)
        e[-fade:] = np.linspace(1, 0, fade)
        amb[i0:i1, 0] += x * g * e
        amb[i0:i1, 1] += np.roll(x, fade // 3) * g * e
    return amb


def build_sfx(rng):
    bus = np.zeros((N, 2))

    def put(clip, at, gain=1.0):
        add_clip(bus, clip, at, gain)

    # --- S01 the swallow (0.0-4.5)
    put(gulp(rng), 0.02, 1.15)
    put(synth_macro_dive_whoosh(rng, dur=1.4, pan_dir=1.0), 0.18, 0.75)
    put(sub_drop(90, 38, 1.6), 0.05, 0.55)
    for k, at in enumerate((0.95, 1.65, 2.35, 3.05, 3.75)):
        put(synth_macro_dive_whoosh(rng, dur=0.55, pan_dir=-1.0 if k % 2 else 1.0),
            at, 0.34 + 0.05 * k)
    put(pan_stereo(noise(rng, 0.25, lo=200, hi=1800) * env(int(0.25 * SR), 0.002, 0.09), 0.0),
        1.92, 0.22)

    # --- S02 inside (4.5-12.0): heartbeat is the clock of the shot
    put(synth_macro_dive_whoosh(rng, dur=0.7, pan_dir=1.0), 4.42, 0.55)
    put(synth_matchcut_shimmer(rng, dur=0.9), 4.52, 0.32)
    for k in range(7):
        at = 5.30 + k * 0.86
        if at > 11.9:
            break
        put(synth_asmr_heartbeat(gain_scale=1.0), at, 0.52 - 0.03 * k)
    # the drop and the landing, frame-exact with the animation (drops at 4.5-6.2)
    put(pan_stereo(noise(rng, 1.7, lo=60, hi=520) * np.linspace(0.03, 0.9, int(1.7 * SR)), 0.0),
        4.55, 0.30)
    put(synth_tarsal_landing(rng, pan=0.10), 6.15, 0.85)
    put(sub_drop(72, 34, 0.55), 6.15, 0.55)
    put(synth_asmr_dewdrop(rng, base_hz=430.0, pan=-0.2), 4.96, 0.34)
    put(sub_drop(74.0, 40.0, 0.30), 5.22, 0.40)
    for at in (7.4, 9.3, 10.6):
        put(gurgle(rng, 1.2), at, 0.30)

    # --- S03 armed (12.0-20.5): the machine is audible, part by part
    put(synth_matchcut_shimmer(rng, dur=1.0), 12.02, 0.40)
    put(synth_400g_ballistic_launch(rng, intensity=0.5, pan=-0.1), 12.10, 0.32)
    for k, at in enumerate((12.9, 13.35, 13.8, 14.25)):
        put(synth_asmr_dewdrop(rng, base_hz=320 + 40 * k, pan=-0.4 + 0.2 * k), at, 0.30)
    put(scan_sweep(1.2), 15.30, 0.40)
    put(synth_chitin_gear_click(rng, freq_base=240.0), 16.05, 0.55)
    put(synth_chitin_gear_click(rng, freq_base=200.0), 16.62, 0.50)
    put(sweep_rise(rng, dur=2.4, f0=160, f1=1800), 17.9, 0.42)
    put(synth_resilin_tension_riser(dur=1.9), 18.45, 0.55)
    for at in (19.1, 19.55, 19.95):
        put(synth_chitin_gear_click(rng, freq_base=300.0), at, 0.42)

    # --- S04 fire (20.5-25.5): silence, then three hits
    put(synth_macro_dive_whoosh(rng, dur=0.5, pan_dir=-1.0), 20.05, 0.40)
    # the rule from the doc: 0.3 s of silence before the pop
    for at, gain, punch in ((20.86, 1.55, 1.15), (21.62, 1.10, 0.95), (22.40, 0.95, 0.85)):
        put(muffled_pop(rng, 0.6, 900.0, punch), at, gain)
        put(sub_drop(88, 30, 0.8), at, 0.85)
    put(synth_matchcut_shimmer(rng, dur=1.4), 20.88, 0.45)
    put(gurgle(rng, 1.8), 23.15, 0.34)
    put(sweep_rise(rng, dur=2.0, f0=120, f1=2400), 23.4, 0.38)

    # --- S05 everted (25.5-32.5)
    put(synth_binaural_spoke_doppler(rng, dur=2.4), 25.55, 0.55)
    put(gurgle(rng, 2.6), 25.7, 0.42)
    put(synth_resilin_tension_riser(dur=4.4), 26.6, 0.70)
    put(sweep_rise(rng, dur=4.6, f0=90, f1=3000), 27.2, 0.46)
    # the release: out of the mouth
    put(synth_macro_dive_whoosh(rng, dur=1.5, pan_dir=1.0), 31.25, 1.05)
    put(synth_400g_ballistic_launch(rng, intensity=1.0, pan=0.20), 31.35, 0.72)
    put(sub_drop(70, 28, 1.4), 31.38, 0.80)

    # --- S06 alive (32.5-36.5): relief, and one wet step
    put(chord(2.4, 110.0), 32.55, 0.62)
    put(synth_matchcut_shimmer(rng, dur=1.6), 32.60, 0.42)
    for k, at in enumerate((33.55, 34.35, 35.15)):
        put(synth_tarsal_landing(rng, pan=-0.3 + 0.3 * k), at, 0.40)
    put(synth_asmr_dewdrop(rng, base_hz=520.0, pan=0.35), 35.6, 0.30)

    # --- S07/S08 the numbers (36.5-45.0)
    for at, gain, freq in ((36.52, 1.0, 46.0), (41.02, 1.2, 40.0)):
        put(sub_drop(freq * 1.6, freq, 1.1), at, gain)
        put(synth_chitin_gear_click(rng, freq_base=180.0), at, 0.55)
        put(synth_matchcut_shimmer(rng, dur=1.2), at, 0.40)
    put(chord(2.4, 82.0), 41.05, 0.40)
    put(sub_drop(60, 26, 1.6), 44.30, 0.50)
    put(synth_matchcut_shimmer(rng, dur=1.6), 44.32, 0.34)

    # --- detail layer. Measured, not guessed: these are the seconds whose onset
    # count came back lowest on the first pass (compare_craft counts 0.5 s windows).
    weak = [1.0, 4.0, 6.0, 9.0, 11.0, 15.0, 18.0, 24.0, 34.0, 37.0, 39.0, 43.0, 44.0]
    for sec in weak:
        for k in range(3):
            at = sec + 0.16 + k * 0.29 + float(rng.uniform(-0.05, 0.05))
            kind = (k + int(sec)) % 4
            if kind == 0:
                put(synth_chitin_gear_click(rng, freq_base=float(rng.uniform(420, 900)),
                                            pan=float(rng.uniform(-0.45, 0.45))), at, 0.30)
            elif kind == 1:
                put(synth_asmr_dewdrop(rng, base_hz=float(rng.uniform(360, 780)),
                                       pan=float(rng.uniform(-0.5, 0.5))), at, 0.26)
            elif kind == 2:
                put(sub_drop(float(rng.uniform(88, 120)), 52.0, 0.22), at, 0.34)
            else:
                put(gurgle(rng, 0.42), at, 0.22)

    # every cut gets a whoosh that peaks ON the frame, like the 38 s cut: a cut
    # the ear cannot hear is a cut the eye has to explain
    for k, c in enumerate(CUTS[1:-1]):
        put(synth_macro_dive_whoosh(rng, dur=0.42, pan_dir=1.0 if k % 2 else -1.0), c - 0.02, 0.55)
        # and a sub exactly on the frame: a cut with no onset under it is a cut
        # the ear has to discover
        put(sub_drop(96.0, 44.0, 0.55), c, 0.60)
    bus *= SFX_GAIN
    # the delivery measured 0.114 side/mid at first: a stereo file that is mono
    # in practice. Side gets its own gain before the master bus.
    mid = bus.mean(axis=1, keepdims=True)
    side = (bus - mid) * SIDE_GAIN
    out = np.empty_like(bus)
    out[:, 0] = (mid + side)[:, 0]
    out[:, 1] = (mid - side)[:, 1]
    return out


def tempo_stretch(m, factor):
    """Pitch-preserving time compression, used only if the read runs long.

    A 45 s film has no room for a 49 s read, and cutting words to fit would cost
    the story. `atempo` is WSOLA: the consonants stay where they were.
    """
    if abs(factor - 1.0) < 0.01:
        return m
    import subprocess, tempfile, os
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory() as td:
        a = os.path.join(td, "a.wav")
        b = os.path.join(td, "b.wav")
        sf.write(a, m.astype(np.float32), SR, subtype="PCM_24")
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", a,
                        "-filter:a", f"atempo={factor:.4f}", b], check=True)
        y, sr = sf.read(b, always_2d=False)
        y = np.asarray(y, dtype=np.float64)
        if sr != SR:
            from scipy.signal import resample_poly
            y = resample_poly(y, SR, sr)
        return y


def build_vo():
    """Place the generated lines. Missing files are an error, not a silent pad."""
    vo = np.zeros(N)
    placed = []
    cursor = 0.0
    for name, anchor, text in VO_ANCHORS:
        p = VO / f"sb_{name}.wav"
        if not p.exists():
            raise SystemExit(f"missing VO stem {p}")
        x, sr = sf.read(str(p), always_2d=True)
        m = x.mean(axis=1).astype(np.float64)
        if sr != SR:
            from scipy.signal import resample_poly
            m = resample_poly(m, SR, sr)
        m = trim_silence(m)
        m = tempo_stretch(m, STRETCH)
        m *= 0.97 / max(np.max(np.abs(m)), 1e-9)
        f = int(0.010 * SR)
        m[:f] *= np.linspace(0, 1, f)
        m[-f:] *= np.linspace(1, 0, f)
        rms = np.sqrt(np.mean(m[np.abs(m) > 1e-4] ** 2) + 1e-12)
        m *= 10 ** (-18 / 20) / rms
        at = max(anchor, cursor + MIN_GAP)
        at = min(at, max(0.2, 44.86 - len(m) / SR))
        i = int(round(at * SR))
        k = min(len(m), N - i)
        vo[i:i + k] += m[:k]
        cursor = at + len(m) / SR
        placed.append((name, round(at, 3), round(len(m) / SR, 3), text))
    return vo, placed


def gap_audit(placed):
    rows = []
    prev_end = None
    for name, at, dur, _ in placed:
        if prev_end is not None:
            rows.append((at - prev_end, name))
        prev_end = max(prev_end or 0.0, at + dur)
    gaps = [g for g, _ in rows]
    speech = sum(d for _, _, d, _ in placed)
    print(f"[vo] {len(placed)} lines, speech {speech:.2f}s of {DUR:.0f}s = "
          f"{100 * speech / DUR:.0f}%")
    if gaps:
        print(f"[vo] gap median {np.median(gaps):.2f}s  max {max(gaps):.2f}s  "
              f"({rows[int(np.argmax(gaps))][1]})")
    print(f"[vo] tail {DUR - (placed[-1][1] + placed[-1][2]):.2f}s")
    bad = [f"{g:.2f}s before {n}" for g, n in rows if g > 0.9]
    if bad:
        print("[vo] LONG GAPS: " + ", ".join(bad))
    return speech


def main() -> int:
    HERE.joinpath("build").mkdir(exist_ok=True)
    rng = np.random.default_rng(45045)
    fit_vo()
    vo, placed = build_vo()
    speech = gap_audit(placed)

    sfx = build_sfx(rng)
    amb = ambience(rng)

    # a slow pressure bed under the two hard acts, gated at every cut
    bed = np.zeros((N, 2))
    for t0, t1, gain in ((0.0, 4.5, 0.28), (12.0, 20.5, 0.22), (25.5, 31.5, 0.30)):
        i0, i1 = int(t0 * SR), int(t1 * SR)
        m = i1 - i0
        t = np.arange(m) / SR
        x = np.sin(2 * np.pi * 41.0 * t) * 0.5 + np.sin(2 * np.pi * 61.5 * t + 1.0) * 0.3
        e = np.ones(m)
        f = int(0.25 * SR)
        e[:f] = np.linspace(0, 1, f)
        e[-f:] = np.linspace(1, 0, f)
        # two detuned partials, one per side: a bed that is mono in both
        # channels reads as one speaker no matter how loud it is
        xl = x + 0.35 * np.sin(2 * np.pi * 41.7 * t + 0.7)
        xr = x + 0.35 * np.sin(2 * np.pi * 40.3 * t + 2.1)
        bed[i0:i1, 0] += xl * e * gain
        bed[i0:i1, 1] += xr * e * gain

    import os as _os
    vo = vo * float(_os.environ.get("SB_VO_TRIM", "1.0"))
    # the wide layers carry the stereo image: a narrated film is mono by default,
    # and at 0.11 side/mid the delivery sounded like one speaker
    def widen(st, gain):
        mid = st.mean(axis=1, keepdims=True)
        side = (st - mid) * gain
        out = np.empty_like(st)
        out[:, 0] = (mid + side)[:, 0]
        out[:, 1] = (mid - side)[:, 1]
        return out

    stats = master_v17_soundtrack(vo, sfx, widen(amb + bed, 2.6), str(OUT),
                                  target_lufs=-14.0, fade_in_sec=0.04,
                                  fade_out_sec=0.30)

    x, sr = sf.read(str(OUT), always_2d=True)
    pk = float(np.max(np.abs(x)))
    if pk > 0.891:
        x *= 0.891 / pk
        sf.write(str(OUT), x, sr, subtype="PCM_24")
        pk = float(np.max(np.abs(x)))
    print(f"[audio] {OUT}  peak {20*np.log10(pk):.2f} dBFS")
    print(json.dumps({k: (round(v, 3) if isinstance(v, (int, float)) else v)
                      for k, v in stats.items()}, indent=1)[:600])
    for n, at, d, txt in placed:
        shot = "S0%d" % min(8, sum(1 for c in CUTS if c <= at))
        print(f"   {n}  {at:6.2f}s  {d:5.2f}s  {shot}  {txt[:44]}")
    print(json.dumps([{"line": n, "at": at, "dur": d} for n, at, d, _ in placed]))
    _ = speech
    return 0


if __name__ == "__main__":
    sys.exit(main())
