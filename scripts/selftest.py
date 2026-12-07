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
