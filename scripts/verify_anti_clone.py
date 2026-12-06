#!/usr/bin/env python3
"""
Anti-Clone Gate (P3)
====================
Two films in a row must not be the same film with the nouns swapped. The fingerprint is
derived from `film.json` (rhythm, optics, sound, world) and compared against a registry.

  .venv/bin/python3 scripts/verify_anti_clone.py --film films/planthopper-gears-v17.json
  .venv/bin/python3 scripts/verify_anti_clone.py --film <new.json> --register
  .venv/bin/python3 scripts/verify_anti_clone.py --self-test

Pass rule: divergence >= 65% against EVERY registered film.
Self-test: the same film against itself scores 0% (and must fail), a synthetic
different film scores high (and must pass) — otherwise the metric is decorative.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
REGISTRY = REPO / "films" / "fingerprints.json"
MIN_DIVERGENCE = 0.65
# A season sibling shares a world, lens and palette on purpose (films/season.json), so the
# 65% foreign bar would make every episode illegal. Siblings are held to 25% instead — the
# number the series gate already enforces between neighbouring episodes.
SIBLING_DIVERGENCE = 0.25


def fingerprint(film: dict) -> dict:
    shots = film.get("shots") or {}
    durs = [(s["end"] - s["start"] + 1) / film.get("fps", 30) for s in shots.values()]
    durs_sorted = sorted(durs)
    n = len(durs_sorted) or 1
    mean = sum(durs_sorted) / n
    var = sum((d - mean) ** 2 for d in durs_sorted) / n
    shutters = [s.get("shutter", 0.2) for s in shots.values()] or [0.2]
    spps = [s.get("spp", 2) for s in shots.values()] or [2]
    typ = film.get("typography") or {}
    fp_block = film.get("fingerprint") or {}
    return {
        "id": film.get("id"),
        "aspect": film.get("aspect"),
        "mean_shot_s": round(mean, 3),
        "median_shot_s": round(durs_sorted[n // 2], 3),
        "shot_sd_s": round(var ** 0.5, 3),
        "cuts_per_min": round(60.0 / mean, 1) if mean else 0,
        "mean_shutter": round(sum(shutters) / len(shutters), 3),
        "spp_mode": max(set(spps), key=spps.count),
        "cards_per_word": round((typ.get("cards") or 0) / max(typ.get("narrated_words") or 1, 1), 3),
        "vo_lines": len((film.get("audio") or {}).get("vo_lines") or []),
        "loops": bool((film.get("loop") or {}).get("last_frame") is not None),
        "series": film.get("series") or "",
        "world": fp_block.get("world", "unspecified"),
        "palette": sorted(fp_block.get("palette", [])),
        "instruments": sorted(fp_block.get("instruments", [])),
        "sound_materials": sorted(fp_block.get("sound_materials", [])),
    }


def _jaccard_gap(a, b):
    sa, sb = set(a), set(b)
    if not sa and not sb:
        return 0.0
    return 1.0 - len(sa & sb) / max(len(sa | sb), 1)


def _num_gap(a, b, scale):
    return min(abs(a - b) / max(scale, 1e-9), 1.0)


def divergence(a: dict, b: dict) -> dict:
    """0 = identical, 1 = unrelated. Weighted, with every component reported."""
    comps = {
        "world": 1.0 if a["world"] != b["world"] else 0.0,
        "palette": _jaccard_gap(a["palette"], b["palette"]),
        "instruments": _jaccard_gap(a["instruments"], b["instruments"]),
        "sound_materials": _jaccard_gap(a["sound_materials"], b["sound_materials"]),
        "rhythm": min((_num_gap(a["mean_shot_s"], b["mean_shot_s"], 2.0) +
                       _num_gap(a["shot_sd_s"], b["shot_sd_s"], 1.5)) / 2.0, 1.0),
        "optics": min((_num_gap(a["mean_shutter"], b["mean_shutter"], 0.15) +
                       (0.0 if a["spp_mode"] == b["spp_mode"] else 1.0)) / 2.0, 1.0),
        "delivery": min((_num_gap(a["cards_per_word"], b["cards_per_word"], 0.5) +
                         _num_gap(a["vo_lines"], b["vo_lines"], 12.0) +
                         (0.0 if a["aspect"] == b["aspect"] else 1.0)) / 3.0, 1.0),
    }
    weights = {"world": 0.22, "palette": 0.14, "instruments": 0.14, "sound_materials": 0.16,
               "rhythm": 0.14, "optics": 0.10, "delivery": 0.10}
    total = sum(comps[k] * weights[k] for k in comps)
    return {"divergence": round(total, 3), "components": {k: round(v, 3) for k, v in comps.items()}}


def load_registry():
    if not REGISTRY.exists():
        return {"version": 1, "films": []}
    return json.loads(REGISTRY.read_text())


def save_registry(reg):
    REGISTRY.parent.mkdir(parents=True, exist_ok=True)
    REGISTRY.write_text(json.dumps(reg, indent=2) + "\n")


def register(film, fp):
    reg = load_registry()
    reg["films"] = [f for f in reg["films"] if f.get("id") != fp["id"]] + [fp]
    save_registry(reg)
    return len(reg["films"])


def check(film, threshold=None):
    fp = fingerprint(film)
    reg = load_registry()
    others = [f for f in reg["films"] if f.get("id") != fp["id"]]
    rows, errors = [], []
    for other in others:
        sibling = bool(fp.get("series")) and fp.get("series") == other.get("series")
        bar = SIBLING_DIVERGENCE if sibling else (threshold or MIN_DIVERGENCE)
        d = divergence(fp, other)
        ok = d["divergence"] >= bar
        rows.append({"against": other["id"], **d, "passed": ok, "bar": bar,
                     "sibling": sibling})
        if not ok:
            flat = [k for k, v in d["components"].items() if v < 0.3]
            errors.append(f"{fp['id']} vs {other['id']}: divergence {d['divergence']:.0%} "
                          f"< {bar:.0%} ({'series sibling' if sibling else 'foreign film'}) "
                          f"— too close: {flat}")
    return fp, rows, errors


def self_test():
    reg_has_planthopper = any(f.get("id") == "planthopper-gears-v17" for f in load_registry()["films"])
    planthopper = json.loads((REPO / "films/planthopper-gears-v17.json").read_text())
    mine = fingerprint(planthopper)
    same = divergence(mine, mine)

    # a synthetic film that shares nothing
    other = json.loads(json.dumps(planthopper))
    other["id"] = "synthetic-control"
    other["aspect"] = "16:9"
    other["fingerprint"] = {"world": "deep_sea_vent", "palette": ["teal", "bone"],
                            "instruments": ["rov_arm", "thermocouple"],
                            "sound_materials": ["water", "glass", "brass"]}
    other["typography"] = {"cards": 40, "narrated_words": 200}
    other["audio"] = {"vo_lines": ["a", "b", "c"]}
    for s in other["shots"].values():
        s["shutter"] = round(s["shutter"] * 0.5, 3)
        s["spp"] = 4
    diff = divergence(mine, fingerprint(other))

    ok = same["divergence"] < 0.20 and diff["divergence"] >= MIN_DIVERGENCE
    print(f"  identical film  -> {same['divergence']:.0%} (must be < 20%)")
    print(f"  unrelated film  -> {diff['divergence']:.0%} (must be >= {MIN_DIVERGENCE:.0%})")
    if not reg_has_planthopper:
        print("  note: reference film not registered yet; --register will add it")
    print("SELF-TEST PASSED — the metric separates a clone from a new film" if ok
          else "SELF-TEST FAILED — the metric cannot separate them")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--film")
    ap.add_argument("--register", action="store_true")
    ap.add_argument("--threshold", type=float, default=MIN_DIVERGENCE)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        return self_test()
    if not args.film:
        ap.error("--film required (or --self-test)")

    film = json.loads(Path(args.film).read_text())
    fp, rows, errors = check(film, args.threshold)

    if args.register:
        count = register(film, fp)
        print(f"registered {fp['id']} (registry now holds {count} films)")

    if args.json:
        print(json.dumps({"film": fp["id"], "fingerprint": fp, "rows": rows,
                          "passed": not errors, "errors": errors}, indent=2))
        return 0 if not errors else 1

    print("=" * 70)
    print(f"ANTI-CLONE GATE  |  {fp['id']}")
    print("=" * 70)
    print(f"  world={fp['world']}  rhythm={fp['mean_shot_s']}s/shot ({fp['cuts_per_min']} cpm)  "
          f"aspect={fp['aspect']}")
    for r in rows:
        print(f"  vs {r['against']:<32}{r['divergence']:.0%}  "
              f"{'ok' if r['passed'] else 'TOO CLOSE'}")
        low = {k: v for k, v in r["components"].items() if v < 0.3}
        if low:
            print(f"      shared: {list(low)}")
    print("-" * 70)
    if errors:
        print("FAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("PASSED — this film is its own film.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
