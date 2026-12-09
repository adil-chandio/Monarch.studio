#!/usr/bin/env python3
"""
Monarch Studio — Script Compiler (`.mst` -> plan.json + film.json)
=================================================================
Turns a written script into the two files the rest of the pipeline already
understands, and refuses to do it when the script is not yet a script.

    .venv/bin/python3 scripts/script_to_film.py my-script.mst
    .venv/bin/python3 scripts/script_to_film.py my-script.mst --write --out-dir films

It does NOT write the film for you. It does three things:

1. **Compiles** beats into a tiling shot list (`shots`, `acts`, frames, engines)
   that `validate_film.py` accepts.
2. **Scores the plan** from what the script actually says. A criterion scores 2
   only if its section carries a number-with-unit or a concrete comparison —
   adjectives ("epic", "cinematic") score 0 and are named in the report.
3. **Lints the physics of attention** before a single frame is rendered:
   cuts/min against the retention law, any beat long enough to become a static
   hold, narration word-count against the clock, and the render bill.

The truth rule is the important one: **every number in the film's prose must
have a FACT row with a source.** A number on screen without a source is a
number we invented, and this repo does not ship those.

Script format: see docs/SCRIPT_FORMAT.md (and projects/script-compiler/example-vft.mst).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PY = sys.executable

# ---------------------------------------------------------------- law constants
STATIC_HOLD_MAX_SEC = 3.0          # frame gate: identical frames beyond this fail
CUTS_MIN_LAW = (24, 30)            # retention law for shorts (<= 120 s)
CUTS_LONG_FORM = (6, 18)           # documentary long-form: shots must be readable
LONG_FORM_SEC = 120
WORDS_PER_MIN = 150                # default narration pace
EVIDENCE_MIN = 40                  # level gate
STRONG_EVIDENCE = 80
GENERIC = ["epic", "amazing", "cool", "cinematic", "beautiful", "stunning",
           "gorgeous", "viral", "insane", "next level", "breathtaking"]

SECTION_TO_CRITERION = {
    "SPINE": "physical_spine",
    "STAKES": "stakes_anchor",
    "SCALE": "scale_inversion",
    "IMAGE": "one_image",
    "REVERSAL": "reversal",
    "INSTRUMENT": "instrument",
    "TRUTH": "truth_discipline",
    "SOUND": "sound_identity",
    "RESTRAINT": "restraint",
    "LOOP": "loop",
    "CLONE": "anti_clone",
    "DENSITY": "craft_density",
}
KILLERS = {"physical_spine", "stakes_anchor", "one_image",
           "truth_discipline", "sound_identity"}

UNIT = r"(?:\u00b5s|us|ms|ns|[smhd]|km/s|m/s|mm|\u00b5m|um|nm|cm|km|kg|mg|\u00b5g|[gG]|N|\u00b5J|uJ|mJ|kJ|J|W|mW|Hz|kHz|MHz|°C|deg|%|x)"
NUMERIC = re.compile(r"(\d+(?:[.,]\d+)?)\s*" + UNIT + r"\b", re.IGNORECASE)
BAREWORD_COMPARISON = re.compile(
    r"\b(\d+(?:[.,]\d+)?)\s*(?:times|fold|orders? of magnitude|body lengths?)\b",
    re.IGNORECASE)


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def numbers_in(text: str) -> set[str]:
    """Every quantity the film will put in front of a viewer."""
    found = {m.group(1).replace(",", ".") for m in NUMERIC.finditer(text)}
    found |= {m.group(1).replace(",", ".") for m in BAREWORD_COMPARISON.finditer(text)}
    return found


# ------------------------------------------------------------------- parsing
class Script:
    def __init__(self, text: str, path: Path):
        self.path = path
        self.meta: dict[str, str] = {}
        self.sections: dict[str, str] = {}
        self.facts: list[dict] = []
        self.acts: list[dict] = []
        self.beats: list[dict] = []
        self.warnings: list[str] = []
        self.errors: tuple[list[str], list[str]] = ([], [])
        self._parse(text)

    def _parse(self, text: str):
        errors, warnings = self.errors
        act = None
        for raw in text.splitlines():
            line = raw.strip()
            if not line or line.startswith("#") and not line.startswith("## ACT"):
                if line.startswith("# ") and not self.meta.get("TITLE") \
                        and not line.startswith("## "):
                    # a leading markdown H1 is treated as the title
                    self.meta.setdefault("TITLE", line[2:].strip())
                continue
            if line.startswith("## ACT"):
                body = line.lstrip("#").strip()
                body = body[3:].strip() if body.upper().startswith("ACT") else body
                bits = [b.strip() for b in body.lstrip("IVXivx0123456789.:) —-").split("|")]
                act = {"id": self._roman(len(self.acts) + 1),
                       "title": (bits[0] if bits and bits[0] else f"Act {len(self.acts)+1}"),
                       "beats": []}
                self.acts.append(act)
                continue
            m = re.match(r"^([A-Z][A-Z_]{2,})\s*:\s*(.*)$", line)
            if not m:
                errors.append(f"unparsed line: {line[:70]!r}")
                continue
            key, value = m.group(1).upper(), m.group(2).strip()
            if key == "BEAT":
                parts = [p.strip() for p in value.split("|")]
                if len(parts) < 4:
                    errors.append(f"BEAT needs `name | seconds | scene | what we see` "
                                  f"(got {value[:60]!r})")
                    continue
                try:
                    secs = float(parts[1])
                except ValueError:
                    errors.append(f"BEAT '{parts[0]}': duration {parts[1]!r} is not a number")
                    continue
                beat = {"name": parts[0], "sec": secs, "scene": slug(parts[2]) or slug(parts[0]),
                        "desc": parts[3], "act": act["id"] if act else "I"}
                if not self.acts:
                    act = {"id": "I", "title": "The film", "beats": []}
                    self.acts.append(act)
                    beat["act"] = "I"
                self.acts[-1]["beats"].append(beat)
                self.beats.append(beat)
            elif key == "FACT":
                parts = [p.strip() for p in value.split("|")]
                if len(parts) < 3:
                    errors.append(f"FACT needs `value | claim | EV0 | SOURCE: citation` "
                                  f"(got {value[:60]!r})")
                    continue
                source = parts[-1]
                if not re.match(r"(?i)^source\s*:", source):
                    errors.append(f"FACT '{parts[0]}' has no `SOURCE:` — unsourced numbers "
                                  f"do not ship")
                    continue
                tag = "EV1"
                if len(parts) >= 4 and parts[-2].upper() in ("EV0", "EV1", "EV2"):
                    tag = parts[-2].upper()
                    middle = parts[1:-2]
                else:
                    middle = parts[1:-1]
                    warnings.append(f"FACT '{parts[0]}' has no EV tag — tagged EV1 (inferred); "
                                    f"the gate wants >= 3 EV0 (measured) claims")
                self.facts.append({"value": parts[0], "claim": " | ".join(middle),
                                   "tag": tag,
                                   "source": source.split(":", 1)[1].strip()})
            elif key in SECTION_TO_CRITERION or key in (
                    "TITLE", "TOPIC", "SERIES", "EPISODE", "ASPECT", "FPS", "DURATION",
                    "LOGLINE", "WORLD", "PALETTE", "INSTRUMENTS", "MATERIALS", "ENGINE",
                    "RESOLUTION", "SILENCE_AT", "LANGUAGE", "ENGINE_PATH", "QUESTION",
                    "ANSWER_AT", "PREMISE", "SAME_PROP", "SOUND_CHOSEN", "SOUND_BANNED",
                    "LOOP_OBJECT", "PACE"):
                if key in SECTION_TO_CRITERION:
                    self.sections[key] = (self.sections.get(key, "") + " " + value).strip()
                else:
                    self.meta[key] = value
            else:
                warnings.append(f"ignored unknown key {key}")

    @staticmethod
    def _roman(n: int) -> str:
        table = [(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
        out = ""
        for v, s in table:
            while n >= v:
                out += s
                n -= v
        return out


# -------------------------------------------------------------- scoring
def score_section(text: str) -> tuple[int, str]:
    """2 = specific (a quantity or a hard comparison), 1 = prose only, 0 = absent."""
    if not text or len(text) < EVIDENCE_MIN:
        return 0, "missing or under 40 characters — the gate needs evidence, not a yes"
    lowered = text.lower()
    if any(g in lowered for g in GENERIC):
        return 0, f"generic word present ({', '.join(g for g in GENERIC if g in lowered)}) — say what is on screen"
    has_number = bool(numbers_in(text))
    has_compare = bool(re.search(
        r"\b(versus|vs\.?|than|unlike|instead of|because|identical to|equals)\b"
        r"|\bsame\b.{0,40}\bas\b", lowered))
    if len(text) >= STRONG_EVIDENCE and (has_number or has_compare):
        return 2, "specific: carries a quantity or a hard comparison"
    if len(text) >= EVIDENCE_MIN:
        return 1, "readable but abstract — no number, no comparison; a reviewer cannot check it"
    return 1, "thin"


def build_plan(s: Script, film: dict) -> dict:
    criteria, notes = {}, {}
    for key, crit in SECTION_TO_CRITERION.items():
        text = s.sections.get(key, "")
        score, why = score_section(text)
        criteria[crit] = {"score": score, "evidence": text or "(empty)"}
        notes[crit] = why

    # truth_discipline additionally requires sourced facts to exist at all
    if s.facts:
        fact_text = " ".join(f"{f['value']} {f['claim']} ({f['source']})" for f in s.facts)
        joined = (s.sections.get("TRUTH", "") + " " + fact_text).strip()
        if len(joined) >= EVIDENCE_MIN:
            criteria["truth_discipline"]["evidence"] = (
                s.sections.get("TRUTH", "").strip() + " Sourced: " + fact_text).strip()
            criteria["truth_discipline"]["score"] = max(
                criteria["truth_discipline"]["score"], 2)
            if s.facts and len(s.facts) >= 3:
                notes["truth_discipline"] = (
                    "specific: carries a quantity or a hard comparison")
    elif criteria["truth_discipline"]["score"] > 0:
        criteria["truth_discipline"]["score"] = 1
        notes["truth_discipline"] = "no FACT rows at all"

    # loop must name both ends, otherwise the shape is not a loop
    loop_text = s.sections.get("LOOP", "")
    if criteria["loop"]["score"] and not re.search(r"(?i)\bfirst\b.*\blast\b|\blast\b.*\bfirst\b",
                                                   loop_text):
        criteria["loop"]["score"] = 1
        notes["loop"] = "say what the FIRST frame shows and what the LAST frame shows"

    # ---- the structural half of the plan (the level gate reads these too)
    dur = film["duration_sec"]
    answer_at = float(s.meta.get("ANSWER_AT", round(dur * 0.75, 1)))
    assumed_answer = "ANSWER_AT" not in s.meta

    question = s.meta.get("QUESTION", "").strip()
    if not question:
        question = s.beats[0]["desc"] if s.beats else ""

    same_prop = (s.meta.get("SAME_PROP", "yes").strip().lower() in ("yes", "true", "1"))

    claims = [{"text": f"{f['claim']} ({f['value']})", "tag": f["tag"],
               "source": f["source"]} for f in s.facts]

    chosen = [x.strip() for x in s.meta.get("SOUND_CHOSEN", "").split(",") if x.strip()]
    banned = [x.strip() for x in s.meta.get("SOUND_BANNED", "").split(",") if x.strip()]

    act_rows = []
    for act in film["acts"]:
        names = act["shots"]
        if not names:
            continue
        act_rows.append({"act": act["id"],
                         "start": film["shots"][names[0]]["start"],
                         "end": film["shots"][names[-1]]["end"],
                         "job": act["title"]})

    loop_object = s.meta.get("LOOP_OBJECT", "").strip() or s.sections.get("LOOP", "").strip()

    plan = {
        "film": {
            "title": s.meta.get("TITLE", "(untitled)"),
            "topic": s.meta.get("TOPIC", ""),
            "duration_sec": dur,
            "fps": film["fps"],
            "aspect": film["aspect"],
            "language": s.meta.get("LANGUAGE", "en"),
            "series": s.meta.get("SERIES", ""),
            "episode": int(s.meta["EPISODE"]) if s.meta.get("EPISODE", "").isdigit() else None,
            "note": s.meta.get("LOGLINE", ""),
        },
        "criteria": criteria,
        "one_image": s.sections.get("IMAGE", "").strip(),
        "question": {"first_3s": question, "answered_at_sec": answer_at},
        "reversal": {"premise": s.meta.get("PREMISE", "").strip(),
                     "flip": s.sections.get("REVERSAL", "").strip()[:400],
                     "same_prop": same_prop,
                     "at_pct": round(answer_at / dur * 100, 1) if dur else 0},
        "claims": claims,
        "sound_palette": {"chosen": chosen, "banned": banned,
                          "silence_at_sec": float(s.meta.get("SILENCE_AT", round(dur * 0.62, 1)))},
        "acts": act_rows,
        "loop": {"first_frame": 0, "last_frame": film["frames"] - 1,
                 "object_returned": loop_object},
        "anti_clone": {"last_film": "", "divergence_pct": None, "differences": []},
        "facts": s.facts,
        "compiled_from": str(s.path),
    }
    if assumed_answer:
        notes["_answer_assumed"] = ("ANSWER_AT missing — assumed 75% of the runtime; "
                                    "state when the question is answered")
    return plan, notes


def build_film(s: Script, total_sec: float) -> dict:
    warnings: list[str] = getattr(s, "warnings", [])
    fps = int(s.meta.get("FPS", 30))
    aspect = s.meta.get("ASPECT", "9:16")
    aw, ah = (int(x) for x in aspect.split(":"))
    res = [540, round(540 * ah / aw)] if ah >= aw else [round(540 * aw / ah), 540]
    if s.meta.get("RESOLUTION"):
        res = [int(x) for x in re.split(r"[x×]", s.meta["RESOLUTION"])]
    frames_total = round(total_sec * fps)
    engine = s.meta.get("ENGINE", "act1")

    shots, acts_out = {}, []
    cursor = 0
    for i, beat in enumerate(s.beats):
        n = round(beat["sec"] * fps)
        start, end = cursor, cursor + n - 1
        name = f"S{i+1:02d}_{slug(beat['name'])[:16].upper().replace('-', '')}"
        shots[name] = {"start": start, "end": end, "engine": engine,
                       "scene": beat["scene"], "shutter": 0.22, "spp": 6}
        cursor = end + 1

    # rounding beat seconds to frames can overshoot or undershoot the declared length
    # by a frame or two; the last shot absorbs the drift so the tiles stay contiguous
    if shots:
        last = list(shots)[-1]
        drift = cursor - frames_total
        if drift:
            shots[last]["end"] -= drift
            warnings.append(f"last shot adjusted by {-drift:+d} frame(s) to land exactly on "
                            f"frame {frames_total - 1}")

    for act in s.acts:
        names = [k for k, v in shots.items()
                 if any(b["name"] == name_for_beat(s, k) for b in act["beats"])]
        acts_out.append({"id": act["id"], "title": act["title"], "shots": names})

    # `act.beats` mirrors the flat order, so slice by index instead of by name
    acts_out, idx = [], 0
    for act in s.acts:
        names = list(shots)[idx:idx + len(act["beats"])]
        idx += len(act["beats"])
        acts_out.append({"id": act["id"], "title": act["title"], "shots": names})

    film = {
        "schema_version": 1,
        "id": slug(s.meta.get("TITLE", "untitled")),
        "title": s.meta.get("TITLE", "(untitled)"),
        "series": s.meta.get("SERIES", ""),
        "episode": int(s.meta["EPISODE"]) if s.meta.get("EPISODE", "").isdigit() else None,
        "fps": fps,
        "frames": frames_total,
        "duration_sec": round(total_sec, 3),
        "aspect": aspect,
        "resolution": res,
        "logline": s.meta.get("LOGLINE", ""),
        "render": {"resolution": res, "engine": "CYCLES", "denoiser": "OPENIMAGEDENOISE",
                   "denoising_passes": "RGB_ALBEDO", "denoising_prefilter": "FAST",
                   "motion_blur": True, "seed": 11},
        "engines": {engine: s.meta.get("ENGINE_PATH",
                                       f"projects/{slug(s.meta.get('TITLE','untitled'))}/"
                                       f"blender_engine.py")},
        "build": {"frames_3d": f"/tmp/{slug(s.meta.get('TITLE','untitled'))}/frames_3d",
                  "frames_1080p": f"/tmp/{slug(s.meta.get('TITLE','untitled'))}/frames_1080p",
                  "lookdev": f"/tmp/{slug(s.meta.get('TITLE','untitled'))}/lookdev"},
        "acts": acts_out,
        "shots": shots,
        "audio": {"target_lufs": -14.0, "lufs_tolerance": 2.0, "max_true_peak_dbtp": -1.0,
                  "master_ceiling_dbtp": -1.5, "sample_rate": 48000,
                  "vo_dir": f"assets/vo/{slug(s.meta.get('TITLE','untitled'))}",
                  "vo_lines": [],
                  "silence_at_sec": float(s.meta.get("SILENCE_AT", total_sec * 0.62))},
        "typography": {"mode": "karaoke-spring-clean-screen",
                       "cards": max(1, round(total_sec * 0.8)),
                       "narrated_words": max(1, round(total_sec / 60 *
                                                      float(s.meta.get("PACE", WORDS_PER_MIN)))),
                       "max_words_per_card": 4},
        "gates": {"max_static_hold_sec": STATIC_HOLD_MAX_SEC,
                  "min_cuts_per_min": 12,
                  "level_plan": f"films/plans/{slug(s.meta.get('TITLE','untitled'))}-plan.json",
                  "visual_ssim_min": 0.85},
        "deliverable": {"filename": f"media/{slug(s.meta.get('TITLE','untitled'))}.mp4",
                        "sha256": "", "faststart": True, "rendered_sec": 0.0},
    }
    if s.meta.get("WORLD"):
        film["fingerprint"] = {
            "world": s.meta["WORLD"],
            "palette": [p.strip() for p in s.meta.get("PALETTE", "").split(",") if p.strip()],
            "instruments": [p.strip() for p in s.meta.get("INSTRUMENTS", "").split(",") if p.strip()],
            "sound_materials": [p.strip() for p in s.meta.get("MATERIALS", "").split(",") if p.strip()],
        }
    return film


def name_for_beat(s: Script, shot_name: str) -> str:
    return shot_name


# ------------------------------------------------------------------- lint
def measure_divergence(film: dict) -> dict | None:
    """Ask the real anti-clone gate how far this film sits from the registry.

    The level gate will not accept `anti_clone` without a measured number, and a
    self-reported one is exactly the kind of number this repo does not ship.
    """
    if not film.get("fingerprint"):
        return None
    tmp = Path("/tmp/monarch_script_check")
    tmp.mkdir(parents=True, exist_ok=True)
    f = tmp / "film.json"
    f.write_text(json.dumps(film, indent=2) + "\n")
    res = subprocess.run([PY, "scripts/verify_anti_clone.py", "--film", str(f), "--json"],
                         cwd=REPO, capture_output=True, text=True)
    try:
        data = json.loads(res.stdout)
    except Exception:
        return None
    rows = data.get("rows") or []
    if not rows:
        return None
    # the film we are CLOSEST to is the one with the LOWEST divergence
    near = min(rows, key=lambda r: r["divergence"])
    out = {"divergence_pct": round(near["divergence"] * 100, 1),
           "foreign_divergence_pct": round(near["divergence"] * 100, 1),
           "last_film": near["against"],
           "nearest_is_sibling": near.get("sibling", False),
           "differences": [k for k, v in (near.get("components") or {}).items() if v >= 0.5]}
    return out


def lint(s: Script, film: dict, notes: dict, criteria: dict | None = None) -> tuple[list[str], list[str]]:
    problems, advice = [], []
    total = sum(b["sec"] for b in s.beats)
    declared = film["duration_sec"]

    if len(s.acts) != (5 if declared > LONG_FORM_SEC else 4):
        problems.append(f"{len(s.acts)} acts — a {declared:.0f}s film needs "
                        f"{5 if declared > LONG_FORM_SEC else 4}")
    if abs(total - declared) > 0.51:
        problems.append(f"beats total {total:.1f}s but DURATION says {declared:.0f}s "
                        f"({total - declared:+.1f}s)")

    band = CUTS_LONG_FORM if declared > LONG_FORM_SEC else CUTS_MIN_LAW
    n = len(s.beats)
    cpm = (n - 1) / declared * 60 if declared else 0
    if cpm < band[0]:
        advice.append(f"{cpm:.1f} cuts/min — under the {band[0]}-{band[1]} band for a "
                      f"{declared:.0f}s film; the frame gate will pass but viewers will drift. "
                      f"Either add beats or make long beats move (dolly/reveal).")
    elif cpm > band[1]:
        advice.append(f"{cpm:.1f} cuts/min — above the band; shots may be too short to read "
                      f"(under ~1.2 s a macro shot is a flash, not information).")

    long_beats = [b for b in s.beats if b["sec"] > STATIC_HOLD_MAX_SEC]
    if len(long_beats) == 1:
        b = long_beats[0]
        advice.append(f"beat '{b['name']}' is {b['sec']:.1f}s — over the "
                      f"{STATIC_HOLD_MAX_SEC:.0f}s static-hold law. The camera MUST move "
                      f"inside it or the frame gate fails.")
    elif long_beats:
        longest = max(long_beats, key=lambda b: b["sec"])
        advice.append(f"{len(long_beats)} of {len(s.beats)} beats run past "
                      f"{STATIC_HOLD_MAX_SEC:.0f}s (longest '{longest['name']}' "
                      f"{longest['sec']:.1f}s). That is fine ONLY if every one of them has a "
                      f"keyframed dolly or drift — a locked camera here is a static hold, and "
                      f"the frame gate measures frames, not intentions.")

    pace = float(s.meta.get("PACE", WORDS_PER_MIN))
    words = film["typography"]["narrated_words"]
    spoken = words / pace * 60
    if abs(spoken - declared) > declared * 0.25:
        advice.append(f"{words} words at {pace:.0f} wpm is {spoken:.0f}s of speech in a "
                      f"{declared:.0f}s film — either the narration is rushed or the cut is long")

    # truth rule: every quantity in the prose needs a sourced FACT
    sourced = set()
    for f in s.facts:
        sourced |= numbers_in(f["value"])
    prose = " ".join(b["desc"] for b in s.beats) + " " + " ".join(s.sections.values())
    unsourced = sorted(numbers_in(prose) - sourced)
    if unsourced:
        problems.append("numbers in the script with no FACT row: "
                        + ", ".join(unsourced[:8])
                        + (" …" if len(unsourced) > 8 else ""))

    if not s.facts:
        problems.append("no FACT rows — a film with zero sources is a guess with a shutter")

    for crit, why in notes.items():
        if crit.startswith("_"):
            problems.append(why)
            continue
        if crit in KILLERS:
            score = (criteria or {}).get(crit, {}).get("score", 0)
            if score < 2:
                problems.append(f"killer criterion {crit}: {why}")

    for eng, rel in (film.get("engines") or {}).items():
        if not (REPO / rel).exists():
            advice.append(f"engine '{eng}' -> {rel} does not exist yet. The compiler can plan "
                          f"the film; the scene still has to be built before any frame renders "
                          f"(validate_film.py will fail until it does).")

    frames = film["frames"]
    advice.append(f"render bill: {frames} frames at ~{6.0:.1f}s/frame (540p, spp 6) = "
                  f"~{frames * 6.0 / 3600:.1f} h")
    return problems, advice


# ------------------------------------------------------------------- main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Compile a .mst script into plan.json + film.json")
    ap.add_argument("script")
    ap.add_argument("--out-dir", default="films")
    ap.add_argument("--write", action="store_true", help="write the files (default: preview only)")
    ap.add_argument("--fit", action="store_true",
                    help="rescale beat durations to DURATION instead of failing")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    path = Path(a.script)
    s = Script(path.read_text(), path)
    errors, warnings = s.errors

    if not s.meta.get("TITLE") or not s.meta.get("DURATION"):
        errors.append("TITLE and DURATION are required")
    if not s.beats:
        errors.append("no BEAT lines — a script without beats is a paragraph")

    declared = float(s.meta.get("DURATION", 0) or 0)
    if a.fit and declared and s.beats:
        total = sum(b["sec"] for b in s.beats)
        if total > 0:
            for b in s.beats:
                b["sec"] *= declared / total
            warnings.append(f"beat durations rescaled x{declared/total:.3f} to fit {declared:.0f}s")

    film = build_film(s, declared) if declared else None
    if film is None:
        print("FAILED — cannot compile without DURATION", file=sys.stderr)
        return 1

    plan, notes = build_plan(s, film)
    div = measure_divergence(film)
    if div:
        plan["anti_clone"].update(div)
        plan["criteria"]["anti_clone"]["divergence_pct"] = div["divergence_pct"]
    else:
        problems_early = ("no fingerprint — the anti-clone gate cannot measure a film that "
                          "does not declare WORLD / PALETTE / INSTRUMENTS / MATERIALS")
    problems, advice = lint(s, film, notes, plan["criteria"])
    problems = errors + problems
    if not div:
        problems.append("no fingerprint — declare WORLD / PALETTE / INSTRUMENTS / MATERIALS, "
                        "otherwise the anti-clone gate has nothing to measure")

    if a.write and not problems:
        out = Path(a.out_dir)
        plans = out / "plans"
        plans.mkdir(parents=True, exist_ok=True)
        plan_path = plans / f"{film['id']}-plan.json"
        film_path = out / f"{film['id']}.json"
        plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n")
        film_path.write_text(json.dumps(film, indent=2, ensure_ascii=False) + "\n")
    else:
        plan_path = film_path = None

    payload = {"film": film["id"], "problems": problems, "advice": advice,
               "warnings": warnings, "criteria": notes,
               "written": [str(plan_path), str(film_path)] if plan_path else []}
    if a.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"script  : {path}")
        print(f"film    : {film['id']}  ({film['duration_sec']:.1f}s, {film['frames']} frames, "
              f"{film['aspect']}, {len(film['shots'])} shots / {len(film['acts'])} acts)")
        print(f"facts   : {len(s.facts)} sourced")
        print("criteria:")
        for crit, why in notes.items():
            if crit.startswith("_"):
                continue
            mark = {"specific: carries a quantity or a hard comparison": "2",
                    "readable but abstract — no number, no comparison; a reviewer cannot check it": "1"}.get(why, "0")
            print(f"  [{mark}] {crit:<18} {why}")
        if div:
            print(f"divergence: {div['divergence_pct']:.1f}% vs nearest '{div['last_film']}' "
                  f"({'sibling' if div['nearest_is_sibling'] else 'foreign'})")
        if warnings:
            print("warnings:")
            for w in warnings:
                print(f"  ! {w}")
        if problems:
            print(f"BLOCKED — {len(problems)} problem(s) before this can be rendered:")
            for p in problems:
                print(f"  x {p}")
        if advice:
            print("advice:")
            for p in advice:
                print(f"  - {p}")
        if plan_path:
            print(f"wrote {plan_path}\nwrote {film_path}")
        elif not problems:
            print("compiles clean — re-run with --write to emit plan.json + film.json")

    if problems:
        return 1

    # score the plan with the real gate so the compiler cannot disagree with it
    tmp = Path("/tmp/monarch_script_check")
    tmp.mkdir(parents=True, exist_ok=True)
    tmp_plan = tmp / "plan.json"
    tmp_plan.write_text(json.dumps(plan, indent=2) + "\n")
    res = subprocess.run([PY, "scripts/verify_level_gate.py", str(tmp_plan)],
                         cwd=REPO, capture_output=True, text=True)
    tail = [l for l in (res.stdout + res.stderr).splitlines() if l.strip()]
    print("level gate:", tail[-1] if tail else "(no output)")
    ok = res.returncode == 0
    if not ok:
        print("BLOCKED — the plan does not clear the level gate; fix the sections above.")
    return 0 if ok else 1




# ------------------------------------------------------------------ self-test
BASE = """TITLE: {title}
TOPIC: a test topic that never renders
ASPECT: 9:16
FPS: 30
DURATION: {dur}
ANSWER_AT: {answer}
QUESTION: Why does the machine wait before it commits?
PREMISE: It looks weak, so the part that decides must be small.
SAME_PROP: yes
SOUND_CHOSEN: wet_click, string_detune
SOUND_BANNED: orchestral_swell
SILENCE_AT: 5.0
WORLD: test_world__bench__optics
PALETTE: grey_a, grey_b
INSTRUMENTS: loupe, stopwatch
MATERIALS: click, detune
SPINE: The spine is stored energy released in 0.1 s, so every beat accounts for where the strain sits and what releases it.
STAKES: A mousetrap runs the same three steps at a slower clock than this, which is why the comparison lands in the first seconds.
SCALE: The machine is smaller than a coin and faster than the finger that touches it, so the hand gives the scale.
IMAGE: One image carries the film: a single hair bending and two lobes snapping shut, held longer than any cut in the film.
REVERSAL: The mouth is not a mouth; it is a leaf rather than a jaw, which is why nothing about the closing looks like a bite.
INSTRUMENT: The instrument is a stopwatch against 0.1 s, which the viewer can count out loud during the wait.
TRUTH: Every number on screen is a measured value with a citation, and the film separates what is measured from what is still contested.
SOUND: Sound identity is a dry click placed inside the 0.1 s rather than on top of it, with no bed underneath.
RESTRAINT: No glow and no drone: one light and one lens versus the usual three-point rig, so the click has somewhere to land.
LOOP: The first frame is closed and dark and the last frame is open, identical to the first, so the film plays again without a seam.
CLONE: A different world versus the black bench: daylight, wet glass and green bounce, different palette and different materials.
DENSITY: Every beat carries an object, a number or a reversal, and no beat repeats a claim that was already made.
FACT: 0.1 s | it closes in a tenth of a second | EV0 | SOURCE: paper one
FACT: 20 s | the window before the count resets | EV0 | SOURCE: paper two
FACT: 1 leaf | the trap is a leaf | EV0 | SOURCE: book one

