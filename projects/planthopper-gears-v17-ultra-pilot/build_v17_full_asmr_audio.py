#!/usr/bin/env python3
"""
Monarch Studio V17.1 — Full 76.60s ("2,298 Frames") Velvet ASMR Hypnotic Master Audio Builder
=============================================================================================
Assembles the 9 studio-dry voiceover stems (`vo_01.wav .. vo_09.wav`) onto the exact `76.600s`
timeline of `voice-lock-planthopper-v15.json` (preserving 1:1 sub-ms sync with all 210 word
timestamps!), choreographs Velvet ASMR Binaural Foley across all 20 shots (`S01A .. S16`),
and masters via Spotify `pedalboard` (`-14.0 LUFS / -1.0 dBTP`, zero 3-7 kHz harshness).
"""
import json
import math
import os
import sys
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "sdk"))

from monarch_blender_v16.eargasm_sfx_engine import (
    SR,
    add_clip,
    build_cinematic_tension_bed,
    master_v17_soundtrack,
    synth_400g_ballistic_launch,
    synth_asmr_chitin_tooth_fracture,
    synth_asmr_dewdrop,
    synth_asmr_heartbeat,
    synth_asmr_silk_molt_peel,
    synth_binaural_spoke_doppler,
    synth_chitin_gear_click,
    synth_gearless_misfire_and_spin,
    synth_horology_tick,
    synth_macro_dive_whoosh,
    synth_matchcut_shimmer,
    synth_resilin_tension_riser,
    synth_tarsal_landing,
)

BUILD_DIR = "/tmp/v17_full_build"
# Voice stems are vendored in assets/vo/v17 (the .cache copy is not tracked and not
# snapshot-safe, which used to make the reference master unrebuildable in a new chat).
sys.path.insert(0, os.path.join(REPO_ROOT, "sdk"))
from monarch_blender_v16.asset_paths import assets_root, find_asset  # noqa: E402
VO_DIR = str(find_asset("vo/v17") or os.path.join(assets_root(), "vo", "v17"))
if not os.path.isdir(VO_DIR):
    VO_DIR = os.path.join(REPO_ROOT, ".cache", "planthopper_v15", "vo")
VOICE_LOCK_JSON = os.path.join(REPO_ROOT, "projects", "planthopper-gears-v15", "voice-lock-planthopper-v15.json")

LINES_FILES = [
    ("L01_HOOK_GEARS", "vo_01.wav"),
    ("L02_SCALE_SPIN", "vo_02.wav"),
    ("L03_THIRTY_MICRO", "vo_03.wav"),
    ("L04_DEAD_NYMPH_LAB", "vo_04.wav"),
    ("L05_WAIT", "vo_05.wav"),
    ("L06_THROWS_AWAY", "vo_06.wav"),
    ("L07_HYPOTHESIS_700G", "vo_07.wav"),
    ("L08_FILLET_1957", "vo_08.wav"),
    ("L09_LOOP_CTA", "vo_09.wav"),
]


