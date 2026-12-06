#!/usr/bin/env python3
"""
Multi-aspect gate (P2)
======================
Checks that derived masters are:
  * geometrically exact (aspect within 2.5e-3 — one even-pixel rounding step on 1080 wide)
  * subject-preserving (the detail centroid survives inside the framed area)
  * never upscaled (output dimensions <= source)
and proves the subject-aware crop beats a blind centre crop on an off-centre subject.

  .venv/bin/python3 scripts/verify_multi_aspect_gate.py
  .venv/bin/python3 scripts/verify_multi_aspect_gate.py --json
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "sdk"))

from monarch_blender_v16.multi_aspect import (  # noqa: E402
    aspect_value, crop_window, detect_subject, grade_aspect_fit, reframe_image, subject_from_file,
)

TOL = 2.5e-3
GOLDENS = ["09_S05_neural_xray_resilin_f0640.jpg", "15_S11_broken_tooth_fracture_f1568.jpg",
           "20_S16_mobius_loop_match_f2297.jpg"]


def check_goldens():
    from PIL import Image
    errors, rows = [], []
    gdir = REPO / "benchmarks/v17.1_full_film_golden"
    with tempfile.TemporaryDirectory() as td:
        for name in GOLDENS:
            src = gdir / name
            if not src.exists():
                errors.append(f"golden missing: {name}")
                continue
            for aspect in ("16:9", "1:1"):
                out = Path(td) / f"{Path(name).stem}_{aspect.replace(':', 'x')}.jpg"
                r = reframe_image(src, aspect, out, subject_xy=subject_from_file(src))
                w, h = r["size"]
                sw, sh = Image.open(src).size
                if abs(w / h - aspect_value(aspect)) > TOL:
                    errors.append(f"{name} {aspect}: aspect {w/h:.4f} outside tolerance")
                if w > sw or h > sh:
                    errors.append(f"{name} {aspect}: upscaled ({w}x{h} from {sw}x{sh})")
                cx, cy = detect_subject(np.asarray(Image.open(out).convert("L"), dtype=np.float32))
                if not (0.1 * w <= cx <= 0.9 * w and 0.1 * h <= cy <= 0.9 * h):
                    errors.append(f"{name} {aspect}: subject centroid ({cx:.0f},{cy:.0f}) "
                                  f"fell outside the safe area")
                rows.append({"golden": name, "aspect": aspect, "size": [w, h],
                             "aspect_err": round(abs(w / h - aspect_value(aspect)), 5),
                             "subject": [round(cx), round(cy)]})
    return rows, errors


def check_subject_vs_blind():
    """An off-centre subject must survive the aware crop and be lost by the blind one."""
    from PIL import Image
    h, w = 1920, 1080
    arr = np.full((h, w, 3), 18, dtype=np.uint8)
    arr[150:330, 420:660] = 240           # bright blob near the top
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "offcentre.jpg"
        Image.fromarray(arr).save(src)
        aware = Path(td) / "aware.jpg"
        blind = Path(td) / "blind.jpg"
        reframe_image(src, "1:1", aware, subject_xy=subject_from_file(src))
        box = crop_window(w, h, "1:1")    # no subject -> blind centre crop
        Image.open(src).crop((box[0], box[1], box[0] + box[2], box[1] + box[3])).save(blind)

        a = np.asarray(Image.open(aware).convert("L"), dtype=np.float32)
        b = np.asarray(Image.open(blind).convert("L"), dtype=np.float32)
        aware_kept = float(a.max()) > 200
        blind_lost = float(b.max()) < 200
        return {"aware_keeps_subject": aware_kept, "blind_loses_subject": blind_lost}, \
               ([] if (aware_kept and blind_lost) else
                ["subject-aware crop did not beat the blind crop — the rule is decorative"])


def check_retention():
    """Subject-aware crop must retain the shot's energy; a blind crop must not."""
    from PIL import Image
    h, w = 1920, 1080
    arr = np.full((h, w, 3), 18, dtype=np.uint8)
    arr[150:330, 420:660] = 240
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "offcentre.jpg"
        Image.fromarray(arr).save(src)
        aware = Path(td) / "aware.jpg"
        blind = Path(td) / "blind.jpg"
        reframe_image(src, "1:1", aware, subject_xy=subject_from_file(src))
        box = crop_window(w, h, "1:1")
        Image.open(src).crop((box[0], box[1], box[0] + box[2], box[1] + box[3])).save(blind)
        a = grade_aspect_fit(aware, "9:16")["energy_retained"]   # measure content, not crop
        b = grade_aspect_fit(blind, "9:16")["energy_retained"]
    rows = {"aware_energy": a, "blind_energy": b}
    errors = []
    if not (a > b):
        errors.append("subject-aware crop retained no more energy than the blind crop")
    return rows, errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    rows, errors = check_goldens()
    control, ctrl_errors = check_subject_vs_blind()
    deriv, deriv_errors = check_retention()
    errors += ctrl_errors + deriv_errors

    if args.json:
        print(json.dumps({"passed": not errors, "rows": rows, "control": control,
                          "retention": deriv, "errors": errors}, indent=2))
        return 0 if not errors else 1

    print("=" * 74)
    print("MULTI-ASPECT GATE")
    print("=" * 74)
    for r in rows:
        print(f"  {r['golden'][:44]:<46}{r['aspect']:<6}{r['size'][0]}x{r['size'][1]:<7}"
              f"err {r['aspect_err']:.5f}")
    print(f"  control: aware keeps subject = {control['aware_keeps_subject']}, "
          f"blind loses it = {control['blind_loses_subject']}")
    if deriv:
        print(f"  retention control: aware {deriv.get('aware_energy')} vs blind {deriv.get('blind_energy')}")
    print("-" * 74)
    if errors:
        print("FAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("PASSED — exact aspect, subject preserved, zero upscaling.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
