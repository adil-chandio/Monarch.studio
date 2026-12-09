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
    synth_asmr_silk_molt_peel,
    synth_400g_ballistic_launch, synth_binaural_spoke_doppler,
    master_v17_soundtrack,
)

DUR = 45.0
N = int(round(DUR * SR))
VO = HERE / "build" / "vo"
OUT = HERE / "build" / "short_bomb_mix.wav"

# frames of the cut -> seconds (24 fps)
CUTS = [0.00, 2.29, 4.58, 7.38, 9.96, 12.17, 14.96, 17.17, 19.38, 21.38,
        22.96, 24.54, 26.33, 28.92, 31.50, 33.92, 36.33, 39.33, 42.33, 45.00]
# 19 beats, 18 cuts: the cut is the loudest event in the film, so every one of
# them gets a whoosh that peaks on the frame and a sub under it

# line : (file, anchor_sec, text). The anchor is where the line WANTS to start -
# the cut or the event it belongs to. Placement is then forced forward if the
# previous line is still speaking, so nothing overlaps and nothing is padded.
VO_ANCHORS = [
    ("L1", 0.22, "POV: you just swallowed a beetle."),
    ("L2", 2.42, "Bad idea. Really bad idea."),
    ("L3", 4.66, "Not a normal beetle. A bombardier. And inside your stomach, it is armed."),
    ("L4", 12.28, "Two tanks. Peroxide and hydroquinone. A chamber lined with enzymes. One valve."),
    ("L5", 20.05, "It fires. A boiling explosion, five hundred times a second. Inside your body."),
    ("L6", 26.44, "Your stomach turns inside out, and launches it back into the world. Alive."),
    ("L7", 33.20, "Forty three percent of the time. One survived five hundred and sixty two days."),
    ("L8", 39.46, "Full story this week."),
    ("L9", 42.30, "Subscribe. Rate your survival chances, one to ten."),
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
    """Every beat gets its own events; nothing here is a bed with a whoosh on top."""
    bus = np.zeros((N, 2))

    def put(clip, at, gain=1.0):
        add_clip(bus, clip, at, gain)

    # --- B01/B02 the swallow and the dive (0.00-4.58)
    put(gulp(rng), 0.02, 1.20)
    put(sub_drop(92, 36, 1.8), 0.04, 0.60)
    put(synth_macro_dive_whoosh(rng, dur=1.5, pan_dir=1.0), 0.16, 0.80)
    for k, at in enumerate((0.62, 1.28, 1.94, 2.42, 3.10, 3.72, 4.22)):
        put(synth_macro_dive_whoosh(rng, dur=0.5, pan_dir=-1.0 if k % 2 else 1.0),
            at, 0.34 + 0.04 * k)
    put(pan_stereo(noise(rng, 0.28, lo=180, hi=1900) * env(int(0.28 * SR), 0.002, 0.10), 0.0), 1.55, 0.24)
    put(gurgle(rng, 1.1), 3.30, 0.28)

    # --- B03 the drop and the landing (4.58-7.38)
    put(pan_stereo(noise(rng, 1.8, lo=55, hi=560) * np.linspace(0.03, 0.95, int(1.8 * SR)), 0.0), 4.62, 0.34)
    put(synth_tarsal_landing(rng, pan=0.10), 6.22, 0.90)
    put(sub_drop(74, 32, 0.60), 6.22, 0.60)
    put(gurgle(rng, 0.9), 5.10, 0.26)

    # --- B04 the animal under the lens (7.38-9.96): heartbeat is the clock
    for k in range(4):
        put(synth_asmr_heartbeat(gain_scale=1.0), 7.55 + k * 0.62, 0.54)
    for k, at in enumerate((7.70, 8.15, 8.62, 9.05, 9.48)):
        put(synth_chitin_gear_click(rng, freq_base=float(rng.uniform(360, 780)),
                                    pan=float(rng.uniform(-0.4, 0.4))), at, 0.30)
    put(gurgle(rng, 1.2), 8.80, 0.30)

    # --- B05 it stands up (9.96-12.17)
    put(synth_asmr_heartbeat(gain_scale=1.0), 10.05, 0.50)
    put(synth_asmr_silk_molt_peel(rng, dur=1.1), 10.30, 0.34)
    for at in (10.90, 11.35, 11.80):
        put(synth_chitin_gear_click(rng, freq_base=280.0, pan=0.25), at, 0.42)
    put(synth_asmr_heartbeat(gain_scale=1.0), 11.70, 0.46)

    # --- B06 the machine comes apart (12.17-14.96)
    for k, at in enumerate((12.24, 12.62, 12.98, 13.36, 13.74, 14.12)):
        put(synth_chitin_gear_click(rng, freq_base=float(180 + 26 * k), pan=-0.4 + 0.16 * k), at, 0.50)
    put(synth_matchcut_shimmer(rng, dur=1.2), 12.20, 0.40)
    put(sweep_rise(rng, dur=1.6, f0=180, f1=1400), 13.20, 0.30)
    put(synth_resilin_tension_riser(dur=1.3), 13.62, 0.42)

    # --- B07 the tank fills (14.96-17.17)
    for k, at in enumerate((15.10, 15.34, 15.58, 15.84, 16.10, 16.38, 16.66, 16.94)):
        put(synth_asmr_dewdrop(rng, base_hz=float(300 + 44 * k), pan=-0.45 + 0.11 * k), at, 0.34)
    put(sweep_rise(rng, dur=1.9, f0=140, f1=900), 15.10, 0.24)

    # --- B08 the valve cracks (17.17-19.38)
    put(synth_chitin_gear_click(rng, freq_base=210.0), 17.22, 0.80)
    put(sub_drop(86, 44, 0.34), 17.22, 0.55)
    put(synth_chitin_gear_click(rng, freq_base=260.0), 17.86, 0.55)
    put(scan_sweep(1.0), 18.30, 0.40)
    put(synth_resilin_tension_riser(dur=1.2), 18.02, 0.50)

    # --- B09 the chamber mixes (19.38-21.38)
    put(synth_binaural_spoke_doppler(rng, dur=1.5), 19.44, 0.50)
    put(gurgle(rng, 1.6), 19.60, 0.44)
    put(sweep_rise(rng, dur=1.7, f0=120, f1=2600), 19.62, 0.42)

    # --- B10/B11/B12 the three pulses - 0.30 s of silence, then the hit
    for k, (at, gain, punch) in enumerate(((21.40, 1.60, 1.20),
                                           (22.98, 1.15, 0.98),
                                           (24.56, 1.00, 0.88))):
        put(muffled_pop(rng, 0.62, 900.0, punch), at, gain)
        put(sub_drop(90, 30, 0.85), at, 0.90)
        put(synth_matchcut_shimmer(rng, dur=1.1), at, 0.40 - 0.06 * k)
        if k < 2:
            put(gurgle(rng, 1.0), at + 0.55, 0.26)

    # --- B13 the cavity collapses (26.33-28.92)
    put(synth_binaural_spoke_doppler(rng, dur=1.8), 26.36, 0.55)
    put(gurgle(rng, 2.2), 26.45, 0.46)
    put(synth_resilin_tension_riser(dur=2.2), 26.55, 0.70)
    put(sweep_rise(rng, dur=2.4, f0=90, f1=2800), 26.60, 0.44)

    # --- B14 fired out (28.92-31.50)
    put(synth_macro_dive_whoosh(rng, dur=1.6, pan_dir=1.0), 28.95, 1.05)
    put(synth_400g_ballistic_launch(rng, intensity=1.0, pan=0.20), 29.02, 0.78)
    put(sub_drop(70, 26, 1.5), 29.04, 0.85)
    put(gurgle(rng, 1.4), 30.10, 0.30)

    # --- B15/B16 wet landing, then the walk (31.50-36.33)
    put(synth_tarsal_landing(rng, pan=-0.15), 31.56, 0.95)
    put(sub_drop(78, 34, 0.55), 31.56, 0.60)
    put(chord(2.2, 110.0), 31.60, 0.52)
    put(synth_matchcut_shimmer(rng, dur=1.4), 31.62, 0.40)
    for k, at in enumerate((32.40, 32.95, 33.50, 34.10, 34.70, 35.30, 35.85)):
        put(synth_tarsal_landing(rng, pan=-0.35 + 0.12 * k), at, 0.34)
    put(synth_asmr_dewdrop(rng, base_hz=520.0, pan=0.35), 35.10, 0.28)

    # --- B17/B18/B19 the two numbers and the button (36.33-45.00)
    for at, gain, freq in ((36.36, 1.00, 46.0), (39.36, 1.25, 40.0)):
        put(sub_drop(freq * 1.7, freq, 1.2), at, gain)
        put(synth_chitin_gear_click(rng, freq_base=180.0), at, 0.62)
        put(synth_matchcut_shimmer(rng, dur=1.3), at, 0.42)
    put(chord(2.2, 82.0), 39.40, 0.36)
    put(sub_drop(58, 24, 1.8), 42.35, 0.55)
    put(synth_matchcut_shimmer(rng, dur=1.8), 42.38, 0.36)
    put(chord(2.0, 110.0), 42.40, 0.34)

    # --- the cut layer: 18 cuts, whoosh peaking on the frame, sub underneath
    for k, c in enumerate(CUTS[1:-1]):
        put(synth_macro_dive_whoosh(rng, dur=0.44, pan_dir=1.0 if k % 2 else -1.0), c - 0.02, 0.58)
        put(sub_drop(96.0, 44.0, 0.50), c, 0.62)

    # --- detail layer, placed by measurement: these are the seconds the onset
    # detector found empty on this cut. Two events per weak second, quiet enough
    # to sit under the read and sharp enough to be heard on a phone.
    weak = [6, 11, 21, 23, 25, 35, 36, 38, 41, 2, 5, 21, 2, 5]
    for sec in weak:
        for k, off in enumerate((0.18, 0.62, 0.44)):
            at = sec + off + float(rng.uniform(-0.04, 0.04))
            if (k + sec) % 3 == 0:
                put(synth_chitin_gear_click(rng, freq_base=float(rng.uniform(460, 880)),
                                            pan=float(rng.uniform(-0.4, 0.4))), at, 0.42)
            elif (k + sec) % 3 == 1:
                put(synth_asmr_dewdrop(rng, base_hz=float(rng.uniform(380, 760)),
                                       pan=float(rng.uniform(-0.45, 0.45))), at, 0.36)
            else:
                put(sub_drop(float(rng.uniform(90, 120)), 52.0, 0.26), at, 0.46)

    # --- surface texture: the mix measured 3.2 % in 800-2k and 1.5 % in 2-5k,
    # which is why it read as a low rumble with words on it. Sharp ticks, 1-3 kHz,
    # panned, every ~0.45 s, following the shot they belong to.
    for k in range(112):
        at = 0.30 + k * 0.400 + float(rng.uniform(-0.09, 0.09))
        if at > 44.5:
            break
        put(synth_chitin_gear_click(rng, freq_base=float(rng.uniform(900, 2400)),
                                    pan=float(np.sin(k * 1.7) * 0.55)), at, 0.46)
        put(synth_asmr_dewdrop(rng, base_hz=float(rng.uniform(600, 1100)),
                               pan=float(-np.sin(k * 1.3) * 0.5)), at + 0.22, 0.30)

    bus *= SFX_GAIN
    mid = bus.mean(axis=1, keepdims=True)
    side = (bus - mid) * SIDE_GAIN
    out = np.empty_like(bus)
    out[:, 0] = (mid + side)[:, 0]
    out[:, 1] = (mid - side)[:, 1]
    return out


def tempo_stretch(m, factor):
    """Pitch-preserving time compression, used only if the read runs long."""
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
