#!/usr/bin/env python3
"""Self-test for the v19 gate tooling — proves each part can pass *and* fail.

    .venv/bin/python3 scripts/selftest.py

A gate that only ever says no is as broken as one that only ever says yes, so every check
below asserts both directions. No pytest in this venv; plain asserts, one process, ~30 s.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from craft import probes as P  # noqa: E402
import importlib.util  # noqa: E402

FAILS: list[str] = []
CHECKS = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if cond:
        print(f"  ok   {name}")
    else:
        print(f"  FAIL {name} {detail}")
        FAILS.append(name)


def load(path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod            # dataclasses look their module up here
    spec.loader.exec_module(mod)
    return mod


# --------------------------------------------------------------- validator
print("validator")
V = load("scripts/validate_cards.py", "validate_cards")
good_card = {
    "id": "S01", "frames": [0, 47],
    "job": "The abdomen lifts before anything fires.",
    "beat": {"t_in": "flat", "t_mid": "half up", "t_out": "aimed"},
    "state_change": {"object": "Valve", "channel": "rot_norm", "from": 0.0, "to": 0.8, "at_frame": 30},
    "camera": {"verbs": ["dolly_in"], "from": {"az": 0, "el": 0, "radius": 10, "lens": 50},
               "to": {"az": 0, "el": 0, "radius": 7, "lens": 50}},
    "probes": [
        {"id": "a", "type": "state_reached", "target": "Valve", "channel": "rot_norm", "min": 0.5},
        {"id": "b", "type": "frame_delta", "min": 0.008},
        {"id": "c", "type": "camera_distance", "min": 1.0},
    ],
    "evidence": [{"tag": "EV2", "claim": "structural"}],
    "kill_if": ["b fails"],
}
errs: list[str] = []
V.check_card(json.loads(json.dumps(good_card)), errs, [], [])
check("a complete card is accepted", not errs, str(errs))


def card_without_state():
    c = json.loads(json.dumps(good_card))
    c["state_change"]["to"] = c["state_change"]["from"]
    return c


errs = []
V.check_card(card_without_state(), errs, [], [])
check("a card whose from == to is rejected", any("nothing changes" in e for e in errs), str(errs))

errs = []
c = json.loads(json.dumps(good_card))
c["probes"] = c["probes"][:2]
V.check_card(c, errs, [], [])
check("a card with fewer than three probes is rejected", any("need >= 3" in e for e in errs), str(errs))

errs = []
c = json.loads(json.dumps(good_card))
c["probes"][1]["within"] = [40, 400]
V.check_card(c, errs, [], [])
check("a probe window outside the shot is rejected", any("outside shot" in e for e in errs), str(errs))

errs = []
c = json.loads(json.dumps(good_card))
c["camera"]["verbs"] = ["fly_by_wire"]
V.check_card(c, errs, [], [])
check("an invented camera verb is rejected", any("taxonomy" in e for e in errs), str(errs))

# ------------------------------------------------------------------ probes
print("probes on calibrated clips")
cal = json.loads((ROOT / "benchmarks/calibration/calibration.json").read_text())


def ctx_from_clip(path: Path) -> P.Ctx:
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    raw = subprocess.run([ff, "-v", "error", "-i", str(path), "-vf", "scale=160:90:flags=area",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    n = len(raw) // (160 * 90)
    arr = np.frombuffer(raw[:n * 160 * 90], np.uint8).reshape(n, 90, 160).astype(np.float32) / 255
    from PIL import Image, ImageFilter
    blur = {i: np.asarray(Image.fromarray((arr[i] * 255).astype(np.uint8))
                          .filter(ImageFilter.GaussianBlur(3)), np.float32) / 255 for i in range(n)}
    return P.Ctx(gray={i: arr[i] for i in range(n)}, gray_blur=blur)


def motion(card_id: str, clip: str, min_end: float, ratio: float) -> bool:
    ctx = ctx_from_clip(ROOT / f"benchmarks/calibration/{clip}.mp4")
    card = {"id": card_id, "frames": [0, 71],
            "probes": [{"id": "m", "type": "frame_delta", "min": min_end, "ratio_min": ratio}]}
    return P.evaluate(card, ctx)[0].status == P.PASS


check("push_6pct passes the motion floor", motion("X1", "push_6pct", 0.008, 1.6))
check("pan_80px passes the motion floor", motion("X2", "pan_80px", 0.008, 1.6))
check("static fails the motion floor", not motion("X3", "static", 0.008, 1.6))
check("grain-only fails the motion floor", not motion("X4", "grain", 0.008, 1.6))
check("grain does not out-score a real push",
      cal["clips"]["grain"]["ratio"] < cal["clips"]["push_6pct"]["ratio"])

print("probes on a synthetic scene trace")
trace = {f: {"Valve.rot_norm": v, "ReactionCore.emission": e}
         for f, (v, e) in zip(range(0, 48), [(i / 47 * 2.0, 0.6 + i / 47 * 10) for i in range(48)])}
c_ctx = P.Ctx(trace=trace)
card = {"id": "S01", "frames": [0, 47], "probes": [
    {"id": "s", "type": "state_reached", "target": "Valve", "channel": "rot_norm",
     "min": 1.5, "direction": "up", "within": [0, 47]},
    {"id": "e", "type": "emission_curve", "target": "ReactionCore", "min": 8.0, "within": [0, 47]}]}
res = {r.probe_id: r for r in P.evaluate(card, c_ctx)}
check("state_reached passes on a rising channel", res["s"].status == P.PASS, res["s"].note)
check("emission_curve passes on a curve that climbs", res["e"].status == P.PASS, res["e"].note)

card2 = json.loads(json.dumps(card))
card2["probes"][0]["direction"] = "down"
check("state_reached fails when the channel moves the wrong way",
      P.evaluate(card2, c_ctx)[0].status == P.FAIL)

card3 = json.loads(json.dumps(card))
check("state probes skip — never pass — without a trace",
      P.evaluate(card3, P.Ctx())[0].status == P.SKIP)

flat = {f: {"Valve.rot_norm": 0.0} for f in range(48)}
card4 = {"id": "S02", "frames": [0, 47], "probes": [
    {"id": "s", "type": "state_reached", "target": "Valve", "channel": "rot_norm", "min": 0.1}]}
check("state_reached fails on a channel that never moves",
      P.evaluate(card4, P.Ctx(trace=flat))[0].status == P.FAIL)

# ------------------------------------------------------------------- trace
print("engine trace")
ET = load("craft/engine_trace.py", "engine_trace")
film = json.loads((ROOT / "films/wet-leaf.json").read_text())
payload = ET.build_trace(ROOT / "projects/bombardier-beetle/wetleaf_engine.py", film,
                         sources=[ROOT / "projects/bombardier-beetle/blender_bombardier_act2.py"])
store = {int(k): v for k, v in payload["store"].items()}
em = max(v.get("ReactionCore.emission", 0) for f, v in store.items() if 648 <= f <= 679)
check("S08 ignition reaches > 15 emission", em > 15, f"peak {em}")
fill = [store[f]["tank_a_fluid.scale_z"] for f in range(456, 546) if "tank_a_fluid.scale_z" in store.get(f, {})]
check("S05 tanks fill, they do not drain", fill and fill[-1] > fill[0], f"{fill[:1]} -> {fill[-1:]}")
valve = max(v.get("Valve.rot_norm", 0) for f, v in store.items() if 680 <= f <= 701)
check("S09 valve reaches most of a quarter turn", 0.9 <= valve <= 1.0, f"rot_norm {valve:.3f}")
check("20 of 23 shots traced, 3 compositing cards declared untraced",
      len(payload["report"]["shots"]) == 20 and len(payload["report"]["untraced"]) == 3,
      str(len(payload["report"]["shots"])))

# ------------------------------------------------------------ compile card
print("compile card")
CC = load("craft/compile_card.py", "compile_card_mod")
card = {"id": "S90", "frames": [100, 172],
        "job": "The tank empties into the chamber.",
        "beat": {"t_in": "full", "t_mid": "half", "t_out": "empty"},
        "state_change": {"object": "tank_a_fluid", "channel": "scale_z",
                         "from": 0.92, "to": 0.35, "at_frame": 150},
        "camera": {"verbs": ["dolly_in"], "from": {"az": 0, "el": 5, "radius": 20, "lens": 50},
                   "to": {"az": 12, "el": 10, "radius": 14, "lens": 50}},
        "probes": [{"id": "a", "type": "state_reached", "target": "tank_a_fluid",
                    "channel": "scale_z", "min": 0.3, "direction": "down", "within": [100, 172]}],
        "evidence": [{"tag": "EV1", "claim": "documented"}], "kill_if": []}
shot = CC.compile_card(card)
check("state change lands exactly on its target at at_frame",
      abs(shot.trace[150]["tank_a_fluid.scale_z"] - 0.35) < 1e-6,
      str(shot.trace[150]))
check("camera hits both endpoints exactly",
      shot.trace[100]["Camera.radius"] == 20.0 and shot.trace[172]["Camera.radius"] == 14.0)
check("compiled script is valid Python", bool(compile(shot.script, "shot", "exec")))
check("every frame of the shot is traced", len(shot.trace) == 73, str(len(shot.trace)))
res = P.evaluate({"id": "S90", "frames": [100, 172], "probes": card["probes"]},
                 P.Ctx(trace=shot.trace))[0]
check("a compiled card passes its own probe", res.status == P.PASS, res.note)

# -------------------------------------------------------------------- crew
print("crew")
CREW = load("agents/crew.py", "crew")
repfile = ROOT / "films/cards/wet-leaf/probe-report.json"
if repfile.exists():
    bundle = json.loads((ROOT / "films/cards/wet-leaf/cards.json").read_text())
    report = json.loads(repfile.read_text())
    out = CREW.run(bundle["cards"], report)
    kinds = {o.kind for o in out.applied + out.requests + out.cues + out.proposals}
    check("crew binds the three failed state shots to the compiler",
          sum(o.kind == "bind_compiler" for o in out.applied) == 3,
          str([o.shot for o in out.applied]))
    check("crew answers the sound failure with a level cue",
          any(o.shot == "S08" and o.kind == "audio_cue" for o in out.cues))
    check("crew asks for a scene object rather than pushing a camera that already travels",
          sum(o.kind == "request_object" for o in out.requests) >= 5)
    check("crew proposes trims for the over-budget shots",
          len(out.proposals) >= 5)
    verified = CREW.verify(out.cards)
    check("re-compiling the repaired cards clears every trace failure",
          verified["summary"]["fail"] == 0, str(verified["summary"]))
    errs = []
    for c in out.cards:
        V.check_card(c, errs, [], [])
    check("repaired cards still pass the card gate", not errs, str(errs[:3]))

# ------------------------------------------------------------------- judge
print("judge")
J = load("craft/judge.py", "judge_mod")
base = {"shots": {}, "results": []}


def fake_report(pass_motion: bool) -> dict:
    results = []
    for cid, frames in (("S01", [0, 47]), ("S02", [48, 95])):
        results.append({"probe_id": f"{cid}_m", "kind": "frame_delta",
                        "status": "pass" if pass_motion else "fail",
                        "measured": 0.03 if pass_motion else 0.002,
                        "requirement": ">= 0.008", "note": "", "shot": cid, "source": "pixels"})
        results.append({"probe_id": f"{cid}_s", "kind": "state_reached", "status": "pass",
                        "measured": 1.0, "requirement": "up >= 0.5", "note": "", "shot": cid,
                        "source": "trace"})
    return {"results": results}


cards_demo = [{"id": "S01", "frames": [0, 47], "evidence": [{"tag": "EV2", "claim": "x"}],
               "probes": []},
              {"id": "S02", "frames": [48, 95], "evidence": [{"tag": "EV2", "claim": "x"}],
               "probes": []}]
cmp = J.compare(cards_demo, cards_demo, fake_report(False), fake_report(True), label=("bad", "good"))
check("judge prefers the variant whose motion probes pass",
      cmp["tally"]["good"] == 2 and cmp["tally"]["bad"] == 0, str(cmp["tally"]))
dead = J.score_film(cards_demo, fake_report(False))
check("a sourced-but-dead film still scores below the keep line",
      dead["film_score"] < 0.75, str(dead["film_score"]))
check("rubric coverage is reported, not assumed", 0 < dead["rubric_coverage"] < 1,
      str(dead["rubric_coverage"]))

# ------------------------------------------------------------------ skills
print("skills")
SV = load("scripts/validate_skills.py", "validate_skills")
for skill in ("04-lookdev-visual-gate", "06-compositing-forensic-qa-and-drive", "11-shot-card-gate"):
    problems = SV.check_skill(SV.ROOT / "skills" / skill, run=False)
    check(f"{skill} satisfies the Agent Skills rules", not problems, str(problems))

# ------------------------------------------------------------- job splitter
print("job splitter")
SJ = load("craft/split_jobs.py", "split_jobs")
film_demo = {"slug": "demo", "shots": {
    f"S{i:02d}": {"start": i * 48, "end": i * 48 + 47} for i in range(1, 11)}}
set_of = {f"S{i:02d}": ("cutaway" if i % 3 == 0 else "card" if i % 3 == 2 else "leaf")
          for i in range(1, 11)}
for label, jobs in (("chunked", SJ.split_by_frames(film_demo, 144, set_of)),
                    ("balanced", SJ.split_balanced(film_demo, 4, set_of))):
    spans = [(j["frames"][0], j["frames"][1]) for j in jobs]
    covered = sum(b - a + 1 for a, b in spans)
    contiguous = all(spans[i][1] + 1 == spans[i + 1][0] for i in range(len(spans) - 1))
    check(f"{label} split covers every frame exactly once", covered == 480, str(covered))
    check(f"{label} split is contiguous with no gaps or overlaps", contiguous, str(spans))
jobs4 = SJ.split_balanced(film_demo, 4, set_of)
costs = [j["cost"] for j in jobs4]
# makespan, not spread: a light worker is idle capacity, not a late delivery
check("balanced split finishes within 25 % of perfect balance",
      max(costs) / (sum(costs) / 4) < 1.25, f"{max(costs) / (sum(costs) / 4):.2f}x ideal")
check("the cheap cards let one worker take far more frames",
      max(j["frames"][1] - j["frames"][0] + 1 for j in SJ.split_balanced(film_demo, 4, set_of))
      > 1.4 * min(j["frames"][1] - j["frames"][0] + 1 for j in SJ.split_balanced(film_demo, 4, set_of)))

# ------------------------------------------------------------- integration
print("integration")
rep = ROOT / "films/cards/wet-leaf/probe-report.json"
if rep.exists():
    r = json.loads(rep.read_text())
    s = r["summary"]
    check("delivered film fails its own cards (>= 6 fails)", s["fail"] >= 6, str(s["fail"]))
    check("no probe silently passed without a measurement",
          s["pass"] + s["fail"] + s["skip"] == s["total"], str(s))

print("-" * 70)
print(f"{CHECKS - len(FAILS)}/{CHECKS} checks passed")
if FAILS:
    print("FAILED: " + ", ".join(FAILS))
    sys.exit(1)
print("selftest green")
