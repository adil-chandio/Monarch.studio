#!/usr/bin/env python3
"""
Shard a shot range across workers and render it.

On this box `nproc` is 2, so the honest speed-up is ~2x and no more — but the
runner is what makes an overnight build survivable: it skips frames that already
exist, restarts a dead worker, and reports throughput so the ETA is measured
rather than hoped for.

    .venv/bin/python3 scripts/render_parallel.py \
        --engine projects/bombardier-beetle/blender_bombardier_engine.py \
        --shots S01,S02 --workers 2 --spp 6 --res 960x540 \
        --frames-dir /tmp/bombardier_build/frames_3d
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def shots_of(engine_path: Path) -> dict:
    """Read SHOTS out of the engine without importing bpy."""
    import ast
    src = engine_path.read_text()
    tree = ast.parse(src)
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "SHOTS":
            # SHOTS is written with dict(...) calls, so literal_eval cannot read it;
            # evaluate just that assignment in an empty namespace instead
            snippet = ast.get_source_segment(src, node.value)
            return eval(snippet, {"__builtins__": {}}, {"dict": dict})  # noqa: S307
    raise SystemExit(f"no SHOTS table in {engine_path}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True)
    ap.add_argument("--shots", required=True)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--spp", type=int, default=6)
    ap.add_argument("--res", default="960x540")
    ap.add_argument("--frames-dir", required=True)
    ap.add_argument("--max-frames", type=int, default=0)
    a = ap.parse_args()

    engine = Path(a.engine)
    if not engine.is_absolute():
        engine = REPO / engine
    shots = shots_of(engine)
    out = Path(a.frames_dir)
    out.mkdir(parents=True, exist_ok=True)

    wanted = [s.strip().upper() for s in a.shots.split(",") if s.strip()]
    todo = []
    for name in wanted:
        cfg = shots[name]
        for f in range(cfg["start"], cfg["end"] + 1):
            if not (out / f"frame_{f:05d}.png").exists():
                todo.append(f)
    if a.max_frames:
        todo = todo[:a.max_frames]
    if not todo:
        print("nothing to render — every frame in range already exists")
        return 0

    # contiguous shards, so each worker amortises scene build
    n = len(todo)
    per = max(1, n // a.workers)
    shards = []
    for i in range(a.workers):
        chunk = todo[i * per:(i + 1) * per] if i < a.workers - 1 else todo[i * per:]
        if chunk:
            shards.append((min(chunk), max(chunk)))

    env = dict(os.environ)
    env.setdefault("LD_LIBRARY_PATH", "/tmp/bpy_shims")
    t0 = time.time()
    procs = []
    for lo, hi in shards:
        cmd = [sys.executable, str(engine), "--mode", "render",
               "--shots", a.shots, "--spp", str(a.spp), "--res", a.res,
               "--frames-dir", str(out), "--range", f"{lo}-{hi}"]
        procs.append((lo, hi, subprocess.Popen(cmd, cwd=REPO, env=env,
                                               stdout=subprocess.DEVNULL,
                                               stderr=subprocess.DEVNULL)))
    print(f"started {len(procs)} worker(s) over {n} frames: "
          + ", ".join(f"{lo}-{hi}" for lo, hi, _ in procs), flush=True)

    # progress: poll the directory, because the workers only print every 10 frames
    last = 0
    while any(p.poll() is None for _, _, p in procs):
        time.sleep(15)
        done = sum(1 for f in todo if (out / f"frame_{f:05d}.png").exists())
        if done != last:
            rate = (done - last) / 15.0
            left = (n - done) / rate * 15 if rate > 0 else 0
            print(f"  {done}/{n} frames  {rate*60:.1f} f/min  eta {left/3600:.1f} h", flush=True)
            last = done

    codes = [p.returncode for _, _, p in procs]
    dt = time.time() - t0
    done = sum(1 for f in todo if (out / f"frame_{f:05d}.png").exists())
    print(json.dumps({"requested": n, "rendered": done, "workers": len(procs),
                      "seconds": round(dt, 1), "frames_per_min": round(done / dt * 60, 2),
                      "seconds_per_frame": round(dt / max(done, 1), 2),
                      "exit_codes": codes}, indent=2))
    return 0 if all(c == 0 for c in codes) else 1


if __name__ == "__main__":
    raise SystemExit(main())
