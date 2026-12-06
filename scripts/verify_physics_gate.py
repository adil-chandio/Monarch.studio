#!/usr/bin/env python3
"""
Monarch Studio — Biomechanics Gate (latch-spring catapult)
=========================================================
Fails the build if the simulated jump leaves the published *Issus* envelope, so a
"cinematic" acceleration can never quietly become a lie.

  .venv/bin/python3 scripts/verify_physics_gate.py
  .venv/bin/python3 scripts/verify_physics_gate.py --json
  .venv/bin/python3 scripts/verify_physics_gate.py --self-test   # prove the gate bites

Bands (EV0/EV1 in docs/CREATIVE_ENGINE.md terms):
  peak acceleration   300 .. 500 G      (~400 G measured in the literature)
  stroke duration     0.4 .. 1.2 ms
  takeoff velocity    1.0 .. 4.0 m/s
  energy transfer     15 .. 60 %        (rest stays as leg kinetic energy)
  latch leak          0 G before release
  yaw: geared < 5 deg, gearless > 25 deg, penalty >= 5x   (EV1 order-of-magnitude model)
"""
import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "sdk"))

from monarch_blender_v16.latch_spring import (  # noqa: E402
    CatapultParams, bake_curves, report, simulate_catapult, yaw_error_deg,
)

BANDS = {
    "peak_accel_g": (300.0, 500.0),
    "stroke_ms": (0.4, 1.2),
    "takeoff_vel_m_s": (1.0, 4.0),
    "energy_transfer_pct": (15.0, 60.0),
}


def check(r, label="defaults"):
    errors = []
    for key, (lo, hi) in BANDS.items():
        v = r[key]
        if not (lo <= v <= hi):
            errors.append(f"{label}: {key} = {v:.4g} outside [{lo}, {hi}]")
    if r["leak_before_release"] > 1e-9:
        errors.append(f"{label}: latch leaked {r['leak_before_release']:.4g} G before release")
    if r["yaw_geared_deg"] >= 5.0:
        errors.append(f"{label}: geared yaw {r['yaw_geared_deg']:.2f} deg >= 5 (gears must hold the line)")
    if r["yaw_gearless_deg"] <= 25.0:
        errors.append(f"{label}: gearless yaw {r['yaw_gearless_deg']:.2f} deg <= 25 (the misfire must be visible)")
    if r["yaw_penalty_x"] < 5.0:
        errors.append(f"{label}: yaw penalty {r['yaw_penalty_x']:.2f}x < 5x (gears must matter)")
    return errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    r = report()
    errors = check(r)

    # curve sanity: theta must sweep cocked -> extended without leaving the range
    curves = bake_curves(fps=30, frames=30)
    th = curves["theta"]
    if th.min() < -1e-9 or th.max() > CatapultParams().theta0 + 1e-9:
        errors.append("theta curve leaves [0, theta0]")
    if abs(th[0] - CatapultParams().theta0) > 1e-6 * 100:
        errors.append(f"theta does not start cocked (got {th[0]:.3f})")

    # latch timing: with a 0.5 ms latch, nothing may move before release
    latched = report(CatapultParams(t_release=0.5e-3))
    if latched["leak_before_release"] > 1e-9:
        errors.append("latch leaks while engaged")

    self_test_ok = None
    if args.self_test:
        stiff = report(CatapultParams(k=CatapultParams().k * 100.0))   # absurdly stiff spring
        st_errors = check(stiff, "stiff-spring control")
        self_test_ok = bool(st_errors)
        if not self_test_ok:
            errors.append("self-test failed: a 100x stiffer spring still passed the bands")

    if args.json:
        print(json.dumps({"passed": not errors, "metrics": r, "errors": errors,
                          "self_test": self_test_ok}, indent=2))
        return 0 if not errors else 1

    print("=" * 66)
    print("BIOMECHANICS GATE  |  latch-spring catapult")
    print("=" * 66)
    for k, v in r.items():
        band = BANDS.get(k)
        marker = ""
        if band:
            marker = "  OK" if band[0] <= v <= band[1] else "  OUT OF BAND"
        print(f"  {k:<24}{v:>12}{marker}")
    print("-" * 66)
    if errors:
        print("FAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1
    if self_test_ok:
        print("SELF-TEST PASSED — a 100x stiffer spring was correctly rejected.")
    print("PASSED — the simulated jump sits inside the published envelope.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
