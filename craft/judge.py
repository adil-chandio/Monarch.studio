#!/usr/bin/env python3
"""Dual judge — a numeric judge and a rubric judge, each of which must show its work.

BlenderWorld (arXiv 2610.23986) argues for two judges: one that looks at the output, one
that inspects the live scene. MotionGraphicsBench (arXiv 2611.10592) shows task-specific
verification programs agreeing with humans 93 % of the time against 80–89 % for a VLM
asked to score the same frames. So the judges here are programs, and a dimension that has
no measurement is reported as `unmeasured` rather than given a polite 3 out of 5.

    .venv/bin/python3 -m craft.judge --cards films/cards/wet-leaf/cards.json \\
        --report films/cards/wet-leaf/probe-report.json

    # or pick between two card sets on measured evidence
    .venv/bin/python3 -m craft.judge --compare films/cards/wet-leaf/cards.json \\
        films/cards/wet-leaf/cards.v2.json --report-film films/cards/wet-leaf/probe-report.json
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

MAX_SHOT_FRAMES = 72
DIMENSIONS = ("motion", "state", "rhythm", "sound", "evidence", "coverage", "continuity")
# motion and state carry the film; everything else refines it. A dead shot is not made
# acceptable by being well sourced, and an equal-weight mean would say exactly that.
WEIGHTS = {"motion": 3.0, "state": 3.0, "rhythm": 1.0, "sound": 1.5,
           "evidence": 1.0, "coverage": 1.0, "continuity": 1.0}


@dataclass
class Dim:
    name: str
    value: float | None          # 0..1, None = unmeasured
    detail: str = ""
    weight: float = 1.0

    @property
    def measured(self) -> bool:
        return self.value is not None


@dataclass
class ShotScore:
    id: str
    dims: list[Dim] = field(default_factory=list)

    def add(self, name: str, value, detail: str = "", weight: float | None = None) -> None:
        self.dims.append(Dim(name, value, detail, WEIGHTS.get(name, 1.0) if weight is None else weight))

    @property
    def measured(self) -> list[Dim]:
        return [d for d in self.dims if d.measured]

    @property
    def score(self) -> float | None:
        m = self.measured
        if not m:
            return None
        w = sum(d.weight for d in m)
        return sum(d.value * d.weight for d in m) / w if w else None

    @property
    def verdict(self) -> str:
        s = self.score
        if s is None:
            return "unjudged"
        return "keep" if s >= 0.75 else ("rework" if s >= 0.45 else "reject")


def score_shot(card: dict, results: list[dict]) -> ShotScore:
    s = ShotScore(card["id"])
    by_type: dict[str, list[dict]] = {}
    for r in results:
        by_type.setdefault(r["kind"], []).append(r)

    motion = by_type.get("frame_delta", [])
    if motion:
        passed = sum(r["status"] == "pass" for r in motion)
        worst = min(motion, key=lambda r: (r["status"] == "pass", r["measured"] or 0))
        s.add("motion", passed / len(motion),
              f"endpoint {worst.get('measured')} vs {worst.get('requirement')}")

    state = [r for r in by_type.get("state_reached", []) + by_type.get("emission_curve", [])]
    if state:
        done = sum(r["status"] == "pass" for r in state)
        skipped = sum(r["status"] == "skip" for r in state)
        if skipped == len(state):
            s.add("state", None, "no trace — the promise was never measured")
        else:
            s.add("state", done / len(state), f"{done}/{len(state)} state probes passed")

    lo, hi = card["frames"]
    length = hi - lo + 1
    s.add("rhythm", 1.0 if length <= MAX_SHOT_FRAMES else max(0.0, MAX_SHOT_FRAMES / length),
          f"{length} f ({length / 24:.2f} s)")

    sound = by_type.get("sound_hole", []) + by_type.get("rms_drop", [])
    if sound:
        s.add("sound", sum(r["status"] == "pass" for r in sound) / len(sound),
              sound[0].get("note", ""))

    ev = (card.get("evidence") or [{}])[0]
    tag = ev.get("tag", "?")
    sourced = bool(ev.get("source"))
    s.add("evidence", 1.0 if tag != "EV0" or sourced else 0.0,
          f"{tag}{' (sourced)' if sourced else ''}")

    cov = by_type.get("subject_coverage", [])
    if cov and all(r["status"] == "skip" for r in cov):
        s.add("coverage", None, "needs the camera projection of the subject — not in this pass")
    elif cov:
        s.add("coverage", sum(r["status"] == "pass" for r in cov) / len(cov), "")

    cont = by_type.get("continuity", [])
    if cont:
        s.add("continuity", sum(r["status"] == "pass" for r in cont) / len(cont), "")
    return s


def score_film(cards: list[dict], report: dict) -> dict:
    by_shot: dict[str, list[dict]] = {}
    for r in report["results"]:
        by_shot.setdefault(r["shot"], []).append(r)
    shots = [score_shot(c, by_shot.get(c["id"], [])) for c in cards]
    dims: dict[str, list[float]] = {}
    for s in shots:
        for d in s.measured:
            dims.setdefault(d.name, []).append(d.value)
    film = {k: round(sum(v) / len(v), 3) for k, v in dims.items()}
    measured_shots = [s for s in shots if s.score is not None]
    wsum = sum(WEIGHTS.get(k, 1.0) for k in film)
    return {"shots": shots,
            "film": film,
            "film_score": round(sum(v * WEIGHTS.get(k, 1.0) for k, v in film.items()) / wsum, 3)
            if film else None,
            "rubric_coverage": round(sum(len(s.measured) for s in shots) /
                                     (len(shots) * len(DIMENSIONS)), 3),
            "verdicts": {v: sum(s.verdict == v for s in shots)
                         for v in ("keep", "rework", "reject", "unjudged")},
            "judged_shots": len(measured_shots)}


def print_scorecard(res: dict) -> None:
    print("=" * 96)
    print("DUAL JUDGE  |  numeric (probes) + rubric (measured dimensions only)")
    print("=" * 96)
    head = f"{'shot':6}{'score':>7}{'verdict':>9}  " + "".join(f"{d[:6]:>8}" for d in DIMENSIONS)
    print(head)
    print("-" * 96)
    for s in res["shots"]:
        cells = ""
        for d in DIMENSIONS:
            match = next((x for x in s.dims if x.name == d), None)
            cells += f"{'-':>8}" if match is None or not match.measured else f"{match.value:>8.2f}"
        score = "-" if s.score is None else f"{s.score:.2f}"
        print(f"{s.id:6}{score:>7}{s.verdict:>9}  {cells}")
    print("-" * 96)
    print("film   " + "  ".join(f"{k}={v:.2f}" for k, v in res["film"].items()))
    print(f"film score {res['film_score']}  |  rubric coverage {res['rubric_coverage']*100:.0f} % "
          f"|  verdicts {res['verdicts']}")
    print("=" * 96)


def compare(cards_a: list[dict], cards_b: list[dict], report_a: dict, report_b: dict | None = None,
            label=("A", "B")) -> dict:
    """Pick between two card sets on measured evidence, shot by shot.

    Each variant is judged against its own probe report: comparing a rendered cut against a
    trace-only pass would compare measurements with different provenance.
    """
    a, b = score_film(cards_a, report_a), score_film(cards_b, report_b or report_a)
    winners = {}
    for sa, sb in zip(a["shots"], b["shots"]):
        x, y = sa.score, sb.score
        winners[sa.id] = label[0] if (x or 0) > (y or 0) else (
            label[1] if (y or 0) > (x or 0) else "tie")
    tally = {k: sum(v == k for v in winners.values()) for k in (label[0], label[1], "tie")}
    return {"a": a, "b": b, "winners": winners, "tally": tally}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cards")
    ap.add_argument("--report")
    ap.add_argument("--compare", nargs=2, metavar=("A", "B"))
    ap.add_argument("--report-a", help="probe report for variant A")
    ap.add_argument("--report-b", help="probe report for variant B (default: same as A)")
    ap.add_argument("--json", default="")
    a = ap.parse_args()

    if a.compare:
        rep_a = json.loads(Path(a.report_a).read_text())
        rep_b = json.loads(Path(a.report_b).read_text()) if a.report_b else None
        sets = [json.loads(Path(p).read_text()) for p in a.compare]
        cards = [(x["cards"] if isinstance(x, dict) else x) for x in sets]
        res = compare(cards[0], cards[1], rep_a, rep_b)
        print_scorecard(res["a"])
        print_scorecard(res["b"])
        print(f"per-shot winners: {res['tally']}")
        for sid, w in res["winners"].items():
            if w != "tie":
                print(f"  {sid}: {w}")
        if a.json:
            Path(a.json).write_text(json.dumps({"a": res["a"]["film"], "b": res["b"]["film"],
                                                "tally": res["tally"],
                                                "winners": res["winners"]}, indent=2) + "\n")
        return 0

    cards = json.loads(Path(a.cards).read_text())
    cards = cards["cards"] if isinstance(cards, dict) else cards
    report = json.loads(Path(a.report).read_text())
    res = score_film(cards, report)
    print_scorecard(res)
    if a.json:
        Path(a.json).write_text(json.dumps({
            "film": res["film"], "film_score": res["film_score"],
            "rubric_coverage": res["rubric_coverage"], "verdicts": res["verdicts"],
            "shots": [{"id": s.id, "score": s.score, "verdict": s.verdict,
                       "dims": [d.__dict__ for d in s.dims]} for s in res["shots"]],
        }, indent=2) + "\n")
        print(f"-> {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
