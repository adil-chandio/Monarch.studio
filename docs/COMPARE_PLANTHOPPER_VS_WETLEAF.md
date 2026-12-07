# Planthopper v17 vs Wet Leaf — measured, side by side

Reproduce:

```bash
.venv/bin/python3 scripts/compare_films.py \
    --a media/planthopper-gears-v17-ultra-full-film.mp4 --film-a films/planthopper-gears-v17.json \
    --b media_tmp/wet-leaf-90s-audit.mp4 --film-b films/wet-leaf.json \
    --json benchmarks/compare_planthopper_vs_wetleaf.json \
    --sheet benchmarks/compare_planthopper_vs_wetleaf.png

.venv/bin/python3 scripts/floor_gate.py \
    --reference media/planthopper-gears-v17-ultra-full-film.mp4 --ref-film films/planthopper-gears-v17.json \
    --candidate media_tmp/wet-leaf-90s-audit.mp4 --film films/wet-leaf.json
```

Both decoded at the same short-side resolution, so a portrait cut and a landscape cut are
measured on the same footing. Nothing below comes from a render log.

| metric | Planthopper v17 | Wet Leaf | delta |
|---|---|---|---|
| raster | 1080×1920 (vertical) | 1920×1080 | — |
| fps · duration | 30 · 76.6 s | 24 · 90.0 s | — |
| shots · unique scenes | 20 · 10 | 23 · 9 | similar |
| ASL | 3.83 s | 3.91 s | +2 % slower |
| cuts/min | 14.9 | 14.7 | flat |
| longest shot | 8.07 s | 9.00 s | +11 % |
| shots over 3 s | 9 / 20 (45 %) | 14 / 23 (61 %) | +16 pts |
| **endpoint motion, mean** | **0.1372** | **0.0179** | **7.7× less** |
| **endpoint motion, median** | **0.1250** | **0.0150** | **8.3× less** |
| shots below 0.008 | 0 | 6 | — |
| gap ratio (mean) | 4.78 | 3.65 | less real motion |
| static share | 0.0 % | 2.2 % | — |
| LUFS · true peak · LRA | −14.02 · −1.01 · 1.5 | −14.08 · −2.85 · 5.7 | — |
| saturation · black floor · grain | 0.466 · 0.0 · 15.4 | 0.421 · 1.7 · 17.0 | — |

## The one line that settles it

**The best Wet Leaf shot (0.0456, S06) is below the worst Planthopper shot (0.0587, S07).**
Every one of the 23 Wet Leaf shots sits under the floor set by the weakest shot of the film
it was supposed to beat. Not one exception.

## What the gap is made of

Planthopper per-shot endpoint motion: 0.0587 – 0.2633 across all 20 shots — 2.3 s average
shots with a subject that actually crosses frame, four separate act engines, motion blur on.
Wet Leaf: 0.0014 – 0.0456, 3.9 s average, six shots effectively frozen (S03, S04, S09, S20,
S21, S22 at 0.0014–0.0061), one builder (`animate_section`) shared by 20 of its shots, and a
camera that drifts without anything in the world changing.

Cut rate and shot length are almost identical. That is exactly why the film *looked*
competently edited and still felt dead: the editing matched, the motion did not.

## What I did wrong

1. **I never ran this comparison.** The standing instruction was "level must go up, never
   down". I built gates that check a film against its own cards and never a gate that checks
   it against the film it has to beat. A rule that is not executable does not exist.
2. **The "8/8 gates" I reported measured the wrong things** — loudness, black floor, grain,
   ASL, cut count. All of those are *delivery hygiene*. Wet Leaf passes every one of them
   and is still 7.7× deader than the previous film. Clean delivery of a worse film.
3. **The verdict was available on day one** and I spent the next rounds building
   infrastructure around it instead of naming it in one line: *every shot is below the
   previous film's weakest shot.*

## The rule, now executable

`scripts/floor_gate.py` derives its thresholds from the reference film, not from taste:

| test | Wet Leaf result |
|---|---|
| floor — every shot ≥ reference's weakest shot (0.0587) | **FAIL, 23/23 below** |
| pace — ASL ≤ reference ASL (3.83 s) | **FAIL, 3.91 s** |
| coverage — share of shots over 3 s ≤ reference + 10 pts | **FAIL, 61 % vs 45 %** |

`VERDICT: LEVEL DROPPED — do not ship`, exit 1. That is the gate that should have run before
a single frame of Wet Leaf was rendered, and it is the gate any next film has to clear.
