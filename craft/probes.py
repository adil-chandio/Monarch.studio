#!/usr/bin/env python3
"""Probe library — the part that decides whether a shot did what its card promised.

A probe is a small program that reads a *measurement* and returns pass / fail / skip.
Nothing here looks at a picture and has an opinion. Three evidence classes:

  engine  the value comes from the camera path the renderer actually executed
          (CameraBench: we generate the motion, so we know it exactly — no SfM guess)
  pixels  the value is measured from decoded frames of the delivered file
  audio   the value is measured from the decoded mono soundtrack
  trace   the value was sampled from the live scene during render (FrontierVideo) —
          absent on a film that was rendered before this tool existed, and then the
          probe is SKIP, never PASS

That last rule is the point. A probe with no measurement is not a green light; it is
an unknown, and unknowns are printed with the failures so nobody can pretend.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np

PASS, FAIL, SKIP = "pass", "fail", "skip"


@dataclass
class Result:
    probe_id: str
    kind: str
    status: str
    measured: Any = None
    requirement: str = ""
    source: str = ""
    note: str = ""
    shot: str = ""

    @property
    def ok(self) -> bool:
        return self.status == PASS


@dataclass
class Ctx:
    """Everything a probe may read. Missing entries make probes skip, not pass."""
    card: dict = field(default_factory=dict)
    trace: dict[int, dict[str, float]] | None = None       # frame -> "Object.channel" -> v
    gray: dict[int, np.ndarray] = field(default_factory=dict)   # frame -> 2-D float 0..1
    gray_blur: dict[int, np.ndarray] = field(default_factory=dict)  # grain-killed luma
    rgb: dict[int, np.ndarray] = field(default_factory=dict)    # frame -> HxWx3 0..1
    audio: np.ndarray | None = None
    sr: int = 48000
    coverage: dict[int, float] | None = None
    evidence_text: dict[int, str] | None = None


# ----------------------------------------------------------------- measurement


def _gray_at(ctx: Ctx, frame: int) -> np.ndarray | None:
    return ctx.gray.get(frame)


def _blur_at(ctx: Ctx, frame: int) -> np.ndarray | None:
    v = ctx.gray_blur.get(frame)
    return ctx.gray.get(frame) if v is None else v


def frame_delta(ctx: Ctx, a: int, b: int) -> float | None:
    ga, gb = _gray_at(ctx, a), _gray_at(ctx, b)
    if ga is None or gb is None or ga.shape != gb.shape:
        return None
    return float(np.mean(np.abs(ga - gb)))


def motion_stats(ctx: Ctx, a: int, b: int, gap: int = 8) -> dict | None:
    """Endpoint change, one-frame change and their ratio — on grain-killed luma.

    Calibration (benchmarks/calibration, docs/PROBE_CALIBRATION.md) showed why the
    naive mean-abs delta cannot carry this probe: film grain produces the *same*
    delta at every time gap (0.696 -> 0.696 between 1 frame and 8 frames apart),
    while a real move grows with the gap (a 6 % push: 0.78 -> 1.81, a 80 px pan:
    0.45 -> 2.76). So a still-with-grain scores higher than a slow push on the naive
    metric. Ratio = delta(gap) / delta(gap 1) tells them apart without a magic number.
    """
    frames = [f for f in range(a, b + 1) if _blur_at(ctx, f) is not None]
    if len(frames) < gap + 2:
        return None
    arr = np.stack([_blur_at(ctx, f) for f in frames])
    g1 = float(np.mean(np.abs(np.diff(arr, axis=0))))
    g8 = float(np.mean(np.abs(arr[gap:] - arr[:-gap])))
    end = float(np.mean(np.abs(arr[-1] - arr[0])))
    return {"g1": g1, "g_gap": g8, "endpoint": end,
            "ratio": (g8 / g1) if g1 > 1e-9 else 0.0, "n": len(frames), "gap": gap}


def mean_saturation(ctx: Ctx, frame: int) -> float | None:
    im = ctx.rgb.get(frame)
    if im is None:
        return None
    mx, mn = im.max(axis=2), im.min(axis=2)
    sat = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0.0)
    return float(np.mean(sat))


def luma_std(ctx: Ctx, frame: int) -> float | None:
    g = _gray_at(ctx, frame)
    return None if g is None else float(np.std(g))


def window_rms_db(ctx: Ctx, a: int, b: int) -> float | None:
    if ctx.audio is None:
        return None
    sr = ctx.sr
    i0, i1 = max(0, int(a / 24 * sr)), min(len(ctx.audio), int((b + 1) / 24 * sr))
    if i1 <= i0:
        return None
    seg = ctx.audio[i0:i1]
    rms = float(np.sqrt(np.mean(np.square(seg))))
    return 20 * math.log10(max(rms, 1e-9))


def trace_series(ctx: Ctx, target: str, channel: str, a: int, b: int) -> list[float] | None:
    if ctx.trace is None:
        return None
    key = f"{target}.{channel}"
    vals = [ctx.trace[f][key] for f in range(a, b + 1) if f in ctx.trace and key in ctx.trace[f]]
    return vals or None


# --------------------------------------------------------------------- probes


def p_state_reached(ctx: Ctx, p: dict, a: int, b: int) -> Result:
    """Did the object get where the card said it would, in the direction it said?"""
    pid, kind = p["id"], p["type"]
    target, channel = p.get("target", ""), p.get("channel", "")
    series = trace_series(ctx, target, channel, card_start(ctx), b)
    if series is None:
        sc = ctx.card.get("state_change") or {}
        return Result(pid, kind, SKIP, None,
                      f"{target}.{channel} reaches its value", "trace",
                      "no scene trace for this render — declared on the card as "
                      f"{sc.get('from')} -> {sc.get('to')}, never measured")
    # the excursion, not the endpoint: a part that rises and settles has still risen,
    # and the card promises the state is *reached*, not that it stays there
    v0 = series[0]
    peak = max(series, key=lambda v: abs(v - v0))
    delta = peak - v0
    want = p.get("direction")
    need = float(p.get("min", 0))
    wrong_way = (want == "up" and delta < 0) or (want == "down" and delta > 0)
    ok = abs(delta) >= need and not wrong_way
    note = (f"{target}.{channel} {v0:.3f} -> {peak:.3f} (ends {series[-1]:.3f})")
    if wrong_way:
        note += f" — moved {('up' if delta > 0 else 'down')}, the card asked for {want}"
    return Result(pid, kind, PASS if ok else FAIL, round(delta, 4),
                  f"{('|d|' if not want else want)} >= {need} over the shot", "trace", note)


def p_emission_curve(ctx: Ctx, p: dict, a: int, b: int) -> Result:
    pid, kind = p["id"], p["type"]
    series = trace_series(ctx, p.get("target", ""), "emission", card_start(ctx), b)
    if series is None:
        return Result(pid, kind, SKIP, None, f"emission peaks >= {p.get('min')}", "trace",
                      "no scene trace — the emission curve was never sampled")
    peak = max(series)
    pre_ok = True
    note = ""
    if p.get("pre_max") is not None and p.get("before"):
        lo, hi = p["before"]
        pre = trace_series(ctx, p.get("target", ""), "emission", lo, hi) or []
        if pre:
            pre_peak = max(pre)
            pre_ok = pre_peak <= float(p["pre_max"])
            note = f"pre-window peak {pre_peak:.2f} (<= {p['pre_max']})"
    ok = peak >= float(p.get("min", 0)) and pre_ok
    return Result(pid, kind, PASS if ok else FAIL, round(peak, 3),
                  f"peak >= {p.get('min')}", "trace", note or "sampled during render")


def p_camera_distance(ctx: Ctx, p: dict, a: int, b: int) -> Result:
    cam = ctx.card.get("camera") or {}
    r0 = (cam.get("from") or {}).get("radius")
    r1 = (cam.get("to") or {}).get("radius")
    if r0 is None or r1 is None:
        return Result(p["id"], p["type"], SKIP, None, "radius travelled", "", "card has no poses")
    d = abs(float(r1) - float(r0))
    ok = d >= float(p.get("min", 0))
    return Result(p["id"], p["type"], PASS if ok else FAIL, round(d, 3),
                  f">= {p.get('min')} units", "engine",
                  f"radius {r0} -> {r1} (the path the renderer executed)")


def p_camera_arc(ctx: Ctx, p: dict, a: int, b: int) -> Result:
    cam = ctx.card.get("camera") or {}
    az0 = (cam.get("from") or {}).get("az")
    az1 = (cam.get("to") or {}).get("az")
    el0 = (cam.get("from") or {}).get("el", 0.0)
    el1 = (cam.get("to") or {}).get("el", 0.0)
    if az0 is None or az1 is None:
        return Result(p["id"], p["type"], SKIP, None, "degrees swept", "", "card has no poses")
    d_az = abs(float(az1) - float(az0))
    d_el = abs(float(el1) - float(el0))
    swept = math.hypot(d_az, d_el)
    ok = swept >= float(p.get("min", 0))
    return Result(p["id"], p["type"], PASS if ok else FAIL, round(swept, 2),
                  f">= {p.get('min')} deg", "engine",
                  f"az {az0}->{az1}, el {el0}->{el1}")


def p_lens_delta(ctx: Ctx, p: dict, a: int, b: int) -> Result:
    cam = ctx.card.get("camera") or {}
    l0 = (cam.get("from") or {}).get("lens")
    l1 = (cam.get("to") or {}).get("lens")
    if l0 is None or l1 is None:
        return Result(p["id"], p["type"], SKIP, None, "focal change", "", "card has no poses")
    d = abs(float(l1) - float(l0))
    ok = d >= float(p.get("min", 0))
    return Result(p["id"], p["type"], PASS if ok else FAIL, round(d, 2),
                  f">= {p.get('min')} mm", "engine", f"{l0} -> {l1} mm")


def p_frame_delta(ctx: Ctx, p: dict, a: int, b: int) -> Result:
    """Is this a shot, or a still with a drift? Measured, grain-proof."""
    gap = int(p.get("gap", 8))
    st = motion_stats(ctx, a, b, gap)
    if st is None:
        d = frame_delta(ctx, a, b)
        if d is None:
            return Result(p["id"], p["type"], SKIP, None, f">= {p.get('min')}", "pixels",
                          f"frame {a} or {b} not decoded")
        ok = d >= float(p.get("min", 0.01))
        return Result(p["id"], p["type"], PASS if ok else FAIL, round(d, 4),
                      f">= {p.get('min')} endpoint delta", "pixels",
                      f"window too short for the gap test; frames {a} vs {b}")
    need_end = float(p.get("min", 0.008))
    need_ratio = float(p.get("ratio_min", 1.6))
    ok = st["endpoint"] >= need_end and st["ratio"] >= need_ratio
    why = []
    if st["endpoint"] < need_end:
        why.append(f"endpoint {st['endpoint']:.4f} < {need_end} (barely moves)")
    if st["ratio"] < need_ratio:
        why.append(f"gap ratio {st['ratio']:.2f} < {need_ratio} (change does not grow with time — grain, not motion)")
    return Result(p["id"], p["type"], PASS if ok else FAIL, round(st["endpoint"], 4),
                  f"endpoint >= {need_end} and gap ratio >= {need_ratio}", "pixels",
                  "; ".join(why) or f"endpoint {st['endpoint']:.4f}, ratio {st['ratio']:.2f}")


def p_colour_key(ctx: Ctx, p: dict, a: int, b: int) -> Result:
    vals = [mean_saturation(ctx, f) for f in range(a, b + 1)]
    vals = [v for v in vals if v is not None]
    if not vals:
        return Result(p["id"], p["type"], SKIP, None, f">= {p.get('min_sat')}", "pixels",
                      "no decoded frames in window")
    s = float(np.mean(vals))
    ok = s >= float(p.get("min_sat", 0.1))
    return Result(p["id"], p["type"], PASS if ok else FAIL, round(s, 3),
                  f">= {p.get('min_sat')} mean saturation", "pixels",
                  f"{p.get('target')} over {len(vals)} frames")


def p_sound_hole(ctx: Ctx, p: dict, a: int, b: int) -> Result:
    db = window_rms_db(ctx, a, b)
    if db is None:
        return Result(p["id"], p["type"], SKIP, None, f"<= {p.get('min_db')} dBFS", "audio",
                      "no decoded audio")
    ok = db <= float(p.get("min_db", -20))
    return Result(p["id"], p["type"], PASS if ok else FAIL, round(db, 2),
                  f"<= {p.get('min_db')} dBFS (a hole, not a dip)", "audio", f"frames {a}-{b}")


def p_rms_drop(ctx: Ctx, p: dict, a: int, b: int) -> Result:
    pre = window_rms_db(ctx, max(0, a - 8), max(0, a - 1))
    cur = window_rms_db(ctx, a, b)
    if pre is None or cur is None:
        return Result(p["id"], p["type"], SKIP, None, "level drop", "audio", "no decoded audio")
    drop = pre - cur
    ok = drop >= float(p.get("min_db", 6))
    return Result(p["id"], p["type"], PASS if ok else FAIL, round(drop, 2),
                  f">= {p.get('min_db')} dB drop", "audio", f"{pre:.1f} -> {cur:.1f} dBFS")


def p_subject_coverage(ctx: Ctx, p: dict, a: int, b: int) -> Result:
    if not ctx.coverage:
        return Result(p["id"], p["type"], SKIP, None,
                      f"{p.get('min')}..{p.get('max')} of frame", "trace",
                      "no coverage trace — the subject was never measured against the frame")
    vals = [ctx.coverage[f] for f in range(a, b + 1) if f in ctx.coverage]
    if not vals:
        return Result(p["id"], p["type"], SKIP, None, "coverage", "trace", "no samples in window")
    c = float(np.mean(vals))
    ok = float(p.get("min", 0)) <= c <= float(p.get("max", 1))
    return Result(p["id"], p["type"], PASS if ok else FAIL, round(c, 4),
                  f"{p.get('min')}..{p.get('max')}", "trace", p.get("target", ""))


def p_always_skip(ctx: Ctx, p: dict, a: int, b: int) -> Result:
    return Result(p["id"], p["type"], SKIP, None, p.get("note", "needs data this pass does not have"),
                  "", "probe type has no measurement source in this pass")


DISPATCH: dict[str, Callable[[Ctx, dict, int, int], Result]] = {
    "state_reached": p_state_reached,
    "emission_curve": p_emission_curve,
    "camera_distance": p_camera_distance,
    "camera_arc": p_camera_arc,
    "lens_delta": p_lens_delta,
    "frame_delta": p_frame_delta,
    "colour_key": p_colour_key,
    "sound_hole": p_sound_hole,
    "rms_drop": p_rms_drop,
    "subject_coverage": p_subject_coverage,
    "silhouette_read": p_always_skip,
    "focus_plane_hits": p_always_skip,
    "continuity": p_always_skip,
    "evidence_visible": p_always_skip,
}


# ------------------------------------------------------------------- helpers


def card_start(ctx: Ctx) -> int:
    fr = ctx.card.get("frames") or [0, 0]
    return int(fr[0])


def window(ctx: Ctx, p: dict) -> tuple[int, int]:
    w = p.get("within") or p.get("at")
    if w:
        return int(w[0]), int(w[1])
    fr = ctx.card.get("frames") or [0, 0]
    return int(fr[0]), int(fr[1])


def evaluate(card: dict, ctx: Ctx | None = None) -> list[Result]:
    ctx = ctx or Ctx()
    ctx.card = card
    out = []
    for p in card.get("probes") or []:
        a, b = window(ctx, p)
        fn = DISPATCH.get(p.get("type"))
        r = fn(ctx, p, a, b) if fn else Result(p.get("id", "?"), str(p.get("type")), SKIP,
                                               None, "unknown probe type", "", "not implemented")
        r.shot = card.get("id", "")
        out.append(r)
    return out


def summarise(results: list[Result]) -> dict:
    n = len(results)
    passed = sum(r.status == PASS for r in results)
    failed = sum(r.status == FAIL for r in results)
    skipped = sum(r.status == SKIP for r in results)
    by_source: dict[str, dict[str, int]] = {}
    for r in results:
        d = by_source.setdefault(r.source or "?", {PASS: 0, FAIL: 0, SKIP: 0})
        d[r.status] += 1
    return {"total": n, "pass": passed, "fail": failed, "skip": skipped,
            "verified": passed + failed,
            "verified_share": round((passed + failed) / n, 3) if n else 0.0,
            "by_source": by_source}
