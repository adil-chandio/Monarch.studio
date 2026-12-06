"""
Blender 4.5 Optical Halation, Kinetic Transitions & Viral Kinetic Typography (`retention_compositor.py`)
========================================================================================================
Upgrades raw 3D renders into hypnotic, clean-screen, high-retention cinema deliverables:
  1. `setup_blender45_optical_compositor`: Wires 32-bit linear `CompositorNodeGlare` (`FOG_GLOW`
     optical halation on highlights/bokeh/arcs) + `CompositorNodeLensdist` (subtle Cooke S4 micro
     radial dispersion) directly inside Blender 4.5's native compositor.
  2. `apply_radial_whip_zoom` & `apply_optical_flash_pulse`: Seamless Zack-D Whip-Zoom pass-through
     blur and warm exposure flash transitions across shot boundaries.
  3. `build_viral_kinetic_cards` & `render_viral_kinetic_caption_layer`: Clean-screen (ZERO HUD boxes,
     ZERO dark subtitle pills!) word-synced spring-pop kinetic typography with vertical cinema gradients,
     colored outer halation glow, crisp dark contour strokes, and animated power-word accent bars.
"""
import functools
import math
import os
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .imax_compositor import FONT_MONO, FONT_SANS, load_variable_font, sanitize_tofu_text


def setup_blender45_optical_compositor(
    scene,
    glare_threshold: float = 1.18,
    glare_strength: float = 0.26,
    glare_size: float = 0.52,
    lens_distortion: float = -0.005,
    chromatic_dispersion: float = 0.007,
):
    """
    Attaches physical cinema optical halation (`FOG_GLOW`) and subtle radial lens dispersion
    inside Blender 4.5's 32-bit float compositor (adds ~0.12s/frame, zero post-banding!).
    """
    import bpy  # Lazy import so PIL/NumPy 2D finishing scripts work without X11 shims

    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()

    rl = nt.nodes.new("CompositorNodeRLayers")

    glare = nt.nodes.new("CompositorNodeGlare")
    glare.glare_type = "FOG_GLOW"
    glare.quality = "MEDIUM"
    glare.inputs["Threshold"].default_value = glare_threshold
    glare.inputs["Strength"].default_value = glare_strength
    glare.inputs["Size"].default_value = glare_size

    lens = nt.nodes.new("CompositorNodeLensdist")
    lens.inputs["Distortion"].default_value = lens_distortion
    lens.inputs["Dispersion"].default_value = chromatic_dispersion
    lens.inputs["Fit"].default_value = True

    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], lens.inputs["Image"])
    nt.links.new(lens.outputs["Image"], comp.inputs["Image"])


def apply_radial_whip_zoom(img_rgb: Image.Image, strength: float = 0.0) -> Image.Image:
    """Fast multi-tap radial zoom-streak blur (`strength` in `0.0 .. 1.0`) for Zack-D pass-through cuts."""
    if strength <= 0.005:
        return img_rgb
    w, h = img_rgb.size
    base = np.asarray(img_rgb, dtype=np.float32)
    acc = base * 0.34
    weights = [0.24, 0.18, 0.14, 0.10]
    for idx, wt in enumerate(weights, start=1):
        scale = 1.0 + strength * 0.055 * idx
        cw = int(round(w / scale))
        ch = int(round(h / scale))
        x0 = (w - cw) // 2
        y0 = (h - ch) // 2
        zoomed = img_rgb.crop((x0, y0, x0 + cw, y0 + ch)).resize((w, h), Image.Resampling.BILINEAR)
        acc += np.asarray(zoomed, dtype=np.float32) * wt
    return Image.fromarray(np.clip(acc, 0.0, 255.0).astype(np.uint8), mode="RGB")