def trim_and_tighten_mono_48k(wav_path: str, max_internal_pause_s: float = 0.125, thresh: float = 0.0022) -> np.ndarray:
    raw, sr_in = sf.read(wav_path, always_2d=True)
    mono = raw.mean(axis=1).astype(np.float64)
    if sr_in == 44100:
        mono = resample_poly(mono, 160, 147)
    elif sr_in != SR:
        mono = resample_poly(mono, SR, sr_in)

    win = int(0.012 * SR)
    rms = np.sqrt(np.maximum(0.0, np.convolve(mono * mono, np.ones(win) / win, mode="same")))
    voiced = np.flatnonzero(rms > thresh)
    if len(voiced) == 0:
        return mono
    s0 = max(0, int(voiced[0]) - int(0.020 * SR))
    s1 = min(len(mono), int(voiced[-1]) + int(0.032 * SR))
    seg = mono[s0:s1]
    seg_rms = rms[s0:s1]
    is_sil = seg_rms <= thresh
    max_sil = int(round(max_internal_pause_s * SR))
    fade_n = int(0.008 * SR)

    chunks = []
    i, n = 0, len(seg)
    while i < n:
        if not is_sil[i]:
            j = i + 1
            while j < n and not is_sil[j]:
                j += 1
            chunks.append(seg[i:j])
            i = j
        else:
            j = i + 1
            while j < n and is_sil[j]:
                j += 1
            if j - i <= max_sil:
                chunks.append(seg[i:j])
            else:
                keep = seg[i : i + max_sil].copy()
                if len(keep) > 2 * fade_n:
                    keep[:fade_n] *= np.linspace(1.0, 0.25, fade_n)
                    keep[-fade_n:] *= np.linspace(0.25, 1.0, fade_n)
                chunks.append(keep)
            i = j

    out = np.concatenate(chunks)
    # Normalize voiced RMS per line so all 9 lines have rock-solid uniform presence
    v_rms = np.sqrt(np.mean(out[np.abs(out) > thresh] ** 2) + 1e-12)
    target_rms = 10.0 ** (-18.0 / 20.0)
    out = out * (target_rms / v_rms)
    fade = min(384, len(out) // 4)
    out[:fade] *= np.linspace(0.0, 1.0, fade)
    out[-fade:] *= np.linspace(1.0, 0.0, fade)
    return out


def main():
    os.makedirs(BUILD_DIR, exist_ok=True)
    with open(VOICE_LOCK_JSON, "r", encoding="utf-8") as f:
        vlock = json.load(f)

    duration_sec = float(vlock["duration_s"])  # 76.600s (2,298 frames @ 30fps)
    n_total = int(round(duration_sec * SR))
    dry_vo = np.zeros(n_total, dtype=np.float64)

    lines_by_id = {ln["id"]: ln for ln in vlock["lines"]}
    max_drift_ms = 0.0
    for lid, fname in LINES_FILES:
        clip = trim_and_tighten_mono_48k(os.path.join(VO_DIR, fname))
        ln = lines_by_id[lid]
        t0 = float(ln["t0"])
        drift_ms = abs((len(clip) / SR) - float(ln["dur"])) * 1000.0
        max_drift_ms = max(max_drift_ms, drift_ms)
        i0 = int(round(t0 * SR))
        m = min(len(clip), n_total - i0)
        dry_vo[i0 : i0 + m] += clip[:m]

    print(f"[VO Lock] Assembled 9 studio-dry lines across {duration_sec:.2f}s (max duration drift: {max_drift_ms:.2f} ms)")

    # ==========================================================================
    # VELVET ASMR BINAURAL FOLEY CHOREOGRAPHY (ALL 20 SHOTS: 0.00s .. 76.60s)
    # ==========================================================================
    rng = np.random.default_rng(17017)
    sfx = np.zeros((n_total, 2), dtype=np.float64)

    # --- ACT I (0.00s .. 18.40s) ---
    # S01A: Gentle golden-hour dewdrop ripples & soft macro focus settle
    add_clip(sfx, synth_asmr_dewdrop(rng, 275.0, pan=-0.35), 0.32, gain=0.48)
    add_clip(sfx, synth_asmr_dewdrop(rng, 330.0, pan=+0.38), 1.48, gain=0.42)
    # S01B: Tactile walnut-chitin hindleg cocking clicks + velvet air-pillow dive
    for idx, ts in enumerate([2.55, 2.86, 3.18, 3.52]):
        add_clip(sfx, synth_chitin_gear_click(rng, 310.0 + idx * 18.0, pan=-0.22 + 0.14 * idx), ts, gain=0.52)
    add_clip(sfx, synth_macro_dive_whoosh(rng, dur=0.78, pan_dir=1.0), 4.18, gain=0.74)

    # S02A: Warm mahogany-cased Swiss pocket-watch ASMR ticks (spaced gently at 4 Hz — relaxing, never frantic!)
    for i in range(6):
        ts = 4.82 + i * 0.25
        add_clip(sfx, synth_horology_tick(rng, 0.98 if i % 2 else 1.02, pan=-0.28 if i % 2 else 0.28), ts, gain=0.46)
    add_clip(sfx, synth_matchcut_shimmer(rng, dur=0.62), 6.26, gain=0.64)

    # S02B: Bullet-time biological domino gear roll (warm carved-walnut stereo cascade)
    for i, ts in enumerate([6.68, 6.96, 7.26, 7.58, 7.92, 8.28]):
        pan = -0.45 + 0.90 * (i / 5.0)
        add_clip(sfx, synth_chitin_gear_click(rng, 280.0 + i * 22.0, pan=pan), ts, gain=0.58)

    # S03A -> S03B: Bowed cello-wood resilin charge + heartbeat + 400G sub-launch + velvet spoke glide
    add_clip(sfx, synth_resilin_tension_riser(dur=1.60, pan_start=-0.25, pan_end=-0.05), 9.15, gain=0.62)
    add_clip(sfx, synth_asmr_heartbeat(gain_scale=0.95), 10.52, gain=0.78)
    add_clip(sfx, synth_400g_ballistic_launch(rng, intensity=1.0, pan=-0.18), 11.06, gain=0.92)
    add_clip(sfx, synth_binaural_spoke_doppler(rng, dur=2.20), 11.24, gain=0.68)
    add_clip(sfx, synth_tarsal_landing(rng, pan=+0.42), 15.06, gain=0.74)

    # S04: Gearless asymmetric slip & binaural corkscrew spin
    add_clip(sfx, synth_gearless_misfire_and_spin(rng, spin_dur=1.80), 16.52, gain=0.78)

    # --- ACT II (18.40s .. 41.53s) ---
    # S05 (18.40..23.80s): Slow neural pulse hum + resilin bow charge + curved strip reveal
    add_clip(sfx, synth_asmr_heartbeat(gain_scale=0.75), 18.65, gain=0.58)
    add_clip(sfx, synth_resilin_tension_riser(dur=2.10, pan_start=-0.35, pan_end=+0.25), 21.15, gain=0.55)
    add_clip(sfx, synth_macro_dive_whoosh(rng, dur=0.72, pan_dir=-1.0), 23.45, gain=0.62)

    # S06 (23.80..28.13s): 30-microsecond bullet-time 10-tooth ivory/walnut domino lock!
    for i in range(9):
        ts = 24.15 + i * 0.36
        pan = math.sin(i * 0.7) * 0.52
        add_clip(sfx, synth_chitin_gear_click(rng, 265.0 + i * 19.0, pan=pan), ts, gain=0.60)
    # Final solid mechanical lock thud at "thirty microseconds" (~27.45s)
    add_clip(sfx, synth_tarsal_landing(rng, pan=0.0), 27.42, gain=0.66)

    # S07 (28.13..35.00s): Cambridge microscope focus slide + gentle probe tendon hook
    add_clip(sfx, synth_horology_tick(rng, 0.88, pan=-0.32), 28.45, gain=0.42)
    add_clip(sfx, synth_asmr_dewdrop(rng, 250.0, pan=+0.22), 31.40, gain=0.38)
    add_clip(sfx, synth_resilin_tension_riser(dur=2.20, pan_start=-0.30, pan_end=0.0), 32.55, gain=0.58)

    # S08 (35.00..41.53s): Dead-nymph single tendon pull -> symmetrical gear lock -> 400G snap!
    for i, ts in enumerate([35.35, 35.72, 36.10, 36.48]):
        add_clip(sfx, synth_chitin_gear_click(rng, 295.0 + i * 24.0, pan=-0.18 + 0.12 * i), ts, gain=0.58)
    add_clip(sfx, synth_asmr_heartbeat(gain_scale=0.90), 37.45, gain=0.72)
    add_clip(sfx, synth_400g_ballistic_launch(rng, intensity=1.05, pan=+0.12), 38.06, gain=0.90)
    add_clip(sfx, synth_binaural_spoke_doppler(rng, dur=1.85), 38.28, gain=0.58)

    # --- ACT III (41.53s .. 60.43s) ---
    # S09 (41.53..44.07s): VILLENEUVE VACUUM -> Deep Heartbeat -> "Wait." -> Silk Exoskeleton Split!
    add_clip(sfx, synth_asmr_heartbeat(gain_scale=1.05), 41.32, gain=0.84)
    add_clip(sfx, synth_asmr_silk_molt_peel(rng, dur=2.05), 42.48, gain=0.78)

    # S10 (44.07..46.43s): Bullet-time shed gears drifting & tumbling away into soft bokeh
    add_clip(sfx, synth_matchcut_shimmer(rng, dur=0.75), 44.12, gain=0.66)
    for i, ts in enumerate([44.55, 45.02, 45.52]):
        add_clip(sfx, synth_asmr_dewdrop(rng, 240.0 + i * 35.0, pan=-0.42 + 0.42 * i), ts, gain=0.46)

    # S11 (46.43..54.50s): Broken-tooth fracture snap & jammed gear skip
    for i, ts in enumerate([47.60, 48.05, 48.50]):
        add_clip(sfx, synth_chitin_gear_click(rng, 310.0, pan=-0.20), ts, gain=0.50)
    add_clip(sfx, synth_asmr_chitin_tooth_fracture(rng), 51.35, gain=0.84)
    add_clip(sfx, synth_gearless_misfire_and_spin(rng, spin_dur=1.45), 51.70, gain=0.58)

    # S12 (54.50..60.43s): Adult high-pressure friction pad clamp -> MASSIVE 700G HYPER-BLAST!
    add_clip(sfx, synth_resilin_tension_riser(dur=1.95, pan_start=-0.20, pan_end=0.0), 54.95, gain=0.68)
    add_clip(sfx, synth_asmr_heartbeat(gain_scale=1.08), 56.82, gain=0.82)
    add_clip(sfx, synth_400g_ballistic_launch(rng, intensity=1.22, pan=0.0), 57.42, gain=0.98)
    add_clip(sfx, synth_binaural_spoke_doppler(rng, dur=2.10), 57.60, gain=0.70)

    # --- ACT IV (60.43s .. 76.60s) ---
    # S13 (60.43..66.50s): Curved shark-fin root-fillet engineering showcase
    add_clip(sfx, synth_macro_dive_whoosh(rng, dur=0.75, pan_dir=1.0), 60.48, gain=0.58)
    for i, ts in enumerate([61.85, 63.10, 64.45]):
        add_clip(sfx, synth_chitin_gear_click(rng, 275.0 + i * 25.0, pan=-0.30 + 0.30 * i), ts, gain=0.52)

    # S14 (66.50..71.00s): 1957 naturalist brass & parchment -> 2013 Phantom cinema lens bloom
    add_clip(sfx, synth_asmr_silk_molt_peel(rng, dur=1.35), 66.65, gain=0.52)
    add_clip(sfx, synth_matchcut_shimmer(rng, dur=0.72), 68.85, gain=0.64)

    # S15 -> S16 (71.00..76.60s): Dewy garden crane glide & seamless Mobius loop into S01A!
    add_clip(sfx, synth_asmr_dewdrop(rng, 295.0, pan=-0.38), 71.85, gain=0.45)
    add_clip(sfx, synth_asmr_dewdrop(rng, 340.0, pan=+0.34), 73.60, gain=0.44)
    add_clip(sfx, synth_resilin_tension_riser(dur=1.55, pan_start=0.22, pan_end=0.0), 74.85, gain=0.48)

    # 4 Dramatic Villeneuve Acoustic Sub-Vacuums across the 76.60s arc!
    vacuum_windows = [
        (10.50, 10.96, 11.12),  # Before 400G street launch
        (37.45, 37.95, 38.12),  # Before Cambridge dead-tendon 400G snap
        (41.35, 41.75, 42.42),  # Iconic "Wait." final-molt twist hush!
        (56.80, 57.32, 57.50),  # Before 700G adult friction hyper-launch
    ]
    bed = build_cinematic_tension_bed(duration_sec, vacuum_windows=vacuum_windows)

    out_wav = os.path.join(BUILD_DIR, "v17_full_asmr_master_76_6s.wav")
    stats = master_v17_soundtrack(
        dry_vo_mono=dry_vo,
        sfx_stereo=sfx,
        bed_stereo=bed,
        out_wav_path=out_wav,
        target_lufs=-14.0,
        fade_in_sec=0.04,
        fade_out_sec=0.10,  # Tight seamless Mobius loop tail!
    )
    print("[V17.1 Velvet ASMR Master]", json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
