#!/usr/bin/env python3
"""
Monarch Studio V16 Pilot Master Finisher & Compositor (1080x1920 @ 30fps, 552 frames, 18.40s)
=============================================================================================
1. Upscales 540x960 Cycles+OIDN 3D renders via Lanczos + Contrast-Adaptive Unsharp Mask (CAS)
2. Applies subtle cinema vignette + Kodak 250D fine luma grain (prevents 8-bit bokeh banding)
3. Performs 5-frame horology->SEM match-cut dissolve (frames 189..193) + clean cinema fade-in/out
4. Renders crisp native 1080x1920 vector documentary telemetry & captions (Montserrat + JetBrainsMono,
   100% ASCII-clean / zero Tofu glyphs)
5. Slices 0.000s..18.400s from master_audio_planthopper_v15.wav with smooth cosine tail fade
   and encodes H.264 High@L4.2 CRF 16 + AAC 256k -> media/planthopper-gears-v16-pilot-20s.mp4
"""
import glob
import math
import os
import subprocess
import time
import wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

RAW_DIR = "/tmp/v16_pilot_build/frames_3d"
FINAL_FRAME_DIR = "/tmp/v16_pilot_build/frames_1080p"
AUDIO_SRC = "/home/user/Monarch.studio/.cache/planthopper_v15/master_audio_planthopper_v15.wav"
AUDIO_TRIM = "/tmp/v16_pilot_build/pilot_audio_18_4s.wav"
OUT_MP4 = "/home/user/Monarch.studio/media/planthopper-gears-v16-pilot-20s.mp4"

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FONT_SANS = os.path.join(REPO_ROOT, "sdk", "monarch_blender_v16", "fonts", "Montserrat-VF.ttf")
FONT_MONO = os.path.join(REPO_ROOT, "sdk", "monarch_blender_v16", "fonts", "JetBrainsMono-VF.ttf")

W, H = 1080, 1920
FPS = 30
TOTAL_FRAMES = 552  # 18.400s exact


def clamp01(x):
    return max(0.0, min(1.0, x))


