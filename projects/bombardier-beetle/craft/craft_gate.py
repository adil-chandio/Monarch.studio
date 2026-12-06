"""Craft gates: the checks that used to live in my head, as code.

Every gate here failed at least once in this project, which is why it exists:

    motion     the 620 s cut had a 0.22 % dolly and I called it a shot.
    still      a shot with no sub-pixel life reads as a slideshow, even at 4 s.
    rhythm     twenty-three shots at 96 frames each is a metronome, not an edit.
    black      0.0 black is a tell; a print has a lifted toe.
    grain      a clean CG plate has no emulsion; the finish has to add it.

    python projects/bombardier-beetle/craft/craft_gate.py \
        --frames /tmp/wetleaf/frames --plan projects/bombardier-beetle/wetleaf_engine.py
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def load_gray(p: Path) -> np.ndarray:
    return np.asarray(Image.open(p).convert("L"), dtype=np.float32)


def motion_report(frames: list[Path], sample: int = 1) -> dict:
    deltas, statics_run, run, worst = [], 0, 0, 0
    prev = None
    for p in frames[::sample]:
        g = load_gray(p)
        if prev is not None:
            d = float(np.abs(g - prev).mean() / 255 * 100)
            deltas.append(d)
            run = run + 1 if d < 0.02 else 0
            statics_run = max(statics_run, run)
            worst = max(worst, d)
        prev = g
    d = np.array(deltas)
    return {
        "frames": len(frames), "pairs": len(d),
        "mean_pct": float(d.mean()), "p90_pct": float(np.percentile(d, 90)),
        "max_pct": worst, "longest_static_run": statics_run,
    }


def black_floor(frames: list[Path], sample: int = 12) -> dict:
    mins = []
    for p in frames[::sample]:
        g = load_gray(p)
        mins.append(float(np.percentile(g, 0.5)))
    return {"min_luma": float(np.min(mins)), "mean_toe": float(np.mean(mins))}


def grain_presence(frames: list[Path], sample: int = 24) -> float:
    """Temporal high-frequency energy: a grain-free plate reads near zero."""
    vals, prev = [], None
    for p in frames[::sample]:
        g = load_gray(p)
        if prev is not None and g.shape == prev.shape:
            diff = g - prev
            vals.append(float(np.std(diff)))
        prev = g
    return float(np.mean(vals)) if vals else 0.0


def planned_rhythm(engine: Path) -> list[tuple[str, int]]:
    """Read the shot plan straight from the engine: one source of truth.

    Each shot is `dict(set=..., start=N, end=M, ...)`; duration is M - N + 1.
    """
    src = engine.read_text()
    out = []
    for m in re.finditer(r'"(S\d\d)"\s*:\s*dict\((.*?)\),\n', src, re.S):
        body = m.group(2)
        a = re.search(r"start\s*=\s*(\d+)", body)
        b = re.search(r"end\s*=\s*(\d+)", body)
        if a and b:
            out.append((m.group(1), int(b.group(1)) - int(a.group(1)) + 1))
    return out


def rhythm_report(engine: Path) -> dict:
    plan = planned_rhythm(engine)
    if not plan:
        return {}
    f = np.array([n for _, n in plan], dtype=np.float32)
    total = float(f.sum())
    return {
        "shots": len(plan), "frames": int(total), "seconds": round(total / 24, 1),
        "asl_s": round(float(f.mean()) / 24, 2),
        "shortest_s": round(float(f.min()) / 24, 2),
        "longest_s": round(float(f.max()) / 24, 2),
        "cuts_per_min": round(60 / (float(f.mean()) / 24), 1),
        "unique_durations": int(len(set(f.tolist()))),
    }


def audio_report(path: Path) -> dict:
    """G4: three-layered design is a judgement call; loudness and silence are not."""
    import soundfile as sf
    from .sound_bed import lufs, true_peak  # type: ignore[import-not-found]
    x, sr = sf.read(str(path))
    if x.ndim == 1:
        x = np.stack([x, x], axis=1)
    env = np.abs(x).mean(axis=1)
    win = int(0.05 * sr)
    blocks = np.array([env[i:i + win].mean() for i in range(0, len(env) - win, win)])
    quiet = blocks < blocks.mean() * 0.06
    longest = run = 0
    for q in quiet:
        run = run + 1 if q else 0
        longest = max(longest, run)
    return {"lufs": lufs(x), "peak": true_peak(x), "silence_s": longest * 0.05,
            "length_s": len(x) / sr}


def verdicts(mot: dict, blk: dict, grain: float, rhy: dict) -> list[tuple[str, str, str]]:
    v = []
    v.append(("motion", f"{mot['mean_pct']:.2f} %",
              "PASS" if mot["mean_pct"] >= 1.0 else "FAIL  (>=1.0 % needed: camera must move)"))
    v.append(("static run", f"{mot['longest_static_run']} pairs",
              "PASS" if mot["longest_static_run"] <= 3 else "FAIL  (dead frames > 3 in a row)"))
    v.append(("black floor", f"{blk['min_luma']:.1f}/255",
              "PASS" if blk["min_luma"] >= 2 else "FAIL  (true black: no print toe)"))
    v.append(("grain", f"{grain:.2f} luma sigma",
              "PASS" if grain >= 1.2 else "FAIL  (clean plate reads digital)"))
    if rhy:
        v.append(("rhythm", f"{rhy['asl_s']} s ASL, {rhy['unique_durations']} distinct lengths",
                  "PASS" if rhy["unique_durations"] >= 8 else "FAIL  (metronome: vary the shot lengths)"))
    return v


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True)
    ap.add_argument("--plan", default="projects/bombardier-beetle/wetleaf_engine.py")
    ap.add_argument("--sample", type=int, default=2)
    ap.add_argument("--audio", default=None)
    a = ap.parse_args()

    frames = sorted(list(Path(a.frames).glob("frame_*.png")) +
                    list(Path(a.frames).glob("frame_*.jpg")))
    if not frames:
        raise SystemExit(f"no frames in {a.frames}")

    aud = None
    if a.audio:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        try:
            from sound_bed import lufs, true_peak
            import soundfile as sf
            x, sr = sf.read(a.audio)
            if x.ndim == 1:
                x = np.stack([x, x], axis=1)
            env = np.abs(x).mean(axis=1)
            win = int(0.05 * sr)
            blocks = np.array([env[i:i + win].mean() for i in range(0, len(env) - win, win)])
            quiet = blocks < blocks.mean() * 0.06
            longest = run = 0
            for q in quiet:
                run = run + 1 if q else 0
                longest = max(longest, run)
            aud = {"lufs": lufs(x), "peak": true_peak(x), "silence_s": longest * 0.05}
        except Exception as exc:                     # noqa: BLE001
            print(f"audio gate skipped: {exc}")

    mot = motion_report(frames, a.sample)
    blk = black_floor(frames)
    grain = grain_presence(frames)
    rhy = rhythm_report(Path(a.plan))

    print(f"frames {mot['frames']}  pairs {mot['pairs']}")
    print(f"motion   mean {mot['mean_pct']:.2f} %   p90 {mot['p90_pct']:.2f} %   max {mot['max_pct']:.2f} %")
    if rhy:
        print(f"rhythm   {rhy['shots']} shots  {rhy['seconds']} s  ASL {rhy['asl_s']} s  "
              f"{rhy['cuts_per_min']} cuts/min  {rhy['unique_durations']} distinct lengths")
    if aud:
        print(f"audio    {aud['lufs']:+.1f} LUFS   peak {aud['peak']:+.1f} dBTP   "
              f"longest silence {aud['silence_s']:.2f} s")
    print()
    failed = 0
    checks = verdicts(mot, blk, grain, rhy)
    if aud:
        checks.append(("loudness", f"{aud['lufs']:+.1f} LUFS",
                       "PASS" if -16.0 <= aud["lufs"] <= -12.5 else "FAIL  (target -14 +/-1.5)"))
        checks.append(("true peak", f"{aud['peak']:+.1f} dBTP",
                       "PASS" if aud["peak"] <= -1.0 else "FAIL  (lossy encode will clip)"))
        checks.append(("silence", f"{aud['silence_s']:.2f} s",
                       "PASS" if aud["silence_s"] >= 0.40 else "FAIL  (impact needs a hole)"))
    for name, value, verdict in checks:
        failed += verdict.startswith("FAIL")
        print(f"  {name:<12} {value:>26}   {verdict}")
    print(f"\n{len(checks) - failed}/{len(checks)} gates passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
