#!/usr/bin/env python3
"""Author the 23 shot cards for Wet Leaf, then write them as data.

This file is the *authoring record*: the prose (job, beats), the state changes and
the probes are written here by hand. The mechanical part — camera start/end poses —
is read from the engine's own SHOT_PLAN so a card can never disagree with what was
actually rendered.

    .venv/bin/python3 films/cards/wet-leaf/author.py

Why cards at all: a shot that cannot state a `state_change` is a still. Writing the
cards after the render is a diagnosis, not a direction — which is exactly why this
film is being declared a demo until the probes say otherwise.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ENGINE = ROOT / "projects/bombardier-beetle/wetleaf_engine.py"

# id: (job, (t_in, t_mid, t_out), (object, channel, before, after, at_frame), verbs, probes, evidence)
CARD_TABLE = {
 "S01": ("Establish an animal that looks like it is aiming a gun, before any explanation of what the gun is.",
         ("leaf, rain, and a beetle small in a wet world",
          "the camera drifts down to the flank and the abdomen is already raised",
          "we are close enough to see the orange marginal line, and no words have been offered"),
         ("camera", "radius", 26.0, 17.5, 145), ["dolly_in", "arc_left"],
         [("camera_distance", {"min": 6.0}),
          ("frame_delta", {"min": 0.008, "ratio_min": 1.6}),
          ("subject_coverage", {"target": "Beetle_Rig", "min": 0.02, "max": 0.30})],
         "EV2"),

 "S02": ("Show the animal loading: the abdomen lifts and the whole body braces before anything fires.",
         ("flat on the leaf, unremarkable",
          "the abdomen is halfway up and the legs are gripping harder",
          "the tip is aimed at the frame edge and the leaf has started to hiss"),
         ("Beetle_Rig", "rot_x", 0.0, -0.593, 300), ["arc_right", "dolly_in"],
         [("state_reached", {"target": "Beetle_Rig", "channel": "rot_x", "min": 0.45, "within": [290, 335]}),
          ("frame_delta", {"min": 0.008, "ratio_min": 1.6}),
          ("focus_plane_hits", {"max": 1.5})],
         "EV2"),

 "S03": ("Make the inside of the animal a hostile room rather than a diagram.",
         ("a dark red cavity, wet and moving",
          "the walls contract and something is being pushed forward",
          "the floor of the cavity is all we can see, and it looks like it is about to ignite"),
         ("camera", "radius", 26.0, 18.0, 380), ["dolly_in"],
         [("camera_distance", {"min": 5.0}), ("frame_delta", {"min": 0.008, "ratio_min": 1.6})],
         "EV2"),

 "S04": ("Put the fire inside the animal's own body, so the danger is pointed inward from the start.",
         ("the cavity walls are lit from below",
          "a pulse of light travels along the wall",
          "the wall is bright enough to bleed and the camera is still inside the animal"),
         ("camera", "az", -38.0, 16.0, 440), ["arc_right"],
         [("camera_arc", {"min": 30.0}), ("frame_delta", {"min": 0.008, "ratio_min": 1.6})],
         "EV2"),

 "S05": ("Name the two tanks by their behaviour: one drains, one glows, and neither has a label.",
         ("two glass chambers and a cold bench",
          "the amber chamber's fill line starts to fall",
          "one chamber is visibly emptier and the bench has a warm spill on it"),
         ("tank_a_fluid", "scale_z", 0.92, 0.35, 520), ["dolly_in", "arc_left"],
         [("state_reached", {"target": "tank_a_fluid", "channel": "scale_z", "min": 0.30, "within": [500, 545], "direction": "down"}),
          ("camera_distance", {"min": 6.0})],
         "EV1"),

 "S06": ("Prove the valve is the thing that decides — a part that moves and can fail.",
         ("the barrel sits square, closed",
          "it rotates a quarter turn and the seam opens",
          "fluid is past the valve and the barrel is no longer aligned with its seat"),
         ("Valve", "rot_norm", 0.0, 1.0, 570), ["dolly_in"],
         [("state_reached", {"target": "Valve", "channel": "rot_norm", "min": 0.6, "within": [560, 581]}),
          ("focus_plane_hits", {"max": 1.0})],
         "EV1"),

 "S07": ("Show the two chemicals meeting: the chamber should read as a place where something starts.",
         ("two thin streams enter from above",
          "the streams break into one another and the chamber brightens",
          "the chamber is warmer than the room and the camera is close enough to see it"),
         ("ReactionCore", "emission", 0.6, 6.0, 630), ["arc_right", "dolly_in"],
         [("emission_curve", {"target": "ReactionCore", "min": 4.0, "within": [620, 647]}),
          ("frame_delta", {"min": 0.008, "ratio_min": 1.6})],
         "EV1"),

 "S08": ("Prove the mixture ignites without a spark — the shot the film is built around.",
         ("the valve closes and the track goes quiet",
          "the chamber's brightness accelerates",
          "one hot slug leaves the nozzle and the bench is lit by it"),
         ("ReactionCore", "emission", 0.6, 16.0, 660), ["dolly_in", "roll_ccw"],
         [("emission_curve", {"target": "ReactionCore", "min": 8.0, "within": [656, 672]}),
          ("emission_curve", {"target": "ReactionCore", "max": 1.5, "within": [648, 655]}),
          ("sound_hole", {"at": [648, 655], "min_db": -12.0}),
          ("frame_delta", {"min": 0.008, "ratio_min": 1.6})],
         "EV0"),

 "S09": ("End the ignition on the mechanism, not on the fire: the valve slams and the light dies.",
         ("the chamber is still bright",
          "the barrel snaps back to its seat",
          "the light is gone and only the metal edge is visible"),
         ("Valve", "rot_norm", 0.0, 0.94, 695), ["dolly_out"],
         [("state_reached", {"target": "Valve", "channel": "rot_norm", "min": 0.8, "within": [690, 701]}),
          ("frame_delta", {"min": 0.008, "ratio_min": 1.6})],
         "EV1"),

 "S10": ("Make the jet a train of pulses, not a stream — the rate is the argument.",
         ("a thin hard line leaves the nozzle",
          "the line breaks into discrete slugs",
          "the slugs are countable and the camera is tracking them out of frame"),
         ("Jet", "scale_x", 0.001, 1.0, 760), ["lead_tracking", "dolly_in"],
         [("state_reached", {"target": "Jet", "channel": "scale_x", "min": 0.5, "within": [740, 801], "direction": "up"}),
          ("camera_distance", {"min": 4.0})],
         "EV0"),

 "S11": ("Break the machine apart so the audience sees the parts it has been asked to believe in.",
         ("the assembled instrument, whole",
          "the parts separate along their real seams",
          "the chamber floats away from its tank and the bench is empty in the middle"),
         ("Chamber", "loc_x", 0.0, 1.71, 815), ["arc_right", "dolly_out"],
         [("state_reached", {"target": "Chamber", "channel": "loc_x", "min": 1.0, "within": [805, 833], "direction": "up"}),
          ("camera_distance", {"min": 8.0})],
         "EV2"),

 "S12": ("Take the argument out of the model and into a wet lab, where a hand does the pouring.",
         ("glass on a steel bench, hands at the edge of frame",
          "liquid enters and the meniscus climbs",
          "the flask is fuller than it was and the light has moved across the bench"),
         ("camera", "radius", 20.0, 14.0, 900), ["dolly_in", "arc_left"],
         [("camera_distance", {"min": 5.0}), ("frame_delta", {"min": 0.008, "ratio_min": 1.6})],
         "EV2"),

 "S13": ("Make the colour change the event: brown is the reaction announcing itself.",
         ("clear liquid, cold light",
          "the colour turns and the whole flask darkens",
          "the bench is warmer and the flask is the only saturated thing in frame"),
         ("camera", "radius", 12.0, 8.0, 1000), ["dolly_in"],
         [("camera_distance", {"min": 3.0}), ("colour_key", {"target": "palette:amber", "min_sat": 0.18})],
         "EV1"),

 "S14": ("Put the mechanism in front of a living animal's defence, not a beaker.",
         ("a foam of bubbles on a dark surface",
          "the foam pushes outward from one point",
          "the foam has crossed the frame and the origin is behind it"),
         ("camera", "radius", 14.0, 9.5, 1080), ["dolly_in"],
         [("camera_distance", {"min": 3.5}), ("frame_delta", {"min": 0.008, "ratio_min": 1.6})],
         "EV2"),

 "S15": ("Get close enough that the foam's motion is the subject and the frame is nearly abstract.",
         ("bubbles the size of the frame",
          "the structure collapses and rebuilds",
          "the surface is unrecognisable and still moving"),
         ("camera", "radius", 9.5, 6.5, 1140), ["dolly_in", "arc_right"],
         [("camera_distance", {"min": 2.5}), ("frame_delta", {"min": 0.008, "ratio_min": 1.6})],
         "EV2"),

 "S16": ("Show the evidence as an object on a tray, handled, not as a caption.",
         ("an insect on a steel tray, small",
          "the tray light rakes across the abdomen and the marginal line lights up",
          "the specimen is centred and the tray is empty around it"),
         ("camera", "radius", 24.0, 17.0, 1240), ["dolly_in", "arc_right"],
         [("camera_distance", {"min": 6.0}), ("subject_coverage", {"target": "Beetle_Rig", "min": 0.02, "max": 0.35})],
         "EV2"),

 "S17": ("The claim that carries the whole film: it was eaten, and it was still alive months later.",
         ("a wet red interior, no horizon",
          "the walls move with peristalsis and something hard is visible against them",
          "the hard thing is still there, unmoved, and the wall has closed around it"),
         ("camera", "radius", 22.0, 12.0, 1320), ["dolly_in", "arc_left"],
         [("camera_distance", {"min": 6.0}), ("frame_delta", {"min": 0.008, "ratio_min": 1.6})],
         "EV0"),

 "S18": ("Give the number its own frame, with nothing else competing for the eye.",
         ("the frame is empty except for a held number",
          "the number settles and holds",
          "the number is the only object and the frame is still"),
         ("camera", "radius", 12.4, 10.5, 1400), ["dolly_in"],
         [("camera_distance", {"min": 1.5})],
         "EV0"),

 "S19": ("Rebuild the chamber as an engineering drawing, so the cost of the wall is visible as a line.",
         ("an empty sheet with one line on it",
          "the chamber's section draws itself and the wall thickness appears",
          "the drawing is complete and the wall is the thinnest line on it"),
         ("camera", "radius", 15.0, 11.5, 1520), ["dolly_in"],
         [("camera_distance", {"min": 3.0}), ("frame_delta", {"min": 0.008, "ratio_min": 1.6})],
         "EV1"),

 "S20": ("The reversal lands here: the same chamber that looked like a weapon is a containment vessel.",
         ("the instrument seen wide, cold and dark",
          "the chamber lights from inside and the bench picks it up",
          "the camera has come around to the nozzle side and the chamber is still lit"),
         ("camera", "az", 96.0, 140.0, 1670), ["arc_right", "dolly_in"],
         [("camera_arc", {"min": 30.0}), ("camera_distance", {"min": 8.0}), ("frame_delta", {"min": 0.008, "ratio_min": 1.6})],
         "EV2"),

 "S21": ("Leave the animal alive and moving, so the film ends on a behaviour rather than a symbol.",
         ("the beetle on the leaf, abdomen still raised",
          "it lowers the abdomen and walks out of the light",
          "the leaf holds an empty place where the animal was"),
         ("Beetle_Rig", "loc_x", 0.0, 3.2, 1800), ["side_tracking", "dolly_out"],
         [("state_reached", {"target": "Beetle_Rig", "channel": "loc_x", "min": 1.5, "within": [1780, 1835]}),
          ("frame_delta", {"min": 0.008, "ratio_min": 1.6})],
         "EV2"),

 "S22": ("Return to the world the film opened on, with the animal smaller than it was.",
         ("a wet leaf field at night, wide",
          "the camera pulls back and the animal becomes one dark shape among leaves",
          "the leaf is the subject and the beetle is a detail on it"),
         ("camera", "radius", 34.0, 44.0, 1950), ["dolly_out"],
         [("camera_distance", {"min": 6.0}), ("frame_delta", {"min": 0.008, "ratio_min": 1.6})],
         "EV2"),

 "S23": ("Close the loop on the same frame the film opened with, one idea heavier.",
         ("the end card, alone",
          "the card holds and the track has already stopped",
          "the frame is the last frame of the film"),
         ("camera", "radius", 12.0, 10.0, 2100), ["dolly_in"],
         [("camera_distance", {"min": 1.0})],
         "EV0"),
}

PULL = {
    "S01": [26.0, 17.5], "S02": [24.0, 18.0], "S05": [33.0, 20.0], "S08": [26.0, 19.0],
    "S13": [12.0, 8.0], "S15": [9.5, 6.5], "S21": [26.0, 17.0],
}


def shot_plan() -> dict:
    """Read SHOT_PLAN out of the engine with bracket counting.

    A regex cannot do this: the dict bodies contain their own `),` sequences
    (radius=(26.0, 17.5), ...), so a non-greedy match stops after the first tuple.
    """
    src = ENGINE.read_text()
    out = {}
    for m in re.finditer(r'"(S\d\d)"\s*:\s*dict\(', src):
        sid = m.group(1)
        i = m.end()
        depth = 1
        while depth and i < len(src):
            if src[i] == "(":
                depth += 1
            elif src[i] == ")":
                depth -= 1
            i += 1
        body = src[m.end():i - 1]
        pair = lambda k: tuple(float(v) for v in
                               re.search(rf"{k}\s*=\s*\(\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)", body).groups())
        one = lambda k: float(re.search(rf"{k}\s*=\s*(-?\d+(?:\.\d+)?)", body).group(1))
        azf, azl = pair("az")
        elf, ell = pair("el")
        rf, rl = pair("radius")
        lens = one("lens")
        out[sid] = {
            "frames": [int(one("start")), int(one("end"))],
            "from": {"az": azf, "el": elf, "radius": rf, "lens": lens},
            "to": {"az": azl, "el": ell, "radius": rl, "lens": lens},
        }
    return out


# Only two claims in the film are load-bearing enough to need a citable source.
SOURCE_BY_SID = {
    "S08": "Eisner & Aneshansley 1999, PNAS 96:9705 — catalase/peroxidase yields the heat with no spark",
    "S10": "Aneshansley & Eisner 1969, Science 165:1085 — the jet is pulsed, not a stream",
}

CHANNEL_PROBE = {"emission": "emission_curve", "az": "camera_arc", "radius": "camera_distance",
                 "lens": "lens_delta"}


def derived_state_probe(sid: str, obj: str, channel: str, before, after, at: int, frames) -> dict:
    """The probe that watches the card's own promise. No promise, no shot."""
    kind = CHANNEL_PROBE.get(channel, "state_reached")
    lo, hi = frames
    win = [max(lo, at - 4), min(hi, at + 8)]
    span = abs(float(after) - float(before))
    p = {"id": f"{sid}_state_0", "type": kind, "within": win,
         "direction": "up" if float(after) > float(before) else "down",
         "note": f"{obj}.{channel} {before} -> {after} at {at}"}
    if kind == "state_reached":
        p.update({"target": obj, "channel": channel, "min": round(span * 0.6, 4)})
    elif kind == "emission_curve":
        p.update({"target": obj, "min": round(float(after) * 0.6, 3)})
    else:
        p["min"] = round(span * 0.6, 3)
    return p