def smoothstep(e0, e1, x):
    t = clamp01((x - e0) / max(1e-6, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def load_font(path, size, variation_weight=None):
    f = ImageFont.truetype(path, size)
    if variation_weight is not None:
        try:
            f.set_variation_by_axes([variation_weight])
        except Exception:
            pass
    return f


def build_vignette_mask():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx - W * 0.5) / (W * 0.5)
    ny = (yy - H * 0.5) / (H * 0.5)
    r2 = nx * nx * 0.82 + ny * ny * 0.72
    vig = 1.0 - 0.19 * np.clip(r2, 0.0, 1.4)
    return vig[:, :, None].astype(np.float32)


VIGNETTE = build_vignette_mask()

# Exact VO-synchronized subtitle blocks (strictly ASCII-clean, zero U+00B5 or U+2022)
SUBTITLES = [
    (0.12, 2.15, ["Inside this tiny insect's back legs"], "gold"),
    (2.15, 4.02, ["are real interlocking gears."], "gold"),
    (4.12, 6.32, ["Not inside a Swiss watch..."], "silver"),
    (6.40, 8.66, ["...inside a living creature."], "cyan"),
    (8.86, 12.25, ["At barely four millimeters long,", "this young planthopper launches one full meter,"], "gold"),
    (12.25, 14.98, ["over two hundred times its own body length."], "gold"),
    (15.12, 18.22, ["Without those gears,", "watch what goes wrong."], "amber"),
]

# Top-left documentary specimen/optics micro-telemetry tags
SHOT_HUD = [
    (0.08, 4.03, "SPECIMEN // ISSUS COLEOPTRATUS NYMPH", "BODY LENGTH: 4.2 mm   |   OPTICS: 100mm MACRO f/2.8", (142, 232, 148)),
    (4.03, 6.37, "REFERENCE // SWISS HOROLOGICAL ESCAPEMENT", "28-TOOTH 18K GOLD TRAIN   |   28,800 VPH", (245, 208, 125)),
    (6.37, 8.80, "SCANNING ELECTRON MICROGRAPH // HINDLEG TROCHANTER", "TOOTH PITCH: 25 um   |   PLEURAL RESILIN CATAPULT", (112, 228, 255)),
    (8.80, 15.07, "CAMBRIDGE BALLISTIC TRIAL // 1.00 m VAULT", "LAUNCH: 3.9 m/s   |   PEAK ACCEL: ~400 G (238x BODY)", (248, 214, 130)),
    (15.07, 18.30, "ASYMMETRIC TRIGGER // GEARLESS YAW FAILURE", "DESYNC DELTA: +2.4 ms   |   UNCONTROLLED SPIN", (255, 122, 88)),
]


def draw_rounded_pill(draw, box, fill, outline=None, width=2, radius=18):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def render_hud_and_captions(img_rgba, f_idx):
    t = f_idx / float(FPS)
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    f_tag_title = load_font(FONT_MONO, 21, 700)
    f_tag_sub = load_font(FONT_MONO, 18, 500)
    f_cap = load_font(FONT_SANS, 40, 700)
    f_scale = load_font(FONT_MONO, 19, 600)

    # 1. Minimalist top documentary telemetry pill (y = 84..176)
    for t0, t1, title, sub, accent in SHOT_HUD:
        if t0 <= t <= t1:
            alpha = smoothstep(t0, t0 + 0.22, t) * (1.0 - smoothstep(t1 - 0.22, t1, t))
            if alpha > 0.02:
                a_bg = int(148 * alpha)
                a_fg = int(245 * alpha)
                a_sub = int(205 * alpha)
                bx0, by0, bx1, by1 = 52, 82, W - 52, 174
                draw_rounded_pill(
                    draw,
                    (bx0, by0, bx1, by1),
                    fill=(10, 14, 20, a_bg),
                    outline=(accent[0], accent[1], accent[2], int(155 * alpha)),
                    width=2,
                    radius=16,
                )
                # Left vertical accent bar
                draw.rounded_rectangle(
                    (bx0 + 16, by0 + 18, bx0 + 22, by1 - 18),
                    radius=3,
                    fill=(accent[0], accent[1], accent[2], a_fg),
                )
                draw.text((bx0 + 38, by0 + 17), title, font=f_tag_title, fill=(accent[0], accent[1], accent[2], a_fg))
                draw.text((bx0 + 38, by0 + 50), sub, font=f_tag_sub, fill=(228, 234, 242, a_sub))
            break

    # 2. Shot-specific scientific micro-scalebar / telemetry badge
    if 6.45 <= t <= 8.72:
        # SEM Micrograph 50 um calibration bar (bottom-right above captions)
        a = int(230 * smoothstep(6.45, 6.70, t) * (1.0 - smoothstep(8.50, 8.72, t)))
        sx0, sy0 = W - 330, 1475
        draw_rounded_pill(draw, (sx0, sy0, W - 56, sy0 + 64), fill=(8, 12, 18, int(a * 0.68)), outline=(112, 228, 255, int(a * 0.6)), width=1, radius=12)
        # Scale bracket
        bx_a, bx_b, by_l = sx0 + 24, sx0 + 114, sy0 + 40
        draw.line([(bx_a, by_l), (bx_b, by_l)], fill=(255, 255, 255, a), width=3)
        draw.line([(bx_a, by_l - 7), (bx_a, by_l + 7)], fill=(255, 255, 255, a), width=3)
        draw.line([(bx_b, by_l - 7), (bx_b, by_l + 7)], fill=(255, 255, 255, a), width=3)
        draw.text((sx0 + 132, sy0 + 21), "50 um  SEM", font=f_scale, fill=(185, 240, 255, a))

    elif 10.10 <= t <= 14.85:
        # Live Cambridge ballistic range counter during 1.00m leap!
        a = int(235 * smoothstep(10.10, 10.35, t) * (1.0 - smoothstep(14.55, 14.85, t)))
        prog = smoothstep(10.20, 14.55, t)
        dist_m = 1.00 * prog
        body_x = int(round(238 * prog))
        sx0, sy0 = W - 420, 1470
        draw_rounded_pill(draw, (sx0, sy0, W - 56, sy0 + 68), fill=(12, 15, 20, int(a * 0.72)), outline=(248, 214, 130, int(a * 0.7)), width=2, radius=14)
        txt = f"RANGE: {dist_m:0.2f} m  ({body_x:3d}x)"
        draw.text((sx0 + 24, sy0 + 21), txt, font=f_tag_title, fill=(255, 224, 142, a))

    elif 15.85 <= t <= 18.20:
        # Spin rate alert counter during gearless yaw failure!
        a = int(235 * smoothstep(15.85, 16.08, t) * (1.0 - smoothstep(17.95, 18.20, t)))
        spin_hz = int(round(48 + 38 * smoothstep(15.85, 17.60, t)))
        sx0, sy0 = W - 410, 1470
        draw_rounded_pill(draw, (sx0, sy0, W - 56, sy0 + 68), fill=(24, 10, 10, int(a * 0.78)), outline=(255, 112, 82, int(a * 0.82)), width=2, radius=14)
        draw.text((sx0 + 24, sy0 + 21), f"YAW SPIN: {spin_hz} REV/S", font=f_tag_title, fill=(255, 138, 105, a))

    # 3. Clean Broadcast Documentary Subtitles (bottom safe zone y = 1585..1735)
    for s0, s1, lines, tone in SUBTITLES:
        if s0 <= t <= s1:
            alpha = smoothstep(s0, s0 + 0.14, t) * (1.0 - smoothstep(s1 - 0.14, s1, t))
            if alpha > 0.02:
                line_h = 54
                tot_h = len(lines) * line_h
                max_w = 0
                for ln in lines:
                    bb = draw.textbbox((0, 0), ln, font=f_cap)
                    max_w = max(max_w, bb[2] - bb[0])

                pad_x, pad_y = 34, 20
                cy_base = 1655 - tot_h // 2
                px0 = (W - max_w) // 2 - pad_x
                px1 = (W + max_w) // 2 + pad_x
                py0 = cy_base - pad_y
                py1 = cy_base + tot_h + pad_y - 6

                draw_rounded_pill(
                    draw,
                    (px0, py0, px1, py1),
                    fill=(8, 11, 16, int(168 * alpha)),
                    outline=(255, 255, 255, int(42 * alpha)),
                    width=1,
                    radius=20,
                )

                accent_rgb = {
                    "gold": (255, 248, 232),
                    "silver": (238, 244, 252),
                    "cyan": (212, 248, 255),
                    "amber": (255, 224, 208),
                }.get(tone, (255, 255, 255))

                for idx, ln in enumerate(lines):
                    bb = draw.textbbox((0, 0), ln, font=f_cap)
                    tw = bb[2] - bb[0]
                    tx = (W - tw) // 2
                    ty = cy_base + idx * line_h
                    # Crisp subtle drop shadow
                    draw.text((tx + 2, ty + 3), ln, font=f_cap, fill=(0, 0, 0, int(210 * alpha)))
                    draw.text((tx, ty), ln, font=f_cap, fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], int(252 * alpha)))
            break

    return Image.alpha_composite(img_rgba, overlay)


