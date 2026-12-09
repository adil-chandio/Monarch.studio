"""One caption style, generated once as ASS, burned by libass.

The rejected cut printed type through `retention_compositor`: up to two rows,
56-64 px a word, a per-word spring pop, per-frame, called twice (main + CTA). On a
real 1080x1920 frame that measured 0.0128 of the frame covered in near-white type
over a 568 px band. The benchmark holds one 46 px line at ~140 px. That is the
whole of "itne bare bare captions".

This module is the replacement and the only thing allowed to write type:

    one line, at most two words, fixed y, no box
    120 ms fade in, hard cut out (a card lands, it does not bounce)
    exactly one word per card carries the accent colour

Colour comes from the film's look.json, not from a palette of accents.
"""
from __future__ import annotations

from pathlib import Path

# libass cannot address a variable font's wght axis, and a variable instance
# inherits the VF's family name ("Montserrat Thin"), so a name match silently
# falls back and the type renders as Thin -- the pale 1 px line the first burn
# produced. This style names a static ExtraBold cut with its own family name,
# generated once from the VF (scripts/fonts/make_cap_font.py) and committed next to
# it. 800 is the weight the benchmark's line measures.
FONT_NAME = "MonarchCap ExtraBold"
FONT_FILE = Path(__file__).resolve().parents[3] / "sdk/monarch_blender_v16/fonts/MonarchCap-ExtraBold.ttf"
FONT_DIR = FONT_FILE.parent

# composition space: 1080x1920
FRAME_W, FRAME_H = 1080, 1920
LINE_Y = 1442          # measured: the benchmark's line centre sits at y=1442
# font size, not cap height. Pixels on this font measure: 48 px -> 34 px cap,
# 64 px -> 45 px cap. The benchmark's cap height is a hard 45 px on every card
# (44 glyphs measured, p50 = p90 = 45), so the style is 64 bookended by 60/68
# for long and short lines. v2 ran 45-64 with 186 px outliers from the spring pop.
BASE_PX, LO_PX, HI_PX = 64, 60, 68
MAX_WORDS = 2


def rgb_to_ass(c: tuple[int, int, int]) -> str:
    """ASS wants &HAABBGGRR (alpha first, BGR order)."""
    r, g, b = c[:3]
    return f"&H00{b:02X}{g:02X}{r:02X}"


def _ass_time(t: float) -> str:
    t = max(0.0, t)
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _fit_px(text: str, words: int) -> int:
    """Big enough to read, small enough to keep the band under 200 px.

    Measured on the font: at 48 px Montserrat ExtraBold, cap height ~34 px and
    average advance ~0.62 em. A two-word line at 52 px is ~600 px wide, which
    leaves 240 px of margin a side on a 1080 frame.
    """
    if words == 1:
        return HI_PX if len(text) <= 10 else BASE_PX
    return BASE_PX if len(text) <= 14 else LO_PX


def _cards(lines, accent: tuple[int, int, int]):
    """Split each script line into <= MAX_WORDS cards, longest word carries colour.

    `lines` is [(t0, t1, text)]. A four-word line becomes two cards so no card is
    ever a sentence; timing is split by character count, which is what libass
    would do anyway with \k, but explicit and readable here.
    """
    out = []
    for t0, t1, text in lines:
        toks = text.split()
        if not toks:
            continue
        if len(toks) <= MAX_WORDS:
            out.append((t0, t1, toks))
            continue
        n_cards = (len(toks) + MAX_WORDS - 1) // MAX_WORDS
        per = len(toks) / n_cards
        total_chars = sum(len(x) for x in toks) or 1
        for c in range(n_cards):
            chunk = toks[int(round(c * per)):int(round((c + 1) * per))] or toks[-1:]
            used = sum(len(x) for x in toks[:int(round(c * per))])
            lo = t0 + (t1 - t0) * used / total_chars
            hi = t0 + (t1 - t0) * (used + sum(len(x) for x in chunk)) / total_chars
            out.append((lo, hi, chunk))
    return out


def build_ass(lines, accent: tuple[int, int, int], white=(232, 231, 228),
              out: Path | None = None, fps: int = 24) -> Path:
    """lines = [(t0, t1, "TWO WORDS")] -> an .ass file with one style, two colours."""
    out = out or Path("/tmp/captions.ass")
    acc, wht = rgb_to_ass(accent), rgb_to_ass(white)

    # one style. No border, a shadow that survives a bright plate, no karaoke.
    style = (
        f"Style: Card,{FONT_NAME},{BASE_PX},&H00FFFFFF,&H00FFFFFF,"
        f"{rgb_to_ass((0, 0, 0))},&H96000000,0,0,0,0,100,100,0,0,1,1.6,0,5,0,0,0,1"
    )

    events = []
    for t0, t1, toks in _cards(lines, accent):
        if t1 - t0 < 0.12:
            t1 = t0 + 0.12
        # longest token is the one the eye should land on, and it is the accent
        hero = max(range(len(toks)), key=lambda i: len(toks[i]))
        parts = []
        for i, tok in enumerate(toks):
            col = acc if i == hero else wht   # support words stay quiet
            parts.append(r"{\c" + col + "}" + tok.upper())
        text = r"\N".join([" ".join(parts)]) if len(toks) <= 2 else " ".join(parts)
        px = _fit_px(" ".join(toks), len(toks))
        # one event per card: fade 120 ms in, hold, hard out
        tags = r"{\fs" + str(px) + r"\fad(120,0)\an5\pos(" + f"{FRAME_W // 2},{LINE_Y - 20}" + r")}"
        events.append(
            f"Dialogue: 0,{_ass_time(t0)},{_ass_time(t1)},Card,,0,0,0,,{tags}{text}"
        )

    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {FRAME_W}\nPlayResY: {FRAME_H}\n"
        "WrapStyle: 2\nScaledBorderAndShadow: yes\nYCbCr Matrix: TV.709\n\n"
        "[V4+ Styles]\n"
        "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,"
        "BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,"
        "BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n"
        f"{style}\n\n"
        "[Events]\n"
        "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return out
