#!/usr/bin/env python3
"""Compile a shot card into the thing that renders it.

Until now the card was a document *about* a shot. This module makes it the shot: the card's
`state_change` becomes a keyframed curve, its `camera.from/to` becomes a per-frame path, and
the result is (a) a numeric trace of the shot, (b) a standalone Blender script that applies
exactly that path to a set, and (c) a package the crew and the judge can read.

Two consequences worth stating, because they are easy to fake:

* Compiling a card cannot make a bad film good. It makes the *program* agree with the card.
  Whether the rendered frames agree is a different probe (pixels), run after a render.
* Everything here is deterministic. The same card yields the same curve, the same frames,
  the same script — so a probe result can be reproduced exactly, which is what makes the
  gate worth anything.
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

FPS = 24
CAMERA_CHANNELS = {"az", "el", "radius", "lens"}
OBJECT_CHANNELS = {"loc_x", "loc_y", "loc_z", "rot_x", "rot_y", "rot_z", "rot_norm",
                   "scale_x", "scale_y", "scale_z", "emission"}


def smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


@dataclass
class Shot:
    id: str
    frames: list[int]
    spec: dict
    trace: dict[int, dict] = field(default_factory=dict)
    script: str = ""
    warnings: list[str] = field(default_factory=list)

    @property
    def length(self) -> int:
        return self.frames[1] - self.frames[0] + 1


def camera_path(card: dict) -> dict[int, dict]:
    """Camera moves for the whole shot, eased, with the card's endpoints hit exactly."""
    lo, hi = card["frames"]
    cam = card.get("camera") or {}
    f, t = cam.get("from") or {}, cam.get("to") or {}
    out = {}
    for frame in range(lo, hi + 1):
        u = smoothstep((frame - lo) / max(hi - lo, 1))
        vals = {}
        for ch in ("az", "el", "radius", "lens"):
            if ch in f and ch in t:
                vals[f"Camera.{ch}"] = round(lerp(float(f[ch]), float(t[ch]), u), 6)
        out[frame] = vals
    return out


def object_path(card: dict) -> dict[int, dict]:
    """The state change as a curve: eased in, arrives at `at_frame`, then holds."""
    sc = card.get("state_change") or {}
    obj, ch = sc.get("object"), sc.get("channel")
    if not obj or not ch:
        return {}
    lo, hi = card["frames"]
    at = int(sc.get("at_frame") or (lo + hi) // 2)
    at = max(lo + 1, min(hi, at))
    a, b = float(sc["from"]), float(sc["to"])
    out = {}
    key = f"{obj}.{ch}"
    for frame in range(lo, hi + 1):
        u = smoothstep((frame - lo) / max(at - lo, 1)) if frame <= at else 1.0
        out[frame] = {key: round(lerp(a, b, u), 6)}
    return out


def merge(*paths: dict[int, dict]) -> dict[int, dict]:
    out: dict[int, dict] = {}
    for p in paths:
        for frame, vals in p.items():
            out.setdefault(frame, {}).update(vals)
    return out


def compile_card(card: dict) -> Shot:
    warnings = []
    sc = card.get("state_change") or {}
    obj, ch = sc.get("object", ""), sc.get("channel", "")
    if obj != "camera" and ch not in OBJECT_CHANNELS:
        warnings.append(f"{card['id']}: channel {ch!r} has no compiled curve")
    lo, hi = card["frames"]
    trace = merge(camera_path(card), object_path(card))
    spec = {
        "id": card["id"], "frames": [lo, hi], "fps": FPS,
        "duration_s": round((hi - lo + 1) / FPS, 3),
        "set": (card.get("set") or card.get("world") or "unknown"),
        "camera": card.get("camera"),
        "state_change": sc,
        "probes": card.get("probes", []),
        "keys": {"camera": sorted({k for v in trace.values() for k in v if k.startswith("Camera.")}),
                 "objects": sorted({k for v in trace.values() for k in v if not k.startswith("Camera.")})},
    }
    shot = Shot(card["id"], [lo, hi], spec, trace, warnings=warnings)
    shot.script = render_script(spec, trace)
    return shot


def render_script(spec: dict, trace: dict[int, dict]) -> str:
    """A standalone bpy script: apply this card's path to whatever set is already built."""
    lo, hi = spec["frames"]
    keyframes = json.dumps({str(f): v for f, v in trace.items()}, separators=(",", ":"))
    return f'''"""Generated from shot card {spec['id']} by craft/compile_card.py — do not hand-edit."""
import bpy, json

SPEC = {json.dumps({k: spec[k] for k in ("id", "frames", "fps", "set")}, indent=4)}
TRACE = json.loads(r"""{keyframes}""")
FPS = {spec['fps']}


def _object(name):
    ob = bpy.data.objects.get(name)
    if ob is None:
        raise SystemExit(f"{{SPEC['id']}}: object {{name!r}} is not in the scene")
    return ob


def apply():
    scene = bpy.context.scene
    scene.render.fps = FPS
    cam = scene.camera
    for frame_s, values in TRACE.items():
        frame = int(frame_s)
        for key, value in values.items():
            name, channel = key.split(".")
            ob = cam if name == "Camera" else _object(name)
            if channel == "emission":
                mat = ob.data.materials[0]
                bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
                socket = bsdf.inputs["Emission Strength"]
                socket.default_value = value
                socket.keyframe_insert("default_value", frame=frame)
            elif channel == "rot_norm":
                ob.rotation_euler[1] = value * 1.5707963267948966
                ob.keyframe_insert("rotation_euler", frame=frame)
            elif channel.startswith(("loc_", "rot_", "scale_")):
                axis = "xyz".index(channel[-1])
                attr = {{"loc": "location", "rot": "rotation_euler", "scale": "scale"}}[channel[:3]]
                vec = list(getattr(ob, attr))
                vec[axis] = value
                setattr(ob, attr, vec)
                ob.keyframe_insert(attr, frame=frame)
            else:
                raise SystemExit(f"{{SPEC['id']}}: unknown channel {{channel!r}}")
    scene.frame_start, scene.frame_end = {lo}, {hi}


if __name__ == "__main__":
    apply()
    bpy.ops.render.render(animation=True)
'''


def compile_cards(cards: list[dict]) -> list[Shot]:
    return [compile_card(c) for c in cards]


def merged_trace(shots: list[Shot]) -> dict:
    store: dict[str, dict] = {}
    for s in shots:
        for frame, vals in s.trace.items():
            store.setdefault(str(frame), {}).update(vals)
    return store


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cards")
    ap.add_argument("--out", default="", help="directory for generated .py scripts")
    ap.add_argument("--trace", default="", help="write the merged trace json here")
    a = ap.parse_args()

    bundle = json.loads(Path(a.cards).read_text())
    cards = bundle["cards"] if isinstance(bundle, dict) else bundle
    shots = compile_cards(cards)
    if a.out:
        d = Path(a.out)
        d.mkdir(parents=True, exist_ok=True)
        for s in shots:
            (d / f"{s.id}.py").write_text(s.script)
    if a.trace:
        Path(a.trace).write_text(json.dumps({"store": merged_trace(shots)}, indent=1) + "\n")
    print(f"compiled {len(shots)} cards")
    for s in shots:
        print(f"  {s.id}  {s.length:>4} f  {s.spec['duration_s']:>5.2f} s  "
              f"{len(s.trace)} traced frames  {len(s.script.splitlines()):>3} line script"
              + (f"  WARN {s.warnings[0]}" if s.warnings else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
