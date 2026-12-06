#!/usr/bin/env python3
"""
Monarch Studio — Frame Sequence Gate (motion truth)
===================================================
Enforces the retention law numerically: "no static hold past 3.0 s, first frame in
motion, cut density 24–30 cuts/min". Until now that law was checked by eye.

Usage:
  .venv/bin/python3 scripts/verify_frames.py /tmp/build/frames_1080p
  .venv/bin/python3 scripts/verify_frames.py /tmp/build/frames_3d --fps 30 --max-hold 3.0
  .venv/bin/python3 scripts/verify_frames.py --from-mp4 media/film.mp4
  .venv/bin/python3 scripts/verify_frames.py <dir> --json

Checks:
  1. Frame numbering is contiguous `0..N-1` (a gap = a dropped render, a stutter in the master)
  2. No run of visually identical frames longer than `--max-hold` seconds (default 3.0)
  3. No exact duplicate frames at all (catches a stalled render or a stuck camera)
  4. Reports cut density (frames whose change spikes vs the local median)
  5. Reports first-frame motion (frame 0 must not be a dead stop)

Exit 0 = passed, 1 = failed.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

PROBE = (192, 342)  # decode size (w, h) — enough to detect motion, fast on 2,298 frames


def frame_index(path):
    m = re.search(r"(\d+)", path.stem)
    return int(m.group(1)) if m else None


def load_gray(path):
    from PIL import Image
    im = Image.open(path)
    # JPEG draft mode decodes at 1/8 scale: huge speedup, motion is still visible
    try:
        im.draft("L", PROBE)
    except Exception:
        pass
    im = im.convert("L")
    if im.size != PROBE:
        im = im.resize(PROBE, Image.BILINEAR)
    return np.asarray(im, dtype=np.float32)


def collect(directory):
    d = Path(directory)
    files = [p for p in d.iterdir() if p.suffix.lower() in {".png", ".jpg", ".jpeg"}]
    files = [p for p in files if frame_index(p) is not None]
    files.sort(key=frame_index)
    return files


def extract_from_mp4(mp4, workdir):
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    out = Path(workdir) / "frames"
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run([ff, "-y", "-v", "error", "-i", str(mp4),
                    "-vf", f"scale={PROBE[0]}:{PROBE[1]}", "-q:v", "4",
                    "-start_number", "0", str(out / "f_%05d.jpg")], check=True)
    return collect(out)


def analyse(files, fps, max_hold, motion_floor):
    errors, warnings = [], []
    idx = [frame_index(p) for p in files]
    expected = list(range(len(files)))
    if idx != expected:
        missing = sorted(set(expected) - set(idx))[:8]
        errors.append(f"frame numbering is not contiguous 0..N-1 "
                      f"(first mismatch at position {next(i for i,(a,b) in enumerate(zip(idx, expected)) if a != b)}, "
                      f"missing/extra examples: {missing})")

    n = len(files)
    diffs = np.zeros(max(n - 1, 0), dtype=np.float32)
    prev = None
    for i, p in enumerate(files):
        cur = load_gray(p)
        if prev is not None:
            diffs[i - 1] = float(np.mean(np.abs(cur - prev)))
        prev = cur

    if n < 2:
        return {"frames": n, "errors": errors + ["need >= 2 frames to measure motion"],
                "warnings": warnings}, diffs

    median = float(np.median(diffs))
    p95 = float(np.percentile(diffs, 95))
    floor = motion_floor if motion_floor is not None else max(median * 0.12, 1e-6)

    # static runs
    static = diffs < floor
    runs, start = [], None
    for i, is_static in enumerate(static):
        if is_static and start is None:
            start = i
        elif not is_static and start is not None:
            runs.append((start, i - 1))
            start = None
    if start is not None:
        runs.append((start, len(static) - 1))
    max_run = max((e - s + 1 for s, e in runs), default=0)
    max_hold_sec = (max_run / fps) if fps else 0.0
    if max_hold_sec > max_hold:
        s, e = max(runs, key=lambda r: r[1] - r[0])
        errors.append(f"static hold of {max_hold_sec:.2f}s at frames {s}..{e} "
                      f"exceeds the {max_hold}s law (add a micro-cut, speed ramp or camera move)")

    exact_dupes = int(np.sum(diffs == 0.0))
    if exact_dupes:
        errors.append(f"{exact_dupes} frame pair(s) are pixel-identical "
                      f"(stalled render or a frozen camera)")

    cut_threshold = max(median * 6.0, float(np.percentile(diffs, 90)) * 1.6, 0.5)
    cuts = int(np.sum(diffs > cut_threshold))
    cuts_per_min = cuts / (n / fps) * 60.0 if n else 0.0

    first_motion = float(diffs[:min(10, len(diffs))].mean())
    if first_motion < floor:
        errors.append(f"frame 0 has no motion (mean diff {first_motion:.4f}) — "
                      "the law says the film opens already in motion")

    report = {
        "frames": n,
        "duration_sec": round(n / fps, 2) if fps else None,
        "mean_diff": round(float(diffs.mean()), 4),
        "median_diff": round(median, 4),
        "p95_diff": round(p95, 4),
        "static_floor": round(floor, 5),
        "longest_hold_sec": round(max_hold_sec, 2),
        "static_runs": len(runs),
        "exact_duplicate_pairs": exact_dupes,
        "cuts": cuts,
        "cuts_per_min": round(cuts_per_min, 1),
        "first_10_frame_motion": round(first_motion, 4),
        "errors": errors,
        "warnings": warnings,
        "passed": not errors,
    }
    if n / fps < 6 and cuts_per_min > 60:
        warnings.append("very short clip: cuts/min is noisy, treat it as indicative")
    if 0 < cuts_per_min < 12:
        warnings.append(f"only {cuts_per_min:.1f} cuts/min — retention law expects 24–30 for action")
    return report, diffs


def main():
    ap = argparse.ArgumentParser(description="Monarch frame sequence gate")
    ap.add_argument("dir", nargs="?", help="directory of numbered frames")
    ap.add_argument("--from-mp4", help="analyse a finished MP4 instead of a directory")
    ap.add_argument("--fps", type=float, default=30.0)
    ap.add_argument("--max-hold", type=float, default=3.0, help="longest allowed static hold (s)")
    ap.add_argument("--motion-floor", type=float, default=None,
                    help="absolute mean-abs-diff below which a frame counts as static")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if args.from_mp4:
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            files = extract_from_mp4(args.from_mp4, td)
            report, _ = analyse(files, args.fps, args.max_hold, args.motion_floor)
        report["source"] = args.from_mp4
    else:
        if not args.dir:
            ap.error("give a frame directory or --from-mp4")
        files = collect(args.dir)
        if not files:
            print(f"No numbered frames found in {args.dir}")
            return 1
        report, _ = analyse(files, args.fps, args.max_hold, args.motion_floor)
        report["source"] = args.dir

    if args.json:
        print(json.dumps(report, indent=2))
        return 0 if report["passed"] else 1

    print("=" * 70)
    print(f"MONARCH FRAME GATE  |  {report['source']}")
    print("=" * 70)
    for k in ("frames", "duration_sec", "mean_diff", "median_diff", "longest_hold_sec",
              "static_runs", "exact_duplicate_pairs", "cuts", "cuts_per_min",
              "first_10_frame_motion"):
        print(f"  {k:<26} {report[k]}")
    print("-" * 70)
    if report["passed"]:
        print("PASSED — contiguous, no static hold over the law, first frame in motion.")
        for w in report["warnings"]:
            print(f"  warning: {w}")
        return 0
    print("FAILED:")
    for e in report["errors"]:
        print(f"  - {e}")
    for w in report["warnings"]:
        print(f"  warning: {w}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
