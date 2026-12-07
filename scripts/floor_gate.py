#!/usr/bin/env python3
"""Floor gate — a new film may not be quieter than the film it is measured against.

    .venv/bin/python3 scripts/floor_gate.py \
        --reference media/planthopper-gears-v17-ultra-full-film.mp4 \
        --ref-film  films/planthopper-gears-v17.json \
        --candidate media_tmp/wet-leaf-90s-audit.mp4 \
        --film      films/wet-leaf.json

This is the rule that was missing. Everything built before it checked whether a film matched
its *own* cards; none of it checked whether the film was still at the level of the film that
came before. The standing instruction was "level must go up, never down", and that
instruction was never executable — so it was never enforced, and Wet Leaf shipped with every
shot below the worst shot of the film it was supposed to beat.

Three tests, each taken from the reference film rather than from taste:

  1. floor      every candidate shot's endpoint motion >= the reference's weakest shot
  2. pace       candidate ASL <= reference ASL (longer average shot = slower film)
  3. coverage   candidate share of shots over 3 s <= reference's share + 10 points

Exit 1 if any test fails. Prints the ratio so the size of the gap is not a matter of opinion.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare_films as C  # noqa: E402

PACE_SLACK = 0.0
COVERAGE_SLACK = 0.10


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reference", required=True)
    ap.add_argument("--ref-film", required=True)
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--film", required=True)
    ap.add_argument("--json", default="")
    a = ap.parse_args()

    ref = C.analyse(Path(a.reference), Path(a.ref_film))
    cand = C.analyse(Path(a.candidate), Path(a.film))

    ref_shots = ref["per_shot"]
    floor = min(s["endpoint"] for s in ref_shots)
    floor_shot = min(ref_shots, key=lambda s: s["endpoint"])
    cand_shots = cand["per_shot"]

    print("=" * 88)
    print(f"FLOOR GATE   reference: {Path(a.reference).stem}")
    print(f"             candidate: {Path(a.candidate).stem}")
    print("=" * 88)
    print(f"reference shots {len(ref_shots)}, endpoint {ref_shots[0]['endpoint']:.4f}.."
          f"{max(s['endpoint'] for s in ref_shots):.4f}, mean {ref['endpoint_mean']}")
    print(f"floor = {floor:.4f}  (weakest reference shot: {floor_shot['id']})")
    print("-" * 88)
    print(f"{'shot':7}{'len s':>7}{'endpoint':>10}{'vs floor':>10}  verdict")
    fails = []
    for s in cand_shots:
        ratio = s["endpoint"] / floor if floor else 0
        ok = s["endpoint"] >= floor
        if not ok:
            fails.append(s)
        print(f"{s['id']:7}{s['len'] / cand['fps']:>7.2f}{s['endpoint']:>10.4f}"
              f"{ratio:>9.2f}x  {'ok' if ok else 'BELOW FLOOR'}")
    print("-" * 88)

    ref_over = ref["shots_over_3s"] / max(ref["shots"], 1)
    cand_over = cand["shots_over_3s"] / max(cand["shots"], 1)
    tests = [
        ("floor", not fails,
         f"{len(fails)}/{len(cand_shots)} shots below the reference's weakest shot "
         f"({floor:.4f})"),
        ("pace", cand["asl_s"] <= ref["asl_s"] + PACE_SLACK,
         f"ASL {cand['asl_s']} s vs reference {ref['asl_s']} s"),
        ("coverage", cand_over <= ref_over + COVERAGE_SLACK,
         f"{cand_over*100:.0f} % of shots over 3 s vs reference {ref_over*100:.0f} %"),
    ]
    for name, ok, detail in tests:
        print(f"  {name:9} {'PASS' if ok else 'FAIL'}  {detail}")
    verdict = all(ok for _, ok, _ in tests)
    print("-" * 88)
    print(f"motion per shot: candidate {cand['endpoint_mean']} vs reference "
          f"{ref['endpoint_mean']}  =  {(ref['endpoint_mean'] / max(cand['endpoint_mean'], 1e-9)):.1f}x "
          f"less movement")
    print(f"VERDICT: {'level held' if verdict else 'LEVEL DROPPED — do not ship'}")
    print("=" * 88)

    if a.json:
        Path(a.json).write_text(json.dumps({
            "reference": {"file": a.reference, "endpoint_mean": ref["endpoint_mean"],
                          "floor": floor, "floor_shot": floor_shot["id"],
                          "asl_s": ref["asl_s"]},
            "candidate": {"file": a.candidate, "endpoint_mean": cand["endpoint_mean"],
                          "asl_s": cand["asl_s"], "below_floor": [s["id"] for s in fails]},
            "tests": {n: ok for n, ok, _ in tests},
            "verdict": "pass" if verdict else "fail",
        }, indent=2) + "\n")
        print(f"-> {a.json}")
    return 0 if verdict else 1


if __name__ == "__main__":
    sys.exit(main())