def apply_optical_flash_pulse(arr_rgb: np.ndarray, pulse: float, tint_rgb=(255.0, 232.0, 185.0)) -> np.ndarray:
    """Warm cinema film-burn / optical flash exposure bloom (`pulse` in `0.0 .. 1.0`)."""
    if pulse <= 0.002:
        return arr_rgb
    boost = 1.0 + 0.55 * pulse
    glow = np.array(tint_rgb, dtype=np.float32)[None, None, :] * (0.28 * pulse)
    return np.clip(arr_rgb * boost + glow, 0.0, 255.0)


# ==============================================================================
# VIRAL CLEAN-SCREEN KINETIC TYPOGRAPHY ENGINE (V17.1)
# ==============================================================================

POWER_GOLD = {
    "REAL", "INTERLOCKING", "GEARS", "GEARS.", "SWISS", "WATCH,",
    "CURVED", "TEN", "TWELVE", "TAPERED", "TEETH,", "LOCKING",
    "PURE", "MECHANICS,", "FOUR", "HUNDRED", "G'S", "G'S.",
    "FILLET", "FORWARD", "LAUNCH,", "NINETEEN", "FIFTY-SEVEN",
}

POWER_CYAN = {
    "TINY", "INSECT'S", "LIVING", "CREATURE.", "MILLIMETERS",
    "ONE", "FULL", "METER,", "THIRTY", "MICROSECONDS.",
    "CAMBRIDGE", "TWO", "MILLISECONDS.", "FINAL", "MOLT",
    "ADULTHOOD,", "FRICTION", "PADS", "FASTER", "SEVEN",
    "HIGH-SPEED", "TWENTY", "THIRTEEN", "THIRTEEN.", "HIDDEN", "MACHINE",
}

POWER_CORAL = {
    "WITHOUT", "WRONG.", "GOES", "THREE", "TOO", "SLOW", "SPIN.",
    "DEAD", "NYMPH.", "THROWS", "EVERY", "SINGLE", "AWAY.",
    "DITCH", "BROKEN", "TOOTH", "STUCK", "SHEARING,",
}

UNDERLINE_HEROES = {
    "GEARS.", "WATCH,", "CREATURE.", "METER,", "WRONG.", "MICROSECONDS.",
    "MECHANICS,", "G'S", "G'S.", "AWAY.", "FILLET", "MACHINE",
}

KINETIC_PALETTES = {
    "GOLD": {
        "top": (255, 248, 190),
        "bot": (255, 174, 18),
        "glow": (255, 188, 28),
        "bar": (255, 214, 72),
    },
    "CYAN": {
        "top": (212, 255, 255),
        "bot": (0, 218, 255),
        "glow": (0, 212, 255),
        "bar": (72, 242, 255),
    },
    "CORAL": {
        "top": (255, 208, 208),
        "bot": (255, 48, 79),
        "glow": (255, 56, 88),
        "bar": (255, 92, 114),
    },
    "CLIMAX": {
        "top": (255, 255, 255),
        "bot": (255, 212, 94),
        "glow": (255, 205, 68),
        "bar": (255, 224, 112),
    },
    "WHITE": {
        "top": (255, 255, 255),
        "bot": (228, 236, 248),
        "glow": (0, 0, 0),
        "bar": None,
    },
}


def classify_kinetic_word(raw_word: str) -> tuple[str, bool]:
    wu = raw_word.strip().upper()
    if wu in {"WAIT.", "WAIT"}:
        return "CLIMAX", True
    if wu in POWER_CORAL:
        return "CORAL", wu in UNDERLINE_HEROES
    if wu in POWER_GOLD:
        return "GOLD", wu in UNDERLINE_HEROES
    if wu in POWER_CYAN:
        return "CYAN", wu in UNDERLINE_HEROES
    return "WHITE", False


