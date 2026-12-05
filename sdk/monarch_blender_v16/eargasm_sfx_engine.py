"""
Psychoacoustic 3-Layer Physical Foley, Binaural Doppler & Pedalboard Master (`eargasm_sfx_engine.py`)
=====================================================================================================
Implements the V17 "Eargasm" Sound Design Architecture:
  1. Sub-millisecond cross-correlated studio-dry VO phrase aligner (`align_dry_vo_phrases`)
  2. 3-Layer Procedural Physical Foley Synthesis (`Attack 1-8ms` + `Body 10-150ms` + `Tail` + `tanh`)
  3. Moving-window `10ms` SOS Band-Pass Binaural Doppler & Equal-Power Azimuth Panning
  4. Pre-Impact Sub-Vacuum Envelope (`-18 dB` ambient suck before `400 G` launch & misfire)
  5. Voice-Presence Sidechain Ducking + Spotify `pedalboard` + `pyloudnorm` (`-14.0 LUFS / -1.0 dBTP`)
"""
import math
import os
import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from pedalboard import (
    BrickwallLimiter,
    Compressor,
    Gain,
    HighpassFilter,
    LowShelfFilter,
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
    dec = np.exp(-np.maximum(0.0, t - attack_sec) / max(1e-5, decay_tau_sec))
    return att * dec


def pan_stereo(mono: np.ndarray, pan: float | np.ndarray) -> np.ndarray:
    """Equal-power stereo panner (`pan` in `[-1.0 Left .. +1.0 Right]`)."""
    theta = (np.clip(pan, -1.0, 1.0) + 1.0) * (math.pi * 0.25)
    g_l = np.cos(theta)
    g_r = np.sin(theta)
    return np.stack([mono * g_l, mono * g_r], axis=-1)


def bpf_sos(sig: np.ndarray, f_lo: float, f_hi: float, order: int = 2, sr: int = SR) -> np.ndarray:
    nyq = 0.5 * sr
    lo = max(20.0 / nyq, min(0.92, f_lo / nyq))
    hi = max(lo + 0.01, min(0.97, f_hi / nyq))
    sos = butter(order, [lo, hi], btype="bandpass", output="sos")
    return sosfilt(sos, sig)


def hpf_sos(sig: np.ndarray, f_cut: float, order: int = 2, sr: int = SR) -> np.ndarray:
    nyq = 0.5 * sr
    fc = max(20.0 / nyq, min(0.95, f_cut / nyq))
    sos = butter(order, fc, btype="highpass", output="sos")
    return sosfilt(sos, sig)


def add_clip(bus: np.ndarray, clip_stereo: np.ndarray, onset_sec: float, gain: float = 1.0, sr: int = SR):
    i0 = max(0, int(round(onset_sec * sr)))
    if i0 >= len(bus):
        return
    n = min(len(clip_stereo), len(bus) - i0)
    if n > 0:
        bus[i0 : i0 + n] += clip_stereo[:n] * gain


# ==============================================================================
# 3-LAYER PROCEDURAL PHYSICAL FOLEY RECIPES
# ==============================================================================

def synth_horology_tick(rng: np.random.Generator, pitch_jitter: float = 1.0) -> np.ndarray:
    """
    Swiss 28,800 vph escapement tick:
      - Attack (0.9ms): 4.4kHz steel pallet-fork lock impulse
      - Body (18ms): 11.6kHz + 15.9kHz 18k-gold wheel modal partials
      - Tail (45ms): micro hairspring release tick (+7ms offset)
    """
    n = int(0.065 * SR)
    t = np.arange(n, dtype=np.float64) / SR
    noise = rng.standard_normal(n)

    attack = hpf_sos(noise, 3800.0 * pitch_jitter) * env_exp(n, 0.0011) * 0.85
    body = (
        0.52 * np.sin(2.0 * math.pi * 4350.0 * pitch_jitter * t) * env_exp(n, 0.0032)
        + 0.34 * np.sin(2.0 * math.pi * 11680.0 * pitch_jitter * t) * env_exp(n, 0.0075)
        + 0.18 * np.sin(2.0 * math.pi * 15920.0 * pitch_jitter * t) * env_exp(n, 0.0050)
    )
    # Secondary pallet unlock micro-tick 8.5ms later
    unlock = np.zeros(n)
    u0 = int(0.0085 * SR)
    m = n - u0
    unlock[u0:] = hpf_sos(rng.standard_normal(m), 5200.0) * env_exp(m, 0.0009) * 0.42

    mono = np.tanh((attack + body + unlock) * 1.45) * 0.72
    return pan_stereo(mono, float(rng.uniform(-0.18, 0.18)))


def synth_chitin_gear_click(rng: np.random.Generator, freq_base: float = 3100.0, pan: float = 0.0) -> np.ndarray:
    """
    Tactile ASMR sclerotized biological gear-tooth engagement (`25 um` pitch):
    Warmer, drier, organic woody-chitin resonance vs cold metallic horology!
    """
    n = int(0.055 * SR)
    t = np.arange(n, dtype=np.float64) / SR
    pj = float(rng.uniform(0.93, 1.07))

    attack = bpf_sos(rng.standard_normal(n), 2200.0, 6800.0) * env_exp(n, 0.0016) * 0.80
    # Gliding resonant chitin formant
    f_glide = (freq_base * pj) * (1.0 + 0.35 * np.exp(-t / 0.004))
    phase = 2.0 * math.pi * np.cumsum(f_glide) / SR
    body = (0.65 * np.sin(phase) + 0.28 * np.sin(1.87 * phase)) * env_exp(n, 0.0055)
    sub = 0.22 * np.sin(2.0 * math.pi * 185.0 * pj * t) * env_exp(n, 0.009)

    mono = np.tanh((attack + body + sub) * 1.5) * 0.75
    return pan_stereo(mono, pan)


def synth_macro_dive_whoosh(rng: np.random.Generator, dur: float = 0.85) -> np.ndarray:
    """Zack-D Infinite Macro Zoom dive into the exoskeleton seam (sub-drop + air rush)."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur

    # Accelerating air rush (moving 10ms window band-pass 260Hz -> 2400Hz -> 480Hz)
    raw = rng.standard_normal(n)
    whoosh = np.zeros(n)
    win = int(0.012 * SR)
    for i in range(0, n, win):
        j = min(n, i + win)
        prog = (i / n) ** 1.8
        fc = 260.0 + 2150.0 * math.sin(math.pi * min(1.0, prog * 1.12))
        chunk = bpf_sos(raw[max(0, i - win) : j], max(90.0, fc * 0.55), min(9500.0, fc * 1.65))
        whoosh[i:j] = chunk[-(j - i) :]

    env_w = np.sin(math.pi * (u ** 1.65)) ** 1.4
    # Deep sub-bass dive (160Hz -> 36Hz) at climax of zoom
    f_sub = 165.0 * ((36.0 / 165.0) ** (u ** 1.5))
    sub = np.sin(2.0 * math.pi * np.cumsum(f_sub) / SR) * env_w * 0.65

    mono = np.tanh((whoosh * env_w * 0.95 + sub) * 1.35) * 0.78
    pan_curve = 0.28 * np.sin(2.0 * math.pi * u)
    return pan_stereo(mono, pan_curve)


def synth_matchcut_shimmer(rng: np.random.Generator, dur: float = 0.52) -> np.ndarray:
    """Optical flash match-cut bridge from 18k Swiss Watch -> Electron Microscope SEM."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    env = env_attack_decay(n, 0.045, 0.14)
    # Crystalline harmonic chord + subtle sub pulse
    chime = (
        0.35 * np.sin(2.0 * math.pi * 1480.0 * t)
        + 0.26 * np.sin(2.0 * math.pi * 2217.0 * t)
        + 0.18 * np.sin(2.0 * math.pi * 3322.0 * t)
    ) * env
    air = bpf_sos(rng.standard_normal(n), 1800.0, 7500.0) * env * 0.35
    sub = np.sin(2.0 * math.pi * (95.0 - 45.0 * (t / dur)) * t) * env_attack_decay(n, 0.015, 0.09) * 0.55
    return pan_stereo(np.tanh((chime + air + sub) * 1.2) * 0.70, np.linspace(-0.25, 0.25, n))


def synth_resilin_tension_riser(dur: float = 1.65) -> np.ndarray:
    """Pleural resilin composite spring coiling up under thoracic tension before launch."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur
    f_inst = 155.0 + 620.0 * (u ** 2.1)
    ph = 2.0 * math.pi * np.cumsum(f_inst) / SR
    # Sudden cutoff right at u=0.98 for the Pre-Launch Sub-Vacuum!
    env = (u ** 1.7) * (1.0 - np.clip((u - 0.93) / 0.07, 0.0, 1.0))
    sig = (0.55 * np.sin(ph) + 0.25 * np.sin(2.0 * ph) + 0.14 * np.sin(3.01 * ph)) * env * 0.42
    return pan_stereo(sig, np.linspace(-0.22, -0.05, n))


def synth_400g_ballistic_launch(rng: np.random.Generator) -> np.ndarray:
    """
    Signature `400 G` Planthopper Detonation (`t = 11.07s`):
      - Layer 1 (0..4ms): Supersonic chitin gear-release snap (`3.5kHz..9kHz` transient)
      - Layer 2 (4..140ms): `44 Hz -> 23 Hz` visceral chest sub-punch + `92 Hz` leaf-recoil whip twang
      - Layer 3 (20..480ms): Sparkling micro-dewdrop scatter (`5kHz..12kHz` water droplet pings)
    """
    n = int(0.62 * SR)
    t = np.arange(n, dtype=np.float64) / SR

    snap = hpf_sos(rng.standard_normal(n), 3200.0) * env_exp(n, 0.0024) * 1.05
    pneumatic = bpf_sos(rng.standard_normal(n), 420.0, 2400.0) * env_exp(n, 0.024) * 0.85

    f_sub = 58.0 * np.exp(-t / 0.085) + 23.0
    sub_punch = np.sin(2.0 * math.pi * np.cumsum(f_sub) / SR) * env_attack_decay(n, 0.003, 0.105) * 0.95

    # Elastic leaf stem recoil twang (92 Hz -> 76 Hz underdamped oscillation)
    leaf_twang = (
        np.sin(2.0 * math.pi * (78.0 + 16.0 * np.exp(-t / 0.09)) * t)
        * env_attack_decay(n, 0.008, 0.16)
        * (0.65 + 0.35 * np.sin(2.0 * math.pi * 13.5 * t))
        * 0.42
    )

    mono_core = np.tanh((snap + pneumatic + sub_punch + leaf_twang) * 1.55) * 0.88
    out = pan_stereo(mono_core, -0.22)

    # Layer 3: 6 scattering micro-dewdrops across stereo field!
    for d_onset, d_freq, d_pan in [
        (0.032, 5400.0, -0.45),
        (0.068, 7200.0, +0.32),
        (0.115, 6100.0, -0.18),
        (0.175, 8400.0, +0.52),
        (0.240, 4900.0, -0.35),
        (0.315, 6800.0, +0.22),
    ]:
        dn = int(0.045 * SR)
        dt = np.arange(dn, dtype=np.float64) / SR
        # Rising bubble/droplet chirp
        df = d_freq * (1.0 + 0.42 * (dt / 0.045))
        drop = np.sin(2.0 * math.pi * np.cumsum(df) / SR) * env_exp(dn, 0.0075) * 0.20
        add_clip(out, pan_stereo(drop, d_pan), d_onset, gain=1.0)

    return out


def synth_binaural_spoke_doppler(rng: np.random.Generator, dur: float = 2.15) -> np.ndarray:
    """
    FPV Chase past the CarbonFrameBike (`Left -> Center -> Right` stereo trajectory)
    with moving-window Doppler wind + rapid chrome bicycle spoke aero-pass!
    """
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur

    raw = rng.standard_normal(n)
    wind = np.zeros(n)
    win = int(0.012 * SR)
    for i in range(0, n, win):
        j = min(n, i + win)
        s = i / n
        # Peak Doppler pass right past the center bicycle wheel spokes around s = 0.46!
        doppler = math.exp(-(((s - 0.46) / 0.24) ** 2))
        fc = 280.0 + 2250.0 * doppler
        chunk = bpf_sos(raw[max(0, i - win) : j], fc * 0.55, min(9200.0, fc * 1.7))
        wind[i:j] = chunk[-(j - i) :]

    # Subtle 14-spoke rapid aero-flutter as camera slices past the wheel (`s = 0.28..0.66`)
    spoke_mask = np.exp(-(((u - 0.46) / 0.16) ** 2))
    spoke_mod = 1.0 + 0.48 * spoke_mask * np.sin(2.0 * math.pi * 24.0 * t)
    env = np.sin(math.pi * u) ** 0.85
    mono = np.tanh(wind * spoke_mod * env * 0.95) * 0.62

    pan_traj = np.linspace(-0.72, +0.72, n)
    return pan_stereo(mono, pan_traj)


def synth_tarsal_landing(rng: np.random.Generator) -> np.ndarray:
    """Crisp 6-claw chitinous touchdown + damp stone/foliage micro-settle at 1.00 m."""
    n = int(0.18 * SR)
    t = np.arange(n, dtype=np.float64) / SR
    claw = bpf_sos(rng.standard_normal(n), 1800.0, 6500.0) * env_exp(n, 0.0028) * 0.72
    thud = np.sin(2.0 * math.pi * (145.0 * np.exp(-t / 0.025) + 52.0) * t) * env_exp(n, 0.022) * 0.65
    rustle = bpf_sos(rng.standard_normal(n), 900.0, 4200.0) * env_attack_decay(n, 0.012, 0.045) * 0.28
    return pan_stereo(np.tanh((claw + thud + rustle) * 1.35) * 0.72, +0.42)


def synth_gearless_misfire_and_spin(rng: np.random.Generator, spin_dur: float = 1.75) -> np.ndarray:
    """
    `S04` Asymmetric `2.4 ms` Desync Failure:
      - Staggered double-snap misfire + harsh chitin tooth-slip grind
      - Rapid `15 Hz` binaural spinning flutter (`Left <-> Right` corkscrew tumble)
    """
    n = int(spin_dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / spin_dur

    # Left leg fires at t=0, Right leg misfires clumsy & late at t=0.085s with tooth-slip!
    snap_1 = hpf_sos(rng.standard_normal(n), 2800.0) * env_exp(n, 0.0022) * 0.85
    slip_grind = (
        bpf_sos(rng.standard_normal(n), 1400.0, 4800.0)
        * (0.5 + 0.5 * np.sin(2.0 * math.pi * 165.0 * t))
        * env_attack_decay(n, 0.005, 0.065)
        * 0.80
    )

    misfire_2 = np.zeros(n)
    m0 = int(0.085 * SR)
    rem = n - m0
    misfire_2[m0:] = bpf_sos(rng.standard_normal(rem), 950.0, 3800.0) * env_exp(rem, 0.012) * 0.75

    # Chaotic off-axis corkscrew air flutter (15.5 Hz amplitude modulation + binaural pan spin!)
    flutter_env = env_attack_decay(n, 0.06, 0.65) * (1.0 - smoothstep_np(0.82, 1.0, u))
    air_spin = (
        bpf_sos(rng.standard_normal(n), 420.0, 2900.0)
        * (0.55 + 0.45 * np.sin(2.0 * math.pi * 15.5 * t))
        * flutter_env
        * 0.62
    )
    warn_sub = np.sin(2.0 * math.pi * (82.0 - 28.0 * u) * t) * env_attack_decay(n, 0.01, 0.28) * 0.55

    core_st = pan_stereo(np.tanh((snap_1 + slip_grind + misfire_2 + warn_sub) * 1.45) * 0.78, -0.15)
    spin_st = pan_stereo(air_spin, 0.78 * np.sin(2.0 * math.pi * 6.5 * t))
    return core_st + spin_st


def smoothstep_np(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / max(1e-9, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# ==============================================================================
# DRY VOICEOVER EXTRACTION & FULL STUDIO MASTER MIXER
# ==============================================================================

def align_dry_vo_to_reference(vo_wav_paths, ref_master_wav, duration_sec: float = 18.400) -> np.ndarray:
    """
    Extracts 100% pure studio-dry narration phrases from raw TTS stems and aligns each
    phrase to sub-millisecond accuracy against `ref_master_wav` via normalized cross-correlation.
    """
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

        # Segment spoken phrases (> 8e-3 threshold, 180ms min pause)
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


def build_cinematic_tension_bed(duration_sec: float, vacuum_windows=None) -> np.ndarray:
    """
    Subtle, hypnotic Hans-Zimmer / NatGeo dark macro underscore (`44 Hz` warm sub-pulse +
    `110/165 Hz` organic glass pad) that ducks `-18 dB` into a **Pre-Impact Sub-Vacuum**
    right before key physical detonations!
    """
    n = int(round(duration_sec * SR))
    t = np.arange(n, dtype=np.float64) / SR

    sub_drone = 0.34 * np.sin(2.0 * math.pi * 44.0 * t) * (0.78 + 0.22 * np.sin(2.0 * math.pi * 0.42 * t))
    pad_l = 0.16 * np.sin(2.0 * math.pi * 110.0 * t + 0.2 * np.sin(2.0 * math.pi * 0.3 * t)) + 0.09 * np.sin(
        2.0 * math.pi * 164.81 * t
    )
    pad_r = 0.16 * np.sin(2.0 * math.pi * 110.35 * t) + 0.09 * np.sin(
        2.0 * math.pi * 165.15 * t + 0.3 * np.cos(2.0 * math.pi * 0.27 * t)
    )
    bed = np.stack([sub_drone + pad_l, sub_drone + pad_r], axis=-1) * 0.14

    if vacuum_windows:
        vac_env = np.ones(n, dtype=np.float64)
        for v_start, v_peak, v_end in vacuum_windows:
            drop = smoothstep_np(v_start, v_peak, t) * (1.0 - smoothstep_np(v_peak, v_end, t))
            vac_env *= 1.0 - 0.88 * drop  # -18.4 dB sub-vacuum suck!
        bed *= vac_env[:, None]

    return bed


def master_v17_soundtrack(
    dry_vo_mono: np.ndarray,
    sfx_stereo: np.ndarray,
    bed_stereo: np.ndarray,
    out_wav_path: str,
    target_lufs: float = -14.0,
    fade_in_sec: float = 0.06,
    fade_out_sec: float = 0.28,
) -> dict:
    """
    Applies Spotify `pedalboard` broadcast vocal chain, stereo Foley room glue, automatic
    voice-presence sidechain ducking (`-4.2 dB`), ITU-R BS.1770-4 `-14.0 LUFS` normalization,
    and `-1.0 dBTP` brickwall limiting.
    """
    n = len(dry_vo_mono)
    assert sfx_stereo.shape == (n, 2) and bed_stereo.shape == (n, 2)

    # 1. Polish studio dry VO via Pedalboard
    vo_board = Pedalboard(
        [
            HighpassFilter(cutoff_frequency_hz=82.0),
            LowShelfFilter(cutoff_frequency_hz=175.0, gain_db=1.4, q=0.75),
            PeakFilter(cutoff_frequency_hz=3450.0, gain_db=1.8, q=1.1),
            Compressor(threshold_db=-19.0, ratio=2.6, attack_ms=6.0, release_ms=95.0),
        ]
    )
    vo_proc = vo_board(dry_vo_mono.astype(np.float32), SR).astype(np.float64)
    vo_st = np.stack([vo_proc, vo_proc], axis=-1)

    # 2. Glue stereo Foley bus with subtle acoustic room reflections
    sfx_board = Pedalboard(
        [
            HighpassFilter(cutoff_frequency_hz=26.0),
            Reverb(room_size=0.20, damping=0.68, wet_level=0.09, dry_level=0.95, width=0.85),
            Compressor(threshold_db=-14.0, ratio=2.2, attack_ms=4.0, release_ms=80.0),
        ]
    )
    sfx_glued = sfx_board(np.ascontiguousarray(sfx_stereo.T, dtype=np.float32), SR).T.astype(np.float64)

    # 3. Voice-presence sidechain ducking: duck background bed -5.5 dB and SFX -3.2 dB during active speech,
    #    while letting SFX punch at 100% full glory in every micro-pause!
    vo_pow = np.maximum(0.0, uniform_filter1d(vo_proc * vo_proc, size=int(0.065 * SR)))
    vo_env = np.sqrt(vo_pow)
    speech_gate = np.clip(vo_env / 0.045, 0.0, 1.0)
    speech_smooth = np.clip(uniform_filter1d(speech_gate, size=int(0.11 * SR)), 0.0, 1.0)

    sfx_ducked = sfx_glued * (1.0 - 0.28 * speech_smooth)[:, None]
    bed_ducked = bed_stereo * (1.0 - 0.46 * speech_smooth)[:, None]

    mix = vo_st * 0.92 + sfx_ducked * 0.72 + bed_ducked

    # 4. Clean cinema fade-in / fade-out
    fi = int(round(fade_in_sec * SR))
    fo = int(round(fade_out_sec * SR))
    if fi > 0:
        mix[:fi] *= np.linspace(0.0, 1.0, fi)[:, None]
    if fo > 0:
        mix[-fo:] *= (0.5 - 0.5 * np.cos(np.linspace(math.pi, 0.0, fo)))[:, None]

    # 5. Exact ITU-R BS.1770-4 Loudness Normalization (-14.0 LUFS) + Pedalboard BrickwallLimiter (-1.0 dBTP)
    #    CRITICAL: Use `BrickwallLimiter` (NOT `Limiter`, which applies forced JUCE makeup gain to 0 dBFS!)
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

    # Re-trim tiny post-limiter LUFS drift if > 0.15 LU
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
    os.makedirs(os.path.dirname(os.path.abspath(out_wav_path)), exist_ok=True)
    sf.write(out_wav_path, mastered, SR, subtype="PCM_24")

    return {
        "out_wav": out_wav_path,
        "integrated_lufs": round(post_lufs, 2),
        "true_peak_db": round(peak_dbtp, 2),
        "duration_sec": round(n / SR, 3),
    }