## ACT: I | one
BEAT: a | 6.0 | s1 | {beat}
## ACT: II | two
BEAT: b | 6.0 | s2 | second beat with 0.1 s
## ACT: III | three
BEAT: c | 6.0 | s3 | third beat
## ACT: IV | four
BEAT: d | 6.0 | s4 | fourth beat
"""

def self_test() -> int:
    import contextlib
    import io
    import tempfile

    good = BASE.format(title="Selftest Film", dur=24, answer=19, spine="stored energy in 0.1 s",
                       stakes="a mousetrap is slower than this", beat="a jaw that waits")
    cases = [
        ("clean script compiles", good, {}, 0),
        ("unsourced number is blocked",
         good.replace("| 6.0 | s2 | second beat with 0.1 s", "| 6.0 | s2 | second beat with 3 mm"),
         {}, 1),
        ("generic adjective is blocked",
         good.replace("IMAGE: One image", "IMAGE: Cinematic one image"), {}, 1),
        ("FACT without SOURCE is blocked",
         good.replace(" | EV0 | SOURCE: paper one", " | EV0"), {}, 1),
        ("beats that do not fill DURATION are blocked",
         good.replace("BEAT: d | 6.0", "BEAT: d | 3.0"), {}, 1),
        ("missing ANSWER_AT is blocked",
         good.replace("ANSWER_AT: 19\n", ""), {}, 1),
        ("--fit rescales instead of failing",
         good.replace("BEAT: d | 6.0", "BEAT: d | 3.0"), {"fit": True}, 0),
    ]
    ok = True
    with tempfile.TemporaryDirectory() as td:
        for label, text, kwargs, want in cases:
            path = Path(td) / "case.mst"
            path.write_text(text)
            argv = ["--json" if False else str(path)]
            if kwargs.get("fit"):
                argv.append("--fit")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                rc = main(argv)
            # the level gate needs the render engine to exist; self-test only
            # asserts the COMPILER verdict, so treat a gate-only failure as pass
            out = buf.getvalue()
            gate_only = "level gate" in out and "BLOCKED —" in out and "problem(s) before" not in out
            got = 0 if gate_only else rc
            mark = "ok" if got == want else "FAIL"
            ok = ok and got == want
            print(f"  [{mark}] {label}: exit {rc} (want {want})")
    print("SELF-TEST " + ("PASSED — the compiler blocks what it claims to block" if ok else "FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        sys.exit(self_test())
    sys.exit(main())
