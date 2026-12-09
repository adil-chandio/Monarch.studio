#!/usr/bin/env python3
"""
Monarch Studio — Level Gate (creative plan verifier)
====================================================
Scores a film PLAN against docs/LEVEL_RUBRIC.md BEFORE any render time is spent.
Runs on any topic: the rubric scores craft, not subject matter.

Usage:
  .venv/bin/python3 scripts/verify_level_gate.py plan.json
  .venv/bin/python3 scripts/verify_level_gate.py plan.json --json
  .venv/bin/python3 scripts/verify_level_gate.py --template > plan.json

Pass rule: total >= 22/24, no killer criterion below 2, all structural fields valid.
Exit 0 = passed, 1 = failed.
"""
import argparse
import json
import re
import sys

TOTAL_MAX = 24
PASS_TOTAL = 22
# Same-season siblings share a world on purpose (see films/season.json), so they are held
# to the series bar; anything outside the season still has to clear the foreign bar.
SIBLING_DIVERGENCE_MIN = 25
FOREIGN_DIVERGENCE_MIN = 65
LONG_FORM_SEC = 120
KILLERS = {"physical_spine", "stakes_anchor", "one_image",
           "truth_discipline", "sound_identity"}
CRITERIA = [
    "physical_spine", "stakes_anchor", "scale_inversion", "one_image",
    "reversal", "instrument", "truth_discipline", "sound_identity",
    "restraint", "loop", "anti_clone", "craft_density",
]
EVIDENCE_MIN = 40
IMAGE_MIN = 60
GENERIC_WORDS = ["epic", "amazing", "cool", "cinematic", "beautiful",
                 "stunning", "gorgeous", "viral", "insane", "next level"]
EV_TAGS = {"EV0", "EV1", "EV2"}


def fail(errors, msg):
    errors.append(msg)


def check_criteria(plan, errors):
    crit = plan.get("criteria") or {}
    total = 0
    rows = []
    numeric_killers = []
    for name in CRITERIA:
        entry = crit.get(name) or {}
        score = entry.get("score")
        evidence = (entry.get("evidence") or "").strip()
        if not isinstance(score, int) or score not in (0, 1, 2):
            fail(errors, f"criteria.{name}.score must be 0, 1 or 2 (got {score!r})")
            score = 0
        if len(evidence) < EVIDENCE_MIN:
            fail(errors, f"criteria.{name}.evidence too short ({len(evidence)} chars, need "
                         f">= {EVIDENCE_MIN}) — 'yes' is not evidence")
        if name in KILLERS and score < 2:
            fail(errors, f"KILLER FAILED: {name} scored {score}/2 (must be 2)")
        if name in KILLERS and score == 2 and re.search(r"\d", evidence):
            numeric_killers.append(name)
        total += score
        rows.append((name, score, name in KILLERS))
    if total < PASS_TOTAL:
        fail(errors, f"total {total}/{TOTAL_MAX} < required {PASS_TOTAL}")
    if len(numeric_killers) < 3:
        fail(errors, f"only {len(numeric_killers)}/5 killer criteria carry a number, unit or "
                     f"measurement (need >= 3) — eloquence is not evidence; name a quantity, "
                     f"a material, a year or a rate")
    return total, rows


