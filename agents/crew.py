#!/usr/bin/env python3
"""The crew — five roles that turn a failed probe report into a corrected card set.

FilmAgent (arXiv 2501.12909) got its gains from Critique-Correct-Verify across specialised
roles plus a debate over camera options, and from verifying against something external
instead of trusting the writer. That is the shape here, with one deliberate difference: the
critic is not a language model with an opinion, it is the probe report. A role may only act
on a measured failure, and every action it takes is either a card edit the compiler can
enforce or an explicit request for something the scene does not yet have.

    .venv/bin/python3 -m agents.crew --cards films/cards/wet-leaf/cards.json \
        --report films/cards/wet-leaf/probe-report.json \
        --out films/cards/wet-leaf/cards.v2.json

Roles:

  Critic       classifies each failure: is it the program, the scene, or the mix?
  Director     answers a failed state probe by binding the shot to the compiler
  DOP          answers a failed motion probe with camera travel or a scene request
  Editor       answers a shot longer than the 3.0 s budget with a trim proposal
  Sound        answers a failed sound hole with a level-and-window cue

Nothing is applied silently. `applied` edits land in the v2 cards; `requests` and `cues`
are written to the plan for the build; `proposals` are the ones that would change the
film's structure and therefore need a decision.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from craft import compile_card as CC  # noqa: E402
from craft import probes as P  # noqa: E402

FPS = 24
MAX_SHOT_FRAMES = 72
MOTION_FLOOR = 0.008            # calibrated endpoint floor, docs/PROBE_CALIBRATION.md
PUSH_FACTOR = 1.6               # how far a second pass is allowed to push a camera that
                                # already moves a lot and still fails the floor


@dataclass
class Op:
    role: str
    kind: str                   # bind_compiler | push_camera | request_object | audio_cue
    shot: str                   # trim_proposal | needs_projection
    why: str
    payload: dict = field(default_factory=dict)


@dataclass
class CrewResult:
    cards: list[dict]
    applied: list[Op]
    requests: list[Op]
    cues: list[Op]
    proposals: list[Op]
    notes: list[str]


# ------------------------------------------------------------------ the roles


class Critic:
    name = "critic"

    @staticmethod
    def classify(result: dict) -> str:
        kind, shot = result["kind"], result["status"]
        if shot != P.FAIL:
            return "not a failure"
        if kind in {"state_reached", "emission_curve"}:
            return "program"          # the card promised, the render did not deliver
        if kind == "frame_delta":
            return "picture"          # needs travel or a visible change
        if kind in {"sound_hole", "rms_drop"}:
            return "mix"
        return "unknown"


class Director:
    """A failed state probe means the shot's promise was never animated: bind it to the compiler."""
    name = "director"

    @staticmethod
    def act(card: dict, result: dict) -> list[Op]:
        sc = card.get("state_change") or {}
        if not sc.get("object"):
            return [Op("director", "request_object", card["id"],
                       "no state change to compile", {"needs": "a state_change on a real object"})]
        return [Op("director", "bind_compiler", card["id"],
                   f"{result['probe_id']} measured {result['measured']} against {result['requirement']}; "
                   f"{sc['object']}.{sc['channel']} will be keyframed from the card",
                   {"state_change": sc})]


class DOP:
    """A failed motion probe is answered with travel — or, if travel is already large, an object."""
    name = "dop"

    @classmethod
    def act(cls, card: dict, result: dict) -> list[Op]:
        cam = card.get("camera") or {}
        f, t = cam.get("from") or {}, cam.get("to") or {}
        dr = abs(float(t.get("radius", 0)) - float(f.get("radius", 0)))
        rel = dr / max(float(f.get("radius", 1)), 1e-6)
        ops: list[Op] = []
        if rel < 0.12:
            new_to = dict(t)
            target = float(f.get("radius", 1)) * (1.0 - 0.18)
            new_to["radius"] = round(max(2.0, target), 2) if target < float(f["radius"]) \
                else round(target, 2)
            ops.append(Op("dop", "push_camera", card["id"],
                          f"radius travel {dr:.2f} ({rel*100:.0f} % of distance) is under the "
                          f"calibrated floor; {f.get('radius')} -> {new_to['radius']}",
                          {"to": new_to, "rel_before": round(rel, 3)}))
        ops.append(Op("dop", "request_object", card["id"],
                      "camera alone cannot lift this shot off the floor — it needs something "
                      "in the set that changes state",
                      {"needs": "an animated object in this set",
                       "suggest": cls.suggest(card)}))
        return ops

    @staticmethod
    def suggest(card: dict) -> dict:
        sid = card["id"]
        gut = {"object": "Gut", "channel": "emission",
               "why": "the gut is lit from within by the reaction; nothing in this set emits"}
        if sid in {"S03", "S04", "S17"}:
            return gut
        return {"object": "TBD", "channel": "emission",
                "why": "set inventory for this world has no animated channel in the trace"}


class Editor:
    name = "editor"

    @staticmethod
    def act(card: dict, _result: dict | None = None) -> list[Op]:
        lo, hi = card["frames"]
        length = hi - lo + 1
        if length <= MAX_SHOT_FRAMES:
            return []
        return [Op("editor", "trim_proposal", card["id"],
                   f"{length} f is {length / MAX_SHOT_FRAMES:.2f}x the budget; the state change "
                   f"lands by frame {card['state_change']['at_frame']}, so {MAX_SHOT_FRAMES} f keeps it",
                   {"new_frames": [lo, lo + MAX_SHOT_FRAMES - 1],
                    "gives_back_f": length - MAX_SHOT_FRAMES})]