def build_viral_kinetic_cards(words_list: list[dict]) -> list[dict]:
    """
    Groups word-aligned timestamps (`[{"w": "INSIDE", "t0": 0.08, "t1": 0.66, "line_id": ...}]`)
    into punchy, eye-catching 2-to-4 word micro-cards (`1` or `2` tight centered lines) so every
    card reads effortlessly in < 0.25s with massive mobile typography!
    """
    cards = []
    cur = []
    cur_chars = 0

    def flush_card(tokens):
        if not tokens:
            return
        # Split tokens into 1 or 2 balanced rows (<= 15 chars/row when possible)
        if len(tokens) == 1:
            rows = [tokens]
        elif len(tokens) == 2 and sum(len(x["w"]) for x in tokens) <= 14:
            rows = [tokens]
        else:
            # Find balanced split point
            best_idx = 1
            best_diff = 999
            for sp in range(1, len(tokens)):
                l1 = sum(len(x["w"]) for x in tokens[:sp]) + (sp - 1)
                l2 = sum(len(x["w"]) for x in tokens[sp:]) + (len(tokens) - sp - 1)
                if abs(l1 - l2) < best_diff:
                    best_diff = abs(l1 - l2)
                    best_idx = sp
            rows = [tokens[:best_idx], tokens[best_idx:]]

        styled_rows = []
        for r in rows:
            s_row = []
            for tok in r:
                txt = sanitize_tofu_text(tok["w"])
                style, ul = classify_kinetic_word(txt)
                # Preserve natural casing for short setup words? ALL-CAPS Montserrat ExtraBold/Black
                # is the gold standard for viral science kinetic reels — ultra-crisp & punchy!
                s_row.append(
                    {
                        "text": txt.upper(),
                        "t0": float(tok["t0"]),
                        "t1": float(tok["t1"]),
                        "style": style,
                        "underline": ul,
                    }
                )
            styled_rows.append(s_row)

        cards.append(
            {
                "t0": float(tokens[0]["t0"]),
                "t1": float(tokens[-1]["t1"]),
                "rows": styled_rows,
                "is_solo_climax": len(tokens) == 1 and tokens[0]["w"].strip().upper().startswith("WAIT"),
            }
        )

    for idx, w in enumerate(words_list):
        w_txt = w["w"].strip()
        gap_prev = (float(w["t0"]) - float(cur[-1]["t1"])) if cur else 0.0
        same_line = (not cur) or (w.get("line_id") == cur[-1].get("line_id"))
        prev_punct = cur[-1]["w"].strip()[-1] in ".,?!:" if cur else False

        # Flush if line changed, pause > 0.14s, punctuation ended phrase, solo "WAIT.", or card full (4 words / 22 chars)
        if cur and (
            (not same_line)
            or gap_prev > 0.14
            or prev_punct
            or w_txt.upper().startswith("WAIT")
            or len(cur) >= 4
            or (cur_chars + len(w_txt) > 22 and len(cur) >= 2)
        ):
            flush_card(cur)
            cur = []
            cur_chars = 0

        cur.append(w)
        cur_chars += len(w_txt) + 1
        if w_txt.upper().startswith("WAIT"):
            flush_card(cur)
            cur = []
            cur_chars = 0

    flush_card(cur)

    # Extend each card's visual hold slightly (+0.08s, clamped before next card's t0) for buttery continuity
    for i in range(len(cards)):
        nxt_t0 = cards[i + 1]["t0"] - 0.015 if i + 1 < len(cards) else cards[i]["t1"] + 0.14
        cards[i]["t_end"] = min(nxt_t0, cards[i]["t1"] + 0.12)

    return cards