def prepare_trimmed_audio():
    ffmpeg_bin = sorted(glob.glob("/tmp/py/imageio_ffmpeg/binaries/ffmpeg*"))[0]
    dur = TOTAL_FRAMES / float(FPS)
    os.makedirs(os.path.dirname(AUDIO_TRIM), exist_ok=True)
    cmd = [
        ffmpeg_bin,
        "-y",
        "-i", AUDIO_SRC,
        "-ss", "0.000",
        "-t", f"{dur:.3f}",
        "-af", f"afade=t=in:st=0.00:d=0.08,afade=t=out:st={dur-0.30:.2f}:d=0.30",
        "-c:a", "pcm_s16le",
        "-ar", "48000",
        "-ac", "2",
        AUDIO_TRIM,
    ]
    subprocess.run(cmd, check=True)
    print(f"[Audio] Trimmed {dur:.3f}s master WAV (48000Hz, 2ch) -> {AUDIO_TRIM}")


def load_and_upscale_3d(f_idx):
    p = os.path.join(RAW_DIR, f"frame_{f_idx:04d}.png")
    im = Image.open(p).convert("RGB")
    im_up = im.resize((W, H), Image.Resampling.LANCZOS)
    im_sharp = im_up.filter(ImageFilter.UnsharpMask(radius=1.15, percent=65, threshold=2))
    return im_sharp


