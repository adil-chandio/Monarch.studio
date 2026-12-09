#!/usr/bin/env python3
"""Write a scene trace for a rendered film by executing its engine's animation code.

    .venv/bin/python3 scripts/trace_engine.py --film films/wet-leaf.json \
        --engine projects/bombardier-beetle/wetleaf_engine.py \
        --out films/cards/wet-leaf/trace.json

The output is the input `scripts/probe_pass.py --trace` needs to answer the probes that
were skipped on the delivered film (emission curves, tank fill, valve rotation).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from craft import engine_trace as ET  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--film", required=True)
    ap.add_argument("--engine", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--also", action="append", default=[],
                    help="extra module holding animate_section (the Act II kit)")
    a = ap.parse_args()

    film = json.loads(Path(a.film).read_text())
    sources = [Path(x) for x in a.also]
    payload = ET.build_trace(Path(a.engine), film, only=a.only, sources=sources)
    rep = payload["report"]
    ET.write(Path(a.out), payload)

    print(f"trace -> {a.out}")
    print(f"  film     : {payload['film']}")
    print(f"  engine   : {payload['source']}")
    print(f"  frames   : {payload['frames']} sampled")
    print(f"  shots    : {len(rep['shots'])} traced, {len(rep['untraced'])} untraced")
    for sid, info in rep["shots"].items():
        print(f"    {sid} {info['action']:14} {info['frames'][0]:>5}-{info['frames'][1]:<5} "
              f"{len(info['channels'])} channels")
    for line in rep["untraced"]:
        print(f"    UNTRACED {line}")
    return 0 if rep["shots"] else 1


if __name__ == "__main__":
    sys.exit(main())
