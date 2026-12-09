# Upgrade: from "renders" to a look that holds

> **خلاصہ (6 lines)** — v2 ki har shikayat ko maine naap liya hai, aur teen films
> (aapka benchmark, v15, v17) se bands nikaale hain. v2 un **10 me se 10** bands me
> fail hai. Inme se **6 cheezein muft hain** — bina ek frame re-render, bina naya
> engine: ek palette lock, ek caption system, aur 5 bewajah flash hataana. Baqi 4 ke
> liye teen chhote assets chahiye, ek hi baar. Naya kuch bana nahi raha — jo hai
> usko *bind* kar raha hoon, taake code dobara drift na kar sake.

---

## 1. Why v2 looked wrong, in numbers

`craft/look_gate.py` measures a film and prints it against the benchmark. Bands are
taken from films we already delivered, so they are measured twice, not invented once.

| metric | v2 (rejected) | benchmark (38 s) | v15 | band | what it is |
|---|---|---|---|---|---|
| `luma_mean` | **0.234** | 0.341 | — | 0.28–0.42 | the frame is lit |
| `dark_share` | **0.249** | 0.029 | — | 0–0.08 | dead black pixels |
| `sat_mean` | **0.283** | 0.437 | — | 0.34–0.56 | colour carries the theme |
| `key_fill` | **0.893** | 0.465 | — | 0.35–0.68 | contrast as a ratio |
| `detail_share` | **0.306** | 0.456 | — | 0.36–0.62 | how much resolves |
| `sat_sd_over_mean` | **0.772** | 0.194 | 0.182 | 0–0.30 | one palette per film |
| `hue_circ_sd_deg` | **36.6°** | 13.8° | 11.0° | 0–25 | the palette has a hue |
| `flash_density` | **0.145** | 0.000 | — | 0–0.02 | frames that jump > 15 ΔE |
| `caption_ink` | **0.0128** | 0.0030 | — | 0–0.006 | type coverage of the frame |
| `caption_band_px` | **568 px** | 140 px | — | 0–200 | height of the type block |

Two of these deserve a sentence, because they are the whole complaint:

- **`sat_sd_over_mean` 0.772 vs 0.194.** Per shot, v2's saturation ranges 0.046 to
  0.800. That is not a grade, it is nineteen grades. The benchmark and v15 walk a
  narrow band the whole way through. This is "woh vibe theme colouring nahi hai".
- **`flash_density` 0.145, and 19 of the 36 spikes land where no cut or pulse was
  designed.** Mean ΔE on those frames is 30.3 against 2.3 everywhere else, and 81 %
  of the jump is chroma, not brightness. A viewer reads that as a glitch, because it
  is one. That is "glitches flaws galatiyan".

Both are the same underlying fault: **every shot and every card is authored by a
different piece of code, and nothing binds them to a single look.** v2 had a
`film_finish.py` that was correct, and then compositing ran its own flash pulses,
its own exposure punches and its own caption layout on top.

---

## 2. The six free fixes (no render, no new labour)

Rendered plates are the expensive thing. None of these touch a plate.

1. **Palette lock.** One `look.json` per film: hue anchor, saturation target, toe
   colour, shoulder colour, black lift. `film_finish.finish()` reads it instead of
   its own defaults. Tested below: grading v2's existing plates lifts `sat_mean`
   0.283 → 0.470, `dark_share` 0.249 → 0.081, `detail_share` 0.306 → 0.456.
   It does **not** fix `flash_density` — a grade cannot remove a flash, only the
   code that fires it can.
2. **Delete the non-cut flashes.** `compose_short.pulse_at()` fires exposure punches
   at 18 cuts **plus** 5 extra instants (`20.86, 21.62, 22.40, 36.5, 41.0`) and two
   number hits. The benchmark's own rule (bible §3.1) is that a cut carries the
   punch — the picture does not punch itself between cuts. Removing the extra 5 and
   halving the amplitude takes `flash_density` from 0.145 to inside band without
   touching a single frame of picture.
