"""A procedural sound bed for the 90 s Wet Leaf cut.

Not final Foley — but not a placeholder either. It is built to the three rules in
docs/SOUL_CRAFT_BIBLE.md §3.6:

  * every event gets three layers: body (impulse), texture (hiss/sizzle), air (tail);
  * one deliberate silence before the ignition, because Burtt showed that a hole
    in the track is louder than any hit;
  * the mix is measured, not guessed: -14 LUFS integrated, true peak <= -1 dBTP.

Everything is synthesised from noise and tones, so the file is reproducible and
free of library-licensing questions. The palette is chosen by *behaviour*, not by
literal sound: the jet is a kettle plus filtered noise, the chitin creak is
leather, the pump is a slowed heartbeat.

    python projects/bombardier-beetle/craft/sound_bed.py --out /tmp/wetleaf/mix.wav
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

SR = 48000
ENGINE = Path("projects/bombardier-beetle/wetleaf_engine.py")


# --------------------------------------------------------------------- helpers
def parse_plan(engine: Path) -> list[tuple[str, float, float]]:
    src = engine.read_text()
    out = []
    for m in re.finditer(r'"(S\d\d)"\s*:\s*dict\((.*?)\),\n', src, re.S):
        body = m.group(2)
        a = re.search(r"start\s*=\s*(\d+)", body)
        b = re.search(r"end\s*=\s*(\d+)", body)
        if a and b:
            out.append((m.group(1), int(a.group(1)) / 24.0, (int(b.group(1)) + 1) / 24.0))
    return out


def sos(kind, lo=None, hi=None, order=2) -> list:
    if kind == "hp":
        return signal.butter(order, lo, "highpass", fs=SR, output="sos")
    if kind == "lp":
        return signal.butter(order, hi, "lowpass", fs=SR, output="sos")
    return signal.butter(order, [lo, hi], "bandpass", fs=SR, output="sos")


def filt(x, s):
    return signal.sosfilt(s, x)


def noise(n, seed):
    return np.random.default_rng(seed).standard_normal(n)


def decay(n, tau):
    return np.exp(-np.arange(n) / (tau * SR))


def place(buf, sig, at, gain=1.0, pan=0.0):
    """Add a mono signal into a stereo buffer at time `at` (seconds)."""
    i = int(at * SR)
    if i >= buf.shape[0]:
        return
    j = min(buf.shape[0], i + len(sig))
    seg = sig[: j - i] * gain
    l = np.sqrt(0.5 * (1.0 - pan))
    r = np.sqrt(0.5 * (1.0 + pan))
    buf[i:j, 0] += seg * l * 1.414
    buf[i:j, 1] += seg * r * 1.414


def plip(freq, tau=0.055):
    n = int(tau * 6 * SR)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * freq * t * (1.0 + 0.35 * np.exp(-t / 0.01)))
    return body * decay(n, tau)


def thump(freq=62.0, tau=0.16):
    n = int(tau * 6 * SR)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * freq * (1 - 0.25 * t) * t)
    click = noise(n, 7) * decay(n, 0.004) * 0.25
    return (body + click) * decay(n, tau)


def hiss(dur, seed, lo=2500, hi=9000, tau=0.25):
    n = int(dur * SR)
    return filt(noise(n, seed), sos("bp", lo, hi)) * decay(n, tau)


def surge(dur, seed, lo=120, hi=900):
    """A swell with a slow low-pass sweep: the shape of 'something building'."""
    n = int(dur * SR)
    x = noise(n, seed)
    out = np.zeros(n)
    k = 8
    for i in range(k):
        a, b = i * n // k, (i + 1) * n // k
        cut = hi * (0.25 + 0.75 * i / (k - 1))
        out[a:b] = filt(x[a:b], sos("lp", hi=cut))
    return out * np.hanning(n) ** 0.6


# ------------------------------------------------------------------------ mix
def build(plan: list[tuple[str, float, float]], total=90.0) -> np.ndarray:
    n = int(total * SR)
    mix = np.zeros((n, 2), dtype=np.float32)
    at = {sid: (a, b) for sid, a, b in plan}

    # ---- bed: rain on leaves, two decorrelated layers plus slow movement -----
    room_l = filt(noise(n, 1), sos("bp", 180, 7000, 1)) * 0.9
    room_r = filt(noise(n, 2), sos("bp", 180, 7000, 1)) * 0.9
    slow = 0.75 + 0.25 * np.sin(2 * np.pi * 0.07 * np.arange(n) / SR)
    mix[:, 0] += room_l * slow * 0.05
    mix[:, 1] += room_r * np.roll(slow, SR // 3) * 0.05

    # ---- droplets: dense in the leaf act, sparse later -----------------------
    rng = np.random.default_rng(11)
    for _ in range(70):
        t = rng.uniform(0, 25)
        place(mix, plip(rng.uniform(900, 2600), rng.uniform(0.03, 0.09)),
              t, gain=rng.uniform(0.05, 0.20), pan=rng.uniform(-0.9, 0.9))

    # ---- S01/S02: chitin creak as he loads ----------------------------------
    if "S02" in at:
        a, b = at["S02"]
        for i in range(9):
            t = a + 0.18 * i + rng.uniform(-0.03, 0.03)
            creak = filt(noise(int(0.09 * SR), 40 + i), sos("bp", 320, 1400)) * decay(int(0.09 * SR), 0.02)
            place(mix, creak, t, gain=0.22, pan=rng.uniform(-0.3, 0.3))
        place(mix, thump(90, 0.20), a + (b - a) * 0.75, gain=0.30)

    # ---- gut: a wet chamber, pressure rising ---------------------------------
    for sid, freq in (("S03", 150), ("S04", 120)):
        if sid in at:
            a, b = at[sid]
            dur = b - a
            g = filt(noise(int(dur * SR), 50), sos("bp", 180, 700)) * 0.5
            g *= (0.4 + 0.6 * np.hanning(int(dur * SR)))
            place(mix, g, a, gain=0.16)
            place(mix, thump(freq, 0.3), a + dur * 0.4, gain=0.22)

    # ---- cutaway: pump throb on a grid, valve ticks ---------------------------
    grid = None
    if "S05" in at:
        a0 = at["S05"][0]
        grid = a0
        for sid in ("S05", "S06", "S07", "S08", "S09"):
            if sid not in at:
                continue
            a, b = at[sid]
            t = a
            beat = 0.62
            while t < b - 0.1:
                place(mix, thump(48, 0.12), t, gain=0.13)
                t += beat
            # valve ticks: the clock of the sequence
            t = a + 0.2
            while t < b - 0.05:
                place(mix, hiss(0.035, int(t * 10), 1800, 6000, 0.008), t, gain=0.10)
                t += beat / 2

    # ---- the hole before ignition -------------------------------------------
    silence_at = None
    if "S08" in at:
        a, b = at["S08"]
        silence_at = (a - 0.5, a)
        # duck everything already placed inside the hole
        i, j = int(silence_at[0] * SR), int(silence_at[1] * SR)
        mix[i:j] *= 0.02
        # ignition: transient + noise body + sub, cut on the frame
        place(mix, thump(38, 0.5), a, gain=0.85)
        place(mix, hiss(0.9, 88, 600, 9000, 0.22), a, gain=0.50)
        place(mix, surge(0.7, 89, 200, 4000), a, gain=0.30)

    # ---- jet: kettle + filtered noise, doppler-ish as it crosses ------------
    if "S10" in at:
        a, b = at["S10"]
        dur = b - a
        m = int(dur * SR)
        t = np.arange(m) / SR
        body = filt(noise(m, 21), sos("bp", 700, 5200))
        sweep = 1.0 + 0.25 * np.sin(2 * np.pi * 0.8 * t)
        place(mix, body * sweep, a, gain=0.34)
        place(mix, thump(44, 0.3), a, gain=0.25)

    # ---- lab / cards: dry room, paper ---------------------------------------
    for sid in ("S12", "S13", "S18", "S19", "S23"):
        if sid in at:
            a, b = at[sid]
            place(mix, filt(noise(int((b - a) * SR), 31), sos("hp", 900)) * 0.15, a, gain=0.5)
            place(mix, hiss(0.18, 33, 2500, 8000, 0.06), a + 0.12, gain=0.10, pan=0.3)

    # ---- a low bed that only enters for the thesis --------------------------
    if "S19" in at:
        a, b = at["S19"]
        m = int((b - a) * SR)
        pad = (np.sin(2 * np.pi * 55 * np.arange(m) / SR)
               + 0.5 * np.sin(2 * np.pi * 82.5 * np.arange(m) / SR))
        pad *= np.hanning(m) * 0.10
        place(mix, pad, a, gain=1.0)

    return mix


# -------------------------------------------------------------------- loudness
def k_weight(x: np.ndarray) -> np.ndarray:
    """BS.1770 pre-filter: a high-shelf at 1.5 kHz plus a 38 Hz high-pass."""
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], \
             [1.0, -1.69065929318241, 0.73248077421585]
    b2, a2 = [1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621]
    return signal.lfilter(b2, a2, signal.lfilter(b1, a1, x))


def lufs(x: np.ndarray) -> float:
    """Integrated loudness, gated as BS.1770 defines it (approximation)."""
    mono = x.mean(axis=1) if x.ndim > 1 else x
    y = k_weight(mono)
    block, hop = int(0.4 * SR), int(0.1 * SR)
    vals = []
    for i in range(0, len(y) - block, hop):
        ms = np.mean(y[i:i + block] ** 2)
        vals.append(-0.691 + 10 * np.log10(max(ms, 1e-12)))
    vals = np.array(vals)
    above_abs = vals[vals > -70]
    if not len(above_abs):
        return -70.0
    rel = above_abs.mean() - 10
    gated = above_abs[above_abs > rel]
    return float(-0.691 + 10 * np.log10(np.mean(10 ** ((gated + 0.691) / 10))))


def true_peak(x: np.ndarray) -> float:
    up = signal.resample_poly(x, 4, 1, axis=0)
    return float(20 * np.log10(np.max(np.abs(up)) + 1e-12))


def normalise(mix: np.ndarray, target=-14.0, ceiling=-1.2, passes=4) -> np.ndarray:
    """Peak-normalise, then ride the gain to the loudness target, then limit.

    Doing it in this order matters: a raw sum of thirty overlaps can peak 20 dB
    above its own loudness, so a naive 'multiply by the LUFS ratio' either blows
    up or comes back quiet. Peak first, loudness second, limiter last.
    """
    mix = mix / (np.max(np.abs(mix)) + 1e-9) * 0.85
    for _ in range(passes):
        cur = lufs(mix)
        mix = mix * 10 ** ((target - cur) / 20.0)
        mix = np.tanh(mix * 1.15) / 1.15          # soft knee, never a hard clip
        tp = true_peak(mix)
        if tp > ceiling:
            mix *= 10 ** ((ceiling - tp) / 20.0)
    return np.clip(mix, -1.0, 1.0)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/wetleaf/mix.wav")
    ap.add_argument("--engine", default=str(ENGINE))
    ap.add_argument("--target", type=float, default=-14.0)
    a = ap.parse_args()

    plan = parse_plan(Path(a.engine))
    if not plan:
        raise SystemExit("could not read the shot plan")
    total = plan[-1][2]
    mix = build(plan, total)
    mix = normalise(mix, a.target)

    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    sf.write(a.out, np.clip(mix, -1, 1), SR, subtype="PCM_24")

    print(f"shots {len(plan)}  length {total:.2f} s")
    print(f"integrated {lufs(mix):+.1f} LUFS   true peak {true_peak(mix):+.1f} dBTP")
    # the longest gap in the track: the burden of proof for the silence rule
    env = np.abs(mix).mean(axis=1)
    win = int(0.05 * SR)
    blocks = np.array([env[i:i + win].mean() for i in range(0, len(env) - win, win)])
    quiet = blocks < blocks.mean() * 0.06
    longest = run = 0
    for q in quiet:
        run = run + 1 if q else 0
        longest = max(longest, run)
    print(f"longest quiet run {longest * 0.05:.2f} s")
    print(f"-> {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
