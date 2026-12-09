"""INJECTOR — 20 second sound design, authored from the same SHOT table as the picture.

Rules this follows, and the failures it avoids:
  * every cut lands on a sound event (the cut list is read out of engine.py, not retyped)
  * >= 3 discrete events per second on average -> Planthopper measured 4.57, Wet Leaf 0.93
  * no continuous hiss bed. The quiet layer is a filtered room tone at -38 dBFS that is
    gated by shot, plus a 13 Hz pulse train only where the picture has pulses.
  * low end is carried by the mechanism (40-90 Hz thumps), mid by metal, top by water/air.

    .venv/bin/python3 projects/injector-20s/make_audio.py
"""
from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 48000
ROOT = Path(__file__).resolve().parent
ENGINE = ROOT / "engine.py"
OUT = ROOT / "audio"
rng = np.random.default_rng(7)


def shots():
    """Read the cut list out of engine.py so picture and sound cannot drift apart."""
    src = ENGINE.read_text()
    block = re.search(r"^SHOTS = \[(.*?)^\]", src, re.S | re.M)
    body = "[" + block.group(1) + "]"
    ns: dict = {}
    exec(body, {"__builtins__": {}}, ns)  # noqa: S102 - our own literal table
    return ns["body"] if "body" in ns else ns["__result"]


def cut_list():
    src = ENGINE.read_text()
    starts = [int(m) for m in re.findall(r"start=(\d+)", src)]
    ends = [int(m) for m in re.findall(r"end=(\d+)", src)]
    ids = re.findall(r'id="(S\d\d)"', src)
    sets = re.findall(r'set="(\w+)"', src)
    ats = [int(m) for m in re.findall(r"at=(\d+)", src)]
    return [dict(id=i, start=s, end=e, set=st, at=a)
            for i, s, e, st, a in zip(ids, starts, ends, sets, ats)]


CUTS = cut_list()
N = int(SR * 20.0)
FPS = 24


def t_axis():
    return np.arange(N) / SR


def seconds(frame: int) -> float:
    return frame / FPS


def silence():
    return np.zeros((2, N))


def place(buf, sig, at_sec, gain=1.0, pan=0.0):
    i = int(at_sec * SR)
    if i >= N:
        return
    m = min(len(sig), N - i)
    l = math.sqrt(0.5 * (1.0 - pan))
    r = math.sqrt(0.5 * (1.0 + pan))
    buf[0, i:i + m] += sig[:m] * gain * l * 1.414
    buf[1, i:i + m] += sig[:m] * gain * r * 1.414


def mix(*parts):
    """Sum signals of different lengths (no broadcast errors, no silent truncation)."""
    n = max(len(p) for p in parts)
    out = np.zeros(n)
    for p in parts:
        out[:len(p)] += p
    return out


def env(n, attack=0.002, decay=0.15, curve=3.0):
    a = max(1, int(attack * SR))
    d = max(1, n - a)
    e = np.concatenate([np.linspace(0, 1, a), np.exp(-np.linspace(0, curve, d))])
    return e[:n]


def noise(n):
    return rng.standard_normal(n)


def band(x, lo, hi, order=3):
    ny = SR / 2
    b, a = signal.butter(order, [max(lo, 20) / ny, min(hi, ny * 0.98) / ny], btype="band")
    return signal.lfilter(b, a, x)


def lowpass(x, f, order=2):
    b, a = signal.butter(order, min(f, SR / 2 * 0.98) / (SR / 2), btype="low")
    return signal.lfilter(b, a, x)


def sweep_sine(n, f0, f1, curve=2.0):
    tt = np.linspace(0, 1, n) ** curve
    f = f0 + (f1 - f0) * tt
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


# ------------------------------------------------------------------ elements


def hinge_creak(dur=1.5):
    n = int(dur * SR)
    x = band(noise(n), 260, 1400)
    am = 0.5 + 0.5 * np.sin(2 * np.pi * 11 * np.arange(n) / SR)
    sw = np.linspace(0.6, 1.0, n)
    return x * am * sw * env(n, 0.05, dur, 2.0)


def metal_tick(f=1800, dur=0.06):
    n = int(dur * SR)
    return (np.sin(2 * np.pi * f * np.arange(n) / SR) * 0.7 +
            noise(n) * 0.35) * env(n, 0.0005, dur, 6.0)


def thump(f=62, dur=0.30):
    n = int(dur * SR)
    return sweep_sine(n, f * 1.6, f, 3.0) * env(n, 0.004, dur, 5.0)


def ratchet_click():
    return mix(metal_tick(2400, 0.05) * 0.8, thump(150, 0.09) * 0.35)


def glug(f0=520, f1=180, dur=0.16):
    n = int(dur * SR)
    return sweep_sine(n, f0, f1, 1.4) * env(n, 0.004, dur, 4.0)


def trickle(dur=1.0):
    n = int(dur * SR)
    x = band(noise(n), 900, 4200)
    am = 0.35 + 0.65 * np.abs(np.sin(2 * np.pi * 17 * np.arange(n) / SR))
    return x * am * env(n, 0.05, dur, 1.5)


