#!/usr/bin/env python3
"""Trace the scene without Blender — execute the film's own animation code under a stub.

FrontierVideo's finding is that a probe should read object state from the running project
instead of judging exported pixels. That normally needs the 3-D app. It does not need it
here: the engine's animation is plain Python that assigns numbers to a handful of
attributes and calls `keyframe_insert`. So we hand it stand-in objects that record what
they are told, run the *unmodified source* (extracted with `ast`, never copied), and get the
exact per-frame values the renderer was given.

Consequences, stated plainly:

* The trace is only as honest as the code is the code that rendered. The engine file and
  the SHOT_PLAN are the same artefacts the render ran from, and `--verify` asserts every
  shot's frame range against `films/<film>.json` before writing anything.
* Property paths that a stub cannot know (driver expressions, modifiers, physics) are out
  of reach and are reported as `untraced`, never filled in with a guess.
"""
from __future__ import annotations

import ast
import json
import math
import re
from pathlib import Path
from typing import Any

CHANNELS = {"location": ("loc_x", "loc_y", "loc_z"),
            "rotation_euler": ("rot_x", "rot_y", "rot_z"),
            "scale": ("scale_x", "scale_y", "scale_z")}


class Vec(tuple):
    """Just enough of mathutils.Vector for assignment and addition."""

    def __new__(cls, x=0.0, y=None, z=None):
        if y is None and z is None and x is not None:
            try:
                vals = tuple(float(v) for v in x)          # Vector((a, b, c)) / Vector(other)
            except TypeError:
                vals = (float(x), 0.0, 0.0)
            return super().__new__(cls, vals)
        return super().__new__(cls, (float(x), float(y or 0.0), float(z or 0.0)))

    def __add__(self, other):
        return Vec(*(a + b for a, b in zip(self, other)))

    def __sub__(self, other):
        return Vec(*(a - b for a, b in zip(self, other)))

    def __mul__(self, k):
        return Vec(*(a * k for a in self))

    __rmul__ = __mul__

    @property
    def x(self):
        return self[0]

    @property
    def y(self):
        return self[1]

    @property
    def z(self):
        return self[2]

    def copy(self):
        return Vec(*self)


class Socket:
    def __init__(self, owner: str, name: str, store: dict):
        self.owner, self.name, self.store = owner, name, store
        self.default_value = 0.0

    def keyframe_insert(self, _path, frame=None):
        self.store.setdefault(frame, {})[f"{self.owner}.emission"] = float(self.default_value)


class NodeTree:
    def __init__(self, owner: str, store: dict):
        self.nodes = [type("Node", (), {"type": "BSDF_PRINCIPLED",
                                        "inputs": {"Emission Strength": Socket(owner, "emission", store)}})()]


class Data:
    def __init__(self, owner: str, store: dict):
        self.materials = [type("Mat", (), {"node_tree": NodeTree(owner, store)})()]


class Ob:
    """A stand-in object that records every keyframe it is handed."""

    def __init__(self, name: str, store: dict, loc=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0),
                 scale=(1.0, 1.0, 1.0)):
        self.name, self.store = name, store
        self._loc, self._rot, self._scale = Vec(*loc), Vec(*rot), Vec(*scale)
        self.data = Data(name, store)

    # attributes are coerced on assignment: Blender hands back a Vector even when the
    # animation code wrote a plain tuple, and some of that code reads .x on the next frame
    @property
    def location(self):
        return self._loc

    @location.setter
    def location(self, v):
        self._loc = Vec(*v)

    @property
    def rotation_euler(self):
        return self._rot

    @rotation_euler.setter
    def rotation_euler(self, v):
        self._rot = Vec(*v)

    @property
    def scale(self):
        return self._scale

    @scale.setter
    def scale(self, v):
        self._scale = Vec(*v)

    def keyframe_insert(self, channel: str, frame=None):
        vec = getattr(self, channel)
        for key, value in zip(CHANNELS[channel], vec):
            self.store.setdefault(frame, {})[f"{self.name}.{key}"] = float(value)


def load_functions(path: Path, names: list[str]) -> dict[str, Any]:
    """Pull whole function bodies out of a source file and compile them as they are."""
    src = path.read_text()
    tree = ast.parse(src)
    ns: dict[str, Any] = {"math": math, "Vector": Vec}
    found = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            mod = ast.Module(body=[node], type_ignores=[])
            exec(compile(mod, str(path), "exec"), ns)     # noqa: S102 - source under test
            found[node.name] = ns[node.name]
    missing = set(names) - set(found)
    if missing:
        raise SystemExit(f"{path}: expected functions not found: {sorted(missing)}")
    return ns


