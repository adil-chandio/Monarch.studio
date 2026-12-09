#!/usr/bin/env python3
"""
Derive platform masters from one render (P2).

  .venv/bin/python3 scripts/reframe_masters.py \
      --frames /tmp/v17_full_build/frames_1080p --out /tmp/masters --aspects 16:9,1:1 --every 200
  .venv/bin/python3 scripts/reframe_masters.py --frames <dir> --out <dir> --aspects 16:9
"""
import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "sdk"))

from monarch_blender_v16.multi_aspect import reframe_image, subject_from_file  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--aspects", default="16:9,1:1")
    ap.add_argument("--every", type=int, default=1, help="take every Nth frame")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    src = Path(args.frames)
    files = sorted(p for p in src.iterdir() if p.suffix.lower() in {".jpg", ".png"})[:: max(1, args.every)]
    if args.limit:
        files = files[: args.limit]
    if not files:
        print(f"no frames in {src}")
        return 1

    rows = []
    for aspect in [a.strip() for a in args.aspects.split(",") if a.strip()]:
        for f in files:
            out = Path(args.out) / aspect.replace(":", "x") / f"{f.stem}.jpg"
            r = reframe_image(f, aspect, out, subject_xy=subject_from_file(f))
            rows.append({"source": f.name, "aspect": aspect, **r})
    print(json.dumps({"count": len(rows), "first": rows[0] if rows else None}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