def check_structure(plan, errors):
    film = plan.get("film") or {}
    dur = film.get("duration_sec")
    fps = film.get("fps", 30)
    if not isinstance(dur, (int, float)) or dur <= 0:
        fail(errors, "film.duration_sec missing or invalid")
        dur = 0
    if not isinstance(fps, (int, float)) or fps <= 0:
        fail(errors, "film.fps invalid")
        fps = 30
    last_expected = int(round(dur * fps)) - 1

    # acts: contiguous, ending at the last frame. The count is a law, not a taste:
    # a 30-90s short carries 4 acts (hook, mechanism, reversal, loop); past two
    # minutes a 4-act spine forces 30s acts and the middle sags, so long-form
    # carries 5. The exception is bounded and stated here so it cannot creep.
    acts = plan.get("acts") or []
    dur = float(film.get("duration_sec") or 0)
    want_acts = 5 if dur > LONG_FORM_SEC else 4
    if len(acts) != want_acts:
        fail(errors, f"acts must contain exactly {want_acts} entries for a {dur:.0f}s film "
                     f"(got {len(acts)}) — 4 acts up to {LONG_FORM_SEC:.0f}s, 5 beyond it")
    prev_end = -1
    for i, act in enumerate(acts):
        s, e = act.get("start"), act.get("end")
        if not isinstance(s, int) or not isinstance(e, int):
            fail(errors, f"acts[{i}] needs integer start/end")
            continue
        if s != prev_end + 1:
            fail(errors, f"acts[{i}] starts at {s}, expected {prev_end + 1} (gap or overlap)")
        if e < s:
            fail(errors, f"acts[{i}] end {e} < start {s}")
        prev_end = e
    if acts and prev_end != last_expected:
        fail(errors, f"last act ends at {prev_end}, expected {last_expected} "
                     f"({dur}s @ {fps}fps)")

    # question
    q = plan.get("question") or {}
    if len((q.get("first_3s") or "").strip()) < 20:
        fail(errors, "question.first_3s missing/short — the unanswered question must be posed early")
    answered = q.get("answered_at_sec")
    if not isinstance(answered, (int, float)):
        fail(errors, "question.answered_at_sec must be a number")
    elif dur and not (dur * 0.75 <= answered <= dur + 0.01):
        fail(errors, f"question answered at {answered}s, must land in the final 25% "
                     f"({dur * 0.75:.1f}s..{dur}s)")

    # reversal
    rev = plan.get("reversal") or {}
    if rev.get("same_prop") is not True:
        fail(errors, "reversal.same_prop must be true (the same prop must disprove the premise)")
    pct = rev.get("at_pct")
    if not isinstance(pct, (int, float)) or not (65 <= pct <= 85):
        fail(errors, f"reversal.at_pct must be 65..85 (got {pct!r})")
    if len((rev.get("premise") or "").strip()) < 20 or len((rev.get("flip") or "").strip()) < 20:
        fail(errors, "reversal needs both a premise and a flip (>= 20 chars each)")

    # one image
    img = (plan.get("one_image") or "").strip()
    if len(img) < IMAGE_MIN:
        fail(errors, f"one_image too short ({len(img)} chars, need >= {IMAGE_MIN}) — "
                     "describe a specific frame, not a mood")
    low = img.lower()
    hits = [w for w in GENERIC_WORDS if w in low]
    if hits and len(img) < 140:
        fail(errors, f"one_image leans on generic words {hits} without concrete detail — "
                     "name the object, the light, the motion")

    # claims / truth discipline
    claims = plan.get("claims") or []
    ev0 = [c for c in claims if c.get("tag") == "EV0"]
    bad_tags = [c.get("tag") for c in claims if c.get("tag") not in EV_TAGS]
    if bad_tags:
        fail(errors, f"claims use unknown tags {bad_tags} (allowed: EV0, EV1, EV2)")
    if len(ev0) < 3:
        fail(errors, f"need >= 3 EV0 (measured/published) claims, found {len(ev0)}")
    for c in ev0:
        if not (c.get("source") or "").strip():
            fail(errors, f"EV0 claim without a source: {str(c.get('text'))[:60]!r}")

    # sound palette
    sp = plan.get("sound_palette") or {}
    chosen = sp.get("chosen") or []
    banned = sp.get("banned") or []
    if len(chosen) < 2:
        fail(errors, "sound_palette.chosen needs >= 2 materials (a decision, not a default)")
    if len(banned) < 1:
        fail(errors, "sound_palette.banned needs >= 1 rejected default (proves intent)")
    if not isinstance(sp.get("silence_at_sec"), (int, float)):
        fail(errors, "sound_palette.silence_at_sec required (the deliberate silence)")

    # loop
    lp = plan.get("loop") or {}
    if lp.get("first_frame") != 0 or lp.get("last_frame") != last_expected:
        fail(errors, f"loop must be first_frame 0 and last_frame {last_expected} "
                     f"(got {lp.get('first_frame')!r}..{lp.get('last_frame')!r})")
    if len((lp.get("object_returned") or "").strip()) < 10:
        fail(errors, "loop.object_returned must name the object that returns, changed")

    # anti-clone
    ac = plan.get("anti_clone") or {}
    div = ac.get("divergence_pct")
    series = (ac.get("series") or "").strip()
    if series and series != "none":
        # a declared season episode: series bar applies, but the foreign bar still must be met
        if not isinstance(div, (int, float)) or div < SIBLING_DIVERGENCE_MIN:
            fail(errors, f"anti_clone.divergence_pct must be >= {SIBLING_DIVERGENCE_MIN} for a "
                         f"season sibling (got {div!r})")
        foreign = ac.get("foreign_divergence_pct")
        if not isinstance(foreign, (int, float)) or foreign < FOREIGN_DIVERGENCE_MIN:
            fail(errors, f"a season sibling must still clear {FOREIGN_DIVERGENCE_MIN}% against "
                         f"the nearest FOREIGN film (anti_clone.foreign_divergence_pct, "
                         f"got {foreign!r}) — sharing a series is not permission to clone")
    else:
        if not isinstance(div, (int, float)) or div < FOREIGN_DIVERGENCE_MIN:
            fail(errors, f"anti_clone.divergence_pct must be >= {FOREIGN_DIVERGENCE_MIN} "
                         f"(got {div!r})")


