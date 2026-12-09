#!/usr/bin/env python3
"""Split a render into frame-range jobs for Flamenco (or any worker pool).

Flamenco splits by frames, requires identical paths and Blender on every worker, and is
happiest when each job is a contiguous range that can be resumed. So: contiguous, gapless,
disjoint, and costed before it is balanced.

    .venv/bin/python3 craft/split_jobs.py films/wet-leaf.json --chunk 240 --costs card_render
    .venv/bin/python3 craft/split_jobs.py films/wet-leaf.json --workers 4 --out jobs.json

Cost model: a shot costs `frames * cost_per_frame(set)`. Cutaway/jet sets are heavier
(volume scattering, emission), leaf/gut are medium, cards are trivial. The model is a
starting point, not a measurement — the render log is the measurement, and the numbers
here exist so the split can be argued with.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

COST_PER_FRAME = {"leaf": 1.0, "gut": 1.15, "cutaway": 1.6, "jet": 1.4, "lab": 1.1,
                  "foam": 1.2, "tray": 1.0, "card": 0.15, "blueprint": 0.1}


def shot_costs(film: dict, set_of: dict[str, str] | None = None) -> list[dict]:
    out = []
    for sid, shot in (film.get("shots") or {}).items():
        frames = shot["end"] - shot["start"] + 1
        kind = (set_of or {}).get(sid, shot.get("set", "leaf"))
        out.append({"shot": sid, "start": shot["start"], "end": shot["end"],
                    "frames": frames, "set": kind,
                    "cost": round(frames * COST_PER_FRAME.get(kind, 1.0), 2)})
    return sorted(out, key=lambda s: s["start"])


def split_by_frames(film: dict, chunk: int, set_of=None) -> list[dict]:
    shots = shot_costs(film, set_of)
    total = sum(s["frames"] for s in shots)
    jobs, cur = [], []
    for s in shots:
        cur.append(s)
        if sum(x["frames"] for x in cur) >= chunk:
            jobs.append(cur)
            cur = []
    if cur:
        jobs.append(cur)
    out = []
    for i, group in enumerate(jobs):
        out.append({"job": f"{film.get('slug', 'film')}-{i:02d}",
                    "frames": [group[0]["start"], group[-1]["end"]],
                    "shots": [g["shot"] for g in group],
                    "cost": round(sum(g["cost"] for g in group), 2)})
    assert sum(j["frames"][1] - j["frames"][0] + 1 for j in out) == total, "split lost frames"
    return out


def split_balanced(film: dict, workers: int, set_of=None) -> list[dict]:
    """Greedy longest-first over a contiguous order, so ranges stay gapless."""
    shots = shot_costs(film, set_of)
    if workers < 1 or workers > len(shots):
        raise SystemExit(f"workers must be 1..{len(shots)}")
    # contiguous partition: choose workers-1 cut points that minimise the heaviest part
    n = len(shots)
    prefix = [0]
    for s in shots:
        prefix.append(prefix[-1] + s["cost"])
    best = None
    from itertools import combinations
    for cuts in combinations(range(1, n), workers - 1):
        bounds = (0, *cuts, n)
        parts = [(bounds[i], bounds[i + 1]) for i in range(len(bounds) - 1)]
        loads = [prefix[b] - prefix[a] for a, b in parts]
        key = (max(loads), -min(loads))      # then the lightest worker, so no one idles
        if best is None or key < best[0]:
            best = (key, parts)
    _, parts = best
    out = []
    for i, (a, b) in enumerate(parts):
        group = shots[a:b]
        out.append({"job": f"{film.get('slug', 'film')}-w{i:02d}",
                    "frames": [group[0]["start"], group[-1]["end"]],
                    "shots": [g["shot"] for g in group],
                    "cost": round(sum(g["cost"] for g in group), 2)})
    total = sum(j["frames"][1] - j["frames"][0] + 1 for j in out)
    assert total == sum(s["frames"] for s in shots), "balanced split lost frames"
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("film")
    ap.add_argument("--chunk", type=int, default=0)
    ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--engine", default="", help="read each shot's set from the engine's SHOT_PLAN")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    film = json.loads(Path(a.film).read_text())
    set_of = None
    if a.engine:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from craft.engine_trace import shot_plan
        set_of = {sid: cfg["set"] for sid, cfg in shot_plan(Path(a.engine)).items()}
    if a.workers:
        jobs = split_balanced(film, a.workers, set_of)
    else:
        jobs = split_by_frames(film, a.chunk or 240, set_of)
    widths = [j["frames"][1] - j["frames"][0] + 1 for j in jobs]
    print(f"{len(jobs)} jobs over {sum(widths)} frames")
    for j, w in zip(jobs, widths):
        print(f"  {j['job']:22} {j['frames'][0]:>5}-{j['frames'][1]:<5} {w:>4} f  "
              f"cost {j['cost']:>7.2f}  {len(j['shots'])} shots")
    spread = max(widths) / max(min(widths), 1)
    print(f"  heaviest/lightest cost: "
          f"{max(j['cost'] for j in jobs) / max(min(j['cost'] for j in jobs), 1e-9):.2f}x")
    if a.out:
        Path(a.out).write_text(json.dumps({"film": film.get("slug"), "jobs": jobs}, indent=2) + "\n")
        print(f"  -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