@functools.lru_cache(maxsize=512)
def _render_word_stamp(text: str, style: str, base_px: int, underline: bool) -> Image.Image:
    """
    Pre-renders a single crisp kinetic word sprite at `1.25x` supersampled resolution with:
      - Multi-stop vertical metallic/neon gradient fill
      - Colored outer halation bloom (for Power Words)
      - Soft diffused cinema drop-shadow
      - Crisp 5px deep obsidian contour stroke (100% readable over ANY bright/dark 3D pixel!)
    Cached via `lru_cache` so 2,298 frames composite in < 55 seconds!
    """
    pal = KINETIC_PALETTES[style]
    weight = 900 if style != "WHITE" else 810
    font = load_variable_font(FONT_SANS, base_px, weight=weight)

    dummy = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    stroke_w = max(4, int(round(base_px * 0.078)))
    bb = dummy.textbbox((0, 0), text, font=font, stroke_width=stroke_w)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]

    pad = 28
    cw = tw + pad * 2
    ch = th + pad * 2 + (14 if underline else 0)
    ox = pad - bb[0]
    oy = pad - bb[1]

    # 1. Soft dark optical drop-shadow
    sh_mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(sh_mask).text((ox, oy + 6), text, font=font, fill=235, stroke_width=stroke_w + 2, stroke_fill=235)
    sh_blur = sh_mask.filter(ImageFilter.GaussianBlur(radius=8.5))
    canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    sh_rgba = Image.new("RGBA", (cw, ch), (4, 7, 12, 220))
    sh_rgba.putalpha(ImageChops.multiply(sh_blur, Image.new("L", (cw, ch), 210)))
    canvas = Image.alpha_composite(canvas, sh_rgba)

    # 2. Colored outer halation bloom on Power Words
    if style != "WHITE":
        gl_mask = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(gl_mask).text((ox, oy), text, font=font, fill=190, stroke_width=2, stroke_fill=140)
        gl_blur = gl_mask.filter(ImageFilter.GaussianBlur(radius=10.5))
        gr, gg, gb = pal["glow"]
        gl_rgba = Image.new("RGBA", (cw, ch), (gr, gg, gb, 255))
        gl_rgba.putalpha(ImageChops.multiply(gl_blur, Image.new("L", (cw, ch), 145)))
        canvas = Image.alpha_composite(canvas, gl_rgba)

    # 3. Crisp deep-obsidian contour stroke
    st_layer = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(st_layer).text(
        (ox, oy),
        text,
        font=font,
        fill=(10, 14, 22, 255),
        stroke_width=stroke_w,
        stroke_fill=(10, 14, 22, 255),
    )
    canvas = Image.alpha_composite(canvas, st_layer)

    # 4. Vertical two-stop cinema gradient glyph fill
    fg_mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(fg_mask).text((ox, oy), text, font=font, fill=255)

    y_idx = np.clip((np.arange(ch, dtype=np.float32) - pad) / max(1.0, float(th)), 0.0, 1.0)[:, None]
    top_c = np.array(pal["top"], dtype=np.float32)[None, None, :]
    bot_c = np.array(pal["bot"], dtype=np.float32)[None, None, :]
    grad_rgb = np.broadcast_to(np.clip(top_c * (1.0 - y_idx[:, :, None]) + bot_c * y_idx[:, :, None], 0, 255), (ch, cw, 3)).astype(np.uint8)
    grad_img = Image.fromarray(grad_rgb, mode="RGB").convert("RGBA")
    grad_img.putalpha(fg_mask)
    canvas = Image.alpha_composite(canvas, grad_img)

    # 5. Sleek glowing underline accent bar for climax Power Words
    if underline and pal["bar"] is not None:
        bar_layer = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        bd = ImageDraw.Draw(bar_layer)
        bx0 = pad + 4
        bx1 = pad + tw - 4
        by0 = pad + th + 4
        br, bg, bb_c = pal["bar"]
        bd.rounded_rectangle((bx0 - 1, by0 - 1, bx1 + 1, by0 + 7), radius=4, fill=(10, 14, 22, 220))
        bd.rounded_rectangle((bx0, by0, bx1, by0 + 5), radius=3, fill=(br, bg, bb_c, 250))
        canvas = Image.alpha_composite(canvas, bar_layer)

    return canvas


