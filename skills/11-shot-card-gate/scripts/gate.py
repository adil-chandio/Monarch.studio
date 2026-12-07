#!/usr/bin/env python3
"""One entry point for the shot-card gate: check, trace, probe, judge."""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PY = sys.executable


def run(args: list[str]) -> int:
    return subprocess.run([PY, *args], cwd=ROOT).returncode


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("check")
    c.add_argument("cards")
    c.add_argument("--film", default="")

    t = sub.add_parser("trace")
    t.add_argument("film")
    t.add_argument("--engine", required=True)
    t.add_argument("--also", action="append", default=[])
    t.add_argument("--out", required=True)

    p = sub.add_parser("probe")
    p.add_argument("cards")
    p.add_argument("--video", default="")
    p.add_argument("--trace", default="")
    p.add_argument("--trace-only", action="store_true")
    p.add_argument("--report", default="")

    j = sub.add_parser("judge")
    j.add_argument("--cards", required=True)
    j.add_argument("--report", required=True)

    a = ap.parse_args()
    if a.cmd == "check":
        args = ["scripts/validate_cards.py", a.cards] + (["--film", a.film] if a.film else [])
        return run(args)
    if a.cmd == "trace":
        args = ["scripts/trace_engine.py", "--film", a.film, "--engine", a.engine, "--out", a.out]
        for extra in a.also:
            args += ["--also", extra]
        return run(args)
    if a.cmd == "probe":
        args = ["scripts/probe_pass.py", "--cards", a.cards]
        if a.video:
            args += ["--video", a.video]
        if a.trace:
            args += ["--trace", a.trace]
        if a.trace_only:
            args.append("--trace-only")
        if a.report:
            args += ["--report", a.report]
        return run(args)
    return run(["-m", "craft.judge", "--cards", a.cards, "--report", a.report])


if __name__ == "__main__":
    sys.exit(main())