def template():
    return {
        "film": {"title": "", "topic": "", "duration_sec": 0, "fps": 30,
                 "aspect": "9:16", "language": "en"},
        "criteria": {name: {"score": 0, "evidence": ""} for name in CRITERIA},
        "one_image": "",
        "question": {"first_3s": "", "answered_at_sec": 0},
        "reversal": {"premise": "", "flip": "", "same_prop": False, "at_pct": 0},
        "claims": [{"text": "", "tag": "EV0", "source": ""}],
        "sound_palette": {"chosen": [], "banned": [], "silence_at_sec": 0},
        "acts": [{"act": "I", "start": 0, "end": 0, "job": ""}],
        "loop": {"first_frame": 0, "last_frame": 0, "object_returned": ""},
        "anti_clone": {"last_film": "", "divergence_pct": 0, "differences": []},
    }


def main():
    ap = argparse.ArgumentParser(description="Monarch creative level gate")
    ap.add_argument("plan", nargs="?", help="plan JSON path")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--template", action="store_true", help="print a blank plan and exit")
    args = ap.parse_args()

    if args.template:
        print(json.dumps(template(), indent=2))
        return 0
    if not args.plan:
        ap.error("plan path required (or use --template)")

    with open(args.plan) as fh:
        plan = json.load(fh)

    errors = []
    total, rows = check_criteria(plan, errors)
    check_structure(plan, errors)
    passed = not errors
    report = {
        "plan": args.plan,
        "film": (plan.get("film") or {}).get("title"),
        "score": f"{total}/{TOTAL_MAX}",
        "passed": passed,
        "criteria": [{"name": n, "score": s, "killer": k} for n, s, k in rows],
        "errors": errors,
    }

    if args.json:
        print(json.dumps(report, indent=2))
        return 0 if passed else 1

    print("=" * 70)
    print(f"MONARCH LEVEL GATE  |  {report['film'] or '(untitled)'}")
    print("=" * 70)
    for n, s, k in rows:
        bar = "#" * s + "." * (2 - s)
        print(f"  {'K' if k else ' '} {bar}  {s}/2  {n}")
    print("-" * 70)
    print(f"  SCORE {total}/{TOTAL_MAX}   (pass >= {PASS_TOTAL}, killers must be 2/2)")
    print("-" * 70)
    if passed:
        print("PASSED — plan is at level. Allowed to spend render time.")
        return 0
    print("FAILED — fix the plan before rendering. Nothing here is fixed by better pixels:")
    for e in errors:
        print(f"  - {e}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
