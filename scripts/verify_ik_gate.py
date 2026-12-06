#!/usr/bin/env python3
"""
Monarch Studio — Leg IK Gate (P1)
================================
Proves three things that a still frame cannot:
  1. a planted foot does not move in world space  (< 0.05 mm)
  2. the leg never over-reaches                   (0 violations)
  3. the knee never inverts                       (0 inversions)
and proves the *metric itself* works by catching the classic bug (feet parented to the
rig) plus a deliberately under-sized leg.

  .venv/bin/python3 scripts/verify_ik_gate.py
  .venv/bin/python3 scripts/verify_ik_gate.py --self-test
  .venv/bin/python3 scripts/verify_ik_gate.py --json
"""
import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "sdk"))

from monarch_blender_v16.leg_ik import LegChain, bake_leg_curves, foot_slide, report  # noqa: E402

MAX_SLIDE_MM = 0.05
MIN_BUG_SLIDE_MM = 0.5   # the rig-locked bug must be visible, or the metric is useless


def run_checks(n_frames=120, fps=30, chain=None):
    errors = []
    chain = chain or LegChain()
    good = bake_leg_curves(chain, n_frames, fps, mode="world_locked")
    bad = bake_leg_curves(chain, n_frames, fps, mode="rig_locked")
    g, b = foot_slide(good), foot_slide(bad)

    slide_mm = g["max_plant_drift_m"] * 1e3
    if slide_mm > MAX_SLIDE_MM:
        errors.append(f"planted foot slides {slide_mm:.4f} mm (limit {MAX_SLIDE_MM} mm)")
    violations = int((~good["reach_ok"]).sum())
    if violations:
        errors.append(f"{violations} frame(s) over-reach the leg (l1+l2 = "
                      f"{(chain.l1 + chain.l2) * 1e3:.2f} mm)")
    inversions = int((~good["knee_forward"]).sum())
    if inversions:
        errors.append(f"{inversions} frame(s) have an inverted knee")

    bug_mm = b["max_plant_drift_m"] * 1e3
    if bug_mm < MIN_BUG_SLIDE_MM:
        errors.append(f"the rig-locked control only slides {bug_mm:.3f} mm "
                      f"(< {MIN_BUG_SLIDE_MM} mm) — the test cannot detect the bug it targets")

    metrics = {
        "world_locked_slide_mm": round(slide_mm, 6),
        "rig_locked_bug_slide_mm": round(bug_mm, 3),
        "contact_frames": g["contact_frames"],
        "reach_violations": violations,
        "knee_inversions": inversions,
        "frames": n_frames,
    }
    return metrics, errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    metrics, errors = run_checks()

    self_test = None
    if args.self_test:
        # a leg that is too short for the track MUST be rejected
        short = LegChain(l1=1.0e-3, l2=1.0e-3)
        _, st_errors = run_checks(chain=short)
        self_test = any("over-reach" in e for e in st_errors)
        if not self_test:
            errors.append("self-test failed: an undersized leg (2.0 mm reach) was accepted")

    if args.json:
        print(json.dumps({"passed": not errors, "metrics": metrics,
                          "errors": errors, "self_test": self_test}, indent=2))
        return 0 if not errors else 1

    print("=" * 66)
    print("LEG IK GATE  |  plant contact")
    print("=" * 66)
    for k, v in metrics.items():
        print(f"  {k:<26}{v:>12}")
    print("-" * 66)
    if errors:
        print("FAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1
    if self_test:
        print("SELF-TEST PASSED — an undersized leg was correctly rejected.")
    print("PASSED — feet are planted in the world, knees bend forward, reach holds.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
