#!/usr/bin/env python3
"""
Monarch V17 Ultra Pilot — Psychoacoustic 3-Layer Binaural Foley & Pedalboard Master Builder
===========================================================================================
Builds `/tmp/v17_pilot_build/v17_ultra_master_18_4s.wav` (`48 kHz`, `24-bit`, `-14.0 LUFS`):
  1. Sub-millisecond cross-correlated pure studio-dry VO (`vo_01.wav` + `vo_02.wav`)
  2. Pre-Impact Sub-Vacuum tension underscore (`-18 dB` drops before `11.07s` launch & `16.53s` misfire)
  3. Frame-synced 3-layer physical modal Foley across all 8 shots (`S01A`..`S04`)
  4. Voice-presence sidechain ducking + Spotify `pedalboard` + `pyloudnorm` studio mastering
"""
import json
import os
import sys
import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "sdk"))

from monarch_blender_v16.eargasm_sfx_engine import (
    SR,
    add_clip,
    align_dry_vo_to_reference,
    bpf_sos,
    build_cinematic_tension_bed,
    env_attack_decay,
    master_v17_soundtrack,
    pan_stereo,
    synth_400g_ballistic_launch,
    synth_binaural_spoke_doppler,
    synth_chitin_gear_click,
    synth_gearless_misfire_and_spin,
    synth_horology_tick,
    synth_macro_dive_whoosh,
    synth_matchcut_shimmer,
    synth_resilin_tension_riser,
    synth_tarsal_landing,
)

BUILD_DIR = "/tmp/v17_pilot_build"
OUT_WAV = os.path.join(BUILD_DIR, "v17_ultra_master_18_4s.wav")
OUT_MANIFEST = os.path.join(BUILD_DIR, "v17_sfx_events_manifest.json")
DURATION = 18.400  # 552 frames @ 30.00 fps


