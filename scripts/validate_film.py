#!/usr/bin/env python3
"""
Monarch Studio — `film.json` validator (single source of truth)
===============================================================
One file describes a film; every other constant (shot registry, frame math, VO lines,
gates) is derived from it. This validator is what makes "derived" trustworthy.

Usage:
  .venv/bin/python3 scripts/validate_film.py films/planthopper-gears-v17.json
  .venv/bin/python3 scripts/validate_film.py --new > films/my-film.json   # start a film

Rules enforced here (fatal):
  - frames == round(duration_sec * fps)
  - every shot has start <= end, and shots tile 0..frames-1 with zero gaps/overlaps
  - every shot belongs to exactly one act; acts are ordered and cover every shot once
  - engine keys resolve to existing files inside the repo
  - spp in 1..8, shutter in 0.0..1.0, aspect matches resolution
  - audio VO line files exist in vo_dir; sample_rate == 48000
  - typography: narrated_words >= cards >= 1
  - deliverable sha256 is 64 hex chars when present
Warnings (non-fatal) are listed separately so a human can judge them.
"""
import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def new_film_template():
    return {
        "schema_version": 1,
        "id": "my-film",
        "title": "",
        "fps": 30,
        "frames": 0,
        "duration_sec": 0,
        "aspect": "9:16",
        "resolution": [1080, 1920],
        "render": {"resolution": [540, 960], "engine": "CYCLES",
                   "denoiser": "OPENIMAGEDENOISE", "denoising_passes": "RGB_ALBEDO",
                   "denoising_prefilter": "FAST", "motion_blur": True},
        "engines": {"act1": "projects/<project>/blender_<engine>.py"},
        "build": {"frames_3d": "/tmp/<build>/frames_3d",
                  "frames_1080p": "/tmp/<build>/frames_1080p",
                  "lookdev": "/tmp/<build>/lookdev",
                  "master_wav": "/tmp/<build>/master.wav",
                  "audio_builder": "projects/<project>/build_audio.py",
                  "compositor": "projects/<project>/compose_master.py"},
        "acts": [{"id": "I", "title": "", "shots": ["S01"]}],
        "shots": {"S01": {"start": 0, "end": 0, "engine": "act1", "scene": "", "shutter": 0.22, "spp": 2}},
        "audio": {"target_lufs": -14.0, "lufs_tolerance": 2.0, "max_true_peak_dbtp": -1.0,
                  "master_ceiling_dbtp": -1.5, "sample_rate": 48000, "vo_dir": "assets/vo/<film>",
                  "vo_lines": [], "silence_at_sec": 0},
        "typography": {"mode": "karaoke-spring-clean-screen", "cards": 0, "narrated_words": 0, "max_words_per_card": 4},
        "gates": {"max_static_hold_sec": 3.0, "min_cuts_per_min": 12,
                  "level_plan": "docs/examples/example_plan_spider_web.json", "visual_ssim_min": 0.85},
        "deliverable": {"filename": "media/<film>.mp4", "sha256": "", "faststart": True, "drive_file_id": ""},
    }