def main():
    t0 = time.time()
    os.makedirs(FINAL_FRAME_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(OUT_MP4), exist_ok=True)

    missing = [f for f in range(TOTAL_FRAMES) if not os.path.exists(os.path.join(RAW_DIR, f"frame_{f:04d}.png"))]
    if missing:
        raise RuntimeError(f"Missing {len(missing)} raw 3D frames! First missing: {missing[:10]}")

    prepare_trimmed_audio()

    rng = np.random.default_rng(16042)
    print(f"[Compositor] Upscaling + grading + compositing {TOTAL_FRAMES} frames at 1080x1920...")

    for f in range(TOTAL_FRAMES):
        base_img = load_and_upscale_3d(f)

        # Subtle 4-frame optical match-cut cross-dissolve from Swiss Watch (190) -> SEM Gears (191)!
        if 189 <= f <= 192:
            alpha_m = (f - 188) / 5.0
            im_a = load_and_upscale_3d(min(190, f))
            im_b = load_and_upscale_3d(max(191, f))
            base_img = Image.blend(im_a, im_b, alpha_m)

        arr = np.asarray(base_img, dtype=np.float32) * VIGNETTE

        # Fine organic 35mm cinema luma grain (sigma = 2.0/255)
        grain = rng.normal(0.0, 2.0, size=(H, W, 1)).astype(np.float32)
        arr = np.clip(arr + grain, 0.0, 255.0)

        # Cinema fade-in (frames 0..10) & clean Beat-2 boundary fade-out (frames 539..551)
        fade = 1.0
        if f < 10:
            fade = smoothstep(0.0, 10.0, float(f))
        elif f > 538:
            fade = 1.0 - smoothstep(538.0, 551.0, float(f))

        img_rgba = Image.fromarray(arr.astype(np.uint8), mode="RGB").convert("RGBA")
        composed = render_hud_and_captions(img_rgba, f).convert("RGB")

        if fade < 0.999:
            c_arr = (np.asarray(composed, dtype=np.float32) * fade).astype(np.uint8)
            composed = Image.fromarray(c_arr, mode="RGB")

        composed.save(os.path.join(FINAL_FRAME_DIR, f"frame_{f:04d}.jpg"), quality=96, subsampling=0)
        if f % 60 == 0 or f == TOTAL_FRAMES - 1:
            print(f"  [Composite] frame {f:04d}/{TOTAL_FRAMES-1:04d} ({time.time()-t0:.1f}s)")

    ffmpeg_bin = sorted(glob.glob("/tmp/py/imageio_ffmpeg/binaries/ffmpeg*"))[0]
    cmd = [
        ffmpeg_bin,
        "-y",
        "-framerate", str(FPS),
        "-i", os.path.join(FINAL_FRAME_DIR, "frame_%04d.jpg"),
        "-i", AUDIO_TRIM,
        "-c:v", "libx264",
        "-preset", "slow",
        "-crf", "16",
        "-profile:v", "high",
        "-level:v", "4.2",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        "-c:a", "aac",
        "-b:a", "256k",
        "-shortest",
        OUT_MP4,
    ]
    print("[Encode] Running FFmpeg H.264 High@L4.2 CRF 16 master encode...")
    subprocess.run(cmd, check=True)
    sz_mb = os.path.getsize(OUT_MP4) / (1024 * 1024)
    print(f"[DONE] Master Pilot MP4 ready: {OUT_MP4} ({sz_mb:.2f} MiB) in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
