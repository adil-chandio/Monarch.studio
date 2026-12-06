"""
Monarch Studio — Series Engine (V18 P5)
=======================================
A season is N films that *belong together* without any two of them being the same
film. That is a harder constraint than either the level gate (one film is good)
or the anti-clone gate (two films differ): a season forces the two to hold at
once.

`season.json` declares:

  series.identity   — the glue (world, palette, instruments, sound materials, motif)
  escalation.axis   — the one measurable thing that must grow every episode
  episodes[]        — per-episode one_image, stakes, motif, rhythm, cost of scale

The gate proves five things that a human reviewer would otherwise trust by feel:

  1. IDENTITY KEPT      every realised film shares the series world and palette.
  2. ESCALATION REAL    stakes grow by >= `min_step` orders of magnitude every
                        episode — and every step carries a NEW cost (escalation
                        is never free; if the cost repeats, the escalation is fake).
  3. NO REPEATED FILM   episode one_images are pairwise distinct (token overlap).
  4. MOTIF MUTATES      the motif changes every episode BUT returns in the finale
                        (a season with no callback is a playlist, not a series).
  5. SIBLINGS DIVERGE   consecutive episodes diverge on fingerprint; they share
                        the world, so the bar is lower than a foreign film's 65%.

Usage
-----
  from sdk.monarch_blender_v16.series import load_season, validate_season
  report = validate_season(load_season("films/season.json"))
  report.ok, report.errors

CLI: scripts/verify_series_gate.py
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO = Path(__file__).resolve().parents[2]

MIN_EPISODES = 3
MIN_ONE_IMAGE_CHARS = 40
MAX_ONE_IMAGE_OVERLAP = 0.45      # two episodes must not be the same image
MIN_MOTIF_GAP = 0.40              # consecutive motifs must actually move
MIN_CALLBACK_OVERLAP = 0.30       # finale must rhyme with episode 1
MIN_SIBLING_DIVERGENCE = 0.25     # same-world siblings; foreign films need 0.65
MIN_SHARED_PALETTE = 2
MIN_SHARED_SOUND = 1
RUNTIME_BUCKET_SEC = 6.0

_STOP = {"the", "a", "an", "of", "as", "is", "in", "on", "to", "and", "that",
         "with", "its", "it", "at", "by", "for", "from", "into", "than", "now"}


# ---------------------------------------------------------------- text helpers
def tokens(text: str) -> set:
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if w not in _STOP}


def overlap(a: str, b: str) -> float:
    """Jaccard overlap, 0 = nothing in common, 1 = identical wording."""
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


# ------------------------------------------------------------------- data types
@dataclass
class Episode:
    n: int
    id: str
    title: str
    one_image: str
    motif: str
    cost: str
    runtime_sec: float
    stakes: float                  # log10 of the escalation axis
    film: str | None = None
    rhythm: Dict[str, Any] = field(default_factory=dict)
    realised: bool = False
    raw: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Season:
    id: str
    title: str
    logline: str
    identity: Dict[str, Any]
    axis: Dict[str, Any]
    episodes: List[Episode]
    budget_sec: float | None = None
    raw: Dict[str, Any] = field(default_factory=dict)
    path: str = ""


def load_season(path) -> Season:
    path = Path(path)
    if not path.is_absolute():
        path = (REPO / path) if (REPO / path).exists() else path
    data = json.loads(path.read_text())
    series = data.get("series") or {}
    esc = data.get("escalation") or {}
    eps = []
    for i, e in enumerate(data.get("episodes") or []):
        film = e.get("film")
        film_exists = bool(film) and (REPO / film).exists()
        eps.append(Episode(
            n=int(e.get("n", i + 1)),
            id=e.get("id") or f"ep{i + 1}",
            title=e.get("title") or "",
            one_image=e.get("one_image") or "",
            motif=e.get("motif") or "",
            cost=(e.get("stakes") or {}).get("new_cost") or "",
            runtime_sec=float(e.get("runtime_sec") or 0.0),
            stakes=float((e.get("stakes") or {}).get(esc.get("name") or "scale", 0.0)),
            film=film,
            rhythm=e.get("rhythm") or {},
            realised=bool(e.get("realised")) and film_exists,
            raw=e,
        ))
    return Season(
        id=series.get("id") or "",
        title=series.get("title") or "",
        logline=series.get("logline") or "",
        identity=series.get("identity") or {},
        axis=esc,
        episodes=eps,
        budget_sec=data.get("budget_sec"),
        raw=data,
        path=str(path),
    )


# --------------------------------------------------------------- fingerprinting
def _anti_clone_module():
    """Reuse the shipping fingerprint function — one definition, not two."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "monarch_verify_anti_clone", REPO / "scripts" / "verify_anti_clone.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def episode_fingerprint(season: Season, ep: Episode, _mod=None) -> dict:
    """Real fingerprint for a realised episode; a declared-spec fingerprint otherwise.

    A planned episode must still declare its rhythm, otherwise the season gate
    would be checking nothing. Missing rhythm is reported, not silently filled.
    """
    ident = season.identity
    try:
        base = {"world": ident.get("world", "unspecified"),
                "palette": sorted(ident.get("palette") or []),
                "instruments": sorted(ident.get("instruments") or []),
                "sound_materials": sorted(ident.get("sound_materials") or [])}
    except AttributeError:
        base = {"world": "unspecified", "palette": [], "instruments": [], "sound_materials": []}

    if ep.realised:
        mod = _mod or _anti_clone_module()
        film = json.loads((REPO / ep.film).read_text())
        fp = mod.fingerprint(film)
        fp["source"] = "film"
        return fp

    # Per-episode accents: a series shares its core palette and adds one colour
    # per episode. Sharing everything is a template, sharing nothing is not a series.
    def _plus(core, add):
        return sorted({*(core or []), *(ep.raw.get(add) or [])})

    r = ep.rhythm
    mean = float(r.get("mean_shot_s") or 0.0)
    sd = float(r.get("shot_sd_s") or 0.0)
    return {
        "id": ep.id,
        "aspect": r.get("aspect", ident.get("aspect", "9:16")),
        "mean_shot_s": round(mean, 3),
        "median_shot_s": round(mean, 3),
        "shot_sd_s": round(sd, 3),
        "cuts_per_min": round(60.0 / mean, 1) if mean else 0,
        "mean_shutter": float(r.get("mean_shutter") or 0.2),
        "spp_mode": int(r.get("spp", 2)),
        "cards_per_word": float(r.get("cards_per_word") or 0.0),
        "vo_lines": int(r.get("vo_lines") or 0),
        "loops": True,
        "world": base["world"],
        "palette": _plus(base["palette"], "palette_add"),
        "instruments": _plus(base["instruments"], "instruments_add"),
        "sound_materials": _plus(base["sound_materials"], "sound_add"),
        "source": "spec",
    }


