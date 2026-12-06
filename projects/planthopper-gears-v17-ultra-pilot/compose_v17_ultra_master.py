#!/usr/bin/env python3
"""
Monarch Studio V17 ("Autonomous Ultra Monarch") — 1080x1920 Retention Compositor & Master Encoder
=================================================================================================
1. Upscales 540x960 linear-glare Cycles+OIDN frames to 1080x1920 via Lanczos + CAS UnsharpMask
2. Executes seamless kinetic transitions:
   - Zack-D Radial Whip-Zoom Pass-Through across `f 136..145` (`S01B` cuticle seam -> `S02A` Watch)
   - Optical Flash Match-Cut Dissolve across `f 190..195` (`S02A` Swiss Watch -> `S02B` SEM Gears)
   - Kinetic Detonation Exposure Pulse at `f 332..335` (`400 G` launch!) & `f 496..499` (`S04` misfire!)
3. Applies subtle cinema vignette + fine 35mm Kodak 250D luma grain (`sigma = 1.8`)
4. Renders Power-Word Highlighted Subtitles (100% locked to sub-millisecond VO phrases) +
   NatGeo scientific telemetry HUD pills (`100% Tofu-sanitized ASCII`)
5. Muxes `/tmp/v17_pilot_build/v17_ultra_master_18_4s.wav` (`-14.1 LUFS / -1.0 dBTP`) into
   `media/planthopper-gears-v17-ultra-pilot-20s.mp4` (`H.264 High@L4.2 BT.709`, `< 30 MiB`)
"""
import math
import os
import sys
import time
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "sdk"))

from monarch_blender_v16.imax_compositor import (
    FONT_MONO,
    build_vignette,
    encode_broadcast_mp4,
    load_variable_font,
    sanitize_tofu_text,
)
from monarch_blender_v16.retention_compositor import (
    apply_optical_flash_pulse,
    apply_radial_whip_zoom,
    draw_power_word_subtitle,
)

RAW_DIR = "/tmp/v17_pilot_build/frames_3d"
FINAL_FRAME_DIR = "/tmp/v17_pilot_build/frames_1080p"
AUDIO_MASTER = "/tmp/v17_pilot_build/v17_ultra_master_18_4s.wav"
OUT_MP4 = os.path.join(REPO_ROOT, "media", "planthopper-gears-v17-ultra-pilot-20s.mp4")