def main():
    os.makedirs(BUILD_DIR, exist_ok=True)
    rng = np.random.default_rng(17042)
    n_samples = int(round(DURATION * SR))

    vo_stems = [
        os.path.join(REPO_ROOT, ".cache/planthopper_v15/vo/vo_01.wav"),
        os.path.join(REPO_ROOT, ".cache/planthopper_v15/vo/vo_02.wav"),
    ]
    ref_wav = os.path.join(REPO_ROOT, ".cache/planthopper_v15/master_audio_planthopper_v15.wav")
    print("[V17 Audio] Extracting & sub-ms cross-correlating pure studio-dry VO stems...")
    dry_vo = align_dry_vo_to_reference(vo_stems, ref_wav, duration_sec=DURATION)

    # Pre-Launch Sub-Vacuum drops right before f=332 (11.07s) and f=496 (16.53s)!
    vacuum_windows = [
        (10.55, 11.04, 11.16),  # S03A->S03B pre-400G launch sub-vacuum
        (16.18, 16.50, 16.62),  # S04 pre-misfire sub-vacuum
    ]
    bed = build_cinematic_tension_bed(DURATION, vacuum_windows=vacuum_windows)
    sfx = np.zeros((n_samples, 2), dtype=np.float64)
    events_log = []

    def log_ev(t_sec, name, desc):
        events_log.append({"frame": int(round(t_sec * 30)), "time_s": round(t_sec, 3), "event": name, "detail": desc})

    # --- S01A (0.00s..2.27s): Subtle morning leaf breeze + tiny tarsal micro-steps ---
    breeze_n = int(2.3 * SR)
    breeze = bpf_sos(rng.standard_normal(breeze_n), 450.0, 2100.0) * env_attack_decay(breeze_n, 0.4, 1.1) * 0.08
    add_clip(sfx, pan_stereo(breeze, -0.20), 0.05)
    for step_t, p in [(0.42, -0.15), (0.88, +0.12), (1.55, -0.08)]:
        add_clip(sfx, synth_chitin_gear_click(rng, freq_base=4200.0, pan=p), step_t, gain=0.26)
    log_ev(0.05, "S01A_MACRO_AMBIENCE", "Subtle morning leaf air + delicate chitin antenna/tarsal micro-ticks")

    # --- S01B (2.30s..4.70s): Hindleg cocking clicks + Zack-D Infinite Macro Dive Whoosh ---
    for idx, ct in enumerate(np.linspace(2.65, 3.75, 5)):
        add_clip(sfx, synth_chitin_gear_click(rng, freq_base=2750.0 + idx * 180.0, pan=-0.12), float(ct), gain=0.42)
    add_clip(sfx, synth_macro_dive_whoosh(rng, dur=0.92), 3.98, gain=0.95)
    log_ev(3.98, "S01B_ZACKD_MACRO_DIVE", "Accelerating sub-bass + air-whip dive straight into hindleg seam")

    # --- S02A (4.73s..6.40s): 28,800 vph Swiss Horological Escapement Ticks (8 ticks/sec) ---
    t_tick = 4.76
    while t_tick < 6.36:
        pj = float(rng.uniform(0.96, 1.04))
        add_clip(sfx, synth_horology_tick(rng, pitch_jitter=pj), t_tick, gain=0.72)
        t_tick += 0.125
    log_ev(4.76, "S02A_SWISS_ESCAPEMENT_8HZ", "Crisp 4.4kHz + 11.7kHz 18k-gold horological pallet-fork ticks")

    # --- S02A -> S02B (6.32s..6.84s): Optical Flash Match-Cut Shimmer ---
    add_clip(sfx, synth_matchcut_shimmer(rng, dur=0.52), 6.30, gain=0.85)
    log_ev(6.30, "S02_OPTICAL_MATCHCUT", "Harmonic crystal flash + sub pulse into Electron Microscope")

    # --- S02B (6.43s..8.77s): SEM Chamber Sub-Hum + Speed-Ramped 25um Chitin Gear Ratchets ---
    sem_n = int(2.30 * SR)
    sem_t = np.arange(sem_n, dtype=np.float64) / SR
    sem_hum = (0.55 * np.sin(2.0 * np.pi * 38.0 * sem_t) + 0.25 * np.sin(2.0 * np.pi * 76.0 * sem_t)) * env_attack_decay(
        sem_n, 0.20, 1.35
    ) * 0.24
    add_clip(sfx, pan_stereo(sem_hum, 0.0), 6.45, gain=1.0)
    # Tooth-by-tooth engagement slows down in bullet-time around 7.3s..8.0s, then accelerates!
    tooth_times = [6.62, 6.76, 6.92, 7.12, 7.38, 7.68, 7.98, 8.20, 8.38, 8.54]
    for idx, tt in enumerate(tooth_times):
        pan_pos = -0.22 if idx % 2 == 0 else +0.22
        add_clip(sfx, synth_chitin_gear_click(rng, freq_base=2950.0 + 60.0 * idx, pan=pan_pos), tt, gain=0.68)
    log_ev(7.38, "S02B_SEM_BULLETTIME_MESH", "Bullet-time 25um sclerotized trochanteral gear-tooth engagement")

    # --- S03A (8.80s..10.80s): Pleural Resilin Tension Coil + Pre-Launch Sub-Vacuum ---
    add_clip(sfx, synth_resilin_tension_riser(dur=1.68), 9.36, gain=0.82)
    for ct in [9.55, 9.95, 10.32]:
        add_clip(sfx, synth_chitin_gear_click(rng, freq_base=2500.0, pan=-0.25), ct, gain=0.45)
    log_ev(9.36, "S03A_RESILIN_COIL_VACUUM", "Rising pleural spring tension -> -18dB pre-launch sub-vacuum at 11.04s")

    # --- S03B (11.07s / f=332): 400G Catapult Detonation + Dewdrop Scatter + FPV Spoke Doppler! ---
    add_clip(sfx, synth_400g_ballistic_launch(rng), 11.065, gain=1.05)
    add_clip(sfx, synth_binaural_spoke_doppler(rng, dur=2.25), 11.12, gain=0.88)
    log_ev(11.065, "S03B_400G_DETONATION_FPV", "400G snap + leaf recoil twang + 6 dewdrop pings + L->R spoke Doppler")

    # --- S03C (15.07s / f=452): Hero 1.00m Parabolic Touchdown ---
    add_clip(sfx, synth_tarsal_landing(rng), 15.065, gain=0.88)
    log_ev(15.065, "S03C_1M_TOUCHDOWN", "Crisp 6-claw tarsal catch + damp Cambridge stone micro-settle")

    # --- S04 (15.97s..18.40s): Crouch Coil -> Asymmetric 2.4ms Misfire & Binaural Spin Tumble ---
    add_clip(sfx, synth_resilin_tension_riser(dur=0.52), 16.00, gain=0.65)
    add_clip(sfx, synth_gearless_misfire_and_spin(rng, spin_dur=1.78), 16.53, gain=0.96)
    log_ev(16.53, "S04_ASYMMETRIC_YAW_TUMBLE", "Staggered misfire tooth-slip grind + 15.5Hz binaural corkscrew spin")

    stats = master_v17_soundtrack(
        dry_vo_mono=dry_vo,
        sfx_stereo=sfx,
        bed_stereo=bed,
        out_wav_path=OUT_WAV,
        target_lufs=-14.0,
        fade_in_sec=0.06,
        fade_out_sec=0.26,
    )
    stats["events"] = events_log
    with open(OUT_MANIFEST, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)
    print(f"[V17 Audio] Mastered -> {OUT_WAV} | LUFS={stats['integrated_lufs']} | Peak={stats['true_peak_db']} dBTP")


if __name__ == "__main__":
    main()
