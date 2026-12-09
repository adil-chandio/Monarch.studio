#!/usr/bin/env python3
"""
Trap-jaw pilot finishing — 540x960 3J frames -> 1080x1920 master + AAC
=====================================================================
  .venv/bin/python3 projects/trapjaw-latch-pilot/compose_trapjaw_master.py \
      --frames /tmp/trapjaw_build/frames_3d --audio /tmp/trapjaw_build/trapjaw_master.wav \
      --out media/trapjaw-latch-pilot.mp4

The 3D pass renders at 540x960 (`spp=6`, native Cycles shutter blur + OIDN). This step
upscales with Lanczos, applies the look (slight contrast/saturation lift plus a
vignette that keeps the frame's centre on the jaw), and encodes H.264 High@4.2 with
`+faststart` — the same delivery contract as every other film in this repo.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[2]
OUT_W, OUT_H = 1080, 1920


def vignette(w, h, strength=0.55, power=2.2):
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = w / 2, h / 2
    r = np.sqrt(((xx - cx) / cx) ** 2 + ((yy - cy) / cy) ** 2) / np.sqrt(2)
    return (1 - strength * np.clip(r, 0, 1) ** power).astype(np.float32)


def _card_layer(size, cards, t):
    """Word-synced clean-screen card: spring scale-in, clean out, one emphasis word."""
    if not cards:
        return None
    from PIL import ImageDraw, ImageFont
    for c in cards["cards"]:
        if not (c["start"] <= t <= c["end"]):
            continue
        span = c["end"] - c["start"]
        u = (t - c["start"]) / span
        # spring in over 0.35 s, hold, fade out over the last 0.30 s
        tin = min(1.0, (t - c["start"]) / 0.35) if span > 0.6 else 1.0
        scale = 1.0 + 0.10 * (1 - tin ** 2)
        alpha = 1.0 if u < 0.82 else max(0.0, (1 - u) / 0.18)
        w, h = size
        layer = Image.new("RGBA", size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        font_path = REPO / cards.get("font", "sdk/monarch_blender_v16/fonts/Montserrat-VF.ttf")
        px = int(h * 0.058 * scale)
        font = ImageFont.truetype(str(font_path), px)
        small = ImageFont.truetype(str(font_path), int(px * 0.86))
        # the variable font defaults to a hairline weight, which reads as "thin web type"
        # instead of the house's clean-screen bold. Pin the axis.
        for f, wght in ((font, 700), (small, 500)):
            try:
                f.set_variation_by_axes([wght])
            except Exception:
                pass
        # layout: words on one line, emphasis in series amber
        widths = [d.textlength(wd, font=small if wd != c["emphasis"] else font)
                  for wd in c["words"]]
        space = px * 0.28
        total = sum(widths) + space * (len(c["words"]) - 1)
        x = (w - total) / 2
        y = h * cards.get("position_y", 0.70)
        for wd, wd_w in zip(c["words"], widths):
            emph = wd == c["emphasis"]
            fill = (255, 186, 74, int(255 * alpha)) if emph else (245, 245, 245, int(238 * alpha))
            shadow = (0, 0, 0, int(120 * alpha))
            d.text((x + wd_w / 2 + px * 0.035, y + px * 0.035), wd,
                   font=font if emph else small, fill=shadow, anchor="mm")
            d.text((x + wd_w / 2, y), wd, font=font if emph else small, fill=fill, anchor="mm")
            x += wd_w + space
        return layer
    return None


def upscale_frames(src, dst, cards=None, fps=30):
    src, dst = Path(src), Path(dst)
    dst.mkdir(parents=True, exist_ok=True)
    files = sorted(src.glob("frame_*.png"))
    if not files:
        raise SystemExit(f"no frames in {src}")
    vig = vignette(OUT_W, OUT_H)[..., None]
    written = 0
    for f in files:
        idx = int(f.stem.split("_")[1])
        out = dst / f"frame_{int(f.stem.split('_')[1]):04d}.jpg"
        if out.exists():
            continue
        im = Image.open(f).convert("RGB").resize((OUT_W, OUT_H), Image.LANCZOS)
        a = np.asarray(im, dtype=np.float32) / 255.0
        a = np.clip((a - 0.5) * 1.045 + 0.5, 0.0, 1.0)          # gentle contrast
        a = np.clip(0.5 + (a - 0.5) * 1.03, 0.0, 1.0)           # gentle saturation proxy
        a = a * vig                                              # lens vignette
        a = np.clip(a * 255.0 + 0.5, 0, 255).astype(np.uint8)
        img = Image.fromarray(a)
        layer = _card_layer(img.size, cards, idx / fps)
        if layer is not None:
            img = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")
        img.save(out, quality=95)
        written += 1
    return written, len(files)


def encode(frames, audio, out, fps=30):
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [ff, "-y", "-framerate", str(fps), "-start_number", "0",
           "-i", str(Path(frames) / "frame_%04d.jpg")]
    if audio and Path(audio).exists():
        cmd += ["-i", str(audio)]
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "17",
            "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.2",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-movflags", "+faststart"]
    if audio and Path(audio).exists():
        cmd += ["-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2", "-shortest"]
    cmd += [str(out)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(res.stderr[-1500:])
    return res.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", default="/tmp/trapjaw_build/frames_3d")
    ap.add_argument("--audio", default="/tmp/trapjaw_build/trapjaw_master.wav")
    ap.add_argument("--frames-1080p", default="/tmp/trapjaw_build/frames_1080p")
    ap.add_argument("--out", default="media/trapjaw-latch-pilot.mp4")
    ap.add_argument("--cards", default=None, help="cards.json for word-synced typography")
    args = ap.parse_args()

    cards = json.loads(Path(args.cards).read_text()) if args.cards else None
    n, total = upscale_frames(args.frames, args.frames_1080p, cards=cards)
    print(f"finishing: {n} new / {total} 3D frames -> {OUT_W}x{OUT_H}")
    rc = encode(args.frames_1080p, args.audio, args.out)
    if rc == 0:
        size = Path(args.out).stat().st_size / (1 << 20)
        print(f"wrote {args.out}  {size:.1f} MiB")
    return rc


if __name__ == "__main__":
    sys.exit(main())
