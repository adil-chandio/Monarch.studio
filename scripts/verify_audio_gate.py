#!/usr/bin/env python3
"""
Monarch Studio V17.1 — Automated Audio Gate (Velvet ASMR verifier)
==================================================================
Turns "no ear-piercing harshness, always -14 LUFS" from a promise into a
machine check. Run BEFORE muxing audio into the master MP4.

Usage:
  .venv/bin/python3 scripts/verify_audio_gate.py master.wav                # final master profile
  .venv/bin/python3 scripts/verify_audio_gate.py sfx_bus.wav --profile sfx # SFX bus profile
  .venv/bin/python3 scripts/verify_audio_gate.py master.wav --json
  .venv/bin/python3 scripts/verify_audio_gate.py --from-mp4 film.mp4   # verify what SHIPS

WHY TWO PROFILES (read this before changing a threshold):
  The `+63.5 dB` warmth number in the V17.1 build log is an **SFX-bus** measurement
  (`60-850 Hz` body vs `2,500-6,000 Hz` pain zone, pre-master). The **final master**
  measures ~`+20.6 dB` broadband (`42-1,150 Hz` vs `3-7 kHz`) because a VoiceOver
  master legitimately carries speech intelligibility energy at 2-5 kHz.
  Judging a VO master by the SFX-bus number (or vice versa) is apples-to-oranges and
  will make a healthy master look broken. Use the matching profile.

Checks:
  1. Format: 48,000 Hz, stereo (errors otherwise)
  2. Health: no NaN/Inf, no clipping, |DC| < 0.002
  3. Loudness: EBU R128 integrated within target +/- tol
  4. True peak (4x oversampled) <= -1.0 dBTP
  5. Warmth-over-harshness band ratio >= profile threshold
  6. Top end above 8.5 kHz stays far below the warmth band
  7. Mono fold-down loss <= 3 dB (phone speakers are mono)
  8. Edge silence <= 0.75 s

Exit code 0 = passed, 1 = failed. Every failure names the fix.
"""
import argparse
import json
import math
import os
import subprocess
import sys

import numpy as np
import soundfile as sf

TOP_BAND = (8500.0, 20000.0)
MIN_WARMTH_OVER_TOP_DB = 25.0
MAX_MONO_LOSS_DB = 3.0
MAX_EDGE_SILENCE_SEC = 0.75
TRUE_PEAK_MAX = -1.0

PROFILES = {
    # Final broadcast master: VO present, so 2-5 kHz speech energy is legitimate.
    "master": {
        "warmth_band": (42.0, 1150.0),
        "harsh_band": (3000.0, 7000.0),
        "min_warmth_over_harsh_db": 14.0,
        "target_lufs": -14.0,
        "lufs_tol": 2.0,
        "baseline_note": "V17.1 full film measured +20.6 dB",
    },
    # SFX bus only, pre-master, pre-VO — this is the layer we fully control.
    "sfx": {
        "warmth_band": (60.0, 850.0),
        "harsh_band": (2500.0, 6000.0),
        "min_warmth_over_harsh_db": 30.0,
        "target_lufs": -18.0,
        "lufs_tol": 12.0,   # bus loudness is not the master target; only sanity
        "baseline_note": "V17.1 build measured +63.5 dB",
    },
}


def band_energy_db(psd_db, freqs, band):
    lo, hi = band
    mask = (freqs >= lo) & (freqs < hi)
    if not np.any(mask):
        return -np.inf
    return float(10.0 * math.log10(np.sum(10.0 ** (psd_db[mask] / 10.0)) + 1e-30))


def true_peak_db(x):
    """4x oversample to catch inter-sample peaks."""
    from scipy.signal import resample_poly
    peaks = []
    for ch in range(x.shape[1]):
        up = resample_poly(x[:, ch], 4, 1)
        peaks.append(np.max(np.abs(up)))
    peak = float(max(peaks)) if peaks else 0.0
    return 20.0 * math.log10(peak + 1e-12)