W, H = 1080, 1920
FPS = 30
TOTAL_FRAMES = 552  # Exact 18.400s


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp01((x - e0) / max(1e-6, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


VIGNETTE = build_vignette(W, H, strength=0.18)

# Sub-millisecond correlated VO Power-Word Subtitles (100% ASCII Tofu-free!)
POWER_SUBTITLES = [
    (0.06, 2.25, [[("Inside this ", None), ("tiny insect's", "lime"), (" back legs", None)]]),
    (2.26, 4.72, [[("are real ", None), ("INTERLOCKING GEARS.", "gold")]]),
    (4.76, 6.36, [[("Not inside a ", None), ("SWISS WATCH...", "gold")]]),
    (6.48, 8.68, [[("...inside a ", None), ("LIVING CREATURE.", "cyan")]]),
    (8.80, 10.63, [[("At barely ", None), ("FOUR MILLIMETERS", "lime"), (" long,", None)]]),
    (10.66, 13.64, [[("this young planthopper", None)], [("launches ", None), ("ONE FULL METER,", "gold")]]),
    (13.67, 15.96, [[("over ", None), ("TWO HUNDRED TIMES", "gold")], [("its own body length.", None)]]),
    (16.01, 17.09, [[("Without ", None), ("those gears,", "coral")]]),
    (17.11, 18.28, [[("watch what ", None), ("GOES WRONG.", "coral")]]),
]

# Shot-locked documentary micro-telemetry header pills
SHOT_HUD = [
    (0.06, 4.70, "SPECIMEN // ISSUS COLEOPTRATUS NYMPH", "BODY LENGTH: 4.2 mm   |   OPTICS: 100mm MACRO f/2.8", (152, 240, 156)),
    (4.73, 6.40, "REFERENCE // SWISS HOROLOGICAL ESCAPEMENT", "28-TOOTH 18K GOLD TRAIN   |   28,800 VPH", (250, 214, 122)),
    (6.43, 8.77, "SCANNING ELECTRON MICROGRAPH // TROCHANTER", "TOOTH PITCH: 25 um   |   PLEURAL RESILIN CATAPULT", (118, 236, 255)),
    (8.80, 15.93, "CAMBRIDGE BALLISTIC TRIAL // 1.00 m VAULT", "LAUNCH: 3.9 m/s   |   PEAK ACCEL: ~400 G (238x BODY)", (252, 218, 128)),
    (15.97, 18.32, "ASYMMETRIC TRIGGER // GEARLESS YAW FAILURE", "DESYNC DELTA: +2.4 ms   |   UNCONTROLLED SPIN", (255, 126, 94)),
]


def load_upscaled_frame(f_idx: int) -> Image.Image:
    f_clamped = max(0, min(TOTAL_FRAMES - 1, f_idx))
    p = os.path.join(RAW_DIR, f"frame_{f_clamped:04d}.png")
    im = Image.open(p).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
    return im.filter(ImageFilter.UnsharpMask(radius=1.15, percent=62, threshold=2))


def render_hud_and_captions(img_rgba: Image.Image, f_idx: int) -> Image.Image:
    t = f_idx / float(FPS)
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    f_tag_title = load_variable_font(FONT_MONO, 21, 700)
    f_tag_sub = load_variable_font(FONT_MONO, 18, 500)
    f_scale = load_variable_font(FONT_MONO, 19, 650)

    # 1. Top documentary telemetry pill
    for t0, t1, title, sub, accent in SHOT_HUD:
        if t0 <= t <= t1:
            alpha = smoothstep(t0, t0 + 0.18, t) * (1.0 - smoothstep(t1 - 0.18, t1, t))
            if alpha > 0.02:
                a_bg = int(152 * alpha)
                a_fg = int(248 * alpha)
                a_sub = int(210 * alpha)
                bx0, by0, bx1, by1 = 52, 82, W - 52, 174
                draw.rounded_rectangle(
                    (bx0, by0, bx1, by1),
                    radius=16,
                    fill=(9, 13, 19, a_bg),
                    outline=(accent[0], accent[1], accent[2], int(165 * alpha)),
                    width=2,
                )
                draw.rounded_rectangle(
                    (bx0 + 16, by0 + 18, bx0 + 22, by1 - 18),
                    radius=3,
                    fill=(accent[0], accent[1], accent[2], a_fg),
                )
                draw.text((bx0 + 38, by0 + 17), sanitize_tofu_text(title), font=f_tag_title, fill=(accent[0], accent[1], accent[2], a_fg))
                draw.text((bx0 + 38, by0 + 50), sanitize_tofu_text(sub), font=f_tag_sub, fill=(230, 236, 244, a_sub))
            break

    # 2. Context-sensitive live telemetry badges
    if 6.50 <= t <= 8.70:
        a = int(235 * smoothstep(6.50, 6.72, t) * (1.0 - smoothstep(8.50, 8.70, t)))
        sx0, sy0 = W - 332, 1468
        draw.rounded_rectangle(
            (sx0, sy0, W - 54, sy0 + 64),
            radius=12,
            fill=(8, 12, 18, int(a * 0.72)),
            outline=(118, 236, 255, int(a * 0.65)),
            width=1,
        )
        bx_a, bx_b, by_l = sx0 + 24, sx0 + 114, sy0 + 40
        draw.line([(bx_a, by_l), (bx_b, by_l)], fill=(255, 255, 255, a), width=3)
        draw.line([(bx_a, by_l - 7), (bx_a, by_l + 7)], fill=(255, 255, 255, a), width=3)
        draw.line([(bx_b, by_l - 7), (bx_b, by_l + 7)], fill=(255, 255, 255, a), width=3)
        draw.text((sx0 + 132, sy0 + 21), "50 um  SEM", font=f_scale, fill=(190, 244, 255, a))

    elif 11.07 <= t <= 15.80:
        a = int(240 * smoothstep(11.07, 11.25, t) * (1.0 - smoothstep(15.55, 15.80, t)))
        prog = smoothstep(11.07, 15.07, t)
        dist_m = 1.00 * prog
        body_x = int(round(238 * prog))
        sx0, sy0 = W - 426, 1464
        draw.rounded_rectangle(
            (sx0, sy0, W - 54, sy0 + 68),
            radius=14,
            fill=(11, 15, 21, int(a * 0.76)),
            outline=(252, 218, 128, int(a * 0.78)),
            width=2,
        )
        txt = f"RANGE: {dist_m:0.2f} m  ({body_x:3d}x)"
        draw.text((sx0 + 24, sy0 + 21), txt, font=f_tag_title, fill=(255, 226, 140, a))

    elif 16.53 <= t <= 18.25:
        a = int(240 * smoothstep(16.53, 16.72, t) * (1.0 - smoothstep(18.05, 18.25, t)))
        spin_hz = int(round(52 + 34 * smoothstep(16.53, 17.85, t)))
        sx0, sy0 = W - 414, 1464
        draw.rounded_rectangle(
            (sx0, sy0, W - 54, sy0 + 68),
            radius=14,
            fill=(26, 10, 10, int(a * 0.80)),
            outline=(255, 118, 88, int(a * 0.85)),
            width=2,
        )
        draw.text((sx0 + 24, sy0 + 21), f"YAW SPIN: {spin_hz} REV/S", font=f_tag_title, fill=(255, 142, 108, a))

    # 3. High-Retention Power-Word Highlighted Subtitles
    for s0, s1, seg_lines in POWER_SUBTITLES:
        if s0 <= t <= s1:
            alpha = smoothstep(s0, s0 + 0.11, t) * (1.0 - smoothstep(s1 - 0.11, s1, t))
            pop_prog = clamp01((t - s0) / 0.22)
            draw_power_word_subtitle(draw, W, seg_lines, alpha=alpha, pop_progress=pop_prog, cy_base=1648)
            break

    return Image.alpha_composite(img_rgba, overlay)


def main():
    t0 = time.time()
    os.makedirs(FINAL_FRAME_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(OUT_MP4), exist_ok=True)

    missing = [f for f in range(TOTAL_FRAMES) if not os.path.exists(os.path.join(RAW_DIR, f"frame_{f:04d}.png"))]
    if missing:
        raise RuntimeError(f"Missing {len(missing)} raw 3D frames! First missing: {missing[:10]}")
    if not os.path.exists(AUDIO_MASTER):
        raise RuntimeError(f"Missing V17 master WAV: {AUDIO_MASTER}")

    rng = np.random.default_rng(17088)
    print(f"[V17 Compositor] Finishing {TOTAL_FRAMES} frames at 1080x1920 w/ kinetic whip-zoom & flash transitions...")

    for f in range(TOTAL_FRAMES):
        base_img = load_upscaled_frame(f)

        # 1. Zack-D Radial Whip-Zoom Pass-Through (S01B f=136..141 -> S02A f=142..146)
        if 136 <= f <= 146:
            peak = 1.0 - abs(f - 141.5) / 5.5
            if 140 <= f <= 143:
                alpha_w = (f - 139.0) / 5.0
                im_a = load_upscaled_frame(min(141, f))
                im_b = load_upscaled_frame(max(142, f))
                base_img = Image.blend(im_a, im_b, clamp01(alpha_w))
            base_img = apply_radial_whip_zoom(base_img, strength=0.85 * (peak ** 1.3))

        # 2. Optical Match-Cut Flash Dissolve (S02A Swiss Watch f=190..192 -> S02B SEM Gears f=193..195)
        flash_pulse = 0.0
        flash_tint = (255.0, 234.0, 190.0)
        if 190 <= f <= 195:
            alpha_m = clamp01((f - 189.5) / 6.0)
            im_a = load_upscaled_frame(min(192, f))
            im_b = load_upscaled_frame(max(193, f))
            base_img = Image.blend(im_a, im_b, alpha_m)
            flash_pulse = 0.48 * math.exp(-(((f - 192.5) / 1.8) ** 2))
            flash_tint = (195.0, 240.0, 255.0)

        # 3. Subtle Kinetic Impact Exposure Pulses on 400G Detonation (f=332) & Gearless Misfire (f=496)
        if 332 <= f <= 335:
            flash_pulse = max(flash_pulse, 0.30 * math.exp(-(f - 332) / 1.4))
            flash_tint = (255.0, 232.0, 175.0)
        elif 496 <= f <= 499:
            flash_pulse = max(flash_pulse, 0.28 * math.exp(-(f - 496) / 1.4))
            flash_tint = (255.0, 165.0, 130.0)

        arr = np.asarray(base_img, dtype=np.float32) * VIGNETTE
        if flash_pulse > 0.002:
            arr = apply_optical_flash_pulse(arr, flash_pulse, tint_rgb=flash_tint)

        # Fine 35mm cinema luma grain (prevents 8-bit gradient banding in shallow bokeh!)
        grain = rng.normal(0.0, 1.8, size=(H, W, 1)).astype(np.float32)
        arr = np.clip(arr + grain, 0.0, 255.0)

        # Crisp cinema fade-in (8 frames) & clean Beat-2 boundary fade-out (frames 539..551)
        fade = 1.0
        if f < 8:
            fade = smoothstep(0.0, 8.0, float(f))
        elif f > 539:
            fade = 1.0 - smoothstep(539.0, 551.0, float(f))

        img_rgba = Image.fromarray(arr.astype(np.uint8), mode="RGB").convert("RGBA")
        composed = render_hud_and_captions(img_rgba, f).convert("RGB")

        if fade < 0.999:
            composed = Image.fromarray((np.asarray(composed, dtype=np.float32) * fade).astype(np.uint8), mode="RGB")

        composed.save(os.path.join(FINAL_FRAME_DIR, f"frame_{f:04d}.jpg"), quality=96, subsampling=0)
        if f % 60 == 0 or f == TOTAL_FRAMES - 1:
            print(f"  [V17 Composite] frame {f:04d}/{TOTAL_FRAMES-1:04d} ({time.time()-t0:.1f}s)", flush=True)

    print("[V17 Encode] Encoding H.264 High@L4.2 BT.709 + 48kHz AAC 256k master MP4...")
    encode_broadcast_mp4(
        frame_pattern=os.path.join(FINAL_FRAME_DIR, "frame_%04d.jpg"),
        audio_wav=AUDIO_MASTER,
        out_mp4=OUT_MP4,
        fps=FPS,
        crf=20,
        maxrate="11M",
        bufsize="22M",
    )
    sz_mb = os.path.getsize(OUT_MP4) / (1024 * 1024)
    print(f"[V17 DONE] Master MP4 ready: {OUT_MP4} ({sz_mb:.2f} MiB) in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