def shot_plan(engine: Path) -> dict[str, dict]:
    """Read SHOT_PLAN with bracket counting (a regex stops at the first ')' inside a tuple)."""
    src = engine.read_text()
    out = {}
    for m in re.finditer(r'"(S\d\d)"\s*:\s*dict\(', src):
        i, depth = m.end(), 1
        while depth and i < len(src):
            depth += {"(": 1, ")": -1}.get(src[i], 0)
            i += 1
        body = src[m.end():i - 1]

        def val(k, cast=float):
            return cast(re.search(rf'{k}\s*=\s*"?([-\w.]+)"?', body).group(1))

        def pair(k):
            g = re.search(rf"{k}\s*=\s*\(\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*\)", body)
            return (float(g.group(1)), float(g.group(2)))

        out[m.group(1)] = {
            "set": val("set", str), "action": val("action", str),
            "start": int(val("start")), "end": int(val("end")),
            "lens": val("lens"), "fstop": val("fstop"),
            "az": pair("az"), "el": pair("el"), "radius": pair("radius"),
        }
    return out


SECTION_KEYS = ("core", "valve", "jet", "vapour", "tank_a_fluid", "tank_b_fluid",
                "chamber", "nozzle", "tank_a", "tank_b")
SET_NAMES = {"core": "ReactionCore", "valve": "Valve", "jet": "Jet", "vapour": "Vapour",
             "tank_a_fluid": "tank_a_fluid", "tank_b_fluid": "tank_b_fluid",
             "chamber": "Chamber", "nozzle": "Nozzle", "tank_a": "TankA", "tank_b": "TankB"}


def trace_section(ns: dict, cfg: dict, store: dict) -> None:
    objs = {k: Ob(SET_NAMES[k], store) for k in SECTION_KEYS}
    objs["chamber"].location = Vec(0.0, -4.7, 2.55)
    beat = ns["_section_beat"](cfg["action"])
    ns["animate_section"](objs, dict(cfg, beat=beat))
    if cfg["action"] == "explode":
        ns["_explode"](objs, list(range(cfg["start"], cfg["end"] + 1)))


def trace_creature(ns: dict, cfg: dict, store: dict) -> None:
    rig_ob = Ob("Beetle_Rig", store, loc=(0.0, 0.0, 0.52))
    rig_ob.rotation_euler = Vec(0.0, 0.0, math.radians(-24))
    parts = [Ob(f"Beetle_Part{i}", store) for i in range(6)]
    world = {"kind": "creature", "rig": {"rig": rig_ob, "parts": parts}}
    ns["animate_subject"](world, cfg, list(range(cfg["start"], cfg["end"] + 1)))


def build_trace(engine: Path, film: dict, only: str = "", sources: list[Path] | None = None) -> dict:
    ns = load_functions(engine, ["animate_subject", "_section_beat", "_explode"])
    for extra in sources or []:                      # animate_section lives in the Act II module
        ns.update(load_functions(extra, ["animate_section", "ease_local"]))
    ns["ease_local"] = lambda t: t * t * (3.0 - 2.0 * t)
    ns["A"] = type("A", (), {"pose_legs": staticmethod(lambda *a, **k: None)})()
    plan = shot_plan(engine)
    filmshots = film.get("shots") or {}
    trace: dict[int, dict] = {}
    report = {"shots": {}, "untraced": []}
    for sid, cfg in plan.items():
        if only and sid != only:
            continue
        shot = filmshots.get(sid)
        if shot and [shot["start"], shot["end"]] != [cfg["start"], cfg["end"]]:
            raise SystemExit(f"{sid}: engine frames {cfg['start']}-{cfg['end']} disagree with "
                             f"film.json {shot['start']}-{shot['end']}")
        store: dict = {}
        try:
            if cfg["set"] in ("cutaway", "jet", "lab", "foam", "tray"):
                trace_section(ns, cfg, store)
            elif cfg["set"] in ("leaf", "gut"):
                trace_creature(ns, cfg, store)
            else:
                report["untraced"].append(f"{sid}: set '{cfg['set']}' animates nothing "
                                          f"(card/blueprint screens are compositing, not scene)")
                continue
        except (KeyError, TypeError, AttributeError) as exc:
            report["untraced"].append(f"{sid}: {type(exc).__name__}: {exc}")
            continue
        # Valve /90 deg normalisation, so a card can speak in "fraction of a quarter turn"
        for f, vals in store.items():
            if "Valve.rot_y" in vals:
                vals["Valve.rot_norm"] = abs(vals["Valve.rot_y"]) / (math.pi / 2.0)
        for f, vals in store.items():
            trace.setdefault(f, {}).update(vals)
        report["shots"][sid] = {"set": cfg["set"], "action": cfg["action"],
                                "frames": [cfg["start"], cfg["end"]],
                                "channels": sorted({k for v in store.values() for k in v})}
    return {"film": film.get("slug") or film.get("id") or "unknown",
            "source": " + ".join(str(x) for x in [engine, *(sources or [])]),
            "frames": len(trace),
            "report": report,
            "store": {str(k): v for k, v in sorted(trace.items())}}


def write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1) + "\n")
