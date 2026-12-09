#!/usr/bin/env python3
"""Validate shot cards — the gate that stops a still from being rendered as a shot.

    .venv/bin/python3 scripts/validate_cards.py films/cards/wet-leaf/cards.json
    .venv/bin/python3 scripts/validate_cards.py films/cards/wet-leaf --film films/wet-leaf.json

Rules (a card that breaks one of the first six is rejected, not warned):

 1. `job` is one sentence — something must *happen* for a reason.
 2. three timed beats (in, mid, out).
 3. `state_change` with a numeric from/to and an `at_frame` inside the shot.
 4. at least three probes, one of which watches the state change or the camera,
    and one of which proves the frame is not static.
 5. probe windows must lie inside the shot's frame range.
 6. `kill_if` may only name probes that exist.
 7. shot length <= 72 frames (3.0 s at 24 fps) unless the card declares `hold`.
 8. if a `--film` is given: cards and film shots must be a one-to-one match.

Exit 0 = every card is renderable. Exit 1 = at least one card is a still in disguise.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

VERBS = {
    "static", "dolly_in", "dolly_out", "pedestal_up", "pedestal_down", "truck_left",
    "truck_right", "pan_left", "pan_right", "tilt_up", "tilt_down", "roll_cw",
    "roll_ccw", "zoom_in", "zoom_out", "arc_left", "arc_right", "lead_tracking",
    "side_tracking", "tail_tracking", "dolly_zoom",
}
CHANNELS = {"loc_x", "loc_y", "loc_z", "rot_x", "rot_y", "rot_z", "rot_norm",
            "scale_x", "scale_y", "scale_z", "emission", "radius", "az", "el", "lens"}
PROBE_TYPES = {
    "state_reached", "emission_curve", "camera_distance", "camera_arc", "lens_delta",
    "frame_delta", "subject_coverage", "silhouette_read", "colour_key",
    "focus_plane_hits", "continuity", "evidence_visible", "sound_hole", "rms_drop",
}
STATIC_PROBES = {"frame_delta", "camera_distance", "camera_arc", "lens_delta", "rms_drop"}
MAX_SHOT_FRAMES = 72
EVIDENCE_TAGS = {"EV0", "EV1", "EV2"}


def load(path: Path) -> tuple[dict, list[dict]]:
    if path.is_dir():
        cards = []
        for f in sorted(path.glob("*.json")):
            data = json.loads(f.read_text())
            cards.extend(data.get("cards", [data]) if isinstance(data, dict) else data)
        return {"film": path.name, "cards": cards}, cards
    data = json.loads(path.read_text())
    cards = data.get("cards") if isinstance(data, dict) else data
    return data, cards


def check_card(card: dict, errors: list[str], warnings: list[str],
               waivers: list[str] | None = None) -> None:
    cid = card.get("id", "?")
    err = lambda m: errors.append(f"{cid}: {m}")
    warn = lambda m: warnings.append(f"{cid}: {m}")

    if not re.fullmatch(r"S\d{2}[A-Z]?", str(cid)):
        err("id must look like S01 / S07B")

    frames = card.get("frames")
    if not (isinstance(frames, list) and len(frames) == 2 and all(isinstance(f, int) for f in frames)):
        err("frames must be [start, end] integers")
        frames = [0, 0]
    start, end = frames
    if end < start:
        err(f"end {end} < start {start}")
    length = end - start + 1
    waiver = (card.get("waiver") or "").strip()
    if length > MAX_SHOT_FRAMES:
        if waiver:
            if waivers is not None:
                waivers.append(f"{cid}: {length} frames — {waiver}")
        elif not card.get("camera", {}).get("hold"):
            err(f"{length} frames > {MAX_SHOT_FRAMES} (3.0 s at 24 fps); no hold and no waiver")

    if not (card.get("job") or "").strip():
        err("no job")

    job = (card.get("job") or "").strip()
    if len(job) < 12:
        err("job missing or shorter than 12 characters — 'a look' is not a job")
    elif " " not in job:
        err("job is not a sentence")

    beat = card.get("beat") or {}
    for k in ("t_in", "t_mid", "t_out"):
        if len(str(beat.get(k) or "").strip()) < 4:
            err(f"beat.{k} missing — the shot has no timed obligation")

    sc = card.get("state_change") or {}
    obj = str(sc.get("object") or "").strip()
    ch = sc.get("channel")
    if not obj:
        err("state_change.object missing — a shot with nothing changing is a still")
    if ch not in CHANNELS:
        err(f"state_change.channel {ch!r} not in {sorted(CHANNELS)}")
    for k in ("from", "to"):
        if not isinstance(sc.get(k), (int, float)):
            err(f"state_change.{k} must be a number")
    if isinstance(sc.get("from"), (int, float)) and isinstance(sc.get("to"), (int, float)):
        if abs(float(sc["to"]) - float(sc["from"])) < 1e-6:
            err("state_change from == to — nothing changes")
    at = sc.get("at_frame")
    if not isinstance(at, int) or not (start <= at <= end):
        err(f"state_change.at_frame {at!r} outside {start}..{end}")

    cam = card.get("camera") or {}
    verbs = cam.get("verbs") or []
    if not verbs:
        err("camera.verbs empty")
    for v in verbs:
        if v not in VERBS:
            err(f"camera verb {v!r} not in the CameraBench taxonomy")
    for side in ("from", "to"):
        pose = cam.get(side) or {}
        for k in ("az", "el", "radius", "lens"):
            if not isinstance(pose.get(k), (int, float)):
                err(f"camera.{side}.{k} missing")
        if isinstance(pose.get("radius"), (int, float)) and pose["radius"] <= 0:
            err(f"camera.{side}.radius must be > 0")
        if isinstance(pose.get("lens"), (int, float)) and pose["lens"] <= 0:
            err(f"camera.{side}.lens must be > 0")
    if verbs == ["static"]:
        warn("camera is static — legal only if the state change carries the shot")

    probes = card.get("probes") or []
    if len(probes) < 3:
        err(f"{len(probes)} probes, need >= 3")
    ids = {p.get("id") for p in probes}
    for p in probes:
        pid = p.get("id") or "?"
        if p.get("type") not in PROBE_TYPES:
            err(f"probe {pid}: unknown type {p.get('type')!r}")
        win = p.get("within") or p.get("at")
        if win:
            if len(win) != 2 or not all(isinstance(x, int) for x in win):
                err(f"probe {pid}: window must be two integers")
            elif not (start <= win[0] <= win[1] <= end):
                err(f"probe {pid}: window {win} outside shot {start}..{end}")
        if p.get("type") in {"state_reached", "emission_curve", "subject_coverage",
                             "evidence_visible", "colour_key", "silhouette_read"} and not p.get("target"):
            err(f"probe {pid}: needs a target")
        if p.get("type") not in {"state_reached", "emission_curve", "subject_coverage",
                                 "evidence_visible", "sound_hole", "rms_drop", "colour_key"} \
                and "min" not in p and "max" not in p:
            err(f"probe {pid}: needs min or max")
    if not any(p.get("type") in STATIC_PROBES for p in probes):
        err("no probe proves the frame is not static (frame_delta / camera_* / lens_delta)")
    if not any(p.get("type") in {"state_reached", "emission_curve", "camera_distance",
                                 "camera_arc", "lens_delta"} for p in probes):
        err("no probe watches the state change or the camera move")

    ev = card.get("evidence") or []
    if not ev:
        warn("no evidence tag — every shot should know whether it is fact or dramatisation")
    for e in ev:
        if e.get("tag") not in EVIDENCE_TAGS:
            err(f"evidence tag {e.get('tag')!r} not in EV0/EV1/EV2")
        if e.get("tag") == "EV0" and not (e.get("source") or "").strip():
            err(f"EV0 claim without a source: {str(e.get('claim'))[:50]!r}")

    for k in card.get("kill_if") or []:
        name = str(k).split(" ")[0]
        if name not in ids:
            err(f"kill_if names unknown probe {name!r}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cards")
    ap.add_argument("--film", default=None, help="also cross-check against a film.json")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    bundle, cards = load(Path(a.cards))
    errors: list[str] = []
    warnings: list[str] = []
    waivers: list[str] = []
    seen = set()
    for card in cards:
        if card.get("id") in seen:
            errors.append(f"duplicate card id {card.get('id')}")
        seen.add(card.get("id"))
        check_card(card, errors, warnings, waivers)

    if a.film:
        film = json.loads(Path(a.film).read_text())
        shots = set((film.get("shots") or {}))
        if shots != seen:
            for missing in sorted(shots - seen):
                errors.append(f"film shot {missing} has no card")
            for extra in sorted(seen - shots):
                errors.append(f"card {extra} has no shot in {a.film}")
        for card in cards:
            shot = (film.get("shots") or {}).get(card.get("id"))
            if shot and card.get("frames") != [shot.get("start"), shot.get("end")]:
                errors.append(f"{card.get('id')}: card frames {card.get('frames')} != film shot "
                              f"[{shot.get('start')}, {shot.get('end')}]")

    report = {"cards": a.cards, "count": len(cards), "passed": not errors,
              "errors": errors, "warnings": warnings, "waivers": waivers}
    if a.json:
        print(json.dumps(report, indent=2))
        return 0 if not errors else 1

    print("=" * 78)
    print(f"SHOT CARD GATE  |  {len(cards)} cards  |  {a.cards}")
    print("=" * 78)
    states = sum(1 for c in cards if (c.get("state_change") or {}).get("object"))
    probes = sum(len(c.get("probes") or []) for c in cards)
    print(f"  cards with a state change : {states}/{len(cards)}")
    print(f"  probes declared           : {probes}")
    if waivers:
        print(f"  legacy over budget        : {len(waivers)}/{len(cards)} shots longer than "
              f"{MAX_SHOT_FRAMES} f (waived, counted, not hidden)")
    for w in warnings:
        print(f"  warn  {w}")
    if errors:
        print("-" * 78)
        for e in errors:
            print(f"  FAIL  {e}")
        print("-" * 78)
        print(f"REJECTED — {len(errors)} problem(s). Fix the cards before spending render time.")
        return 1
    print("-" * 78)
    print("PASSED — every card states a change, a move and a way to be proven wrong.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