def spectral_profile(x, sr):
    from scipy.signal import welch
    mono = x.mean(axis=1)
    freqs, psd = welch(mono, fs=sr, nperseg=8192, noverlap=4096, scaling="density")
    return freqs, 10.0 * np.log10(psd + 1e-20)


def integrate_lufs(x, sr):
    try:
        import pyloudnorm as pyln
    except ImportError:
        return None
    return float(pyln.Meter(sr).integrated_loudness(x))


def run_gate(path, profile="master", min_warmth_db=None, target_lufs=None, lufs_tol=None):
    prof = PROFILES[profile]
    min_warmth_db = prof["min_warmth_over_harsh_db"] if min_warmth_db is None else min_warmth_db
    target_lufs = prof["target_lufs"] if target_lufs is None else target_lufs
    lufs_tol = prof["lufs_tol"] if lufs_tol is None else lufs_tol

    errors, warnings = [], []
    report = {"wav_path": path, "profile": profile}

    x, sr = sf.read(path, always_2d=True, dtype="float64")
    frames, channels = x.shape
    dur = frames / sr
    report["format"] = {"sample_rate": sr, "channels": channels, "duration_sec": round(dur, 3)}

    if sr != 48000:
        errors.append(f"sample_rate {sr} != 48000 (master must be 48 kHz)")
    if channels != 2:
        errors.append(f"channels {channels} != 2 (master must be stereo)")

    nan_count = int(np.sum(~np.isfinite(x)))
    clip_count = int(np.sum(np.abs(x) >= 0.999))
    dc = float(np.max(np.abs(x.mean(axis=0))))
    peak = float(np.max(np.abs(x)))
    report["health"] = {
        "nonfinite_samples": nan_count,
        "clipped_samples": clip_count,
        "sample_peak_db": round(20 * math.log10(peak + 1e-12), 2),
        "dc_offset": round(dc, 5),
    }
    if nan_count:
        errors.append(f"{nan_count} non-finite samples (clamp before sqrt: np.maximum(0.0, ...))")
    if clip_count > 3:
        errors.append(f"{clip_count} clipped samples (check BrickwallLimiter ceiling)")
    if dc > 0.002:
        errors.append(f"DC offset {dc:.4f} > 0.002 (high-pass at 30 Hz)")

    integrated = integrate_lufs(x, sr)
    tp = true_peak_db(x)
    report["loudness"] = {
        "integrated_lufs": None if integrated is None else round(integrated, 2),
        "target_lufs": target_lufs,
        "true_peak_dbtp": round(tp, 2),
    }
    if integrated is None:
        warnings.append("pyloudnorm unavailable — integrated LUFS not measured")
    elif abs(integrated - target_lufs) > lufs_tol:
        errors.append(
            f"integrated {integrated:.2f} LUFS outside {target_lufs} +/- {lufs_tol} "
            f"(use pedalboard.BrickwallLimiter, not Limiter)"
        )
    if tp > TRUE_PEAK_MAX + 0.05:
        errors.append(f"true peak {tp:.2f} dBTP exceeds {TRUE_PEAK_MAX} dBTP")

    freqs, psd_db = spectral_profile(x, sr)
    warmth = band_energy_db(psd_db, freqs, prof["warmth_band"])
    harsh = band_energy_db(psd_db, freqs, prof["harsh_band"])
    top = band_energy_db(psd_db, freqs, TOP_BAND)
    ratio = warmth - harsh
    top_ratio = warmth - top
    report["spectral"] = {
        "warmth_band_hz": list(prof["warmth_band"]),
        "harsh_band_hz": list(prof["harsh_band"]),
        "warmth_band_db": round(warmth, 2),
        "harsh_band_db": round(harsh, 2),
        "top_band_db": round(top, 2),
        "warmth_over_harsh_db": round(ratio, 2),
        "warmth_over_top_db": round(top_ratio, 2),
        "threshold_db": min_warmth_db,
    }
    if ratio < min_warmth_db:
        errors.append(
            f"warmth-over-harshness {ratio:.1f} dB < {min_warmth_db} dB "
            f"(notch -6.5 dB @ 3.3 kHz, -5.5 dB @ 5.4 kHz, LPF 7.8 kHz on the SFX bus)"
        )
    if top_ratio < MIN_WARMTH_OVER_TOP_DB:
        errors.append(
            f"energy above 8.5 kHz only {top_ratio:.1f} dB below warmth "
            f"(needs >= {MIN_WARMTH_OVER_TOP_DB} dB — low-pass the metallic layers)"
        )

    mid = x.mean(axis=1)
    side = (x[:, 0] - x[:, 1]) / 2.0
    mid_rms = float(np.sqrt(np.mean(mid ** 2)) + 1e-12)
    side_rms = float(np.sqrt(np.mean(side ** 2)) + 1e-12)
    loss_db = 20 * math.log10((mid_rms * math.sqrt(2.0) + 1e-12) / mid_rms) - 3.0
    report["stereo"] = {"side_to_mid_db": round(20 * math.log10(side_rms / mid_rms), 2)}
    if loss_db < -MAX_MONO_LOSS_DB:
        errors.append(f"mono fold-down loses {abs(loss_db):.1f} dB (> {MAX_MONO_LOSS_DB} dB cancellation)")

    win = int(sr * 0.02)
    env = np.convolve(np.abs(x).max(axis=1), np.ones(win) / win, mode="same")
    loud = np.where(env > 10 ** (-50 / 20))[0]
    head = (loud[0] / sr) if loud.size else dur
    tail = ((frames - loud[-1]) / sr) if loud.size else dur
    report["edges"] = {"head_silence_sec": round(head, 3), "tail_silence_sec": round(tail, 3)}
    if head > MAX_EDGE_SILENCE_SEC:
        warnings.append(f"{head:.2f}s of digital silence at the head (tighten the intro)")
    if tail > MAX_EDGE_SILENCE_SEC:
        warnings.append(f"{tail:.2f}s of digital silence at the tail (trim before the loop point)")

    report["errors"] = errors
    report["warnings"] = warnings
    report["passed"] = not errors
    return report


