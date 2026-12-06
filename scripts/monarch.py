#!/usr/bin/env python3
"""
Monarch CLI — one entry point for a film described by `film.json`.

  .venv/bin/python3 scripts/monarch.py doctor
  .venv/bin/python3 scripts/monarch.py validate films/planthopper-gears-v17.json
  .venv/bin/python3 scripts/monarch.py status   films/planthopper-gears-v17.json
  .venv/bin/python3 scripts/monarch.py render   films/planthopper-gears-v17.json --shots S10,S11
  .venv/bin/python3 scripts/monarch.py render   films/planthopper-gears-v17.json --execute
  .venv/bin/python3 scripts/monarch.py verify   media/film.mp4 --film films/planthopper-gears-v17.json
  .venv/bin/python3 scripts/monarch.py script   my-script.mst --write   # .mst -> plan + film
  .venv/bin/python3 scripts/monarch.py season   films/season.json          # series gate + build queue
  .venv/bin/python3 scripts/monarch.py package  films/film.json --mp4 x.mp4  # upload package + platform gate
  .venv/bin/python3 scripts/monarch.py gates                              # all gate self-tests

`render` is RESUMABLE: it scans `build.frames_3d` for what already exists, computes the
contiguous gaps per shot, and only renders those. A crashed session loses at most the
batch that was in flight. Dry-run by default — pass `--execute` to actually render.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PY = sys.executable

# measured on this repo (benchmarks/PRODUCTION_LEDGER.md)
SEC_PER_FRAME = {4: 9.1, 3: 6.0, 2: 4.3, 1: 2.2}


def load(film_path):
    return json.loads(Path(film_path).read_text())


def frames_dirs(film):
    """`build.frames_3d` may be one directory or a list — split builds are normal
    (Act I pilot + Acts II-IV full build). Missing frames are the union complement."""
    raw = (film.get("build") or {}).get("frames_3d") or "/tmp/frames_3d"
    items = raw if isinstance(raw, list) else [raw]
    return [Path(i) for i in items]


def existing_frames(film):
    out = set()
    for d in frames_dirs(film):
        if not d.is_dir():
            continue
        for p in d.glob("frame_*.png"):
            stem = p.stem.split("_")[-1]
            if stem.isdigit():
                out.add(int(stem))
    return out


def shot_ranges(film, only=None):
    shots = film.get("shots") or {}
    items = sorted(shots.items(), key=lambda kv: kv[1]["start"])
    if only:
        wanted = {s.strip().upper() for s in only.split(",") if s.strip()}
        items = [(n, s) for n, s in items if n.upper() in wanted]
    return items


def missing_runs(have, start, end):
    runs, run_start = [], None
    for f in range(start, end + 1):
        if f in have:
            if run_start is not None:
                runs.append((run_start, f - 1))
                run_start = None
        elif run_start is None:
            run_start = f
    if run_start is not None:
        runs.append((run_start, end))
    return runs


def cmd_status(args):
    film = load(args.film)
    have = existing_frames(film)
    total = film["frames"]
    print("=" * 72)
    srcs = ", ".join(str(d) for d in frames_dirs(film))
    print(f"STATUS  |  {film.get('title') or film.get('id')}")
    print(f"  sources: {srcs}")
    print("=" * 72)
    print(f"  {'shot':<7}{'range':<16}{'rendered':<18}{'missing':<10}{'eta':<8}")
    grand_missing, eta = 0, 0.0
    for name, s in shot_ranges(film, args.shots):
        n = s["end"] - s["start"] + 1
        got = sum(1 for f in range(s["start"], s["end"] + 1) if f in have)
        miss = n - got
        grand_missing += miss
        eta += miss * SEC_PER_FRAME.get(s.get("spp", 2), 4.3)
        flag = "" if miss == 0 else f"{miss}"
        print(f"  {name:<7}{s['start']}..{s['end']:<10}{got}/{n:<14}{flag:<10}"
              f"{(miss * SEC_PER_FRAME.get(s.get('spp', 2), 4.3)) / 60:.0f}m")
    print("-" * 72)
    print(f"  film frames {len([f for f in have if f < total])}/{total}   "
          f"missing {grand_missing}   ETA ~{eta / 60:.0f} min")
    print(f"  resume with: monarch render {args.film} --execute")
    return 0


def cmd_render(args):
    film = load(args.film)
    have = existing_frames(film)
    engines = film.get("engines") or {}
    jobs, eta = [], 0.0
    for name, s in shot_ranges(film, args.shots):
        runs = missing_runs(have, s["start"], s["end"])
        if not runs:
            continue
        eng_key = s.get("engine")
        eng_path = engines.get(eng_key)
        if not eng_path:
            print(f"  !! {name}: engine '{eng_key}' not declared")
            continue
        for a, b in runs:
            eta += (b - a + 1) * SEC_PER_FRAME.get(s.get("spp", 2), 4.3)
            jobs.append((name, eng_key, eng_path, a, b))

    if not jobs:
        print("Nothing to render — every requested frame already exists in the build dirs.")
        return 0

    print("=" * 72)
    print(f"RESUME PLAN  |  {len(jobs)} gap run(s), ~{eta / 60:.0f} min at measured rates")
    print("=" * 72)
    cmds = []
    for name, eng_key, eng_path, a, b in jobs:
        if eng_key == "act1":
            cmd = [PY, eng_path, "--mode", "render", "--shot", name, "--start", str(a), "--end", str(b)]
        else:
            cmd = [PY, eng_path, "--mode", "render", "--shots", name, "--start", str(a), "--end", str(b)]
        cmds.append((name, a, b, cmd))
        print(f"  {name:<6} {a}..{b}  ({b - a + 1} frames)")

    if not args.execute:
        print("\nDry run. Add --execute to render these runs (each as its own process).")
        return 0

    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = "/tmp/bpy_shims"
    for name, a, b, cmd in cmds:
        print(f"\n>>> {name} {a}..{b}")
        res = subprocess.run(cmd, cwd=REPO, env=env)
        if res.returncode != 0:
            print(f"!! {name} {a}..{b} failed with {res.returncode}; stopping "
                  f"(re-run the same command to resume from the new gap)")
            return res.returncode
    print("\nAll gap runs finished. Re-run `status` to confirm 100%.")
    return 0


def cmd_verify(args):
    film = load(args.film) if args.film else None
    mp4 = args.mp4
    steps = [
        ("deliverable", [PY, "scripts/verify_v16_gate.py", mp4]),
        ("audio (shipped AAC)", [PY, "scripts/verify_audio_gate.py", "--from-mp4", mp4]),
        ("frames (motion truth)", [PY, "scripts/verify_frames.py", "--from-mp4", mp4, "--fps",
                                   str((film or {}).get("fps", 30))]),
    ]
    failed = []
    for label, cmd in steps:
        print(f"\n=== {label} ===")
        res = subprocess.run(cmd, cwd=REPO)
        if res.returncode != 0:
            failed.append(label)
    print("\n" + "=" * 72)
    if failed:
        print(f"VERIFY FAILED: {failed}")
        return 1
    print("VERIFY PASSED: deliverable + shipped audio + motion truth")
    return 0


def cmd_ship(args):
    """One command: build the delivery kit, then verify what will be uploaded."""
    film = load(args.film)
    kit = [PY, "scripts/make_deliverables.py", "--film", args.film,
           "--frames", str((film.get("build") or {}).get("frames_1080p", "")),
           "--out", args.out]
    if args.mp4:
        kit += ["--mp4", args.mp4]
    print("=== delivery kit ===")
    if subprocess.run(kit, cwd=REPO).returncode != 0:
        print("delivery kit failed")
        return 1
    if not args.mp4:
        print("no --mp4 given: skipped the verify chain")
        return 0
    args_class = argparse.Namespace(mp4=args.mp4, film=args.film)
    return cmd_verify(args_class)


def cmd_season(args):
    """Validate a season and show the production queue: what is shot, what is only planned."""
    sys.path.insert(0, str(REPO))
    from sdk.monarch_blender_v16.series import (
        load_season, validate_season, summarise, _anti_clone_module)

    season = load_season(args.season)
    rep = validate_season(season, _anti_clone_module())
    print(summarise(rep))
    print(f"\n{'n':>2}  {'episode':<22} {'len':>6}  {'stakes':>7}  status")
    print("-" * 68)
    for ep in season.episodes:
        status = "shot" if ep.realised else ("planned (film.json missing)" if ep.film else "planned")
        print(f"{ep.n:>2}  {ep.id:<22} {ep.runtime_sec:>5.1f}s  {ep.stakes:>7.2f}  {status}")
    todo = [ep for ep in season.episodes if not ep.realised]
    print("-" * 68)
    print(f"season '{season.id}': {len(season.episodes) - len(todo)}/{len(season.episodes)} shot, "
          f"{sum(ep.runtime_sec for ep in season.episodes):.0f}s total")
    if todo:
        nxt = sorted(todo, key=lambda e: e.n)[0]
        print(f"next to build: ep{nxt.n} '{nxt.title}' — {nxt.one_image[:70]}...")
    return 0 if rep.ok else 1


def cmd_package(args):
    """Build the per-platform upload package and gate it, including thumbnail provenance."""
    return subprocess.run([PY, "scripts/verify_distribution.py", "--film", args.film,
                           "--out", args.out]
                          + (["--mp4", args.mp4] if args.mp4 else []), cwd=REPO).returncode


def cmd_gates(_args):
    steps = [
        ("repo audit", [PY, "scripts/audit_repo.py"]),
        ("level gate (example passes)", [PY, "scripts/verify_level_gate.py",
                                         "docs/examples/example_plan_spider_web.json"]),
        ("film validates", [PY, "scripts/validate_film.py", "films/planthopper-gears-v17.json"]),
        ("visual gate self-test", [PY, "scripts/verify_visual_gate.py", "--self-test"]),
        ("physics gate self-test", [PY, "scripts/verify_physics_gate.py", "--self-test"]),
        ("ik gate self-test", [PY, "scripts/verify_ik_gate.py", "--self-test"]),
        ("aspect gate", [PY, "scripts/verify_multi_aspect_gate.py"]),
        ("anti-clone self-test", [PY, "scripts/verify_anti_clone.py", "--self-test"]),
        ("series gate self-test", [PY, "scripts/verify_series_gate.py", "--self-test"]),
        ("gpu parity self-test", [PY, "scripts/verify_gpu_parity.py", "--self-test"]),
        ("distribution gate self-test", [PY, "scripts/verify_distribution.py", "--self-test"]),
    ]
    failed = []
    for label, cmd in steps:
        print(f"\n=== {label} ===")
        if subprocess.run(cmd, cwd=REPO).returncode != 0:
            failed.append(label)
    print("\n" + "=" * 72)
    print(f"GATES {'PASSED' if not failed else 'FAILED: ' + str(failed)}")
    return 0 if not failed else 1


def main():
    ap = argparse.ArgumentParser(prog="monarch", description="Monarch Studio film CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor", help="run the repository self-audit")

    p = sub.add_parser("validate", help="validate a film.json")
    p.add_argument("film")

    p = sub.add_parser("status", help="rendered vs missing frames per shot, with ETA")
    p.add_argument("film")
    p.add_argument("--shots", default=None)

    p = sub.add_parser("render", help="resumable render: only the missing frame runs")
    p.add_argument("film")
    p.add_argument("--shots", default=None)
    p.add_argument("--execute", action="store_true", help="actually render (default: dry run)")

    p = sub.add_parser("verify", help="deliverable + shipped-audio + motion gates on one MP4")
    p.add_argument("mp4")
    p.add_argument("--film", default=None)

    p = sub.add_parser("ship", help="delivery kit + verify chain in one call")
    p.add_argument("film")
    p.add_argument("--mp4", default=None)
    p.add_argument("--out", default="media/deliverables")

    p = sub.add_parser("package", help="build the upload package and run the platform gate")
    p.add_argument("film")
    p.add_argument("--mp4", default=None)
    p.add_argument("--out", default="dist")

    p = sub.add_parser("script", help="compile a .mst script into plan.json + film.json")
    p.add_argument("script", help="path to the .mst script")
    p.add_argument("--write", action="store_true", help="emit the files (default: lint only)")
    p.add_argument("--out-dir", default="films")
    p.add_argument("--fit", action="store_true", help="rescale beats to DURATION")

    p = sub.add_parser("season", help="verify a season plan and print the build queue")
    p.add_argument("season", nargs="?", default="films/season.json")

    sub.add_parser("gates", help="run every gate self-test")

    args = ap.parse_args()
    if args.cmd == "doctor":
        return subprocess.run([PY, "scripts/audit_repo.py"], cwd=REPO).returncode
    if args.cmd == "validate":
        return subprocess.run([PY, "scripts/validate_film.py", args.film], cwd=REPO).returncode
    if args.cmd == "status":
        return cmd_status(args)
    if args.cmd == "render":
        return cmd_render(args)
    if args.cmd == "verify":
        return cmd_verify(args)
    if args.cmd == "package":
        return cmd_package(args)
    if args.cmd == "script":
        cmd = [PY, "scripts/script_to_film.py", args.script]
        if args.write:
            cmd += ["--write", "--out-dir", args.out_dir]
        if args.fit:
            cmd.append("--fit")
        return subprocess.run(cmd, cwd=REPO).returncode
    if args.cmd == "season":
        return cmd_season(args)
    if args.cmd == "ship":
        return cmd_ship(args)
    if args.cmd == "gates":
        return cmd_gates(args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