# ------------------------------------------------------------------- validation
@dataclass
class Report:
    ok: bool
    errors: List[str]
    warnings: List[str]
    checks: Dict[str, Any]

    def as_dict(self) -> dict:
        return {"ok": self.ok, "errors": self.errors, "warnings": self.warnings,
                "checks": self.checks}


def validate_season(season: Season, mod=None) -> Report:
    E: List[str] = []
    W: List[str] = []
    C: Dict[str, Any] = {}

    # ---- 0. shape
    if not season.id:
        E.append("series.id missing")
    if not season.title:
        E.append("series.title missing")
    if len(season.logline) < 40:
        E.append(f"series.logline too short ({len(season.logline)} chars, need >= 40)")
    if len(season.episodes) < MIN_EPISODES:
        E.append(f"season has {len(season.episodes)} episodes, need >= {MIN_EPISODES}")
    names = season.axis.get("name")
    if not names:
        E.append("escalation.name missing — a season must declare what grows")
    if float(season.axis.get("min_step") or 0) <= 0:
        E.append("escalation.min_step must be > 0")
    for key in ("world", "palette", "instruments", "sound_materials"):
        if not season.identity.get(key):
            E.append(f"identity.{key} missing — the series has no glue")

    eps = sorted(season.episodes, key=lambda e: e.n)
    C["episodes"] = len(eps)

    # ---- 1. identity kept (realised films must live in the series world)
    ident_rows = []
    for ep in eps:
        if not ep.realised:
            ident_rows.append({"episode": ep.n, "id": ep.id, "realised": False})
            continue
        fp = episode_fingerprint(season, ep, mod)
        shared_pal = len(set(fp["palette"]) & set(season.identity.get("palette") or []))
        shared_snd = len(set(fp["sound_materials"]) & set(season.identity.get("sound_materials") or []))
        row = {"episode": ep.n, "id": ep.id, "realised": True, "world": fp["world"],
               "shared_palette": shared_pal, "shared_sound": shared_snd}
        ident_rows.append(row)
        if fp["world"] != season.identity.get("world"):
            E.append(f"ep{ep.n} world '{fp['world']}' != series world "
                     f"'{season.identity.get('world')}' — that is a different series")
        if shared_pal < MIN_SHARED_PALETTE:
            E.append(f"ep{ep.n} shares only {shared_pal} palette entries with the series "
                     f"(need >= {MIN_SHARED_PALETTE})")
        if shared_snd < MIN_SHARED_SOUND:
            E.append(f"ep{ep.n} shares no sound material with the series — the ear won't "
                     f"recognise it as the same show")
    C["identity"] = ident_rows
    if not any(r.get("realised") for r in ident_rows):
        W.append("no episode points at a realised film yet — identity is declared, not proven")

    # ---- 2. escalation real, and never free
    esc_rows = []
    costs: Dict[str, int] = {}
    for prev, cur in zip(eps, eps[1:]):
        step = round(cur.stakes - prev.stakes, 3)
        ok = step >= float(season.axis.get("min_step") or 0)
        esc_rows.append({"from": prev.n, "to": cur.n, "step": step, "passed": ok})
        if not ok:
            E.append(f"ep{prev.n}->ep{cur.n} escalates {step} orders, need "
                     f">= {season.axis.get('min_step')} — the season stands still")
    for ep in eps:
        if len(ep.cost) < 25:
            E.append(f"ep{ep.n} stakes.new_cost missing/short ({len(ep.cost)} chars) — "
                     f"escalation without a price is a lie")
        costs.setdefault(re.sub(r"\W+", " ", ep.cost.lower())[:60], []).append(ep.n)
    for key, who in costs.items():
        if key and len(who) > 1:
            E.append(f"episodes {who} pay the same price — if scale costs nothing new, "
                     f"it isn't escalation")
    measured = [ep.n for ep in eps if (ep.raw.get("stakes") or {}).get("measured")]
    estimated = [ep.n for ep in eps if (ep.raw.get("stakes") or {}).get("estimated")]
    C["escalation"] = {"axis": names, "steps": esc_rows,
                       "range": round(eps[-1].stakes - eps[0].stakes, 3) if len(eps) > 1 else 0.0,
                       "measured_episodes": measured, "estimated_episodes": estimated}
    if estimated:
        W.append(f"episodes {estimated} carry ESTIMATED stakes — the escalation is arithmetic, "
                 f"not measurement; measured so far: {measured or 'none'}")

    # ---- 3. no repeated film
    dup_rows = []
    for i, a in enumerate(eps):
        for b in eps[i + 1:]:
            if len(a.one_image) < MIN_ONE_IMAGE_CHARS or len(b.one_image) < MIN_ONE_IMAGE_CHARS:
                E.append(f"ep{a.n}/ep{b.n} one_image too short — 'a cool bug' is not an image")
                continue
            ov = overlap(a.one_image, b.one_image)
            dup_rows.append({"a": a.n, "b": b.n, "overlap": round(ov, 3), "passed": ov <= MAX_ONE_IMAGE_OVERLAP})
            if ov > MAX_ONE_IMAGE_OVERLAP:
                E.append(f"ep{a.n} and ep{b.n} are the same image ({ov:.0%} word overlap, "
                         f"max {MAX_ONE_IMAGE_OVERLAP:.0%})")
    C["one_image_distinct"] = dup_rows

    # ---- 4. motif mutates, then returns
    motif_rows = []
    for prev, cur in zip(eps, eps[1:]):
        gap = 1.0 - overlap(prev.motif, cur.motif)
        motif_rows.append({"from": prev.n, "to": cur.n, "gap": round(gap, 3), "passed": gap >= MIN_MOTIF_GAP})
        if gap < MIN_MOTIF_GAP:
            E.append(f"ep{cur.n} motif did not move (gap {gap:.2f} < {MIN_MOTIF_GAP}) — "
                     f"the same visual idea twice is filler")
    if len(eps) > 1:
        cb = overlap(eps[0].motif, eps[-1].motif)
        if cb < MIN_CALLBACK_OVERLAP:
            E.append(f"finale motif does not call back to ep1 ({cb:.0%} overlap, need "
                     f">= {MIN_CALLBACK_OVERLAP:.0%}) — that's a playlist, not a season")
        C["motif"] = {"steps": motif_rows, "callback": round(cb, 3)}

    # ---- 5. siblings diverge on fingerprint
    fps = {ep.n: episode_fingerprint(season, ep, mod) for ep in eps}
    div_rows = []
    for prev, cur in zip(eps, eps[1:]):
        d = (mod or _anti_clone_module()).divergence(fps[prev.n], fps[cur.n])
        ok = d["divergence"] >= MIN_SIBLING_DIVERGENCE
        div_rows.append({"from": prev.n, "to": cur.n, **d, "passed": ok})
        if not ok:
            flat = [k for k, v in d["components"].items() if v < 0.15]
            E.append(f"ep{cur.n} is a re-skin of ep{prev.n} ({d['divergence']:.0%} < "
                     f"{MIN_SIBLING_DIVERGENCE:.0%}); flat: {flat}")
    C["sibling_divergence"] = div_rows

    # ---- 6. rhythm spread + budget
    buckets = {}
    for ep in eps:
        buckets.setdefault(round(ep.runtime_sec / RUNTIME_BUCKET_SEC), []).append(ep.n)
    C["runtime"] = {"per_episode": {ep.n: ep.runtime_sec for ep in eps},
                    "buckets": {str(k): v for k, v in buckets.items()}}
    for k, who in buckets.items():
        if len(who) > 1 and len(eps) > 2:
            W.append(f"episodes {who} share a runtime bucket (~{k * RUNTIME_BUCKET_SEC:.0f}s) — "
                     f"identical length is the first sign of a template")
    total = round(sum(ep.runtime_sec for ep in eps), 1)
    C["runtime"]["total_sec"] = total
    if season.budget_sec:
        drift = abs(total - season.budget_sec) / season.budget_sec
        C["runtime"]["budget_sec"] = season.budget_sec
        C["runtime"]["budget_drift"] = round(drift, 3)
        if drift > 0.10:
            E.append(f"season runtime {total}s drifts {drift:.0%} from budget "
                     f"{season.budget_sec}s (max 10%)")

    partial = [(ep.n, ep.raw.get("realised_sec"), ep.runtime_sec) for ep in eps
               if ep.realised and ep.raw.get("realised_sec")
               and ep.raw["realised_sec"] < ep.runtime_sec * 0.95]
    if partial:
        C["realisation"] = [{"episode": n, "shot_sec": shot, "planned_sec": planned}
                            for n, shot, planned in partial]
        for n, shot, planned in partial:
            W.append(f"ep{n} is a PILOT: {shot}s shot of {planned}s planned — "
                     f"divergence is measured on real shots, the rest is intent")

    for ep in eps:
        if not ep.realised and not ep.rhythm:
            W.append(f"ep{ep.n} has no rhythm spec yet — its divergence is declared, not measured")

    return Report(ok=not E, errors=E, warnings=W, checks=C)


def summarise(report: Report) -> str:
    lines = [f"season gate: {'PASSED' if report.ok else 'FAILED'}"]
    esc = report.checks.get("escalation") or {}
    if esc:
        lines.append(f"  escalation on '{esc['axis']}': {esc['range']} orders across the season")
    cb = (report.checks.get("motif") or {}).get("callback")
    if cb is not None:
        lines.append(f"  finale callback: {cb:.0%} rhyme with episode 1")
    for r in report.checks.get("sibling_divergence") or []:
        lines.append(f"  ep{r['from']}->ep{r['to']} divergence {r['divergence']:.0%} "
                     f"({'ok' if r['passed'] else 'TOO CLOSE'})")
    for e in report.errors:
        lines.append(f"  ERROR {e}")
    for w in report.warnings:
        lines.append(f"  warn  {w}")
    return "\n".join(lines)