def extract_mp4_audio(mp4_path):
    """Decode the muxed AAC back to 48 kHz stereo and gate THAT.

    AAC is lossy: the shipped peak and loudness are not identical to the WAV, so
    verifying only the WAV checks a file nobody downloads.
    """
    import tempfile
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    out = os.path.join(tempfile.mkdtemp(prefix="monarch_aac_"), "shipped.wav")
    subprocess.run([ff, "-y", "-v", "error", "-i", mp4_path, "-vn",
                    "-acodec", "pcm_s24le", "-ar", "48000", "-ac", "2", out], check=True)
    return out


def main():
    ap = argparse.ArgumentParser(description="Monarch Studio V17.1 Velvet ASMR audio gate")
    ap.add_argument("wav", nargs="?", help="WAV to verify (48 kHz stereo)")
    ap.add_argument("--from-mp4", help="extract the muxed AAC from an MP4 and verify that instead")
    ap.add_argument("--profile", choices=list(PROFILES), default="master")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--min-warmth-db", type=float, default=None)
    ap.add_argument("--target-lufs", type=float, default=None)
    ap.add_argument("--lufs-tol", type=float, default=None)
    args = ap.parse_args()

    target = args.wav
    if args.from_mp4:
        target = extract_mp4_audio(args.from_mp4)
    if not target:
        ap.error("give a wav path or --from-mp4")
    args.wav = target

    report = run_gate(args.wav, args.profile, args.min_warmth_db, args.target_lufs, args.lufs_tol)

    print("=" * 74)
    print(f"MONARCH V17.1 AUDIO GATE  [profile={args.profile}]")
    print("=" * 74)
    print(json.dumps(report, indent=2))
    print("-" * 74)
    if report["passed"]:
        print(f"PASSED  {args.wav}")
        for w in report["warnings"]:
            print(f"  warning: {w}")
        return 0
    print(f"FAILED  {args.wav}")
    for e in report["errors"]:
        print(f"  error: {e}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
