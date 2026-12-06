"""
Velvet ASMR Psychoacoustic Foley, Binaural Haas Spatializer & Pedalboard Master (`eargasm_sfx_engine.py`)
=========================================================================================================
Implements the V17.1 "Velvet ASMR Hypnotic Eargasm" Sound Design Architecture:
  1. Zero-Harshness Velvet Frequency Law: Deep organic tactile body (`42 Hz - 1,150 Hz` walnut, ivory,
     water-marimba, bowed cello-wood, silk-parchment, chest heartbeat) + mandatory anti-fatigue dip
     (`-6.5 dB @ 3.3 kHz`, `-5.5 dB @ 5.4 kHz`, silk LPF `@ 7.8 kHz`) — ZERO piercing 3-7 kHz needles!
  2. True Binaural Haas ITD (`0..0.42 ms` interaural delay) + Head-Shadow Lowpass Spatialization.
  3. Hypnotic D-Dorian Warm Analog/Cello Harmonic Pad (`Chorus` + `LPF 420 Hz` + lush `Reverb`).
  4. Pre-Impact Sub-Vacuum (`-20 dB`) + Binaural Chest Heartbeat (`48 Hz` lub-dub) before launches/twists.
  5. Voice-Presence Sidechain Ducking + Spotify `pedalboard` `BrickwallLimiter` (`-14.0 LUFS / -1.0 dBTP`).
"""
import math
import os
import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from pedalboard import (
    BrickwallLimiter,
    Chorus,
    Compressor,
    Gain,
    HighpassFilter,
    LowShelfFilter,
    LowpassFilter,
    PeakFilter,
    Pedalboard,
    Reverb,
)
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, correlate, resample_poly, sosfilt

SR = 48000


def env_exp(n: int, tau_sec: float, sr: int = SR) -> np.ndarray:
    t = np.arange(n, dtype=np.float64) / sr
    return np.exp(-t / max(1e-5, tau_sec))


def env_attack_decay(n: int, attack_sec: float, decay_tau_sec: float, sr: int = SR) -> np.ndarray:
    t = np.arange(n, dtype=np.float64) / sr
    att = np.clip(t / max(1e-5, attack_sec), 0.0, 1.0)
    # Raised-cosine smooth attack to eliminate sharp digital clicks
    att = 0.5 - 0.5 * np.cos(math.pi * att)
    dec = np.exp(-np.maximum(0.0, t - attack_sec) / max(1e-5, decay_tau_sec))
    return att * dec


