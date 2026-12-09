"""The film's look, as data, so it stops being re-decided in code.

v2's failure mode was not any single shot: it was that the grade, the type, the
flash pulses and the caption layout each had their own idea of the look. Nineteen
grades in one 45 s cut (per-shot saturation 0.046 to 0.800). This file is the one
place that answer lives.

    films/<film>/look.json  ->  read by craft/look_grade.py, craft/caption_style.py
                                and craft/look_gate.py (as the band source)
                            ->  versioned with the film, so a cut is reproducible

`projects/bombardier-beetle/craft/look_default.json` is the current film's lock.
A new film copies it, changes the two colours, and inherits everything else.
"""
from __future__ import annotations

import json
from pathlib import Path

DEFAULT = Path(__file__).resolve().parent / "look_default.json"

# grader anchors, measured across the benchmark and v15:
ANCHOR_LUMA = 0.345       # scene mean the exposure match drives every shot toward
TOE = (0.86, 0.97, 1.16)  # cool shadows
SHOULDER = (1.12, 1.02, 0.86)   # warm highlights
BLACK_LIFT = 0.016        # a print has a toe; film never reaches true black
CONTRAST = 1.18

# how much of the exposure match is allowed to be undone, per shot, to protect a
# motivated dark frame. The gate bands are luma 0.28-0.42, so 0.62 is the floor.
LIFT_RANGE = (0.70, 2.40)
SAT_RANGE = (0.72, 1.55)
MAX_SHOT_GAIN = 2.40


def load(path: Path | str | None = None) -> dict:
    p = Path(path) if path else DEFAULT
    look = json.loads(p.read_text())
    for k in ("accent", "hue_anchor_deg", "sat_mean", "captions"):
        if k not in look:
            raise KeyError(f"{p} is missing '{k}'")
    look["_path"] = str(p)
    return look


def save(look: dict, path: Path | str) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    clean = {k: v for k, v in look.items() if not k.startswith("_")}
    p.write_text(json.dumps(clean, indent=2) + "\n")
    return p
