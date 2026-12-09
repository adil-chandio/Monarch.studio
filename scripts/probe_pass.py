#!/usr/bin/env python3
"""Stage-1 probe pass — run every card's probes against a delivered file, cheaply.

    .venv/bin/python3 scripts/probe_pass.py \
        --cards films/cards/wet-leaf/cards.json \
        --video media_tmp/wet-leaf-90s.mp4 \
        --report films/cards/wet-leaf/probe-report.json

Decodes the file once at 160x90 plus a mono 48 kHz track, then answers every probe it
can measure. This is the pass that runs *before* look-dev: minutes, not hours.

Exit 0 only if no probe failed AND at least half the probes were actually verified.
Exit 1 if anything failed. Exit 2 if the pass could not verify enough to mean anything.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from craft import probes as P  # noqa: E402

try:
    import imageio_ffmpeg
    FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:                                    # pragma: no cover
    FFMPEG = "ffmpeg"

W, H, FPS = 160, 90, 24


def decode_rgb(video: Path) -> np.ndarray:
    cmd = [FFMPEG, "-v", "error", "-i", str(video), "-vf", f"scale={W}:{H}",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = len(raw) // (W * H * 3)
    return np.frombuffer(raw[:n * W * H * 3], dtype=np.uint8).reshape(n, H, W, 3)


def decode_audio(video: Path, sr: int = 48000) -> np.ndarray:
    cmd = [FFMPEG, "-v", "error", "-i", str(video), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


BLUR = 3          # px at 160x90 — kills grain, keeps structure (see docs/PROBE_CALIBRATION.md)


def build_ctx(rgb: np.ndarray, audio: np.ndarray, trace: dict | None) -> P.Ctx:
    gray, blur = {}, {}
    for i in range(len(rgb)):
        g8 = rgb[i].mean(axis=2).astype(np.uint8)
        gray[i] = g8.astype(np.float32) / 255.0
        blur[i] = (np.asarray(Image.fromarray(g8).filter(ImageFilter.GaussianBlur(BLUR)),
                              dtype=np.float32) / 255.0)
    rgbn = {i: rgb[i].astype(np.float32) / 255.0 for i in range(len(rgb))}
    return P.Ctx(gray=gray, gray_blur=blur, rgb=rgbn, audio=audio, sr=48000,
                 trace=trace, coverage=None, card={})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cards", required=True)
    ap.add_argument("--video", default="")
    ap.add_argument("--trace", default="", help="optional frame->values trace from a render")
    ap.add_argument("--report", default="")
    ap.add_argument("--shot", default="", help="only this card id")
    ap.add_argument("--trace-only", action="store_true",
                    help="judge only what the scene trace can answer (no video decode)")
    a = ap.parse_args()

    bundle = json.loads(Path(a.cards).read_text())
    cards = bundle["cards"] if isinstance(bundle, dict) else bundle
    if a.shot:
        cards = [c for c in cards if c["id"] == a.shot]

    trace_kinds = {"state_reached", "emission_curve", "subject_coverage"}
    if a.trace_only:
        for card in cards:
            card["probes"] = [p for p in card.get("probes", []) if p.get("type") in trace_kinds]
        cards = [c for c in cards if c["probes"]]

    video = Path(a.video) if a.video else None
    if video and video.exists():
        rgb, audio = decode_rgb(video), decode_audio(video)
    else:
        rgb, audio = np.zeros((0, H, W, 3), np.uint8), np.zeros(0, np.float32)
    trace = None
    if a.trace:
        raw = json.loads(Path(a.trace).read_text())
        raw = raw.get("store", raw)                  # trace_engine.py wraps it with a report
        trace = {int(k): v for k, v in raw.items()}
    ctx = build_ctx(rgb, audio, trace)

    results: list[P.Result] = []
    for card in cards:
        results.extend(P.evaluate(card, ctx))

    s = P.summarise(results)
    print("=" * 96)
    where = f"{video.name}, {len(rgb)} frames decoded at {W}x{H}" if video else "scene trace only"
    print(f"PROBE PASS  |  {where}")
    print("=" * 96)
    print(f"{'shot':5} {'probe':26} {'type':16} {'status':5} {'measured':>10}  requirement")
    print("-" * 96)
    for r in results:
        if r.status == P.SKIP:
            continue
        flag = "PASS" if r.status == P.PASS else "FAIL"
        meas = "-" if r.measured is None else f"{r.measured}"
        print(f"{r.shot:5} {r.probe_id:26} {r.kind:16} {flag:5} {meas:>10}  {r.requirement}")
    if s["skip"]:
        print("-" * 96)
        print(f"{s['skip']} probes skipped (no measurement — not counted as green):")
        seen = {}
        for r in results:
            if r.status == P.SKIP:
                seen.setdefault(r.note, []).append(r.shot)
        for note, shots in list(seen.items())[:8]:
            print(f"   {len(shots):2}x {note[:88]}")
    print("-" * 96)
    print(f"total {s['total']}  |  pass {s['pass']}  |  fail {s['fail']}  |  skip {s['skip']}  "
          f"|  verified {s['verified']} ({s['verified_share']*100:.1f} %)")
    for src, d in sorted(s["by_source"].items()):
        print(f"   {src:8} pass {d['pass']:3}  fail {d['fail']:3}  skip {d['skip']:3}")

    failed_shots = sorted({r.shot for r in results if r.status == P.FAIL})
    print("-" * 96)
    if failed_shots:
        print(f"FAILING SHOTS ({len(failed_shots)}/{len(cards)}): " + ", ".join(failed_shots))
    print("=" * 96)

    report = {"video": str(video) if video else "", "frames": int(len(rgb)), "summary": s,
              "results": [r.__dict__ for r in results]}
    if a.report:
        p = Path(a.report)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(report, indent=2) + "\n")
        print(f"report -> {p}")

    if s["fail"]:
        print("VERDICT: the film does not meet its own cards. Fix the shots, not the cards.")
        return 1
    if s["verified_share"] < 0.5:
        print("VERDICT: too little was measured to certify anything.")
        return 2
    print("VERDICT: every measurable claim on the cards holds.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