def validate(film):
    errors, warnings = [], []

    fps = film.get("fps")
    dur = film.get("duration_sec")
    frames = film.get("frames")
    if not isinstance(fps, (int, float)) or fps <= 0:
        errors.append("fps must be a positive number")
        fps = 30
    if not isinstance(dur, (int, float)) or dur <= 0:
        errors.append("duration_sec must be a positive number")
        dur = 0
    expected = int(round(dur * fps))
    if frames != expected:
        errors.append(f"frames {frames} != round(duration_sec*fps) = {expected}")

    res = film.get("resolution") or [0, 0]
    aspect = film.get("aspect")
    if aspect:
        w, h = res if len(res) == 2 else (0, 0)
        want = {"9:16": (9, 16), "16:9": (16, 9), "1:1": (1, 1), "4:5": (4, 5)}.get(aspect)
        if want and h and abs((w / h) - (want[0] / want[1])) > 0.01:
            errors.append(f"resolution {res} does not match aspect {aspect}")

    shots = film.get("shots") or {}
    if not shots:
        errors.append("shots is empty")
        return errors, warnings

    # tile 0..frames-1
    ordered = sorted(shots.items(), key=lambda kv: kv[1].get("start", 10 ** 9))
    cursor = 0
    for name, s in ordered:
        start, end = s.get("start"), s.get("end")
        if not isinstance(start, int) or not isinstance(end, int):
            errors.append(f"{name}: start/end must be integers")
            continue
        if end < start:
            errors.append(f"{name}: end {end} < start {start}")
        if start != cursor:
            errors.append(f"{name}: starts at {start}, expected {cursor} "
                          f"(gap or overlap in the shot registry)")
        cursor = end + 1
        spp = s.get("spp")
        if not isinstance(spp, int) or not (1 <= spp <= 8):
            errors.append(f"{name}: spp {spp!r} outside 1..8")
        shutter = s.get("shutter")
        if not isinstance(shutter, (int, float)) or not (0.0 <= shutter <= 1.0):
            errors.append(f"{name}: shutter {shutter!r} outside 0.0..1.0")
        eng = s.get("engine")
        if eng not in (film.get("engines") or {}):
            errors.append(f"{name}: engine '{eng}' not declared in engines")
    if frames and cursor != frames:
        errors.append(f"shots end at frame {cursor - 1}, but frames = {frames}")

    # acts cover every shot exactly once, in order
    seen = []
    for i, act in enumerate(film.get("acts") or []):
        for sh in act.get("shots") or []:
            if sh not in shots:
                errors.append(f"act {act.get('id', i)} references unknown shot '{sh}'")
            seen.append(sh)
    dupes = {s for s in seen if seen.count(s) > 1}
    if dupes:
        errors.append(f"shots listed in more than one act: {sorted(dupes)}")
    missing = [s for s in shots if s not in seen]
    if missing:
        errors.append(f"shots not assigned to any act: {missing}")
    if seen != [n for n, _ in ordered]:
        warnings.append("act shot order differs from the frame order — legal, but check the edit")

    # engines exist
    for key, rel in (film.get("engines") or {}).items():
        if not (REPO / rel).exists():
            errors.append(f"engine '{key}' path missing: {rel}")

    # audio
    audio = film.get("audio") or {}
    if audio.get("sample_rate") != 48000:
        errors.append(f"audio.sample_rate {audio.get('sample_rate')} != 48000")
    tp = audio.get("max_true_peak_dbtp")
    ceiling = audio.get("master_ceiling_dbtp")
    if isinstance(tp, (int, float)) and isinstance(ceiling, (int, float)) and ceiling > tp:
        warnings.append(f"master_ceiling_dbtp {ceiling} is above max_true_peak_dbtp {tp} "
                        f"— no codec headroom")
    vo_dir = audio.get("vo_dir")
    if vo_dir:
        root = REPO / vo_dir
        # a VO line is either a stem name or {file, start_sec, end_sec} — the second
        # form is what the mix and the captions actually need, so it is supported
        lines = audio.get("vo_lines") or []
        missing_vo, bad_time, last_end = [], [], -1.0
        for v in lines:
            name = v.get("file") if isinstance(v, dict) else v
            if not isinstance(name, str) or not (root / name).exists():
                missing_vo.append(name if isinstance(name, str) else repr(v))
                continue
            if isinstance(v, dict):
                a, b = v.get("start_sec"), v.get("end_sec")
                if not isinstance(a, (int, float)) or not isinstance(b, (int, float)) or b <= a:
                    bad_time.append(name)
                elif a < last_end - 0.001:
                    bad_time.append(f"{name} overlaps the previous line")
                else:
                    last_end = b
                if isinstance(b, (int, float)) and b > float(film.get("duration_sec") or 0):
                    errors.append(f"VO line '{name}' ends at {b}s, past the film")
        if missing_vo:
            errors.append(f"VO stems missing in {vo_dir}: {missing_vo}")
        if bad_time:
            errors.append(f"VO timeline invalid: {bad_time}")

    # typography
    typ = film.get("typography") or {}
    words, cards = typ.get("narrated_words"), typ.get("cards")
    if not isinstance(words, int) or not isinstance(cards, int):
        errors.append("typography.narrated_words and .cards must be integers")
    elif cards < 1 or words < cards:
        errors.append(f"typography cards {cards} / words {words}: need 1 <= cards <= words")

    # deliverable
    dl = film.get("deliverable") or {}
    sha = (dl.get("sha256") or "").strip()
    if sha and not re.fullmatch(r"[0-9a-f]{64}", sha):
        errors.append("deliverable.sha256 must be 64 lowercase hex chars")

    # build paths
    for k in ("frames_3d", "frames_1080p", "lookdev"):
        v = (film.get("build") or {}).get(k)
        if not v:
            warnings.append(f"build.{k} not set — resume/status will not work for it")
        elif k == "frames_3d" and isinstance(v, list) and not all(isinstance(x, str) for x in v):
            errors.append("build.frames_3d list must contain path strings")

    bio = film.get("biomech") or {}
    if bio:
        if not (REPO / (bio.get("module") or "")).exists():
            errors.append(f"biomech.module missing: {bio.get('module')}")
        if not (REPO / (bio.get("gate") or "")).exists():
            errors.append(f"biomech.gate missing: {bio.get('gate')}")
        params = bio.get("params") or {}
        for k in ("m_body_kg", "k_nm_per_rad", "theta0_rad"):
            if not isinstance(params.get(k), (int, float)) or params[k] <= 0:
                errors.append(f"biomech.params.{k} must be a positive number")
        measured = bio.get("measured") or {}
        targets = bio.get("targets") or {}
        peak = measured.get("peak_accel_g")
        band = targets.get("peak_accel_g")
        if isinstance(peak, (int, float)) and band and not (band[0] <= peak <= band[1]):
            errors.append(f"biomech.measured.peak_accel_g {peak} outside {band} — "
                          f"re-run verify_physics_gate.py and update the film file")

    gates = film.get("gates") or {}
    if not (0 < (gates.get("max_static_hold_sec") or 0) <= 5):
        warnings.append("gates.max_static_hold_sec looks unusual (expected 1.0–3.0)")
    return errors, warnings


def main():
    ap = argparse.ArgumentParser(description="Validate a Monarch film.json")
    ap.add_argument("film", nargs="?")
    ap.add_argument("--new", action="store_true", help="print a blank film.json and exit")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if args.new:
        print(json.dumps(new_film_template(), indent=2))
        return 0
    if not args.film:
        ap.error("film.json path required (or --new)")

    data = json.loads(Path(args.film).read_text())
    errors, warnings = validate(data)

    if args.json:
        print(json.dumps({"film": args.film, "passed": not errors,
                          "errors": errors, "warnings": warnings}, indent=2))
        return 0 if not errors else 1

    shots = data.get("shots") or {}
    print("=" * 68)
    print(f"FILM VALIDATION  |  {data.get('id')}  ({len(shots)} shots, {data.get('frames')} frames)")
    print("=" * 68)
    if not errors:
        print(f"  PASSED — acts, shot tiling, engines, audio, typography all consistent")
    for w in warnings:
        print(f"  warning: {w}")
    for e in errors:
        print(f"  ERROR:   {e}")
    print("-" * 68)
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
