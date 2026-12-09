# Look lock — measured result

Delivered file: `projects/bombardier-beetle/pov-swallowed-bomb-45s-locked.mp4`
(45.0 s, 1080×1920, 24 fps, audio bed unchanged — atempo 1.000)

Drive (27.8 MiB review copy):
https://drive.google.com/file/d/1BRuM5_L8MfovKTbUszCEfdeiQ1lv7lMc/view

Same plates as the rejected v2. Same audio. No Blender time. Only the six things
that were code.

## Gate, before and after

| metric | v2 (rejected) | locked (this file) | benchmark | band | |
|---|---|---|---|---|---|
| `luma_mean` | 0.234 | **0.334** | 0.341 | 0.28–0.42 | pass |
| `dark_share` | 0.249 | **0.156** | 0.029 | 0–0.08 | fail |
| `sat_mean` | 0.283 | **0.446** | 0.437 | 0.37–0.59 | pass |
| `key_fill` | 0.893 | **0.757** | 0.465 | 0.35–0.68 | fail |
| `detail_share` | 0.306 | **0.438** | 0.456 | 0.36–0.62 | pass |
| `sat_sd_over_mean` | 0.772 | **0.400** | 0.194 | 0–0.30 | fail |
| `hue_circ_sd_deg` | 36.6° | **33.4°** | 13.8° | 0–25 | fail |
| `glitch_density` | 0.045 | **0.000** | 0.000 | 0–0.02 | pass |
| `cut_contrast` | 3.30 | **3.08** | 1.78 | 0–40 | pass |
| `caption_ink` | 0.0072 | **0.0053** | 0.0045 | 0–0.006 | pass |
| `caption_band_px` | 572 | **244** | 108 | 0–200 | fail |

v2: 10/10 out of band. This file: 5/11.

## What each remaining failure actually is

- **`dark_share` and `key_fill` are a render problem, and grading for them
  destroys the picture.** A sweep over plate contrast and toe strength will meet
  both bands (`contrast 1.08 / black_lift 0.030` → dark 0.000, key_fill 0.659) and
  it *looks worse*: the body cavity goes milky and the black background turns
  grey. Those plates were lit with one source and no fill, so there is no shadow
  information to recover; a grade can only lift the floor or leave it. The fix is
  a fill light and a rim in the 3D scene — three primitives, next step, no rewrite.
- **`sat_sd_over_mean` 0.400 and `hue_circ_sd_deg` 33.4° are set content.** The cut
  genuinely moves between a red mouth, a teal tank, an orange card and a black
  void. The benchmark stays on one hue because it never leaves one leaf. A grade
  can measure this but cannot wish it away; the palette lock moved 0.772 → 0.400
  (and 36.6° → 33.4°), which is most of what is available without repainting sets.
- **`caption_band_px` 244 vs 200** is two lines still landing inside one card
  window when a phrase is long (a six-word line becomes three cards at 64 pt). The
  type itself is now the benchmark's: one line, ≤2 words, 45 px cap, one accent
  word, and coverage 0.0053 against 0.0128.

## The four real wins

1. **Glitches are gone**: `glitch_density` 0.045 → **0.000**. A glitch is now
   defined as an isolated spike with quiet on both sides, so a hard cut cannot be
   mistaken for one. The five undocumented exposure punches were the cause.
2. **The palette stopped wandering**: per-shot saturation spread 0.772 → 0.400.
3. **The frame is lit**: 0.234 → 0.334, detail 0.306 → 0.438.
4. **The type is smaller and calmer**: 572 px → 244 px of band, 0.0072 → 0.0053 of
   coverage, one accent colour instead of four.

## Honest read

This closes the part of "not that level" that was craft-in-code. It does not close
the part that is the picture: the locked cut is the same body-interior footage,
correctly graded and correctly typeset. The character work (hand, face, set) is the
other half and is still the harder one.