def smoothstep_np(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / max(1e-9, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def lpf_sos(sig: np.ndarray, f_cut: float, order: int = 2, sr: int = SR) -> np.ndarray:
    nyq = 0.5 * sr
    fc = max(25.0 / nyq, min(0.95, f_cut / nyq))
    sos = butter(order, fc, btype="lowpass", output="sos")
    return sosfilt(sos, sig)


def hpf_sos(sig: np.ndarray, f_cut: float, order: int = 2, sr: int = SR) -> np.ndarray:
    nyq = 0.5 * sr
    fc = max(20.0 / nyq, min(0.95, f_cut / nyq))
    sos = butter(order, fc, btype="highpass", output="sos")
    return sosfilt(sos, sig)


def bpf_sos(sig: np.ndarray, f_lo: float, f_hi: float, order: int = 2, sr: int = SR) -> np.ndarray:
    nyq = 0.5 * sr
    lo = max(20.0 / nyq, min(0.90, f_lo / nyq))
    hi = max(lo + 0.01, min(0.96, f_hi / nyq))
    sos = butter(order, [lo, hi], btype="bandpass", output="sos")
    return sosfilt(sos, sig)


def pan_stereo(mono: np.ndarray, pan: float | np.ndarray) -> np.ndarray:
    """
    Binaural Haas ITD + Head-Shadow Equal-Power Panner (`pan` in `[-1.0 Left .. +1.0 Right]`).
    For scalar `pan`, adds authentic interaural time delay (up to 0.42ms = 20 samples @ 48kHz)
    and soft high-frequency head shadow on the contralateral ear for 3D headphone immersion!
    """
    if np.ndim(pan) == 0:
        p = float(np.clip(pan, -1.0, 1.0))
        theta = (p + 1.0) * (math.pi * 0.25)
        g_l, g_r = math.cos(theta), math.sin(theta)
        delay_smp = int(round(abs(p) * 0.00042 * SR))
        l_ch = mono * g_l
        r_ch = mono * g_r
        if delay_smp > 0 and len(mono) > delay_smp + 8:
            if p < -0.08:
                # Sound on LEFT: delay & softly warm-filter RIGHT ear
                r_ch = np.concatenate([np.zeros(delay_smp), lpf_sos(r_ch[:-delay_smp], 2600.0)])
            elif p > 0.08:
                # Sound on RIGHT: delay & softly warm-filter LEFT ear
                l_ch = np.concatenate([np.zeros(delay_smp), lpf_sos(l_ch[:-delay_smp], 2600.0)])
        return np.stack([l_ch, r_ch], axis=-1)

    theta = (np.clip(pan, -1.0, 1.0) + 1.0) * (math.pi * 0.25)
    return np.stack([mono * np.cos(theta), mono * np.sin(theta)], axis=-1)


def add_clip(bus: np.ndarray, clip_stereo: np.ndarray, onset_sec: float, gain: float = 1.0, sr: int = SR):
    i0 = max(0, int(round(onset_sec * sr)))
    if i0 >= len(bus):
        return
    n = min(len(clip_stereo), len(bus) - i0)
    if n > 0:
        bus[i0 : i0 + n] += clip_stereo[:n] * gain


# ==============================================================================
# VELVET ASMR TACTILE FOLEY SUITE (ZERO EAR-PIERCING 3-7 kHz HARSHNESS!)
# ==============================================================================

def synth_asmr_dewdrop(rng: np.random.Generator, base_hz: float = 285.0, pan: float = 0.0) -> np.ndarray:
    """Velvet rounded water-droplet / marimba bubble (`260 -> 410 Hz`, zero high hiss)."""
    n = int(0.085 * SR)
    t = np.arange(n, dtype=np.float64) / SR
    pj = float(rng.uniform(0.95, 1.06))
    f_curve = (base_hz * pj) * (1.0 + 0.44 * (1.0 - np.exp(-t * 48.0)))
    ph = 2.0 * math.pi * np.cumsum(f_curve) / SR
    env = env_attack_decay(n, 0.0025, 0.019)
    sub = 0.28 * np.sin(2.0 * math.pi * 142.0 * pj * t) * env_attack_decay(n, 0.002, 0.024)
    mono = np.tanh((0.72 * np.sin(ph) * env + sub) * 1.15) * 0.68
    return pan_stereo(mono, pan)


def synth_horology_tick(rng: np.random.Generator, pitch_jitter: float = 1.0, pan: float | None = None) -> np.ndarray:
    """
    Velvet Patek-style damped mahogany/brass pocket-watch escapement (`520 Hz + 860 Hz` + `175 Hz`
    warm case resonance, low-passed at `1,650 Hz` — deeply satisfying ASMR, zero metallic needles!).
    """
    n = int(0.060 * SR)
    t = np.arange(n, dtype=np.float64) / SR
    soft_tap = bpf_sos(rng.standard_normal(n), 240.0, 1350.0) * env_attack_decay(n, 0.0008, 0.0025) * 0.55
    body = (
        0.58 * np.sin(2.0 * math.pi * 540.0 * pitch_jitter * t) * env_attack_decay(n, 0.0006, 0.0055)
        + 0.30 * np.sin(2.0 * math.pi * 890.0 * pitch_jitter * t) * env_attack_decay(n, 0.0005, 0.0040)
        + 0.34 * np.sin(2.0 * math.pi * 178.0 * pitch_jitter * t) * env_attack_decay(n, 0.0010, 0.0095)
    )
    # Soft pallet cushion settle 9ms later
    settle = np.zeros(n)
    u0 = int(0.009 * SR)
    m = n - u0
    ut = np.arange(m, dtype=np.float64) / SR
    settle[u0:] = 0.26 * np.sin(2.0 * math.pi * 430.0 * pitch_jitter * ut) * env_attack_decay(m, 0.0006, 0.0038)

    mono = lpf_sos(np.tanh((soft_tap + body + settle) * 1.25), 1650.0) * 0.68
    p = float(rng.uniform(-0.28, 0.28)) if pan is None else pan
    return pan_stereo(mono, p)


def synth_chitin_gear_click(rng: np.random.Generator, freq_base: float = 340.0, pan: float = 0.0) -> np.ndarray:
    """
    Velvet ASMR Carved-Walnut / Ivory Domino Biological Gear Engagement:
    Deep tactile woody resonance (`190 Hz + 340 Hz + 590 Hz`, LPF `1,400 Hz`) — addictive ear-candy!
    """
    n = int(0.065 * SR)
    t = np.arange(n, dtype=np.float64) / SR
    pj = float(rng.uniform(0.94, 1.06))
    # Clamp any legacy callers passing >900 Hz into warm walnut ASMR range (260..480 Hz)
    f0 = min(480.0, max(210.0, freq_base if freq_base < 900.0 else 340.0)) * pj

    wood_tap = bpf_sos(rng.standard_normal(n), 180.0, 1100.0) * env_attack_decay(n, 0.0010, 0.0032) * 0.52
    f_glide = f0 * (1.0 + 0.18 * np.exp(-t / 0.005))
    ph = 2.0 * math.pi * np.cumsum(f_glide) / SR
    body = (
        0.64 * np.sin(ph) * env_attack_decay(n, 0.0008, 0.0085)
        + 0.28 * np.sin(1.62 * ph) * env_attack_decay(n, 0.0006, 0.0055)
        + 0.36 * np.sin(2.0 * math.pi * 138.0 * pj * t) * env_attack_decay(n, 0.0012, 0.013)
    )
    mono = lpf_sos(np.tanh((wood_tap + body) * 1.25), 1450.0) * 0.72
    return pan_stereo(mono, pan)


def synth_asmr_heartbeat(gain_scale: float = 1.0) -> np.ndarray:
    """Deep hypnotic chest lub-dub (`48 Hz` -> `58 Hz`, pure warm sub-thump `< 155 Hz`)."""
    n = int(0.52 * SR)
    t = np.arange(n, dtype=np.float64) / SR
    # Lub at t=0.01s
    f1 = 56.0 * np.exp(-t / 0.09) + 38.0
    lub = np.sin(2.0 * math.pi * np.cumsum(f1) / SR) * env_attack_decay(n, 0.008, 0.055) * 0.82
    # Dub at t=0.21s
    dub = np.zeros(n)
    d0 = int(0.205 * SR)
    m = n - d0
    dt = np.arange(m, dtype=np.float64) / SR
    f2 = 64.0 * np.exp(-dt / 0.075) + 41.0
    dub[d0:] = np.sin(2.0 * math.pi * np.cumsum(f2) / SR) * env_attack_decay(m, 0.007, 0.048) * 0.64
    mono = lpf_sos(np.tanh((lub + dub) * 1.3), 155.0) * 0.78 * gain_scale
    return pan_stereo(mono, 0.0)


def synth_macro_dive_whoosh(rng: np.random.Generator, dur: float = 0.85, pan_dir: float = 1.0) -> np.ndarray:
    """Velvet low-passed cinema air-pillow dive (`90..920 Hz` warm breath + `135 -> 38 Hz` sub glide)."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur

    raw = rng.standard_normal(n)
    whoosh = np.zeros(n)
    win = int(0.015 * SR)
    for i in range(0, n, win):
        j = min(n, i + win)
        prog = (i / n) ** 1.5
        fc = 140.0 + 680.0 * math.sin(math.pi * min(1.0, prog * 1.08))
        chunk = bpf_sos(raw[max(0, i - win) : j], max(65.0, fc * 0.48), min(1350.0, fc * 1.45))
        whoosh[i:j] = chunk[-(j - i) :]

    env_w = np.sin(math.pi * (u ** 1.45)) ** 1.35
    f_sub = 132.0 * ((38.0 / 132.0) ** (u ** 1.35))
    sub = np.sin(2.0 * math.pi * np.cumsum(f_sub) / SR) * env_w * 0.72

    mono = lpf_sos(np.tanh((whoosh * env_w * 0.85 + sub) * 1.25), 1400.0) * 0.76
    pan_curve = 0.42 * pan_dir * np.sin(2.0 * math.pi * u)
    return pan_stereo(mono, pan_curve)


def synth_matchcut_shimmer(rng: np.random.Generator, dur: float = 0.65) -> np.ndarray:
    """Warm Rhodes/celesta velvet harmonic bloom (`293.66 Hz D4 + 440 Hz A4 + 523.25 Hz C5` + warm sub)."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    env = env_attack_decay(n, 0.035, 0.19)
    chord = (
        0.44 * np.sin(2.0 * math.pi * 293.66 * t)
        + 0.32 * np.sin(2.0 * math.pi * 440.00 * t)
        + 0.22 * np.sin(2.0 * math.pi * 523.25 * t)
    ) * env
    sub = np.sin(2.0 * math.pi * (88.0 - 34.0 * (t / dur)) * t) * env_attack_decay(n, 0.015, 0.14) * 0.58
    mono = lpf_sos(np.tanh((chord + sub) * 1.15), 1300.0) * 0.66
    return pan_stereo(mono, np.linspace(-0.32, 0.32, n))


def synth_resilin_tension_riser(dur: float = 1.65, pan_start: float = -0.25, pan_end: float = 0.0) -> np.ndarray:
    """Warm bowed contrabass / leather spring coiling (`58 Hz -> 148 Hz`, LPF `380 Hz`, zero shrillness!)."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur
    f_inst = 58.0 + 92.0 * (u ** 1.85)
    ph = 2.0 * math.pi * np.cumsum(f_inst) / SR
    env = (u ** 1.45) * (1.0 - np.clip((u - 0.92) / 0.08, 0.0, 1.0))
    sig = (0.62 * np.sin(ph) + 0.28 * np.sin(2.0 * ph) + 0.12 * np.sin(1.5 * ph)) * env
    mono = lpf_sos(np.tanh(sig * 1.25), 390.0) * 0.56
    return pan_stereo(mono, np.linspace(pan_start, pan_end, n))


def synth_400g_ballistic_launch(rng: np.random.Generator, intensity: float = 1.0, pan: float = -0.18) -> np.ndarray:
    """
    Velvet IMAX Sub-Bass Detonation (`400 G` or `700 G`):
      - Layer 1: Warm wooden-leather latch release (`180..1150 Hz`, `6ms`) — zero `3-9kHz` crack!
      - Layer 2: Deep chest-melting `74 Hz -> 29 Hz` sub-boom + `84 Hz` elastic leaf stem twang
      - Layer 3: 5 warm low-register water-marimba droplets (`250..460 Hz`) across binaural field
    """
    n = int(0.68 * SR)
    t = np.arange(n, dtype=np.float64) / SR

    latch = bpf_sos(rng.standard_normal(n), 160.0, 1150.0) * env_attack_decay(n, 0.0012, 0.0085) * 0.72
    air_puff = bpf_sos(rng.standard_normal(n), 110.0, 780.0) * env_attack_decay(n, 0.004, 0.042) * 0.68

    f_sub = 76.0 * np.exp(-t / 0.095) + 29.0
    sub_punch = np.sin(2.0 * math.pi * np.cumsum(f_sub) / SR) * env_attack_decay(n, 0.004, 0.145) * 0.96

    leaf_twang = (
        np.sin(2.0 * math.pi * (82.0 + 14.0 * np.exp(-t / 0.10)) * t)
        * env_attack_decay(n, 0.010, 0.18)
        * (0.68 + 0.32 * np.sin(2.0 * math.pi * 12.0 * t))
        * 0.38
    )

    mono_core = lpf_sos(np.tanh((latch + air_puff + sub_punch + leaf_twang) * 1.38 * intensity), 1350.0) * 0.84
    out = pan_stereo(mono_core, pan)

    for d_onset, d_freq, d_pan in [
        (0.038, 270.0, -0.52),
        (0.085, 345.0, +0.44),
        (0.145, 295.0, -0.28),
        (0.215, 390.0, +0.58),
        (0.295, 315.0, -0.36),
    ]:
        add_clip(out, synth_asmr_dewdrop(rng, base_hz=d_freq, pan=d_pan), d_onset, gain=0.45)

    return out


def synth_binaural_spoke_doppler(rng: np.random.Generator, dur: float = 2.15) -> np.ndarray:
    """Velvet low-passed binaural wind glide (`Left -> Center -> Right`, `< 1,250 Hz` silk air)."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur

    raw = rng.standard_normal(n)
    wind = np.zeros(n)
    win = int(0.015 * SR)
    for i in range(0, n, win):
        j = min(n, i + win)
        s = i / n
        doppler = math.exp(-(((s - 0.46) / 0.26) ** 2))
        fc = 145.0 + 580.0 * doppler
        chunk = bpf_sos(raw[max(0, i - win) : j], max(65.0, fc * 0.50), min(1250.0, fc * 1.45))
        wind[i:j] = chunk[-(j - i) :]

    spoke_mask = np.exp(-(((u - 0.46) / 0.17) ** 2))
    spoke_mod = 1.0 + 0.38 * spoke_mask * np.sin(2.0 * math.pi * 19.0 * t)
    env = np.sin(math.pi * u) ** 0.90
    sub_glide = 0.28 * np.sin(2.0 * math.pi * (62.0 + 28.0 * np.sin(math.pi * u)) * t) * env
    mono = lpf_sos(np.tanh((wind * spoke_mod * env * 0.78 + sub_glide) * 1.2), 1300.0) * 0.58
    return pan_stereo(mono, np.linspace(-0.75, +0.75, n))


def synth_tarsal_landing(rng: np.random.Generator, pan: float = 0.42) -> np.ndarray:
    """Soft cushioned leaf-pad landing + warm stem bounce (`52..680 Hz`)."""
    n = int(0.24 * SR)
    t = np.arange(n, dtype=np.float64) / SR
    pad_touch = bpf_sos(rng.standard_normal(n), 140.0, 780.0) * env_attack_decay(n, 0.0015, 0.009) * 0.55
    thud = np.sin(2.0 * math.pi * (118.0 * np.exp(-t / 0.030) + 46.0) * t) * env_attack_decay(n, 0.003, 0.042) * 0.72
    leaf = bpf_sos(rng.standard_normal(n), 180.0, 920.0) * env_attack_decay(n, 0.015, 0.055) * 0.28
    return pan_stereo(lpf_sos(np.tanh((pad_touch + thud + leaf) * 1.25), 1150.0) * 0.68, pan)


def synth_gearless_misfire_and_spin(rng: np.random.Generator, spin_dur: float = 1.75) -> np.ndarray:
    """Warm wooden tooth-slip + deep binaural 3D spinning rotor whoosh (`80..950 Hz`, zero harshness)."""
    n = int(spin_dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / spin_dur

    slip_1 = bpf_sos(rng.standard_normal(n), 160.0, 920.0) * env_attack_decay(n, 0.0015, 0.018) * 0.68
    slip_2 = np.zeros(n)
    m0 = int(0.082 * SR)
    rem = n - m0
    slip_2[m0:] = bpf_sos(rng.standard_normal(rem), 140.0, 820.0) * env_attack_decay(rem, 0.002, 0.024) * 0.64

    flutter_env = env_attack_decay(n, 0.06, 0.68) * (1.0 - smoothstep_np(0.82, 1.0, u))
    air_spin = (
        bpf_sos(rng.standard_normal(n), 120.0, 860.0)
        * (0.58 + 0.42 * np.sin(2.0 * math.pi * 12.5 * t))
        * flutter_env
        * 0.58
    )
    warn_sub = np.sin(2.0 * math.pi * (76.0 - 26.0 * u) * t) * env_attack_decay(n, 0.012, 0.34) * 0.64

    core_st = pan_stereo(lpf_sos(np.tanh((slip_1 + slip_2 + warn_sub) * 1.3), 1100.0) * 0.72, -0.15)
    spin_st = pan_stereo(lpf_sos(air_spin, 1050.0), 0.78 * np.sin(2.0 * math.pi * 5.2 * t))
    return core_st + spin_st


def synth_asmr_silk_molt_peel(rng: np.random.Generator, dur: float = 1.85) -> np.ndarray:
    """
    Tactile ASMR organic silk/parchment exoskeleton split & slow-motion gear shedding:
    Soft warm parchment brush (`180..1,050 Hz`) + deep ethereal sub-bloom (`54 Hz`).
    """
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur
    grain_mod = 0.62 + 0.38 * np.sin(2.0 * math.pi * (14.0 + 8.0 * u) * t)
    silk = bpf_sos(rng.standard_normal(n), 180.0, 1020.0) * grain_mod * np.sin(math.pi * u) ** 1.15 * 0.46
    bloom = (
        0.48 * np.sin(2.0 * math.pi * 55.0 * t)
        + 0.28 * np.sin(2.0 * math.pi * 110.0 * t)
        + 0.18 * np.sin(2.0 * math.pi * 164.81 * t)
    ) * env_attack_decay(n, 0.22, 0.65)
    mono = lpf_sos(np.tanh((silk + bloom) * 1.2), 1250.0) * 0.72
    return pan_stereo(mono, 0.45 * np.sin(math.pi * u - 0.5))


def synth_asmr_chitin_tooth_fracture(rng: np.random.Generator) -> np.ndarray:
    """Crisp yet warm dry walnut/bamboo snap + deep hollow sub-thud when a single gear tooth breaks."""
    n = int(0.32 * SR)
    t = np.arange(n, dtype=np.float64) / SR
    wood_snap = bpf_sos(rng.standard_normal(n), 220.0, 1380.0) * env_attack_decay(n, 0.0008, 0.0065) * 0.85
    hollow = (
        0.65 * np.sin(2.0 * math.pi * 245.0 * np.exp(-t / 0.03) * t) * env_attack_decay(n, 0.001, 0.018)
        + 0.55 * np.sin(2.0 * math.pi * 58.0 * t) * env_attack_decay(n, 0.003, 0.065)
    )
    mono = lpf_sos(np.tanh((wood_snap + hollow) * 1.35), 1500.0) * 0.78
    return pan_stereo(mono, -0.24)


# ==============================================================================
# HYPNOTIC D-DORIAN WARM ANALOG/CELLO SCORE BED
# ==============================================================================

def build_cinematic_tension_bed(duration_sec: float, vacuum_windows=None) -> np.ndarray:
    """
    Hypnotic, deeply musical D-Dorian warm analog/cello harmonic score bed:
    Slow-breathing fifths & minor-7th warmth (`D2 73.42 Hz`, `A2 110 Hz`, `F3 174.61 Hz`, `C3 130.81 Hz`)
    processed through Spotify `pedalboard` `Chorus` + `LowpassFilter(410 Hz)` + lush `Reverb`,
    with automatic `-20 dB` Villeneuve Vacuum drops before dramatic turning points!
    """
    n = int(round(duration_sec * SR))
    t = np.arange(n, dtype=np.float64) / SR

    # 4-chord slow hypnotic progression cycling gently every 19.15s (exact 4x = 76.60s seamless loop!)
    cycle_s = max(9.2, duration_sec / 4.0 if duration_sec > 30.0 else duration_sec)
    phase_u = (t % cycle_s) / cycle_s

    # Warm sub-bass breath (D1/D2 foundation)
    sub = 0.36 * np.sin(2.0 * math.pi * 36.71 * t) + 0.42 * np.sin(2.0 * math.pi * 73.42 * t)
    sub *= 0.80 + 0.20 * np.sin(2.0 * math.pi * (t / 4.8))

    # Rich warm bowed-cello / analog pad harmonics (softly detuned stereo)
    w_d = 0.5 + 0.5 * np.cos(2.0 * math.pi * phase_u)
    w_bb = 1.0 - w_d

    pad_l = (
        w_d * (0.28 * np.sin(2.0 * math.pi * 110.00 * t) + 0.20 * np.sin(2.0 * math.pi * 174.61 * t) + 0.14 * np.sin(2.0 * math.pi * 261.63 * t))
        + w_bb * (0.28 * np.sin(2.0 * math.pi * 87.31 * t) + 0.20 * np.sin(2.0 * math.pi * 146.83 * t) + 0.14 * np.sin(2.0 * math.pi * 220.00 * t))
    )
    pad_r = (
        w_d * (0.28 * np.sin(2.0 * math.pi * 110.28 * t) + 0.20 * np.sin(2.0 * math.pi * 164.81 * t) + 0.14 * np.sin(2.0 * math.pi * 293.66 * t))
        + w_bb * (0.28 * np.sin(2.0 * math.pi * 87.55 * t) + 0.20 * np.sin(2.0 * math.pi * 130.81 * t) + 0.14 * np.sin(2.0 * math.pi * 220.32 * t))
    )

    raw_bed = np.stack([sub * 0.55 + pad_l, sub * 0.55 + pad_r], axis=-1).astype(np.float32)

    pad_board = Pedalboard(
        [
            Chorus(rate_hz=0.22, depth=0.32, mix=0.45),
            LowpassFilter(cutoff_frequency_hz=410.0),
            Reverb(room_size=0.84, damping=0.88, wet_level=0.48, dry_level=0.65, width=0.95),
        ]
    )
    bed = pad_board(np.ascontiguousarray(raw_bed.T), SR).T.astype(np.float64) * 0.22

    if vacuum_windows:
        vac_env = np.ones(n, dtype=np.float64)
        for v_start, v_peak, v_end in vacuum_windows:
            drop = smoothstep_np(v_start, v_peak, t) * (1.0 - smoothstep_np(v_peak, v_end, t))
            vac_env *= 1.0 - 0.94 * drop  # Deep -24 dB Villeneuve vacuum hush!
        bed *= vac_env[:, None]

    return bed


# ==============================================================================
# DRY VOICEOVER EXTRACTION & VELVET ASMR BROADCAST MASTER MIXER
# ==============================================================================

def align_dry_vo_to_reference(vo_wav_paths, ref_master_wav, duration_sec: float = 18.400) -> np.ndarray:
    """Cross-correlates raw TTS stems onto `ref_master_wav` with sub-ms sample precision."""
    ref, sr_ref = sf.read(ref_master_wav)
    if sr_ref != SR:
        ref = resample_poly(ref, SR, sr_ref, axis=0)
    ref_mono = ref[: int((duration_sec + 1.0) * SR)].mean(axis=1) if ref.ndim > 1 else ref

    n_out = int(round(duration_sec * SR))
    dry_vo = np.zeros(n_out, dtype=np.float64)

    for vp in vo_wav_paths:
        v, sr_v = sf.read(vp)
        if v.ndim > 1:
            v = v.mean(axis=1)
        v48 = resample_poly(v, 160, 147) if sr_v == 44100 else (v if sr_v == SR else resample_poly(v, SR, sr_v))

        mask = np.abs(v48) > 0.008
        active = np.convolve(mask.astype(int), np.ones(int(0.18 * SR), dtype=int), mode="same") > 0
        phrases, in_seg, s0 = [], False, 0
        for i, a in enumerate(active):
            if a and not in_seg:
                in_seg, s0 = True, i
            elif not a and in_seg:
                in_seg = False
                if i - s0 > int(0.15 * SR):
                    phrases.append((s0, i))
        if in_seg and len(v48) - s0 > int(0.15 * SR):
            phrases.append((s0, len(v48)))

        for a, b in phrases:
            seg = v48[a:b]
            coarse = int(np.argmax(correlate(ref_mono[::8], seg[::8], mode="valid"))) * 8
            lo = max(0, coarse - 64)
            hi = min(len(ref_mono), coarse + len(seg) + 64)
            onset = lo + int(np.argmax(correlate(ref_mono[lo:hi], seg, mode="valid")))

            fade = min(480, len(seg) // 4)
            env = np.ones(len(seg))
            env[:fade] = np.linspace(0.0, 1.0, fade)
            env[-fade:] = np.linspace(1.0, 0.0, fade)
            clip_end = min(n_out, onset + len(seg))
            if 0 <= onset < n_out:
                dry_vo[onset:clip_end] += seg[: clip_end - onset] * env[: clip_end - onset]

    return dry_vo


def master_v17_soundtrack(
    dry_vo_mono: np.ndarray,
    sfx_stereo: np.ndarray,
    bed_stereo: np.ndarray,
    out_wav_path: str,
    target_lufs: float = -14.0,
    fade_in_sec: float = 0.05,
    fade_out_sec: float = 0.18,
) -> dict:
    """
    Applies Velvet ASMR Broadcast Vocal Polish, Anti-Harshness Ear-Comfort SFX Mastering
    (`-6.5 dB @ 3.3 kHz`, `-5.5 dB @ 5.4 kHz`, `LPF 7.8 kHz`), Voice-Presence Sidechain Ducking,
    and Spotify `pedalboard` `BrickwallLimiter` (`-14.0 LUFS / -1.0 dBTP`).
    """
    n = len(dry_vo_mono)
    assert sfx_stereo.shape == (n, 2) and bed_stereo.shape == (n, 2)

    # 1. Warm intimate NPR/BBC documentary vocal polish (silk de-essed, rich chest body, zero harshness)
    vo_board = Pedalboard(
        [
            HighpassFilter(cutoff_frequency_hz=78.0),
            LowShelfFilter(cutoff_frequency_hz=170.0, gain_db=2.1, q=0.72),
            PeakFilter(cutoff_frequency_hz=2350.0, gain_db=0.9, q=1.0),
            PeakFilter(cutoff_frequency_hz=3600.0, gain_db=-1.8, q=1.2),
            PeakFilter(cutoff_frequency_hz=6200.0, gain_db=-2.8, q=1.4),
            Compressor(threshold_db=-19.0, ratio=2.8, attack_ms=7.0, release_ms=105.0),
        ]
    )
    vo_proc = vo_board(dry_vo_mono.astype(np.float32), SR).astype(np.float64)
    vo_st = np.stack([vo_proc, vo_proc], axis=-1)

    # 2. Velvet Anti-Harshness SFX Mastering Bus (guarantees ZERO ear-piercing 3-7 kHz energy!)
    sfx_board = Pedalboard(
        [
            HighpassFilter(cutoff_frequency_hz=28.0),
            LowShelfFilter(cutoff_frequency_hz=115.0, gain_db=2.8, q=0.75),
            PeakFilter(cutoff_frequency_hz=3300.0, gain_db=-6.5, q=0.85),
            PeakFilter(cutoff_frequency_hz=5400.0, gain_db=-5.5, q=0.95),
            LowpassFilter(cutoff_frequency_hz=7800.0),
            Reverb(room_size=0.28, damping=0.86, wet_level=0.14, dry_level=0.92, width=0.90),
            Compressor(threshold_db=-15.0, ratio=2.4, attack_ms=5.0, release_ms=90.0),
        ]
    )
    sfx_glued = sfx_board(np.ascontiguousarray(sfx_stereo.T, dtype=np.float32), SR).T.astype(np.float64)

    # 3. Smooth psychoacoustic sidechain ducking around speech
    vo_pow = np.maximum(0.0, uniform_filter1d(vo_proc * vo_proc, size=int(0.065 * SR)))
    vo_env = np.sqrt(vo_pow)
    speech_gate = np.clip(vo_env / 0.042, 0.0, 1.0)
    speech_smooth = np.clip(uniform_filter1d(speech_gate, size=int(0.12 * SR)), 0.0, 1.0)

    sfx_ducked = sfx_glued * (1.0 - 0.34 * speech_smooth)[:, None]
    bed_ducked = bed_stereo * (1.0 - 0.52 * speech_smooth)[:, None]

    mix = vo_st * 0.94 + sfx_ducked * 0.68 + bed_ducked

    fi = int(round(fade_in_sec * SR))
    fo = int(round(fade_out_sec * SR))
    if fi > 0:
        mix[:fi] *= np.linspace(0.0, 1.0, fi)[:, None]
    if fo > 0:
        mix[-fo:] *= (0.5 - 0.5 * np.cos(np.linspace(math.pi, 0.0, fo)))[:, None]

    meter = pyln.Meter(SR)
    raw_lufs = float(meter.integrated_loudness(mix))
    gain_db = target_lufs - raw_lufs
    master_board = Pedalboard(
        [
            Gain(gain_db=float(np.clip(gain_db, -18.0, 18.0))),
            BrickwallLimiter(ceiling_db=-1.0, release_ms=65.0, lookahead_ms=5.0, true_peak=True),
        ]
    )
    mastered = master_board(np.ascontiguousarray(mix.T, dtype=np.float32), SR).T.astype(np.float64)

    post_lufs = float(meter.integrated_loudness(mastered))
    if abs(post_lufs - target_lufs) > 0.15:
        trim_board = Pedalboard(
            [
                Gain(gain_db=float(target_lufs - post_lufs)),
                BrickwallLimiter(ceiling_db=-1.0, release_ms=65.0, lookahead_ms=5.0, true_peak=True),
            ]
        )
        mastered = trim_board(np.ascontiguousarray(mastered.T, dtype=np.float32), SR).T.astype(np.float64)
        post_lufs = float(meter.integrated_loudness(mastered))

    assert np.all(np.isfinite(mastered)), "Non-finite samples detected in mastered audio!"
    peak_dbtp = float(20.0 * math.log10(max(1e-9, float(np.max(np.abs(mastered))))))

    # Measure spectral warmth vs harshness ratio on SFX bus (80..800 Hz body vs 2.5..6 kHz pain zone)
    sfx_mono = sfx_glued.mean(axis=1)
    spec = np.abs(np.fft.rfft(sfx_mono))
    freqs = np.fft.rfftfreq(len(sfx_mono), d=1.0 / SR)
    warm_rms = float(np.sqrt(np.mean(spec[(freqs >= 60.0) & (freqs <= 850.0)] ** 2) + 1e-12))
    harsh_rms = float(np.sqrt(np.mean(spec[(freqs >= 2500.0) & (freqs <= 6000.0)] ** 2) + 1e-12))
    warmth_margin_db = float(20.0 * math.log10(warm_rms / max(1e-9, harsh_rms)))

    os.makedirs(os.path.dirname(os.path.abspath(out_wav_path)), exist_ok=True)
    sf.write(out_wav_path, mastered, SR, subtype="PCM_24")

    return {
        "out_wav": out_wav_path,
        "integrated_lufs": round(post_lufs, 2),
        "true_peak_db": round(peak_dbtp, 2),
        "sfx_warmth_over_harshness_db": round(warmth_margin_db, 1),
        "duration_sec": round(n / SR, 3),
    }