def whoomp(dur=0.55):
    n = int(dur * SR)
    body = sweep_sine(n, 90, 42, 2.5) * 1.0
    air = band(noise(n), 200, 2200) * 0.55
    return (body + air) * env(n, 0.01, dur, 3.5)


def crackle(count=26, dur=0.9):
    n = int(dur * SR)
    out = np.zeros(n)
    for _ in range(count):
        i = rng.integers(0, n - 400)
        seg = noise(400) * env(400, 0.0002, 0.008, 5.0)
        out[i:i + 400] += seg * rng.uniform(0.3, 1.0)
    return band(out, 1200, 8000) * env(n, 0.02, dur, 1.0)


def pulse(f=880, dur=0.10):
    n = int(dur * SR)
    tone = np.sin(2 * np.pi * f * np.arange(n) / SR) * 0.7
    tick = noise(n) * 0.2
    return (tone + tick) * env(n, 0.0008, dur, 5.5)


def splash_hit():
    n = int(0.9 * SR)
    x = band(noise(n), 400, 9000) * env(n, 0.001, 0.9, 4.5)
    return mix(x * 0.9, thump(48, 0.5) * 0.7)


def water_plop(f0=700, f1=240, dur=0.22):
    n = int(dur * SR)
    return sweep_sine(n, f0, f1, 1.2) * env(n, 0.003, dur, 4.0)


def swell(dur=0.6, lo=200, hi=1200):
    n = int(dur * SR)
    x = band(noise(n), lo, hi)
    e = np.sin(np.linspace(0, np.pi, n)) ** 2
    return x * e


def bell(f=1320, dur=1.6):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    x = (np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(2 * np.pi * f * 2.01 * tt) +
         0.25 * np.sin(2 * np.pi * f * 3.02 * tt))
    return x * env(n, 0.002, dur, 4.0)


def pulse_train(dur, rate=13.0, f=880, gain=1.0):
    """The film's title element: thirteen pulses a second, everywhere they exist."""
    out = np.zeros(int(dur * SR))
    k = 0
    while True:
        at = k / rate
        if at >= dur:
            break
        p = pulse(f * (1.0 + 0.06 * math.sin(k)), 0.10)
        i = int(at * SR)
        m = min(len(p), len(out) - i)
        out[i:i + m] += p[:m] * gain
        k += 1
    return out


def reverb(x, decay=0.55, mix=0.22):
    n_ir = int(decay * SR)
    ir = rng.standard_normal(n_ir) * np.exp(-np.linspace(0, 6, n_ir))
    ir = lowpass(ir, 5200)
    ir /= np.sqrt(np.sum(ir ** 2))
    wet = np.stack([signal.fftconvolve(x[0], ir)[:N], signal.fftconvolve(x[1], ir)[:N]])
    return x * (1 - mix) + wet * mix * 2.2


# --------------------------------------------------------------------- score


