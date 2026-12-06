#!/usr/bin/env python3
"""
Delivery Automation (P4)
========================
One command turns a finished film into an upload kit:

  thumbnails/thumb_1..3.jpg   — highest-detail frames, spaced apart, never the same beat
  metadata.md                 — title, description, chapter list from act boundaries
  shorts.md                   — three 30–45 s cutdown specs with exact in/out times
  manifest.json               — sha256 of every artifact, including the master MP4

  .venv/bin/python3 scripts/make_deliverables.py \
      --film films/planthopper-gears-v17.json \
      --frames /tmp/v17_full_build/frames_1080p \
      --mp4 media/planthopper-gears-v17-ultra-full-film.mp4 \
      --out media/deliverables
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def frame_energy(path):
    from PIL import Image
    im = Image.open(path).convert("L")
    if max(im.size) > 640:
        im.thumbnail((640, 640))
    a = np.asarray(im, dtype=np.float32) / 255.0
    gy, gx = np.gradient(a)
    detail = float(np.hypot(gx, gy).mean())
    contrast = float(a.std())
    return detail * 0.7 + contrast * 0.3


def pick_thumbnails(frames, n=3, fps=30, min_gap_sec=8.0, step=15):
    files = sorted(p for p in Path(frames).iterdir() if p.suffix.lower() in {".jpg", ".png"})
    if not files:
        return []
    sampled = files[::step]
    scored = [(frame_energy(f), f) for f in sampled]
    scored.sort(key=lambda t: t[0], reverse=True)
    gap = int(min_gap_sec * fps)
    chosen, idxs = [], []
    for score, f in scored:
        i = int("".join(c for c in f.stem if c.isdigit()) or 0)
        if all(abs(i - j) >= gap for j in idxs):
            chosen.append((score, f, i))
            idxs.append(i)
        if len(chosen) == n:
            break
    return sorted(chosen, key=lambda t: t[2])


def act_times(film):
    fps = film.get("fps", 30)
    out = []
    shots = film.get("shots") or {}
    for act in film.get("acts") or []:
        starts = [shots[s]["start"] for s in act.get("shots", []) if s in shots]
        ends = [shots[s]["end"] for s in act.get("shots", []) if s in shots]
        if not starts:
            continue
        out.append({"id": act.get("id"), "title": act.get("title", ""),
                    "start_sec": round(min(starts) / fps, 2),
                    "end_sec": round((max(ends) + 1) / fps, 2)})
    return out


def mmss(t):
    return f"{int(t // 60):02d}:{int(round(t % 60)):02d}"


def short_windows(film, cap_sec=35.0):
    """One short per act after the first, capped by the FILM, never by the act end."""
    acts = act_times(film)
    dur = film.get("duration_sec", 0)
    rows = []
    for a in acts[1:]:
        start = max(a["start_sec"] + 2.0, 0.0)
        end = min(start + cap_sec, dur)
        rows.append({"act": a["id"], "title": a.get("title"), "start": round(start, 2),
                     "end": round(end, 2), "duration": round(end - start, 2)})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--film", required=True)
    ap.add_argument("--frames", required=True)
    ap.add_argument("--mp4", default=None)
    ap.add_argument("--out", default="media/deliverables")
    ap.add_argument("--thumbs", type=int, default=3)
    args = ap.parse_args()

    film = json.loads(Path(args.film).read_text())
    out = Path(args.out)
    (out / "thumbnails").mkdir(parents=True, exist_ok=True)

    arts = []

    # 1. thumbnails
    picks = pick_thumbnails(args.frames, n=args.thumbs, fps=film.get("fps", 30))
    thumb_rows = []
    for n, (score, f, idx) in enumerate(picks, 1):
        from PIL import Image
        dst = out / "thumbnails" / f"thumb_{n}.jpg"
        Image.open(f).convert("RGB").save(dst, quality=92)
        thumb_rows.append({"file": str(dst), "source_frame": idx,
                           "time": mmss(idx / film.get("fps", 30)), "score": round(score, 4)})
        arts.append(dst)

    # 1b. thumbnail provenance: which frame, which second, which act
    acts_for_thumbs = act_times(film)
    def _act(t):
        cur = acts_for_thumbs[0]["id"] if acts_for_thumbs else "?"
        for a in acts_for_thumbs:
            if t >= a["start_sec"]:
                cur = a["id"]
        return cur
    thumbs_json = [{"file": str(Path(t["file"])), "source_frame": t["source_frame"],
                    "time_sec": round(t["source_frame"] / film.get("fps", 30), 2),
                    "time": t["time"], "act": _act(t["source_frame"] / film.get("fps", 30)),
                    "score": t["score"]} for t in thumb_rows]
    tj = out / "thumbs.json"
    tj.write_text(json.dumps(thumbs_json, indent=2) + "\n")
    arts.append(tj)

    # 2. metadata
    acts = act_times(film)
    dur = film.get("duration_sec", 0)
    meta = [f"# {film.get('title') or film.get('id')}", "",
            f"- Duration: `{dur}s`  ·  `{film.get('frames')}` frames @ `{film.get('fps')} fps`"
            f"  ·  `{film.get('resolution')[0]}x{film.get('resolution')[1]}`",
            "", "## Description", "",
            "A macro documentary short. Every number in it is either measured or simulated — "
            "the launch physics come from a latch-spring integrator, the gears are real "
            "biology, and the sound is designed to never hurt.", "",
            "## Chapters", ""]
    for a in acts:
        meta.append(f"- `{mmss(a['start_sec'])}` — Act {a['id']}: {a['title']}")
    meta += ["", "## Thumbnail candidates", ""]
    for t in thumb_rows:
        meta.append(f"- `{Path(t['file']).name}` (frame {t['source_frame']}, {t['time']})")
    meta_path = out / "metadata.md"
    meta_path.write_text("\n".join(meta) + "\n")
    arts.append(meta_path)

    # 3. shorts specs: one 35 s window inside each of the three most recent acts
    shorts = ["# Shorts cutdown specs", ""]
    for w in short_windows(film):
        shorts.append(f"- Act {w['act']} — `{mmss(w['start'])}` → `{mmss(w['end'])}` "
                      f"({w['duration']}s): hook on the first frame, cut on the act's beat.")
    shorts += ["", "Rule: each short must open on motion and close inside 45 s; keep the "
                   "word-synced cards, drop nothing from the sound design."]
    shorts_path = out / "shorts.md"
    shorts_path.write_text("\n".join(shorts) + "\n")
    arts.append(shorts_path)

    # 4. manifest
    if args.mp4 and Path(args.mp4).exists():
        arts.append(Path(args.mp4))
    manifest = {"film": film.get("id"), "generated": True,
                "artifacts": [{"file": str(p), "sha256": sha256(p), "bytes": p.stat().st_size}
                              for p in arts]}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

    print(json.dumps({"out": str(out), "thumbnails": thumb_rows,
                      "chapters": len(acts), "artifacts": len(manifest["artifacts"])}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
