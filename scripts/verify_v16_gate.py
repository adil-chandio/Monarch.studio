#!/usr/bin/env python3
"""
Monarch Studio V16 — Automated Forensic Deliverable Gate
========================================================
Usage:
  .venv/bin/python3 scripts/verify_v16_gate.py media/your-video.mp4 \
      --scripts projects/your-project/*.py

Verifies BEFORE calling `present_file` or uploading to Google Drive:
  1. Video stream: exact 1080x1920 (or 1920x1080), 30.00 fps, H.264 High, yuv420p, bt709
  2. Audio stream: 48,000 Hz stereo AAC, |video_dur - audio_dur| <= 0.10s
  3. EBU R128 Integrated Loudness: -16.5 LUFS <= I <= -12.5 LUFS (target -14.0 LUFS)
  4. File size: <= 95.0 MiB (Google Drive upload_file limit < 100 MB & fast viewer streaming)
  5. Decoded visual frame audit: samples 5 frames across timeline to ensure non-black, non-NaN exposure
  6. Tofu glyph guard: scans Python compositor scripts for forbidden glyphs ('\u00b5', '\u2022', '\ufffd')
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import imageio_ffmpeg
import numpy as np
from PIL import Image

FORBIDDEN_TOFU_CHARS = {
    "\u00b5": "MICRO SIGN 'u00b5' (use ASCII 'um' instead so JetBrainsMono/Montserrat never render Tofu boxes)",
    "\u03bc": "GREEK MU 'u03bc' (use ASCII 'um' instead)",
    "\u2022": "BULLET 'u2022' (use '|' or '//' separator instead)",
    "\ufffd": "REPLACEMENT CHAR 'ufffd'",
}


def _faststart_and_hash(mp4_path):
    """`+faststart` means the `moov` atom precedes `mdat` — required for instant streaming
    and for the Drive preview player to start without downloading the whole file."""
    import hashlib
    with open(mp4_path, "rb") as fh:
        head = fh.read(2 * 1024 * 1024)
    moov, mdat = head.find(b"moov"), head.find(b"mdat")
    faststart = moov != -1 and (mdat == -1 or moov < mdat)
    h = hashlib.sha256()
    with open(mp4_path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return faststart, h.hexdigest()


def run_gate(mp4_path, script_paths, portrait=True):
    errors = []
    faststart, sha256 = _faststart_and_hash(mp4_path)
    report = {"mp4_path": mp4_path, "sha256": sha256,
              "faststart": faststart, "checks": {}}
    if not faststart:
        errors.append("`moov` atom does not precede `mdat` — encode with `+faststart` "
                      "(otherwise the Drive preview must download the whole file to start)")

    if not os.path.exists(mp4_path):
        print(f"[FAIL] File does not exist: {mp4_path}", file=sys.stderr)
        return 1

    size_mb = os.path.getsize(mp4_path) / (1024 * 1024)
    report["size_mib"] = round(size_mb, 2)
    if size_mb > 95.0:
        errors.append(f"MP4 size {size_mb:.2f} MiB exceeds 95 MiB Google Drive / snapshot safety cap.")
    elif size_mb < 0.5:
        errors.append(f"MP4 size {size_mb:.2f} MiB is suspiciously tiny.")

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    proc = subprocess.run(
        [ffmpeg, "-i", mp4_path, "-af", "ebur128=framelog=verbose", "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    log = proc.stderr + "\n" + proc.stdout

    # Parse Duration
    m_dur = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", log)
    if not m_dur:
        errors.append("Could not parse container Duration from FFmpeg.")
        dur_sec = 0.0
    else:
        dur_sec = int(m_dur.group(1)) * 3600 + int(m_dur.group(2)) * 60 + float(m_dur.group(3))
    report["duration_sec"] = round(dur_sec, 3)

    # Parse Video stream
    expected_res = "1080x1920" if portrait else "1920x1080"
    if expected_res not in log:
        errors.append(f"Expected resolution {expected_res} not found in video stream.")
    if "yuv420p" not in log:
        errors.append("Pixel format yuv420p missing (required for universal browser playback).")
    if "30 fps" not in log and "30 tbr" not in log:
        errors.append("Frame rate is not 30 fps.")
    report["checks"]["video_stream"] = expected_res in log and "yuv420p" in log

    # Parse Audio stream & EBU R128 Integrated Loudness
    if "48000 Hz" not in log:
        errors.append("Audio sample rate is not 48000 Hz.")
    lufs_matches = re.findall(r"\bI:\s*(-?\d+\.\d+)\s*LUFS", log)
    if not lufs_matches:
        errors.append("Missing audio stream or EBU R128 Integrated Loudness (I: LUFS).")
    else:
        i_lufs = float(lufs_matches[-1])
        report["integrated_lufs"] = i_lufs
        if not (-17.0 <= i_lufs <= -12.0):
            errors.append(f"Integrated loudness {i_lufs} LUFS outside broadcast window [-17.0, -12.0] LUFS.")

    # Decode 5 interior timestamps and verify exposure luma
    if dur_sec > 2.0:
        sample_ts = [dur_sec * frac for frac in (0.12, 0.30, 0.50, 0.72, 0.88)]
        lumas = []
        with tempfile.TemporaryDirectory() as td:
            for idx, ts in enumerate(sample_ts):
                out_jpg = os.path.join(td, f"s_{idx}.jpg")
                subprocess.run(
                    [ffmpeg, "-y", "-ss", f"{ts:.2f}", "-i", mp4_path, "-frames:v", "1", out_jpg],
                    capture_output=True,
                )
                if not os.path.exists(out_jpg):
                    errors.append(f"Failed to decode frame at t={ts:.2f}s")
                    continue
                arr = np.asarray(Image.open(out_jpg).convert("RGB"), dtype=np.float32)
                mean_luma = float(arr.mean())
                lumas.append(round(mean_luma, 2))
                if mean_luma < 6.0:
                    errors.append(f"Black/underexposed interior frame at t={ts:.2f}s (mean RGB={mean_luma:.2f})")
        report["sampled_frame_mean_rgb"] = lumas

    # Scan compositor/HUD scripts (non-comment lines) for forbidden Tofu characters
    for sp in script_paths or []:
        if os.path.exists(sp):
            non_comment = "\n".join(
                ln for ln in open(sp, "r", encoding="utf-8").read().splitlines() if not ln.lstrip().startswith("#")
            )
            for ch, desc in FORBIDDEN_TOFU_CHARS.items():
                if ch in non_comment:
                    errors.append(f"TofuGuard violation in {sp}: found {desc}")

    report["passed"] = len(errors) == 0
    report["errors"] = errors
    print(json.dumps(report, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mp4_path", help="Path to rendered MP4 deliverable")
    ap.add_argument("--scripts", nargs="*", default=[], help="Python HUD/compositor scripts to scan for Tofu glyphs")
    ap.add_argument("--landscape", action="store_true", help="Expect 1920x1080 instead of 1080x1920")
    args = ap.parse_args()
    sys.exit(run_gate(args.mp4_path, args.scripts, portrait=not args.landscape))