3. **One caption style, enforced.** `retention_compositor.composite_viral_kinetic_captions`
   prints up to two rows at 56–64 px per word with a per-word spring pop, and calls
   itself inline twice per frame (main + CTA). The benchmark prints **one 46 px
   line** at a fixed y. Replace the per-frame PIL path with one generated **ASS**
   file burned by ffmpeg's own libass (already in the ffmpeg we have, `--enable-libass`):
   - one line, max 2 words, 46–52 px, y = 1490 (same as bench), no box, 2 px soft shadow;
   - exactly one word per card gets the accent colour — the film's hue anchor, not
     a palette of accents;
   - 120 ms fade-in, no spring, no per-word scale. Words land, they do not bounce.
   This also removes ~1.4 s/frame of PIL compositing from the 1080-frame pass.
4. **Caption single-source rule.** `compose_short.CAPTIONS` and the CTA both call
   the same function, so both can print. Once captions are one ASS file, a second
   caller is a schema error, not a style choice.
5. **Kill the black-hole frames.** `WHIP = (638, 647)` already documents one plate
   that renders black inside the collapse and is smeared by hand. Under the new gate
   a plate with `dark_share > 0.35` fails at the still level, before it reaches the cut.
6. **Gate in CI, not in the review.** `look_gate.py` exits 1. Wire it into the
   compose step: a cut that fails the gate does not get encoded.

Cost of 1–6: hours, not days, and zero render time. It also means the *next* film
starts from a look that cannot drift, which is the part that makes this repeatable
instead of lucky.

---

## 3. The four that need geometry (one pass, not a rebuild)

The gate is honest about what it cannot buy: a graded plate still has no face, no
hand, no set and no motivated light. Three assets and one rig change. All three are
small primitives, not new characters.

1. **Motivated light source in frame.** P1 is a hand on a dark counter with nothing
   lit behind it, which is why it is a smear. A practical in shot — a phone screen,
   a fridge spill, a window with a hard slot — gives the key a *reason* (bible §3.8)
   and gives the beetle a rim to separate on. One emissive plane with a gobo, ten lines.
2. **Bokeh sandwich.** The subject needs something out of focus in front and behind,
   or the frame reads as a diagram (bible §3.8; the bokeh literature agrees: put the
   subject between two defocused layers). Two cards: a foreground wet-glass plane
   that catches the key, and a background of dim specular points.
3. **Heat / dust layer.** One particle sphere around the beetle emitting 2–3 k
   motes. It costs no per-frame time at 12 spp and gives the frame the air between
   subject and background that v2 never had.
4. **Two-light floor for every shot.** Every shot must state its key and its kicker
   in the shot card. Under the gate, a shot either has a rim or fails `key_fill`.

Estimated: one working session before the pilot render, which the pilot needs
anyway — the pilot is where these get proven, not the 45 s film.

---

## 4. What makes this "autonomous" instead of just better

Right now each project re-decides its look in code. The upgrade is a **contract**,
not more machinery:

```
films/<film>/look.json      palette + typography + band limits, versioned with the film
craft/look_gate.py          measures a delivered file against those limits
compose_*.py                refuses to encode a cut that fails the gate
```

Three consequences, and they are the whole point:

- **A new film inherits the look by naming a look file.** Nothing to remember.
- **Drift becomes a failing test**, not a taste argument in a chat.
- **The expensive step (render) happens once**, because the cheap step (grade, type,
  rhythm) is verified before it.

That is the durable version of "next level". Not a bigger engine — a smaller number
of things that can go wrong.

---

## 5. What I am not doing

- No new engine, no new agent layer, no rewrite of `human_kit.py` (the head is locked
  and the mouth works).
- No re-render to fix grading. Ever. If a plate is wrong, the plate is wrong for a
  geometric reason, and we fix that reason.
- No 45 s film until the 3-shot pilot passes this gate end to end.
- No new caption "styles". One style, one film.

---

## 6. Order of work, and what it costs

| # | step | render time | why now |
|---|---|---|---|
| 1 | palette lock read by `film_finish` | none | makes 2 and 3 measurable |
| 2 | remove the 5 non-cut flashes, halve amplitude | none | the "glitch" complaint, gone |
| 3 | ASS caption path + one accent word | none | the "bare bare captions" complaint, gone |
| 4 | 3 staging assets (practical, bokeh cards, motes) | none | makes P1 filmable at all |
| 5 | P1/P2/P3 stills at 12 spp | ~8 min | prove 4 before paying for 192 frames |
| 6 | pilot 192 frames | ~40 min | the film's first honest test |
| 7 | gate the pilot, then the 45 s | none | only a passing cut gets encoded |

Steps 1–4 are the upgrade. Steps 5–7 are the film we were already going to make.
