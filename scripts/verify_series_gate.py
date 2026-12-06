#!/usr/bin/env python3
"""
Monarch Studio — Series Gate (V18 P5)
=====================================
Proves that a season of films is a *series*: shared identity, real escalation,
distinct episodes, a motif that mutates and returns, and siblings that diverge.

Usage
-----
  .venv/bin/python3 scripts/verify_series_gate.py films/season.json
  .venv/bin/python3 scripts/verify_series_gate.py films/season.json --json
  .venv/bin/python3 scripts/verify_series_gate.py --self-test
  .venv/bin/python3 scripts/verify_series_gate.py --template > season.json

Exit 0 = passed, 1 = failed.
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from sdk.monarch_blender_v16.series import (  # noqa: E402
    load_season, validate_season, summarise, _anti_clone_module,
)

TEMPLATE = {
    "schema_version": 1,
    "series": {
        "id": "series-slug",
        "title": "Series Title",
        "logline": "One sentence, >= 40 chars, that says what the whole season argues.",
        "identity": {
            "world": "world_slug__lighting_slug__optics_slug",
            "palette": ["core_colour_1", "core_colour_2", "core_colour_3"],
            "instruments": ["instrument_1", "instrument_2"],
            "sound_materials": ["material_1", "material_2"],
            "aspect": "9:16",
            "motif": "the repeated visual device that ties episodes together",
        },
    },
    "escalation": {
        "name": "consequence_log10_j",
        "unit": "what the number measures",
        "min_step": 1.0,
        "why": "why this axis is the spine of the season",
    },
    "budget_sec": 480,
    "episodes": [
        {
            "n": 1, "id": "ep-1", "title": "Episode One",
            "one_image": "A single describable frame, >= 40 chars, unique to this episode.",
            "motif": "the season motif, introduced",
            "stakes": {"consequence_log10_j": -6.0, "new_cost": "what the episode's scale costs (>= 25 chars)"},
            "runtime_sec": 76.6,
            "rhythm": {"mean_shot_s": 3.8, "shot_sd_s": 1.8, "mean_shutter": 0.2,
                       "spp": 2, "cards_per_word": 0.8, "vo_lines": 12},
            "palette_add": ["episode_accent_colour"],
            "instruments_add": ["episode_instrument"],
            "sound_add": ["episode_sound"],
        }
    ],
}


def run(path):
    season = load_season(path)
    mod = _anti_clone_module()
    return season, validate_season(season, mod)


def self_test():
    """A metric that cannot fail on a broken season is not a gate."""
    base = json.loads((REPO / "films/season.json").read_text())
    ok, problems = True, []

    def case(name, mutate, expect):
        nonlocal ok
        data = json.loads(json.dumps(base))
        mutate(data)
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            json.dump(data, fh)
            tmp = fh.name
        try:
            season = load_season(tmp)
            rep = validate_season(season, _anti_clone_module())
        finally:
            Path(tmp).unlink(missing_ok=True)
        hit = any(expect in e for e in rep.errors)
        status = "ok" if hit else "MISSED"
        print(f"  [{status}] {name}: {'caught' if hit else 'NOT caught'} — "
              f"{rep.errors[:1] or 'no errors'}")
        if not hit:
            ok = False
            problems.append(name)
        return rep

    # 1. baseline must pass, otherwise every negative case below is meaningless
    good = validate_season(load_season(REPO / "films/season.json"), _anti_clone_module())
    print(f"  [{'ok' if good.ok else 'FAIL'}] baseline season passes ({len(good.errors)} errors)")
    if not good.ok:
        ok = False
        problems.append("baseline")

    # 2. a duplicated episode (same one_image) must fail
    case("duplicate episode image", lambda d: d["episodes"][1].update(
        one_image=d["episodes"][0]["one_image"]), "same image")

    # 3. a flat season (no escalation) must fail
    def flatten(d):
        for e in d["episodes"]:
            e["stakes"]["consequence_log10_j"] = -3.0
    case("flat escalation", flatten, "stands still")

    # 4. escalation with no new cost must fail
    def free_lunch(d):
        for e in d["episodes"]:
            e["stakes"]["new_cost"] = "nothing at all, the scale is simply bigger now"
    case("escalation without a price", free_lunch, "same price")

    # 5. finale with no callback must fail
    case("no finale callback", lambda d: d["episodes"][-1].update(
        motif="an unrelated shot of a sunset over the workshop"), "playlist")

    # 6. a re-skinned sibling must fail
    def reskin(d):
        d["episodes"][2].update(rhythm=json.loads(json.dumps(d["episodes"][1]["rhythm"])),
                                palette_add=d["episodes"][1].get("palette_add"),
                                instruments_add=d["episodes"][1].get("instruments_add"),
                                sound_add=d["episodes"][1].get("sound_add"))
    case("re-skinned sibling", reskin, "re-skin")

    # 7. a realised episode that abandons the series world must fail.
    #    Proven with a real film.json (the planthopper, re-worlded) so the identity
    #    rule is tested end-to-end, not by poking internals.
    film = json.loads((REPO / "films/planthopper-gears-v17.json").read_text())
    film["id"] = "intruder-film"
    film["fingerprint"]["world"] = "desert_studio__harsh_sun__phone_camera"
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
        json.dump(film, fh)
        alien = fh.name
    try:
        data = json.loads(json.dumps(base))
        data["episodes"][1]["film"] = alien
        data["episodes"][1]["realised"] = True
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            json.dump(data, fh)
            tmp = fh.name
        try:
            rep = validate_season(load_season(tmp), _anti_clone_module())
        finally:
            Path(tmp).unlink(missing_ok=True)
        hit = any("different series" in e for e in rep.errors)
        print(f"  [{'ok' if hit else 'MISSED'}] identity broken: "
              f"{'caught' if hit else 'NOT caught'} — {rep.errors[:1] or 'no errors'}")
        if not hit:
            ok = False
            problems.append("identity broken")
    finally:
        Path(alien).unlink(missing_ok=True)

    # 8. a season that blows its budget must fail
    case("budget drift", lambda d: d.update(budget_sec=120), "drifts")

    # 9. a season of two films is not a season
    case("too short", lambda d: d.update(episodes=d["episodes"][:2]), "need >= 3")

    print(f"SELF-TEST {'PASSED' if ok else 'FAILED'}"
          + (f" — missed: {problems}" if problems else " — the gate separates a season from a playlist"))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description="Verify a season plan")
    ap.add_argument("season", nargs="?", help="path to season.json")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--template", action="store_true")
    a = ap.parse_args()

    if a.template:
        print(json.dumps(TEMPLATE, indent=2))
        return 0
    if a.self_test:
        return self_test()
    if not a.season:
        ap.error("season.json required (or --self-test / --template)")

    season, rep = run(a.season)
    if a.json:
        print(json.dumps({"season": season.id, **rep.as_dict()}, indent=2))
    else:
        print(summarise(rep))
        if rep.warnings:
            print(f"{len(rep.warnings)} warning(s) — planning-stage gaps, not failures")
    return 0 if rep.ok else 1


if __name__ == "__main__":
    sys.exit(main())
