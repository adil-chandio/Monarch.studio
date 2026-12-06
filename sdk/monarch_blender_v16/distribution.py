"""
Monarch Studio — Distribution Package (V18.3 P7)
================================================
One command turns a finished film + its delivery kit into an **upload package** that is
already correct for each platform: titles inside the character limit, descriptions with
legal chapters, shorts windows inside the platform's duration, thumbnails at a defensible
size, checksums on everything.

Two halves, on purpose:

  build_package()  — writes `dist/<film-id>/` (per-platform metadata, shorts specs,
                     thumbnail copies, captions note, CHECKSUMS, README)
  compliance()     — re-reads what was built and fails on a real platform violation

Platform limits are data (`PLATFORMS`), so a limit change is a one-line diff, not a hunt
through prose. Numbers below are the published limits at the time of writing; where a
platform "recommends" rather than "requires", the row is a **warning**, not a failure —
because a gate that fails on advice teaches people to ignore it.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(__file__).resolve().parents[2]

PLATFORMS: Dict[str, Dict[str, Any]] = {
    "youtube_long": {
        "max_duration_sec": 43200, "min_duration_sec": 33,
        "aspects": ["16:9", "9:16"], "title_max": 100, "description_max": 5000,
        "tags_chars_max": 500, "needs_chapters": True,
        "thumb_recommended": [1280, 720], "thumb_max_mb": 2.0,
    },
    "youtube_shorts": {
        "max_duration_sec": 180, "min_duration_sec": 15,
        "aspects": ["9:16"], "title_max": 100, "description_max": 5000,
        "tags_chars_max": 500, "needs_chapters": False,
        "thumb_recommended": None, "thumb_max_mb": 2.0,
    },
    "instagram_reels": {
        "max_duration_sec": 90, "min_duration_sec": 5,
        "aspects": ["9:16"], "title_max": 125, "description_max": 2200,
        "caption_max": 2200, "hashtags_max": 30,
        "thumb_recommended": None, "thumb_max_mb": 8.0,
    },
    "tiktok": {
        "max_duration_sec": 600, "min_duration_sec": 5,
        "aspects": ["9:16"], "title_max": 100, "description_max": 2200,
        "caption_max": 2200, "hashtags_max": 30,
        "thumb_recommended": None, "thumb_max_mb": 8.0,
    },
}

CHAPTER_MIN_SEC = 10.0
MIN_CHAPTERS = 3


def _md():
    """Reuse the delivery kit's chapter/short math — one definition, not two."""
    spec = importlib.util.spec_from_file_location(
        "monarch_make_deliverables", REPO / "scripts" / "make_deliverables.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# --------------------------------------------------------------------- metadata
def build_metadata(film: dict) -> Dict[str, Any]:
    md = _md()
    acts = md.act_times(film)
    dur = float(film.get("duration_sec") or 0)
    title = (film.get("title") or film.get("id") or "").strip()
    chapters = [{"time": md.mmss(a["start_sec"]), "sec": float(a["start_sec"]),
                 "label": f"Act {a['id']}: {a.get('title') or ''}".strip()} for a in acts]
    description = "\n".join([
        film.get("logline") or film.get("description")
        or "A macro documentary short. Every number in it is measured or simulated.",
        "",
        "Chapters:",
        *[f"{c['time']} {c['label']}" for c in chapters],
        "",
        "Filmed and simulated in Blender 4.5 (Cycles, OIDN). Physics from a latch-spring "
        "integrator, not from keyframes.",
    ])
    tags = ["macro", "nature documentary", "biomechanics", "slow motion",
            "science short", "blender cycles", film.get("id", "")]
    return {
        "title": title, "duration_sec": dur,
        "aspect": film.get("aspect", "9:16"),
        "resolution": film.get("resolution"),
        "chapters": chapters,
        "description": description,
        "tags": [t for t in tags if t],
        "tag_chars": len(",".join(t for t in tags if t)),
        "shorts": md.short_windows(film),
        "has_captions": bool((film.get("audio") or {}).get("transcript")
                             or film.get("captions")),
    }


# ------------------------------------------------------------------- media probing
def media_info(mp4) -> Dict[str, Any]:
    """Actual duration/size of the master. The film.json value is a PLAN, this is the file.

    Without this, a 62 s declared film with a 12 s pilot master passes every platform
    duration check — which is exactly what happened before this function existed.
    """
    import re
    import subprocess
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    res = subprocess.run([ff, "-i", str(mp4)], capture_output=True, text=True)
    txt = res.stderr or ""
    dur = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", txt)
    vs = re.search(r"Video:.*?(\d{2,5})x(\d{2,5}).*?(\d+(?:\.\d+)?) fps", txt)
    seconds = (int(dur.group(1)) * 3600 + int(dur.group(2)) * 60 + float(dur.group(3))
               if dur else 0.0)
    return {"file": str(mp4), "duration_sec": round(seconds, 3),
            "width": int(vs.group(1)) if vs else None,
            "height": int(vs.group(2)) if vs else None,
            "fps": float(vs.group(3)) if vs else None,
            "has_audio": "Audio:" in txt}


# ------------------------------------------------------------------ compliance
def compliance(meta: Dict[str, Any], platform: str, *, mp4_seconds=None,
               thumb=None) -> Dict[str, Any]:
    spec = PLATFORMS[platform]
    errors: List[str] = []
    warnings: List[str] = []
    dur = float(mp4_seconds if mp4_seconds is not None else meta["duration_sec"])
    long_form = platform == "youtube_long" or platform == "youtube_shorts"

    if dur <= 0:
        errors.append("master duration unknown — cannot certify any platform limit")
    if dur > spec["max_duration_sec"]:
        errors.append(f"{dur:.1f}s exceeds {platform} max {spec['max_duration_sec']}s")
    if dur < spec["min_duration_sec"]:
        errors.append(f"{dur:.1f}s is under {platform} min {spec['min_duration_sec']}s")
    if meta["aspect"] not in spec["aspects"]:
        errors.append(f"aspect {meta['aspect']} not allowed on {platform} "
                      f"(allowed {spec['aspects']})")
    if len(meta["title"]) > spec["title_max"]:
        errors.append(f"title {len(meta['title'])} chars > {spec['title_max']}")
    if len(meta["description"]) > spec["description_max"]:
        errors.append(f"description {len(meta['description'])} chars > "
                      f"{spec['description_max']}")
    if spec.get("tags_chars_max") and meta["tag_chars"] > spec["tags_chars_max"]:
        errors.append(f"tags {meta['tag_chars']} chars > {spec['tags_chars_max']}")
    if spec.get("hashtags_max") and len(meta["tags"]) > spec["hashtags_max"]:
        errors.append(f"{len(meta['tags'])} hashtags > {spec['hashtags_max']}")

    chapters = sorted(meta["chapters"], key=lambda c: c["sec"])
    if spec.get("needs_chapters"):
        if len(chapters) < MIN_CHAPTERS:
            errors.append(f"{len(chapters)} chapters < {MIN_CHAPTERS} — YouTube will not "
                          f"render a chapter list")
        elif chapters[0]["sec"] != 0:
            errors.append(f"first chapter at {chapters[0]['time']}, must be 00:00")
        gaps = [(b["sec"] - a["sec"], a, b) for a, b in zip(chapters, chapters[1:])]
        short = [(g, a, b) for g, a, b in gaps if g < CHAPTER_MIN_SEC]
        if short:
            g, a, b = short[0]
            errors.append(f"chapter '{a['label'][:28]}' is {g:.0f}s long, minimum "
                          f"{CHAPTER_MIN_SEC:.0f}s")
    else:
        if chapters:
            warnings.append(f"{platform} has no chapter support — strip the chapter lines")

    if thumb is not None:
        p = Path(thumb)
        if not p.exists():
            errors.append("thumbnail file missing")
        else:
            mb = p.stat().st_size / (1 << 20)
            if mb > spec["thumb_max_mb"]:
                errors.append(f"thumbnail {mb:.2f} MB > {spec['thumb_max_mb']} MB")
            rec = spec.get("thumb_recommended")
            if rec:
                from PIL import Image
                w, h = Image.open(p).size
                if (w, h) != tuple(rec):
                    warnings.append(f"thumbnail {w}x{h} != recommended {rec[0]}x{rec[1]} "
                                    f"(native crop, deliberately not upscaled)")

    for w in meta["shorts"]:
        if w["duration"] > spec["max_duration_sec"]:
            errors.append(f"short act {w['act']} {w['duration']}s > {spec['max_duration_sec']}s")
        if w["duration"] < 5:
            warnings.append(f"short act {w['act']} only {w['duration']}s — no hook room")

    if not meta.get("has_captions"):
        warnings.append("no transcript in film.json — captions must be authored by hand "
                        "before upload (silent autoplay is most views)")
    return {"platform": platform, "passed": not errors, "duration_sec": round(dur, 2),
            "errors": errors, "warnings": warnings,
            "checks": {"aspect": meta["aspect"], "title": len(meta["title"]),
                       "description": len(meta["description"]), "chapters": len(chapters),
                       "shorts": len(meta["shorts"])}}


# ---------------------------------------------------------------- provenance
def decode_frame(mp4, t_sec, out_png):
    """Grab the frame the *shipped master* actually contains at t, not a guess.

    The output file is deleted first. Provenance used to reuse fixed temp names, so when
    a seek ran past the end of a shorter master ffmpeg wrote nothing and the check read
    the PREVIOUS film's frame — scoring 0.986 against the wrong film and passing. A gate
    that can silently grade a stale file is worse than no gate.
    """
    import imageio_ffmpeg
    import subprocess
    out = Path(out_png)
    if out.exists():
        out.unlink()
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run([ff, "-y", "-ss", f"{max(t_sec - 0.05, 0):.3f}", "-i", str(mp4),
                    "-frames:v", "1", "-q:v", "2", str(out)],
                   capture_output=True, check=False)
    return out


PROVENANCE_SSIM_MIN = 0.70      # at 96px wide, after grading + text cards
PROVENANCE_COLOUR_MAX = 12.0    # mean RGB distance over a 64x64 downsample
PROVENANCE_WINDOW_SEC = 0.5
PROVENANCE_STEP_SEC = 0.1


def _small(path, width=96):
    import numpy as np
    from PIL import Image
    im = Image.open(path).convert("L")
    h = max(2, round(im.height * width / im.width))
    return np.asarray(im.resize((width, h), Image.LANCZOS), dtype=np.float64) / 255.0


def _rgb_mean(path):
    import numpy as np
    from PIL import Image
    a = np.asarray(Image.open(path).convert("RGB").resize((64, 64)), dtype=float)
    return a.reshape(-1, 3).mean(0)


def provenance(thumbs_json, mp4, ssim_min=None, colour_max=None,
               window=PROVENANCE_WINDOW_SEC, step=PROVENANCE_STEP_SEC) -> Dict[str, Any]:
    """Every thumbnail must be a frame of THIS film.

    The cheapest possible failure is silent: point the kit at a stale `/tmp` frame dir
    and you ship a beautiful thumbnail for the wrong film. The master MP4 is the only
    authority, so we decode it and compare.

    Two relaxations are deliberate and measured:
      * a **window search** (±0.5 s) because the source frame index is exact but the
        composite is not frame-aligned with the 3D pass;
      * comparison at **96 px** because the shipped master carries kinetic text cards
        that the source frames do not.
    Measured on this repo: correct thumbs `0.986 / 0.833 / 0.993`, colour `~2`;
    a frame from a *different* film scores `0.074 / 0.288`, colour `88 / 37`.
    """
    import tempfile
    ssim_min = PROVENANCE_SSIM_MIN if ssim_min is None else ssim_min
    colour_max = PROVENANCE_COLOUR_MAX if colour_max is None else colour_max
    from skimage.metrics import structural_similarity as _ssim

    rows, errors = [], []
    thumbs = json.loads(Path(thumbs_json).read_text())
    for i, t in enumerate(thumbs, 1):
        best = (-1.0, None, None)
        k = 0
        tt = t["time_sec"] - window
        while tt <= t["time_sec"] + window + 1e-9:
            frame = Path(tempfile.gettempdir()) / f"prov_{i}_{k}.jpg"
            k += 1
            decode_frame(mp4, tt, frame)
            if frame.exists() and frame.stat().st_size > 0:
                sc = float(_ssim(_small(frame), _small(t["file"]), data_range=1.0))
                if sc > best[0]:
                    best = (sc, round(tt, 2),
                            round(float(abs(_rgb_mean(frame) - _rgb_mean(t["file"])).mean()), 2))
            tt += step
        passed = best[0] >= ssim_min and (best[2] is not None and best[2] <= colour_max)
        rows.append({"thumb": Path(t["file"]).name, "declared_time": t["time"],
                     "act": t.get("act"), "best_ssim": round(best[0], 3),
                     "matched_at_sec": best[1], "colour_delta": best[2],
                     "passed": passed})
        if not passed:
            why = ("no frame of the master matched" if best[2] is None else
                   f"ssim {best[0]:.3f} (min {ssim_min}) / colour delta {best[2]} "
                   f"(max {colour_max})")
            errors.append(f"{Path(t['file']).name} is not a frame of {Path(mp4).name}: {why}")
    return {"passed": not errors, "errors": errors, "rows": rows,
            "ssim_min": ssim_min, "colour_max": colour_max}


# ----------------------------------------------------------------------- build
def _thumb_16x9(src, dst, size=(1280, 720)):
    """YouTube wants 16:9. Crop the native 16:9 window, then contain-fit on black.

    Deliberately no upscaling beyond the source: a 1080x1920 frame yields a 1080x608
    native crop, which is contained into 1280x720 (scale 0.94) — never invented pixels.
    """
    from PIL import Image
    im = Image.open(src).convert("RGB")
    target_ar = size[0] / size[1]
    w, h = im.size
    if w / h > target_ar:
        cw, ch = int(h * target_ar) // 2 * 2, h
    else:
        cw, ch = w, int(w / target_ar) // 2 * 2
    left, top = (w - cw) // 2, (h - ch) // 2
    crop = im.crop((left, top, left + cw, top + ch))
    scale = min(size[0] / crop.width, size[1] / crop.height, 1.0)
    fitted = crop.resize((max(2, int(crop.width * scale) // 2 * 2),
                          max(2, int(crop.height * scale) // 2 * 2)), Image.LANCZOS)
    canvas = Image.new("RGB", size, (0, 0, 0))
    canvas.paste(fitted, ((size[0] - fitted.width) // 2, (size[1] - fitted.height) // 2))
    canvas.save(dst, quality=92)
    return {"file": str(dst), "size": list(size), "native": [cw, ch],
            "scale": round(scale, 3)}


def build_package(film: dict, out, mp4=None, delivery_dir="media/deliverables") -> Dict[str, Any]:
    out = Path(out)
    film_id = film.get("id") or "film"
    root = out / film_id
    if root.exists():
        shutil.rmtree(root)
    (root / "thumbnails").mkdir(parents=True)

    meta = build_metadata(film)
    artifacts: List[Path] = []

    # thumbnails: copy the kit, then derive a true 16:9 for long-form
    src_thumbs = sorted((REPO / delivery_dir / "thumbnails").glob("thumb_*.jpg"))
    thumb16 = None
    for i, t in enumerate(src_thumbs, 1):
        dst = root / "thumbnails" / t.name
        shutil.copy2(t, dst)
        artifacts.append(dst)
        if i == 1:
            thumb16 = _thumb_16x9(t, root / "thumbnails" / "thumb_16x9.jpg")
            artifacts.append(Path(thumb16["file"]))

    # per-platform metadata
    platforms: Dict[str, Any] = {}
    for name, spec in PLATFORMS.items():
        body = {
            "platform": name,
            "title": meta["title"][: spec["title_max"]],
            "description": meta["description"] if name != "youtube_long"
            else meta["description"],
            "tags": meta["tags"],
            "aspect": meta["aspect"],
            "duration_sec": meta["duration_sec"],
            "chapters": meta["chapters"] if spec.get("needs_chapters") else [],
            "thumbnail": str(Path(thumb16["file"]) if (name == "youtube_long" and thumb16)
                             else (root / "thumbnails" / "thumb_1.jpg")),
        }
        p = root / f"{name}.json"
        p.write_text(json.dumps(body, indent=2) + "\n")
        artifacts.append(p)
        platforms[name] = body

    # shorts specs + exact cut commands
    shorts = []
    for i, w in enumerate(meta["shorts"], 1):
        cmd = (f"ffmpeg -ss {w['start']:.2f} -i master.mp4 -t {w['duration']:.2f} "
               f"-vf scale=1080:1920 -c:v libx264 -crf 18 -preset slow "
               f"-pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart "
               f"short_{i}.mp4")
        shorts.append({**w, "file": f"short_{i}.mp4", "cut_command": cmd})
    sp = root / "shorts.json"
    sp.write_text(json.dumps(shorts, indent=2) + "\n")
    artifacts.append(sp)

    # report + readme
    report = {}
    for name in PLATFORMS:
        # each platform is judged against ITS OWN metadata (chapters stripped where the
        # platform has no chapter support), not against the generic block
        per = dict(meta)
        per["chapters"] = platforms[name]["chapters"]
        report[name] = compliance(
            per, name,
            thumb=(thumb16["file"] if name == "youtube_long"
                   else (root / "thumbnails" / "thumb_1.jpg")))
    readme = [
        f"# Upload package — {meta['title']}",
        "",
        f"Master: `{meta['duration_sec']}s`, `{meta['aspect']}`, "
        f"`{meta['resolution']}` — sha256 below.",
        "",
        "## Order of operations",
        "1. Long-form (YouTube): `youtube_long.json` + `thumbnails/thumb_16x9.jpg`.",
        "2. Shorts: cut with `shorts.json` → `cut_command`, upload vertical, keep the sound.",
        "3. Reels/TikTok: same cuts, captions from the platform's own speech-to-text, "
        "then fix the words by hand — autogenerated captions will mangle 'resilin'.",
        "",
        "## Platform verdicts",
    ]
    for name, rep in report.items():
        state = "PASS" if rep["passed"] else "FAIL"
        readme.append(f"- **{name}**: {state}"
                      + (f" — {rep['errors'][0]}" if rep["errors"] else ""))
    readme.append("")
    if not meta["has_captions"]:
        readme.append("> **Captions are missing.** `film.json` carries no transcript, so no "
                      "SRT was generated. Do not ship silent-autoplay video without them.")
    rp = root / "README.md"
    rp.write_text("\n".join(readme) + "\n")
    artifacts.append(rp)

    manifest = {
        "film": film_id, "package": str(root), "has_captions": meta["has_captions"],
        "compliance": {k: {"passed": v["passed"], "errors": v["errors"],
                           "warnings": v["warnings"]} for k, v in report.items()},
        "artifacts": [{"file": str(p.relative_to(root)), "sha256": sha256(p),
                       "bytes": p.stat().st_size} for p in artifacts],
    }
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (root / "CHECKSUMS.txt").write_text(
        "".join(f"{a['sha256']}  {a['file']}\n" for a in manifest["artifacts"]))
    manifest["all_passed"] = all(v["passed"] for v in report.values())
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def verify_package(out, film: dict | None = None, mp4_seconds=None) -> Dict[str, Any]:
    """Re-read a built package from disk and re-run the platform rules."""
    out = Path(out)
    man = json.loads((out / "manifest.json").read_text())
    root = Path(man["package"])
    film = film or {"id": man["film"]}
    errors: List[str] = []

    for a in man["artifacts"]:
        p = root / a["file"]
        if not p.exists():
            errors.append(f"missing artifact {a['file']}")
        elif sha256(p) != a["sha256"]:
            errors.append(f"checksum drift: {a['file']}")

    checks = {}
    for name in PLATFORMS:
        f = root / f"{name}.json"
        if not f.exists():
            errors.append(f"{name}.json missing")
            continue
        body = json.loads(f.read_text())
        thumb = body.get("thumbnail")
        meta = {"title": body["title"], "description": body["description"],
                "aspect": body["aspect"], "duration_sec": body["duration_sec"],
                "chapters": body["chapters"], "tags": body["tags"],
                "tag_chars": len(",".join(body["tags"])),
                "shorts": json.loads((root / "shorts.json").read_text()),
                "has_captions": bool(man.get("has_captions"))}
        rep = compliance(meta, name, thumb=thumb, mp4_seconds=mp4_seconds)
        checks[name] = rep
        errors.extend(f"{name}: {e}" for e in rep["errors"])

    return {"film": man["film"], "passed": not errors, "errors": errors,
            "checks": checks, "artifacts": len(man["artifacts"]),
            "mp4_seconds": mp4_seconds}


def summarise(rep: Dict[str, Any]) -> str:
    lines = [f"distribution package '{rep['film']}': "
             f"{'PASSED' if rep['passed'] else 'FAILED'} ({rep['artifacts']} artifacts)"]
    for name, c in rep["checks"].items():
        lines.append(f"  {name:<16} {'PASS' if c['passed'] else 'FAIL'} "
                     f"{len(c['errors'])} err / {len(c['warnings'])} warn")
    for e in rep["errors"]:
        lines.append(f"  ERROR {e}")
    return "\n".join(lines)
