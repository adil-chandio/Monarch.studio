#!/usr/bin/env python3
"""
Monarch Studio — Visual Similarity Gate (SSIM vs golden frames)
==============================================================
Closes the last "look-dev was approved by eye" hole: a rendered frame is compared
numerically against the approved golden frame for that shot.

Usage:
  .venv/bin/python3 scripts/verify_visual_gate.py \
      --reference benchmarks/v17.1_full_film_golden/15_S11_broken_tooth_fracture_f1568.jpg \
      --candidate /tmp/build/lookdev/15_S11_broken_tooth_fracture_f1568.png

  .venv/bin/python3 scripts/verify_visual_gate.py --dir benchmarks/v17.1_full_film_golden \
      --candidates /tmp/new_lookdev            # match by filename
  .venv/bin/python3 scripts/verify_visual_gate.py --self-test

How to read the score:
  SSIM >= 0.85  same look (structure, exposure and palette agree)
  0.65 – 0.85   drifted — check f-stop, HDRI rotation, exposure, or a changed prop
  < 0.65        different shot or broken scene

SSIM is deliberately used instead of pixel equality: OIDN/Cycles micro-variance must not
fail a good render, but a wrong f-stop or a mis-rotated HDRI must.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

THRESHOLD = 0.85


def _load(path, size=None):
    from PIL import Image
    im = Image.open(path).convert("L")
    if size and im.size != size:
        im = im.resize(size, Image.LANCZOS)
    return np.asarray(im, dtype=np.float64) / 255.0


def ssim(a, b):
    from skimage.metrics import structural_similarity
    return float(structural_similarity(a, b, data_range=1.0))


def compare(ref_path, cand_path, threshold=THRESHOLD):
    ref = _load(ref_path)
    cand = _load(cand_path, size=(ref.shape[1], ref.shape[0]))
    score = ssim(ref, cand)
    mae = float(np.mean(np.abs(ref - cand)))
    verdict = "pass" if score >= threshold else ("drift" if score >= 0.65 else "fail")
    return {"reference": str(ref_path), "candidate": str(cand_path),
            "ssim": round(score, 4), "mae": round(mae, 4), "verdict": verdict,
            "passed": score >= threshold}


def self_test():
    """A gate nobody has seen fail is not a gate."""
    from PIL import Image, ImageFilter
    import tempfile
    ref = Path(__file__).resolve().parents[1] / "benchmarks/v17.1_full_film_golden/15_S11_broken_tooth_fracture_f1568.jpg"
    if not ref.exists():
        print("self-test needs a golden frame:", ref)
        return 1
    with tempfile.TemporaryDirectory() as td:
        same = Path(td) / "same.png"
        bad = Path(td) / "bad.png"
        im = Image.open(ref).convert("RGB")
        im.save(same)
        # deliberately wrong: heavy blur + flattened exposure (a mis-focused, mis-exposed shot)
        arr = np.asarray(im.filter(ImageFilter.GaussianBlur(6)), dtype=np.float32)
        arr = np.clip(arr * 0.45 + 90, 0, 255).astype(np.uint8)
        Image.fromarray(arr).save(bad)

        ok = compare(ref, same)
        ko = compare(ref, bad)
        print(f"  identical  ssim={ok['ssim']}  -> {ok['verdict']}")
        print(f"  degraded   ssim={ko['ssim']}  -> {ko['verdict']}")
        if ok["passed"] and not ko["passed"]:
            print("SELF-TEST PASSED — the gate separates a good render from a broken one")
            return 0
        print("SELF-TEST FAILED — the gate cannot tell them apart")
        return 1


def main():
    ap = argparse.ArgumentParser(description="Monarch visual (SSIM) gate")
    ap.add_argument("--reference")
    ap.add_argument("--candidate")
    ap.add_argument("--dir", help="directory of golden frames")
    ap.add_argument("--candidates", help="directory of new frames (matched by filename)")
    ap.add_argument("--threshold", type=float, default=THRESHOLD)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        return self_test()

    if args.dir and args.candidates:
        refs = {p.name: p for p in Path(args.dir).iterdir() if p.suffix.lower() in {".jpg", ".png"}}
        cands = {p.stem: p for p in Path(args.candidates).iterdir()
                 if p.suffix.lower() in {".jpg", ".png"}}
        rows, failed = [], []
        for name, ref in sorted(refs.items()):
            stem = Path(name).stem
            cand = cands.get(stem)
            if not cand:
                rows.append({"reference": name, "candidate": None, "ssim": None,
                             "verdict": "missing", "passed": False})
                failed.append(name)
                continue
            r = compare(ref, cand, args.threshold)
            rows.append(r)
            if not r["passed"]:
                failed.append(f"{name} ({r['ssim']})")
        if args.json:
            import json
            print(json.dumps({"passed": not failed, "rows": rows}, indent=2, default=str))
            return 0 if not failed else 1
        print(f"{'golden':<58}{'ssim':>8}  verdict")
        for r in rows:
            name = Path(r["reference"]).name
            score = "-" if r["ssim"] is None else f"{r['ssim']:.3f}"
            print(f"{name:<58}{score:>8}  {r['verdict']}")
        print("-" * 76)
        print("PASSED" if not failed else f"FAILED: {failed}")
        return 0 if not failed else 1

    if not (args.reference and args.candidate):
        ap.error("give --reference and --candidate, or --dir and --candidates, or --self-test")

    r = compare(args.reference, args.candidate, args.threshold)
    if args.json:
        import json
        print(json.dumps(r, indent=2))
        return 0 if r["passed"] else 1
    print(f"SSIM {r['ssim']:.4f}  (MAE {r['mae']:.4f})  -> {r['verdict']}  "
          f"[threshold {args.threshold}]")
    return 0 if r["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
