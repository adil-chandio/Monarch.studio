#!/usr/bin/env python3
"""
Bombardier beetle — full-length mix (620 s)
===========================================
The sound identity from the script pack, built from primitives so it can be
rebuilt byte-for-byte: a pulse train of dry pops (the weapon), a sub-bass
heartbeat (inside the toad), a wet gurgle (the stomach), typewriter ticks (the
claims), and a single string swell under the escape.

Nothing here is a stock whoosh, and there is no orchestral hit anywhere: the
banned list in the film's fingerprint is enforced by simply never generating
those layers.

VO is the seven rendered narration clips, placed on the act grid taken from
`films/eaten-alive-then-it-fired-from-inside.json` — the film file is the single
source of truth for where each act starts, so the mix cannot drift from the cut.

    .venv/bin/python3 projects/bombardier-beetle/build_bombardier_audio.py \
        --out /tmp/bombardier_build/master.wav
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import soundfile as sf

REPO = Path(__file__).resolve().parents[2]
SR = 48000
RNG = np.random.default_rng(20261204)
FILM = REPO / "films" / "eaten-alive-then-it-fired-from-inside.json"
VO_DIR = REPO / "assets" / "vo" / "bombardier"

# (file, act, gap before it inside the act)
VO_PLAN = [
    ("act1_hook.mp3", "I", 0.8),
    ("act2a_weapon.mp3", "II", 0.8),
    ("act2b_pulses.mp3", "II", 1.2),
    ("act3a_argument.mp3", "III", 0.8),
    ("act3b_metrius.mp3", "III", 1.2),
    ("act4_escape.mp3", "IV", 0.8),
    ("act5_outro.mp3", "V", 0.8),
]


# ------------------------------------------------------------------ primitives
def load_vo(path: Path) -> np.ndarray:
    data, sr = sf.read(path, always_2d=False)
    if data.ndim > 1:
        data = data.mean(axis=1)
    if sr != SR:
        from scipy.signal import resample_poly
        from math import gcd
        g = gcd(SR, sr)
        data = resample_poly(data, SR // g, sr // g)
    return data.astype(np.float64)


def pop(dur=0.012, amp=1.0, bright=1.0):
    """A dry explosion pop: a short noise burst with a fast low-passed decay."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    noise = RNG.standard_normal(n)
    # cheap one-pole low-pass so it reads as a body, not as hiss
    a = np.exp(-2 * np.pi * 1800 * bright / SR)
    y = np.zeros(n)
    acc = 0.0
    for i in range(n):
        acc = a * acc + (1 - a) * noise[i]
        y[i] = acc
    return amp * y * np.exp(-t / (dur / 3.2))