def build():
    buf = silence()

    # ---- cut hits: every boundary gets a body, so a cut is heard, not just seen
    for sh in CUTS:
        at = seconds(sh["start"])
        if sh["id"] == "S01":
            place(buf, thump(46, 0.55), at, 0.80)
        else:
            place(buf, thump(52, 0.38), at, 0.62)
            place(buf, metal_tick(3100, 0.05), at, 0.20, pan=0.2)

    # ---- S01 jaws: hinge creak, two ticks, membrane bloom
    s = next(x for x in CUTS if x["id"] == "S01")
    place(buf, hinge_creak(1.4), seconds(s["start"]) + 0.10, 0.34, pan=-0.2)
    place(buf, metal_tick(2100, 0.07), seconds(s["start"]) + 0.06, 0.30, pan=-0.3)
    place(buf, metal_tick(1650, 0.07), seconds(s["at"]) / FPS, 0.34, pan=0.25)
    place(buf, swell(0.5, 300, 2600), seconds(s["at"]) / FPS, 0.22)

    # ---- S02 valve: 24 ratchet teeth over the turn, 10/s
    s = next(x for x in CUTS if x["id"] == "S02")
    t0, t1 = seconds(s["start"]), seconds(s["end"])
    teeth = 24
    for i in range(teeth):
        at = t0 + 0.10 + (t1 - t0 - 0.25) * (i / (teeth - 1)) ** 1.15
        place(buf, ratchet_click(), at, 0.30 - 0.10 * (i / teeth), pan=-0.35 + 0.7 * (i / teeth))

    # ---- S03 fluid: glugs as the level drops, a trickle under it
    s = next(x for x in CUTS if x["id"] == "S03")
    t0, t1 = seconds(s["start"]), seconds(s["end"])
    for i in range(9):
        at = t0 + 0.15 + (t1 - t0 - 0.4) * (i / 8.0) ** 0.9
        place(buf, glug(620 - i * 28, 200 - i * 12, 0.18), at, 0.30, pan=0.2 * math.sin(i))
    place(buf, trickle(t1 - t0 - 0.3), t0 + 0.2, 0.055, pan=0.0)
    place(buf, metal_tick(2600, 0.09), t1 - 0.25, 0.18)

    # ---- S04 chamber: ignition, then crackle
    s = next(x for x in CUTS if x["id"] == "S04")
    at = seconds(s["at"])
    place(buf, whoomp(0.6), at - 0.05, 0.42)
    place(buf, crackle(30, 0.9), at + 0.05, 0.12, pan=0.1)
    place(buf, pulse_train(0.6, 9.0, 520, 0.2), at + 0.1, 0.5)

    # ---- S05 jet: the 13 Hz pulse train, 43 pulses
    s = next(x for x in CUTS if x["id"] == "S05")
    t0, t1 = seconds(s["start"]), seconds(s["end"])
    place(buf, pulse_train(t1 - t0 - 0.05, 13.0, 900, 0.55), t0 + 0.02, 0.55, pan=-0.1)
    place(buf, band(noise(int((t1 - t0) * SR)), 2000, 7000) *
          (0.35 + 0.65 * np.abs(np.sin(2 * np.pi * 13 * np.arange(int((t1 - t0) * SR)) / SR))) *
          env(int((t1 - t0) * SR), 0.05, t1 - t0, 1.2), t0 + 0.02, 0.045, pan=0.2)

    # ---- S06 splash: impact, three plops, three ripples
    s = next(x for x in CUTS if x["id"] == "S06")
    t0 = seconds(s["start"])
    place(buf, splash_hit(), t0 + 0.02, 0.60)
    for i, d in enumerate((0.09, 0.22, 0.40)):
        place(buf, water_plop(760 - i * 90, 250, 0.24), t0 + d, 0.30, pan=-0.2 + 0.2 * i)
    for i, d in enumerate((0.30, 0.75, 1.30)):
        place(buf, swell(0.5, 700, 3600), t0 + d, 0.10, pan=0.3 - 0.15 * i)

    # ---- S07 title: drone + one bell on the word
    s = next(x for x in CUTS if x["id"] == "S07")
    t0, t1 = seconds(s["start"]), seconds(s["end"])
    n = int((t1 - t0) * SR)
    drone = (np.sin(2 * np.pi * 55 * np.arange(n) / SR) * 0.6 +
             np.sin(2 * np.pi * 82.5 * np.arange(n) / SR) * 0.35)
    drone *= np.linspace(0.2, 1.0, n) ** 1.5
    place(buf, drone, t0, 0.22)
    place(buf, bell(1320, 1.4), t0 + 0.05, 0.26)
    place(buf, pulse_train(0.9, 13.0, 700, 0.18), t0 + 0.8, 0.5, pan=0.15)

    # ---- S08 wide: room opens, the membrane breathes at 13 Hz, final hit
    s = next(x for x in CUTS if x["id"] == "S08")
    t0, t1 = seconds(s["start"]), seconds(s["end"])
    place(buf, pulse_train(t1 - t0, 13.0, 480, 0.20), t0 + 0.05, 0.55, pan=0.0)
    n = int((t1 - t0) * SR)
    place(buf, lowpass(noise(n), 900) * env(n, 0.4, t1 - t0, 1.0), t0, 0.05)
    place(buf, thump(40, 1.2), t1 - 0.45, 0.60)
    place(buf, swell(0.9, 300, 4000), t1 - 0.5, 0.12)

    # ---- the quiet layer: gated room tone, never a hiss bed
    tt = t_axis()
    tone = lowpass(noise(N), 700) * 0.5 + lowpass(noise(N), 320) * 0.5
    gate = np.zeros(N)
    for sh in CUTS:
        a, b = seconds(sh["start"]), seconds(sh["end"])
        gate[(tt >= a) & (tt < b)] = rng.uniform(0.6, 1.0)
    gate = lowpass(gate, 30)
    buf[0] += tone * gate * 0.005
    buf[1] += np.roll(tone, 411) * gate * 0.005

    # widen: decorrelate the side signal so the field is not near-mono
    mid = (buf[0] + buf[1]) * 0.5
    side = (buf[0] - buf[1]) * 0.5
    side = lowpass(np.roll(side, 97), 9000) * 1.0 + \
        band(np.roll(side, -143), 220, 6000) * 0.9
    buf = np.stack([mid + side, mid - side])

    buf = reverb(buf, 0.5, 0.20)
    buf = np.tanh(buf * 1.15) / np.tanh(1.15)
    peak = np.max(np.abs(buf))
    buf = buf / max(peak, 1e-9) * 0.92
    return buf


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    buf = build()
    path = OUT / "injector_20s.wav"
    wavfile.write(str(path), SR, (buf.T * 32767).astype(np.int16))
    cuts = [seconds(s["start"]) for s in CUTS]
    print(f"wrote {path}  {buf.shape[1] / SR:.2f}s  cuts at "
          f"{', '.join(f'{c:.2f}' for c in cuts)}")
    # event count, for the record: 24 teeth + 9 glugs + 43 pulses + 13 ...
    print(f"shots {len(CUTS)}  mean shot {20.0 / len(CUTS):.2f}s")


if __name__ == "__main__":
    main()