class Sound:
    name = "sound"

    @staticmethod
    def act(card: dict, result: dict) -> list[Op]:
        if result["kind"] not in {"sound_hole", "rms_drop"}:
            return []
        win = None
        for p in card.get("probes", []):
            if p["id"] == result["probe_id"]:
                win = p.get("at") or p.get("within")
        return [Op("sound", "audio_cue", card["id"],
                   f"{result['measured']} dBFR against a target of {result['requirement']}",
                   {"frames": win, "target_db": -18.0,
                    "how": "automate the room bed down 14 dB across the window, keep the tail",
                    "measured_db": result["measured"]})]


# ------------------------------------------------------------------ the loop


def run(cards: list[dict], report: dict) -> CrewResult:
    by_shot: dict[str, list[dict]] = {}
    for r in report["results"]:
        if r["status"] == P.FAIL:
            by_shot.setdefault(r["shot"], []).append(r)

    v2 = {c["id"]: copy.deepcopy(c) for c in cards}
    applied, requests, cues, proposals = [], [], [], []
    notes = []

    for sid, failures in by_shot.items():
        card = v2[sid]
        for r in failures:
            domain = Critic.classify(r)
            if domain == "program":
                for op in Director.act(card, r):
                    (applied if op.kind == "bind_compiler" else requests).append(op)
                card["driver"] = "compiled"
            elif domain == "picture":
                for op in DOP.act(card, r):
                    if op.kind == "push_camera":
                        card["camera"]["to"] = op.payload["to"]
                        applied.append(op)
                    else:
                        requests.append(op)
            elif domain == "mix":
                cues.extend(Sound.act(card, r))
            else:
                notes.append(f"{sid}: {r['probe_id']} is a {r['kind']} failure with no role that owns it")
        for op in Editor.act(card):
            proposals.append(op)

    for card in v2.values():
        if card.get("waiver"):
            notes.append(f"{card['id']}: waiver kept ({card['frames'][1] - card['frames'][0] + 1} f)")
    return CrewResult([v2[c["id"]] for c in cards], applied, requests, cues, proposals, notes)


def verify(cards: list[dict]) -> dict:
    """Compile the v2 cards and judge them on the trace only — pixels need a render."""
    shots = CC.compile_cards(cards)
    trace = {int(k): v for k, v in CC.merged_trace(shots).items()}
    ctx = P.Ctx(trace=trace)
    results = []
    for card in cards:
        subset = {"id": card["id"], "frames": card["frames"],
                  "probes": [p for p in card.get("probes", [])
                             if p["type"] in {"state_reached", "emission_curve", "subject_coverage"}]}
        results.extend(P.evaluate(subset, ctx))
    return {"summary": P.summarise(results), "results": [r.__dict__ for r in results]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cards", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--out", default="")
    ap.add_argument("--plan", default="")
    a = ap.parse_args()

    bundle = json.loads(Path(a.cards).read_text())
    cards = bundle["cards"] if isinstance(bundle, dict) else bundle
    report = json.loads(Path(a.report).read_text())

    res = run(cards, report)
    before = report["summary"]
    after = verify(res.cards)

    print("=" * 92)
    print(f"CREW  |  {len(cards)} cards  |  in: {before['pass']} pass / {before['fail']} fail / {before['skip']} skip")
    print("=" * 92)
    for row in res.applied:
        print(f"  APPLIED  {row.shot}  {row.kind:14} {row.why}")
    for row in res.requests:
        print(f"  REQUEST  {row.shot}  {row.kind:14} {row.why}")
    for row in res.cues:
        print(f"  CUE      {row.shot}  {row.kind:14} {row.why} -> {row.payload['target_db']} dBFS")
    for row in res.proposals:
        print(f"  PROPOSE  {row.shot}  {row.kind:14} {row.why}")
    if res.notes:
        print("-" * 92)
        for n in res.notes[:6]:
            print(f"  note     {n}")
    print("-" * 92)
    s = after["summary"]
    print(f"  re-verified on the compiled trace: {s['pass']} pass / {s['fail']} fail / "
          f"{s['skip']} skip  ({s['verified']} measured)")
    print(f"  still pending: every pixel probe on the {len(cards)} shots — needs a render")
    print("=" * 92)

    if a.out:
        Path(a.out).write_text(json.dumps({"film": bundle.get("film") if isinstance(bundle, dict) else "",
                                           "cards": res.cards}, indent=2) + "\n")
        print(f"cards v2 -> {a.out}")
    if a.plan:
        Path(a.plan).parent.mkdir(parents=True, exist_ok=True)
        Path(a.plan).write_text(json.dumps({
            "source_cards": a.cards, "source_report": a.report,
            "before": before, "after_trace_verification": after["summary"],
            "applied": [o.__dict__ for o in res.applied],
            "requests": [o.__dict__ for o in res.requests],
            "cues": [o.__dict__ for o in res.cues],
            "proposals": [o.__dict__ for o in res.proposals],
        }, indent=2) + "\n")
        print(f"plan      -> {a.plan}")
    return 0 if after["summary"]["fail"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