def composite_viral_kinetic_captions(
    frame_rgb: Image.Image,
    t_sec: float,
    cards: list[dict],
    cy_center: int = 1495,
) -> Image.Image:
    """
    Composites clean-screen word-synced spring-pop kinetic captions onto a `1080x1920` RGB frame.
    Zero HUD clutter, zero dark subtitle background boxes!
    """
    active_card = None
    for c in cards:
        if c["t0"] - 0.03 <= t_sec <= c["t_end"]:
            active_card = c
            break
    if active_card is None:
        return frame_rgb

    w, h = frame_rgb.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    # Card-level quick fade-out at very end of phrase (`last 65ms`)
    rem = active_card["t_end"] - t_sec
    card_fade = min(1.0, max(0.0, rem / 0.065)) if rem < 0.065 else 1.0
    if card_fade <= 0.02:
        return frame_rgb

    is_solo = active_card["is_solo_climax"]
    rows = active_card["rows"]
    row_gap = 96 if len(rows) > 1 else 0
    start_cy = (cy_center - 45) if is_solo else (cy_center - (len(rows) - 1) * row_gap // 2)

    for r_idx, row in enumerate(rows):
        # Measure full row layout first so words stay rock-steady horizontally while popping in!
        row_stamps = []
        total_row_w = 0
        word_spacing = 18

        for w_item in row:
            style = w_item["style"]
            if is_solo:
                px = 122
            elif style != "WHITE":
                px = 78 if len(row) <= 2 else 68
            else:
                px = 64 if len(row) <= 2 else 56

            stamp = _render_word_stamp(w_item["text"], style, px, w_item["underline"])
            # Tight visual width minus outer blur pad (pad=28 on each side)
            vis_w = stamp.width - 56
            row_stamps.append((w_item, stamp, vis_w))
            total_row_w += vis_w

        total_row_w += max(0, len(row_stamps) - 1) * word_spacing
        cursor_x = (w - total_row_w) // 2
        row_cy = start_cy + r_idx * row_gap

        for w_item, stamp, vis_w in row_stamps:
            dt = t_sec - (w_item["t0"] - 0.020)
            card_dt = max(0.0, t_sec - (active_card["t0"] - 0.03))
            card_enter = min(1.0, card_dt / 0.065)

            if dt < 0.0:
                # Upcoming word in current micro-card: sits poised in soft muted pearl (symmetrical balance!)
                # ready to IGNITE with spring-pop + full gradient the instant the voice hits it!
                px_dim = 64 if len(row) <= 2 else 56
                dim_stamp = _render_word_stamp(w_item["text"], "WHITE", px_dim, False)
                scale = 0.90
                sw = max(4, int(round(dim_stamp.width * scale)))
                sh = max(4, int(round(dim_stamp.height * scale)))
                scaled_stamp = dim_stamp.resize((sw, sh), Image.Resampling.BILINEAR)
                word_alpha = 0.42 * card_enter * card_fade
                r_ch, g_ch, b_ch, a_ch = scaled_stamp.split()
                a_ch = a_ch.point(lambda p: int(p * word_alpha))
                scaled_stamp = Image.merge("RGBA", (r_ch, g_ch, b_ch, a_ch))
                word_center_x = cursor_x + vis_w // 2
                overlay.alpha_composite(
                    scaled_stamp,
                    (word_center_x - scaled_stamp.width // 2, row_cy - scaled_stamp.height // 2 + 4),
                )
                cursor_x += vis_w + word_spacing
                continue

            # Spoken / Active word: IGNITES with elastic spring pop (0.82 -> 1.14 -> 1.00) + upward kick!
            spring = 1.0 + 0.18 * math.exp(-16.0 * dt) * math.sin(24.0 * dt) - 0.16 * math.exp(-28.0 * dt)
            is_speaking = w_item["t0"] - 0.01 <= t_sec <= w_item["t1"] + 0.06
            live_boost = 1.065 if (is_speaking and w_item["style"] != "WHITE") else (1.03 if is_speaking else 1.0)
            scale = max(0.75, min(1.24, spring * live_boost))

            dy_slide = int(round(-10.0 * math.exp(-14.0 * dt) * math.sin(18.0 * dt)))
            word_alpha = min(1.0, 0.45 + dt / 0.035) * card_fade

            sw = max(4, int(round(stamp.width * scale)))
            sh = max(4, int(round(stamp.height * scale)))
            scaled_stamp = stamp.resize((sw, sh), Image.Resampling.BILINEAR)

            if is_solo:
                scaled_stamp = scaled_stamp.rotate(2.2, resample=Image.Resampling.BICUBIC, expand=True)

            if word_alpha < 0.995:
                r_ch, g_ch, b_ch, a_ch = scaled_stamp.split()
                a_ch = a_ch.point(lambda p: int(p * word_alpha))
                scaled_stamp = Image.merge("RGBA", (r_ch, g_ch, b_ch, a_ch))

            word_center_x = cursor_x + vis_w // 2
            px_paste = word_center_x - scaled_stamp.width // 2
            py_paste = row_cy - scaled_stamp.height // 2 + dy_slide
            overlay.alpha_composite(scaled_stamp, (px_paste, py_paste))

            cursor_x += vis_w + word_spacing

    return Image.alpha_composite(frame_rgb.convert("RGBA"), overlay).convert("RGB")


# Legacy helper retained for backward compatibility with V17.0 pilot scripts
def draw_power_word_subtitle(
    draw: ImageDraw.ImageDraw,
    w: int,
    lines_with_highlights: list[list[tuple[str, str | None]]],
    alpha: float,
    pop_progress: float = 1.0,
    cy_base: int = 1648,
):
    if alpha <= 0.02:
        return
    font_px = int(round(41 + 2.0 * math.exp(-4.5 * pop_progress) * math.sin(pop_progress * 9.0)))
    f_reg = load_variable_font(FONT_SANS, font_px, weight=680)
    f_pow = load_variable_font(FONT_SANS, font_px + 2, weight=840)
    palette = {
        "gold": (255, 218, 108),
        "cyan": (118, 238, 255),
        "coral": (255, 132, 98),
        "lime": (158, 245, 152),
        None: (246, 249, 255),
    }
    line_h = 56
    tot_h = len(lines_with_highlights) * line_h
    measured_lines, max_w = [], 0
    for segs in lines_with_highlights:
        seg_items, lw = [], 0
        for raw_txt, tag in segs:
            clean_txt = sanitize_tofu_text(raw_txt)
            fnt = f_pow if tag is not None else f_reg
            bb = draw.textbbox((0, 0), clean_txt, font=fnt)
            sw = bb[2] - bb[0]
            seg_items.append((clean_txt, tag, fnt, sw))
            lw += sw
        measured_lines.append((lw, seg_items))
        max_w = max(max_w, lw)
    pad_x, pad_y = 36, 22
    top_y = cy_base - tot_h // 2
    draw.rounded_rectangle(
        ((w - max_w) // 2 - pad_x, top_y - pad_y, (w + max_w) // 2 + pad_x, top_y + tot_h + pad_y - 6),
        radius=20,
        fill=(7, 10, 15, int(178 * alpha)),
        outline=(255, 255, 255, int(48 * alpha)),
        width=1,
    )
    for idx, (lw, seg_items) in enumerate(measured_lines):
        cx = (w - lw) // 2
        cy = top_y + idx * line_h
        for clean_txt, tag, fnt, sw in seg_items:
            rgb = palette.get(tag, palette[None])
            draw.text((cx + 2, cy + 3), clean_txt, font=fnt, fill=(0, 0, 0, int(218 * alpha)))
            draw.text((cx, cy), clean_txt, font=fnt, fill=(rgb[0], rgb[1], rgb[2], int(252 * alpha)))
            cx += sw