def probes_for(goal_id: str, entries) -> list[dict]:
    out = []
    for i, (kind, args) in enumerate(entries):
        p = {"id": f"{goal_id}_{kind}_{i}", "type": kind}
        p.update(args)
        out.append(p)
    return out


def build_cards() -> dict:
    plan = shot_plan()
    cards = []
    for sid, (job, beats, state, verbs, probes, ev) in CARD_TABLE.items():
        sp = plan[sid]
        obj, channel, before, after, at_frame = state
        cam = {"verbs": verbs, "from": sp["from"], "to": sp["to"]}
        if sid in PULL:
            cam["focus_pull"] = PULL[sid]

        authored = probes_for(sid, probes)
        state_kinds = {"state_reached", "emission_curve", "camera_arc", "camera_distance", "lens_delta"}
        if not any(p["type"] in state_kinds for p in authored):
            authored.insert(0, derived_state_probe(sid, obj, channel, before, after, at_frame, sp["frames"]))
        if not any(p["type"] == "frame_delta" for p in authored):
            authored.append({"id": f"{sid}_frame_delta_9", "type": "frame_delta",
                             "min": 0.008, "ratio_min": 1.6})
        while len(authored) < 3:
            authored.append({"id": f"{sid}_coverage_{len(authored)}", "type": "subject_coverage",
                             "target": "Beetle_Rig", "min": 0.01, "max": 0.45})

        lo, hi = sp["frames"]
        for p in authored:                       # a window may never leave its own shot
            for key in ("within", "at"):
                if p.get(key):
                    p[key] = [max(lo, min(hi, p[key][0])), max(lo, min(hi, p[key][1]))]

        evidence = {"tag": ev, "claim": job}
        if ev == "EV0":
            src = SOURCE_BY_SID.get(sid)
            if src:
                evidence["source"] = src
            else:
                evidence["tag"] = "EV1"
                evidence["note"] = "dramatised staging of a documented behaviour — no single citable frame"
        card = {
            "id": sid,
            "frames": sp["frames"],
            "job": job,
            "beat": {"t_in": beats[0], "t_mid": beats[1], "t_out": beats[2]},
            "state_change": {"object": obj, "channel": channel,
                             "from": before, "to": after, "at_frame": at_frame},
            "camera": cam,
            "sound": {"layers": ["room bed", "material foley per shot", "tail"]},
            "evidence": [evidence],
            "probes": authored,
            "kill_if": [f"{p['id']} fails" for p in authored
                        if p["type"] in {"frame_delta"} or p["id"].endswith("_state_0")],
        }
        if sp["frames"][1] - sp["frames"][0] + 1 > 72:
            card["waiver"] = ("shipped 2026-12, pre-v19: ASL 3.91 s. This card is an audit of what "
                              "was rendered, not a template for what comes next.")
        cards.append(card)
    return {"film": "wet-leaf", "schema": "schemas/shot_card.schema.json",
            "note": "Authored after the render (diagnosis). Camera poses read from the engine's "
                    "SHOT_PLAN so a card cannot disagree with what was rendered.",
            "cards": cards}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", default=str(Path(__file__).with_name("cards.json")))
    a = ap.parse_args()
    bundle = build_cards()
    text = json.dumps(bundle, indent=2)
    if a.write:
        p = Path(a.write)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text + "\n")
        print(f"wrote {len(bundle['cards'])} cards -> {p}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
