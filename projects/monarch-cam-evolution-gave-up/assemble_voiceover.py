#!/usr/bin/env python3
"""Assemble generated scene VO clips into the locked 640-second voice track.

This is intentionally strict: every scene clip must exist, the production metadata must
not flag a script mismatch, and a clip may cross its slot boundary only when the overrun
is verified to be trailing silence. The scene, shot, caption, chapter, and impact windows
are never retimed.

Example after all clips are generated and the registry status is updated:
  .venv/bin/python3 assemble_voiceover.py \
    --clips-dir production_audio/voiceover_clips \
    --out production_audio/voice_track_48k.flac
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

PROJECT_DIR = Path(__file__).resolve().parent
REPO_ROOT = PROJECT_DIR.parents[1]
sys.path.insert(0, str(REPO_ROOT / "sdk"))
from monarch_blender_v16.eargasm_sfx_engine import SR

REGISTRY = json.loads((PROJECT_DIR / "scene_registry.json").read_text(encoding="utf-8"))
FPS = int(REGISTRY["delivery"]["fps"])
TOTAL_FRAMES = int(REGISTRY["delivery"]["total_frames"])
DURATION_SEC = float(REGISTRY["delivery"]["duration_sec"])
SILENCE_THRESHOLD_DBFS = -50.0


def to_mono_at_sr(path: Path) -> np.ndarray:
    audio, sr_in = sf.read(str(path), always_2d=True, dtype="float32")
    if not len(audio):
        raise ValueError(f"Empty scene clip: {path}")
    mono = audio.mean(axis=1)
    if not np.all(np.isfinite(mono)):
        raise ValueError(f"Non-finite sample in scene clip: {path}")
    if sr_in != SR:
        divisor = math.gcd(SR, sr_in)
        mono = resample_poly(mono, SR // divisor, sr_in // divisor).astype(np.float32)
    return mono


def block_rms(samples: np.ndarray, block: int) -> np.ndarray:
    if samples.size == 0:
        return np.zeros(0, dtype=np.float64)
    usable = (len(samples) // block) * block
    if usable == 0:
        return np.array([float(np.sqrt(np.mean(samples.astype(np.float64) ** 2)))])
    blocks = samples[:usable].reshape(-1, block).astype(np.float64)
    return np.sqrt(np.mean(blocks * blocks, axis=1) + 1e-20)


def active_end_sec(samples: np.ndarray) -> float:
    """Last 20 ms block above the conservative activity threshold."""
    block = max(1, int(round(.020 * SR)))
    rms = block_rms(samples, block)
    if not len(rms):
        return 0.0
    active = np.flatnonzero(rms > 10.0 ** (SILENCE_THRESHOLD_DBFS / 20.0))
    return float((active[-1] + 1) * block / SR) if len(active) else 0.0


def trim_verified_silence(samples: np.ndarray, slot_samples: int, scene_id: str) -> tuple[np.ndarray, float]:
    if len(samples) <= slot_samples:
        return samples, 0.0
    tail = samples[slot_samples:]
    block = max(1, int(round(.020 * SR)))
    rms = block_rms(tail, block)
    limit = 10.0 ** (SILENCE_THRESHOLD_DBFS / 20.0)
    if len(rms) and float(np.max(rms)) > limit:
        raise ValueError(
            f"{scene_id} exceeds its locked slot by {(len(samples)-slot_samples)/SR:.3f}s "
            f"with speech/activity above {SILENCE_THRESHOLD_DBFS:.0f} dBFS; regenerate or revise within the same slot."
        )
    trimmed = samples[:slot_samples].copy()
    # A very short end fade prevents a cut click without changing the spoken timing.
    fade = min(int(round(.008 * SR)), len(trimmed))
    if fade:
        trimmed[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    return trimmed, (len(samples) - slot_samples) / SR


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--clips-dir", type=Path,
        default=PROJECT_DIR / "production_audio" / "voiceover_clips",
        help="durable directory containing S0.wav through S6.wav",
    )
    parser.add_argument(
        "--out", type=Path,
        default=PROJECT_DIR / "production_audio" / "voice_track_48k.flac",
        help="output exact 640-second mono lossless audio (FLAC preferred), PCM 24-bit",
    )
    parser.add_argument("--report", type=Path, default=None, help="optional JSON conformance report")
    args = parser.parse_args()

    voice_meta = REGISTRY.get("voiceover", {})
    missing_flagged = voice_meta.get("missing_scene_clips", [])
    mismatch_flagged = voice_meta.get("script_mismatch_scene_clips", [])
    if missing_flagged:
        raise SystemExit(f"VO assembly blocked; registry flags missing scene clips: {', '.join(missing_flagged)}")
    if mismatch_flagged:
        raise SystemExit(f"VO assembly blocked; reconcile/regenerate script-mismatched clips: {', '.join(mismatch_flagged)}")

    total_samples = int(round(DURATION_SEC * SR))
    if total_samples != int(round(TOTAL_FRAMES * SR / FPS)):
        raise SystemExit("Registry duration and frame count do not agree at the locked frame rate.")
    track = np.zeros(total_samples, dtype=np.float32)
    report: dict[str, object] = {
        "status": "complete_scene_vo_conformed",
        "voice_id": voice_meta.get("voice_id"),
        "language": voice_meta.get("language", "en"),
        "sample_rate_hz": SR,
        "channels": 1,
        "duration_sec": DURATION_SEC,
        "total_frames": TOTAL_FRAMES,
        "fps": FPS,
        "scene_clips": {},
        "trimmed_silence_sec": {},
        "script_mismatch_scene_clips": [],
        "missing_scene_clips": [],
        "target_voice_fader_db": voice_meta.get("track_space_db", -14),
    }

    for scene in REGISTRY["scenes"]:
        scene_id = scene["id"]
        path = args.clips_dir / f"{scene_id}.wav"
        if not path.is_file():
            report["missing_scene_clips"].append(scene_id)
            raise SystemExit(f"Missing required VO scene clip: {path}")
        samples = to_mono_at_sr(path)
        slot_frames = int(scene["end_frame"]) - int(scene["start_frame"]) + 1
        slot_samples = int(round(slot_frames * SR / FPS))
        active_end = active_end_sec(samples)
        samples, trimmed = trim_verified_silence(samples, slot_samples, scene_id)
        start_sample = int(round(int(scene["start_frame"]) * SR / FPS))
        end_sample = start_sample + len(samples)
        if end_sample > total_samples:
            raise ValueError(f"{scene_id} would extend past the locked 640-second end frame.")
        track[start_sample:end_sample] = samples
        report["scene_clips"][scene_id] = {
            "path": str(path),
            "source_duration_sec": round((len(samples) + int(round(trimmed * SR))) / SR, 4),
            "slot_start_sec": scene["start_sec"],
            "slot_end_sec": scene["end_sec"],
            "slot_duration_sec": round(slot_frames / FPS, 4),
            "active_end_sec_from_clip_start": round(active_end, 4),
            "conformed_duration_sec": round(len(samples) / SR, 4),
        }
        report["trimmed_silence_sec"][scene_id] = round(trimmed, 4)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(args.out), track, SR, subtype="PCM_24")
    report["out_audio"] = str(args.out)
    report["format"] = "FLAC (lossless PCM_24)" if args.out.suffix.lower() == ".flac" else "WAV (PCM_24)"
    report_path = args.report or args.out.with_suffix(".report.json")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