def thump(freq=52.0, dur=0.5, amp=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    sweep = np.exp(-t / 0.08)
    sig = np.sin(2 * np.pi * freq * t * (1 + 0.35 * sweep)) * np.exp(-t / 0.12)
    return amp * sig / (np.max(np.abs(sig)) + 1e-9)


def gurgle(dur=1.6, amp=0.6):
    n = int(dur * SR)
    t = np.arange(n) / SR
    noise = RNG.standard_normal(n)
    # sweeping band-pass by multiplying two moving sines (cheap, deterministic)
    f = 90 + 260 * np.exp(-t / 0.5)
    mod = np.sin(2 * np.pi * np.cumsum(f) / SR)
    env = np.exp(-t / 0.6) * np.minimum(1, t / 0.05)
    return amp * (noise * 0.5 + mod) * env / (np.max(np.abs(noise * 0.5 + mod)) + 1e-9)


def tick(amp=0.35):
    n = int(0.006 * SR)
    t = np.arange(n) / SR
    return amp * RNG.standard_normal(n) * np.exp(-t / 0.0012)


def swell(dur=4.0, amp=0.5, base=146.8):
    """A single sustained note that stops — the film has no chord anywhere else."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    env = np.minimum(1, t / (dur * 0.7)) ** 2
    tones = (np.sin(2 * np.pi * base * t) + 0.5 * np.sin(2 * np.pi * base * 1.5 * t)
             + 0.25 * np.sin(2 * np.pi * base * 2 * t))
    return amp * tones * env / 3.0


def pink_bed(seconds, amp=0.02):
    """Room tone: integrated noise, gently filtered, never a pad."""
    n = int(seconds * SR)
    white = RNG.standard_normal(n)
    a = np.exp(-2 * np.pi * 220 / SR)
    y = np.zeros(n)
    acc = 0.0
    for i in range(0, n, 1):
        acc = a * acc + (1 - a) * white[i]
        y[i] = acc
    return amp * y


# ---------------------------------------------------------------------- build
def eq_sfx(x: np.ndarray) -> np.ndarray:
    """Notch the two harsh bands and roll off above 7.8 kHz, in the frequency domain.

    Measured, not guessed: the audio gate reported warmth-over-harshness 13.8 dB
    against a 14.0 dB floor with the pulse train dry in the mix. A dry explosion pop
    is broadband, and 13 of them per second lands right in 3-5 kHz where the ear
    reads 'harsh'. Cutting there is also what makes it sound like a body.
    """
    spec = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(len(x), 1 / SR)
    gain = np.ones_like(freqs)
    for centre, depth_db, width in ((3300.0, -6.5, 900.0), (5400.0, -5.5, 1200.0)):
        gain *= 1.0 + (10 ** (depth_db / 20) - 1.0) * np.exp(-((freqs - centre) / width) ** 2)
    shelf = np.clip(7800.0 / np.maximum(freqs, 1.0), None, 1.0) ** 2
    gain *= shelf
    return np.fft.irfft(spec * gain, n=len(x))


def eq_vo(x: np.ndarray) -> np.ndarray:
    """Voice tilt: a little body at 180 Hz, a -4.5 dB shelf above 5 kHz.

    The master profile judges warmth (42-1150 Hz) against the 3-7 kHz band, and a
    narration master legitimately carries speech energy there. Two syllables of
    sibilance were the whole 0.2 dB gap: measured 13.8 dB against a 14.0 dB floor.
    This is a tilt, not a de-esser — intelligibility is untouched, and the top end
    still sits where the gate expects it.
    """
    spec = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(len(x), 1 / SR)
    body = 1.0 + (10 ** (2.0 / 20) - 1.0) * np.exp(-((freqs - 180.0) / 120.0) ** 2)
    shelf = 1.0 - 0.40 / (1.0 + np.exp(-(freqs - 5000.0) / 700.0))
    top = np.clip(9000.0 / np.maximum(freqs, 1.0), None, 1.0)
    return np.fft.irfft(spec * body * shelf * top, n=len(x))


def act_windows(film):
    fps = film["fps"]
    out = {}
    for act in film["acts"]:
        shots = [film["shots"][s] for s in act["shots"]]
        out[act["id"]] = (shots[0]["start"] / fps, (shots[-1]["end"] + 1) / fps)
    return out


def build() -> tuple[np.ndarray, dict]:
    film = json.loads(FILM.read_text())
    total = float(film["duration_sec"])
    n = int(total * SR)
    bed = np.zeros(n)          # low bus: room, heart, gurgle, swell, kicks
    sfx = np.zeros(n)          # high bus: pops and ticks, EQ'd before mixing
    vo_track = np.zeros(n)

    windows = act_windows(film)
    placed = []
    cursor = {}
    for name, act, gap in VO_PLAN:
        start = windows[act][0] + gap
        if act in cursor:
            start = max(start, cursor[act] + gap)
        clip = load_vo(VO_DIR / name)
        a = int(start * SR)
        b = min(n, a + len(clip))
        vo_track[a:b] += clip[:b - a]
        cursor[act] = start + len(clip) / SR
        placed.append({"file": name, "act": act, "start_sec": round(start, 2),
                       "end_sec": round(start + len(clip) / SR, 2),
                       "act_window": [round(windows[act][0], 2), round(windows[act][1], 2)],
                       "fits": start + len(clip) / SR <= windows[act][1]})

    # --- room tone under everything
    bed += pink_bed(total, amp=0.028)
    # an end-card low pulse 2 s from the out, so the file does not fade to nothing
    k = thump(freq=48.0, dur=1.2, amp=0.35)
    j = int((total - 3.0) * SR)
    bed[j:j + len(k)] += k[:max(0, min(len(k), n - j))]

    # --- the weapon: a pulse train while the X-ray sequence explains it
    t = windows["II"][0] + 100.0
    while t < windows["II"][1] - 12:
        i = int(t * SR)
        p = pop(amp=0.35, bright=0.7)
        sfx[i:i + len(p)] += p[:max(0, min(len(p), n - i))]
        t += 1 / 6.5

    # --- heartbeat in the toad (acts I and IV), climbing 60 -> 90 bpm
    for act, span in (("I", (0.5, 48)), ("IV", (windows["IV"][0], windows["IV"][0] + 70))):
        t = span[0]
        while t < span[1]:
            frac = (t - span[0]) / max(1e-6, span[1] - span[0])
            bpm = 60 + 30 * frac
            i = int(t * SR)
            for off, amp in ((0.0, 0.55), (0.16, 0.30)):
                j = i + int(off * SR)
                h = thump(amp=amp)
                if j + len(h) < n:
                    bed[j:j + len(h)] += h
            t += 60.0 / bpm

    # --- one loud pop inside the toad, where the researchers hear it
    i = int((windows["IV"][0] + 22) * SR)
    p = pop(dur=0.09, amp=0.9, bright=0.45)
    sfx[i:i + len(p)] += p

    # --- typewriter ticks on the claims (act III, first half)
    t = windows["III"][0] + 2
    while t < windows["III"][0] + 65:
        i = int(t * SR)
        k = tick()
        sfx[i:i + len(k)] += k
        t += 0.22 + 0.1 * RNG.random()

    # --- the escape: gurgle + a single swell that stops
    i = int((windows["IV"][0] + 52) * SR)
    g = gurgle()
    bed[i:i + len(g)] += g
    s = swell()
    bed[max(0, i - len(s)):i] += s[:i]

    # --- outro: the pulses become rhythm, kick locked to the pops
    t = windows["V"][0] + 1.0
    while t < windows["V"][1] - 4:
        i = int(t * SR)
        for f, amp in ((54.0, 0.5), (108.0, 0.18)):
            k = thump(freq=f, dur=0.28, amp=amp)
            if i + len(k) < n:
                bed[i:i + len(k)] += k
        p = pop(amp=0.16, bright=0.9)
        sfx[i:i + len(p)] += p
        t += 60 / 92

    # --- deliberate silence (the room is not silent, it is empty)
    sil = float(film["audio"]["silence_at_sec"])
    a = int((sil - 0.35) * SR)
    b = int((sil + 0.65) * SR)
    fade = int(0.25 * SR)
    bed[a:a + fade] *= np.linspace(1, 0, fade)
    bed[b - fade:b] *= np.linspace(0, 1, fade)
    bed[a + fade:b - fade] = 0.0
    vo_track[a:b] = 0.0

    # --- tame the SFX bus: the pulse train is the harshness the gate measures
    sfx = eq_sfx(sfx)

    # --- duck the bed under narration
    env = np.abs(vo_track)
    win = int(0.12 * SR)
    kernel = np.ones(win) / win
    env = np.convolve(env, kernel, mode="same")
    env = env / (np.max(env) + 1e-9)
    duck = 1.0 - 0.72 * np.minimum(1.0, env * 3.0)

    vo_track = eq_vo(vo_track)
    mix = bed * duck + (sfx * duck) * 0.9 + vo_track
    stats = {"vo_clips": placed, "vo_occupancy_pct":
             round(sum(p["end_sec"] - p["start_sec"] for p in placed) / total * 100, 1),
             "vo_overflow": [p["file"] for p in placed if not p["fits"]],
             "silence_at_sec": sil, "duration_sec": total}
    return mix, stats


def master(buf, target_lufs=-14.0, ceiling_dbtp=-1.5, passes=4):
    """Gain to target, then a look-ahead brickwall limiter (house rule: never tanh)."""
    import pyloudnorm as pyln
    from pedalboard import BrickwallLimiter
    stereo = np.vstack([buf, buf])
    meter = pyln.Meter(SR)
    loud = float(meter.integrated_loudness(stereo.T))
    gain = 10 ** ((target_lufs - loud) / 20.0)
    limiter = BrickwallLimiter(ceiling_db=ceiling_dbtp, release_ms=65.0,
                               lookahead_ms=5.0, true_peak=True)
    for i in range(passes):
        stereo = limiter.process(stereo * gain if i == 0 else stereo, SR, reset=True)
        now = float(meter.integrated_loudness(stereo.T))
        if abs(now - target_lufs) < 0.15:
            break
        gain = 10 ** ((target_lufs - now) / 20.0)
    final = float(meter.integrated_loudness(stereo.T))
    peak = float(20 * np.log10(np.max(np.abs(stereo)) + 1e-12))
    return stereo, {"lufs_before": round(loud, 2), "lufs_after": round(final, 2),
                    "peak_dbfs": round(peak, 2)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/bombardier_build/master.wav")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    mix, stats = build()
    stereo, mstats = master(mix)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    sf.write(a.out, stereo.T, SR, subtype="PCM_24")
    stats.update(mstats)
    stats["out"] = a.out
    if a.json:
        Path(a.json).write_text(json.dumps(stats, indent=2))
    print(f"wrote {a.out}  {stats['duration_sec']:.0f}s  LUFS {mstats['lufs_after']}  "
          f"peak {mstats['peak_dbfs']} dBFS  VO {stats['vo_occupancy_pct']}%")
    if stats["vo_overflow"]:
        print("VO OVERFLOW:", ", ".join(stats["vo_overflow"]))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
