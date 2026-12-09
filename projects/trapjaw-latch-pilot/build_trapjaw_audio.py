#!/usr/bin/env python3
"""
Trap-jaw pilot audio — the episode's sound identity, synthesised deterministically
================================================================================
Season 'small-machines' keeps one ear: rosewood marimba, walnut ratchet, silk, room.
Episode 2 adds a dry bamboo clack for the release and a 41 Hz chamber thump for the
loading. Nothing here is a stock whoosh; every layer is generated from primitives so
the file can be rebuilt byte-for-byte from the script.

  .venv/bin/python3 projects/trapjaw-latch-pilot/build_trapjaw_audio.py \
      --seconds 12 --out /tmp/trapjaw_build/trapjaw_master.wav
"""
from __future__ import annotations

import argparse
import numpy as np
import soundfile as sf

SR = 48000
RNG = np.random.default_rng(20261204)


def env(n, attack=0.002, decay=0.25, sr=SR):
    a = max(1, int(attack * sr))
    d = max(1, int(decay * sr))
    e = np.concatenate([np.linspace(0, 1, a), np.exp(-np.linspace(0, 6, d))])
    if len(e) < n:
        e = np.concatenate([e, np.zeros(n - len(e))])
    return e[:n]


def marimba(freq, dur=1.2, amp=0.5):
    """Rosewood bar: fundamental + the 4th and 10th partials that make it woody."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    sig = np.zeros(n)
    for ratio, gain, dec in ((1.0, 1.0, 0.55), (4.0, 0.22, 0.18), (10.0, 0.08, 0.09)):
        sig += gain * np.sin(2 * np.pi * freq * ratio * t) * np.exp(-t / dec)
    sig *= np.minimum(1.0, np.linspace(0, 60, n))     # 0.8 ms click-free attack
    return amp * sig / (np.max(np.abs(sig)) + 1e-9)


def band_noise(dur, lo, hi, amp=1.0):
    n = int(dur * SR)
    x = RNG.standard_normal(n)
    spec = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(n, 1 / SR)
    spec[(freqs < lo) | (freqs > hi)] = 0
    y = np.fft.irfft(spec, n)
    return amp * y / (np.max(np.abs(y)) + 1e-9)


def ratchet_click(amp=0.22):
    """Walnut ratchet: a band-limited tick with almost no tail."""
    dur = 0.045
    n = int(dur * SR)
    body = band_noise(dur, 1800, 4200)
    tick = np.sin(2 * np.pi * 2600 * np.arange(n) / SR) * np.exp(-np.linspace(0, 9, n))
    click = 0.75 * body * np.exp(-np.linspace(0, 12, n)) + 0.25 * tick
    return amp * click / (np.max(np.abs(click)) + 1e-9)


def bamboo_clack(amp=0.9):
    """The release: dry, wooden, one transient, no whoosh."""
    dur = 0.30
    n = int(dur * SR)
    click = band_noise(dur, 900, 7000) * np.exp(-np.linspace(0, 26, n))
    body = np.sin(2 * np.pi * 780 * np.arange(n) / SR) * np.exp(-np.linspace(0, 16, n))
    air = band_noise(dur, 200, 900) * np.exp(-np.linspace(0, 8, n)) * 0.25
    sig = click + 0.6 * body + air
    return amp * sig / (np.max(np.abs(sig)) + 1e-9)


def chamber_thump(amp=0.45, freq=41.0, dur=0.9):
    n = int(dur * SR)
    t = np.arange(n) / SR
    sig = (np.sin(2 * np.pi * freq * t) * np.exp(-t / 0.28)
           + 0.35 * np.sin(2 * np.pi * freq * 2.02 * t) * np.exp(-t / 0.12))
    return amp * sig / (np.max(np.abs(sig)) + 1e-9)


def room_tone(seconds, amp=0.05):
    """Silk breath + room: pink-ish noise, gently stereo-decorrelated."""
    n = int(seconds * SR)
    base = band_noise(seconds, 60, 2600)
    lfo = 1.0 + 0.15 * np.sin(2 * np.pi * 0.17 * np.arange(n) / SR)
    return amp * base * lfo, amp * np.roll(base, 733) * lfo


def add(buf, sig, at_sec, gain=1.0, pan=0.0):
    i = int(at_sec * SR)
    if i >= buf.shape[1]:
        return
    j = min(buf.shape[1], i + len(sig))
    seg = sig[: j - i] * gain
    buf[0, i:j] += seg * (1.0 - max(0.0, pan))
    buf[1, i:j] += seg * (1.0 + min(0.0, pan))


def build(seconds=12.0, silence=(7.55, 8.05)):
    n = int(seconds * SR)
    buf = np.zeros((2, n))
    room_l, room_r = room_tone(seconds)
    buf[0] += room_l
    buf[1] += room_r

    # 1. the loading: ratchet clicks tightening in rhythm, 0.0 -> 4.0 s
    t = 0.15
    gap = 0.42
    while t < 3.9:
        add(buf, ratchet_click(0.16 + 0.06 * (t / 4.0)), t, 1.0, pan=0.18 if int(t * 3) % 2 else -0.18)
        gap = max(0.12, gap * 0.86)          # the wind-up accelerates
        t += gap

    # 2. chamber pressure under the loading
    for at in (0.6, 2.1, 3.4):
        add(buf, chamber_thump(0.30), at, 1.0)

    # 3. marimba motif (series ear), D dorian
    for at, f, a in ((0.30, 146.83, 0.34), (4.60, 174.61, 0.30), (10.10, 130.81, 0.26)):
        add(buf, marimba(f, 1.4, a), at, 1.0, pan=-0.12 if at < 5 else 0.12)

    # 4. the release: bamboo clack, then the delayed jaw settle
    add(buf, bamboo_clack(0.95), 8.10, 1.0)
    add(buf, bamboo_clack(0.22), 8.34, 1.0, pan=0.3)

    # 5. deliberate silence: kill everything (the plan's silence_at_sec)
    a, b = int(silence[0] * SR), int(silence[1] * SR)
    fade = int(0.02 * SR)
    for ch in range(2):
        buf[ch, a:b] = 0.0
        buf[ch, max(0, a - fade):a] *= np.linspace(1, 0, min(fade, a))
    return buf


def master(buf, target_lufs=-14.0, ceiling_dbtp=-1.5, passes=4):
    """Gain to target, then a look-ahead brickwall limiter — never a tanh squash.

    The first version wrapped the whole mix in tanh to catch the clack transient; that
    compressed the entire bed and measured -20.9 LUFS instead of -14 because the soft
    knee was acting on every sample. A look-ahead limiter touches only the peaks.
    `pedalboard.BrickwallLimiter` (not `Limiter`) is the house rule: `Limiter` adds
    automatic makeup gain and blows past the target.
    """
    import pyloudnorm as pyln
    from pedalboard import BrickwallLimiter
    meter = pyln.Meter(SR)
    loud = float(meter.integrated_loudness(buf.T))
    gain = 10 ** ((target_lufs - loud) / 20.0)
    limiter = BrickwallLimiter(ceiling_db=ceiling_dbtp, release_ms=65.0,
                               lookahead_ms=5.0, true_peak=True)
    for _ in range(passes):
        buf = limiter.process(buf * gain if _ == 0 else buf, SR, reset=True)
        now = float(meter.integrated_loudness(buf.T))
        if abs(now - target_lufs) < 0.15:
            break
        gain = 10 ** ((target_lufs - now) / 20.0)
    final = float(meter.integrated_loudness(buf.T))
    peak = float(20 * np.log10(np.max(np.abs(buf)) + 1e-12))
    return buf, {"lufs_before": round(loud, 2), "lufs_after": round(final, 2),
                 "peak_dbfs": round(peak, 2), "ceiling_dbtp": ceiling_dbtp}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=12.0)
    ap.add_argument("--out", default="/tmp/trapjaw_build/trapjaw_master.wav")
    args = ap.parse_args()
    buf = build(args.seconds)
    buf, stats = master(buf)
    sf.write(args.out, buf.T, SR, subtype="PCM_24")
    print(f"wrote {args.out}  {args.seconds}s  {stats}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
