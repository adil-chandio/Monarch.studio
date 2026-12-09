# Full craft comparison — Planthopper v17 vs Wet Leaf

Picture, animation, editing, sound. Both files decoded from the delivered encodes at the same
measurement scale; nothing read from render logs.

```bash
.venv/bin/python3 scripts/compare_craft.py \
    --a media/planthopper-gears-v17-ultra-full-film.mp4 --film-a films/planthopper-gears-v17.json \
    --b media_tmp/wet-leaf-90s-audit.mp4 --film-b films/wet-leaf.json \
    --json benchmarks/craft_compare.json --timeline benchmarks/craft_timeline.png
```

`benchmarks/craft_timeline.png` is the whole argument in one image: blue is picture motion per
second, orange is sound level per second. Planthopper is a continuous plateau on both. Wet Leaf
is a thin line with isolated spikes and long dead stretches.

## 1. Visuals

| metric | Planthopper | Wet Leaf | read |
|---|---|---|---|
| mean luma | 0.291 | **0.134** | 2.2× darker |
| contrast (luma sd) | 0.198 | 0.182 | flat |
| **shadow load (frame under 6 %)** | **11.2 %** | **46.9 %** | half the frame is near-black |
| highlight load | 0.9 % | 2.1 % | wet leaf has more blown speculars |
| saturation | 0.466 | 0.421 | slightly duller |
| warm/cool (R/B) | 1.351 | 1.506 | wet leaf leans orange |
| **detail share (frame carrying texture)** | **76.7 %** | **51.4 %** | a third of the image carries nothing |
| detail per frame | 0.0154 | 0.0118 | 23 % less information |
| black floor /255 | 0.0 | 1.7 | — |
| grain sigma | 15.4 | 17.0 | — |
| luma flicker per frame | 0.111 | 0.079 | less happening |

**Read:** Wet Leaf is not "moody", it is under-information. 47 % of every frame sits below 6 %
luma and only half the frame carries detail, against three quarters in Planthopper. When half
the picture is black and the other half is smooth, the eye has nothing to land on — no amount of
grain or grade fixes that.

## 2. Animation

| metric | Planthopper | Wet Leaf | ratio |
|---|---|---|---|
| **motion per frame** | **8.33** | **2.78** | **3.0×** |
| **dynamic degree (pixels changing per second)** | **63.5 %** | **23.5 %** | **2.7×** |
| camera travel (frame-widths/s) | 0.0968 | 0.0619 | 1.6× |
| subject residual (motion a translation cannot explain) | 7.44 | 4.35 | 1.7× |
| motion variance / jerkiness | 2.62 | **6.01** | wet leaf is 2.3× more erratic |
| **longest still run** | **0.87 s** | **8.46 s** | 10× |

**Read:** Planthopper moves 3× more per frame and 2.7× more of the screen changes, and it never
stops for longer than 0.87 s. Wet Leaf has an **8.5-second stretch where essentially nothing
moves**, and what motion it does have is uneven — variance 6.01 means a few busy moments and long
dead ones instead of a sustained floor. This is the same finding as the floor gate, from a
different angle.

## 3. Editing

| metric | Planthopper | Wet Leaf |
|---|---|---|
| shots | 20 | 23 |
| ASL · sd | 3.83 s · 1.91 | 3.91 s · 2.06 |
| cut rate /min | 14.9 | 14.7 |
| **cut strength vs average frame change** | **1.65×** | **0.63×** |
| **cuts landing on an audio onset** | **14 / 19 (74 %)** | **9 / 22 (41 %)** |

**Read:** the cut *rate* is identical — that is why the film looks competently edited. The cut
**strength** is not: in Planthopper a cut is 1.65× a normal frame change, so it snaps; in Wet
Leaf a cut is 0.63× — quieter than the motion around it, so the cut disappears. And only 41 % of
Wet Leaf cuts land on a sound event against 74 %. Editing without hits is arithmetic, not rhythm.

## 4. Sound design

| metric | Planthopper | Wet Leaf | read |
|---|---|---|---|
| loudness · LRA | −14.02 LUFS · 1.5 | −14.08 LUFS · 5.7 | level matched, dynamics not |
| **event rate (onsets/s)** | **4.57** | **0.93** | **5× fewer sounds** |
| spectral centroid | 1437 Hz | **7472 Hz** | wet leaf is 5× brighter |
| spectral flatness (noise vs tone) | 0.035 | 0.110 | wet leaf reads as hiss |
| band sub 20–60 Hz | 14.3 % | 23.5 % | — |
| band bass 60–250 Hz | **53.8 %** | **14.3 %** | planthopper has body |
| band low-mid 250–800 | 28.1 % | 2.1 % | — |
| band mid 0.8–2 k | 2.2 % | 17.6 % | — |
| band presence 2–5 k | 0.7 % | 20.9 % | — |
| band air 5–12 k | 0.9 % | **21.5 %** | wet leaf is top-heavy |
| stereo width (side/mid) | 0.369 | 0.371 | same |
| crest factor | 14.8 dB | 16.4 dB | — |
| silence share | 0.6 % | 1.5 % | — |

**Read:** Planthopper's mix is 82 % below 250 Hz — weight, room, body — with almost nothing above
5 kHz, and **4.6 sound events per second**. Wet Leaf is the inverse: 14 % bass, 42 % above 2 kHz,
and **one event per second**. That is the difference between a designed track and a hiss bed with
a few thumps. The loudness is identical (−14), which is exactly why the old delivery gate passed
it: it was measuring level, not design.

## 5. What this adds up to

| family | gap |
|---|---|
| visuals | 4× more of the frame in shadow, 1.5× less of it carrying detail |
| animation | 3× less motion, 10× longer dead stretch |
| editing | cuts at the same rate but half the strength, half as often on a hit |
| sound | 5× fewer events, 82 % → 14 % bass weight, 6× more air |

Plot with motion and sound per second (`craft_timeline.png`) says the same thing without a
single word: one film is an event stream, the other is a slideshow with a hiss.

## 6. Caveats, stated

- `typography frames` (13.6 % vs 46.4 %) is a *proxy* for bright hard-edged mass and cannot tell
  text from blown speculars — it is not used in any conclusion above.
- `subject residual` is a translation-model estimate; it under-reports rotational camera moves.
- Band percentages are content, not level, so they are comparable here because both files sit at
  −14 LUFS. They are not a target curve.
- This measures the delivered files. It cannot hear whether an idea was good — only whether the
  craft underneath it is present.
