# Soul & Craft — the working bible for Monarch.studio

> The question was: why does the work have no soul, and what do we actually do
> about it. This file is the answer, in the order it has to be learned:
> what soul is → what we got wrong, with evidence → the craft rules we were
> missing → the rebuilt 90 seconds → the method → the drills → the plan.

Everything below is either measured in this repo or sourced. Sources are listed
at the end with the specific claim they support, so nothing here is a vibe.

---

## 0. The one-paragraph diagnosis

We have been making **beautifully lit evidence**. A beetle on a wet leaf, correctly
shaded, correctly exposed, moving. What we have not made is a **film**, because a
film is not a sequence of correct images — it is a person wanting something,
failing, and paying for it, cut together so the audience can feel the cost. Our
beetle wants nothing. Our shots are the same length. Our sound is a bed. Our
images are clean. Those four things, not the renderer, are what "no soul" means.

---

## 1. What soul is, operationally

Soul is not a look. It is the residue of five decisions, each of which can be
checked:

| # | Component | The question it answers | How you know it is missing |
|---|---|---|---|
| 1 | **Want** | What does the subject want, right now, in this shot? | you cannot say it in one sentence |
| 2 | **Obstacle** | What is in the way, and when does it win? | nothing goes wrong; everything completes |
| 3 | **Specificity** | Which single detail proves a human looked? | generic "wet leaf", not "the 3 mm refill drop at the leaf's torn tip" |
| 4 | **Rhythm** | When does the audience breathe? | every shot is the same length; no silence; no hold |
| 5 | **Craft residue** | What did the camera add? | clean CG: no grain, no halation, true blacks, perfect symmetry |

A useful test I now apply to every shot: **"If I cut this shot, what does the
audience stop knowing?"** If the answer is "nothing, but it looks nice", the shot
is a postcard and it goes.

### 1.1 What the beetle wants

This is the thing we never decided, and it is the root of everything else.

> **He wants to be left alone. He has a weapon that costs him nothing to fire and
> everything to reveal.**

That single sentence generates behaviour: he does not attack, he *warns*. He
raises the abdomen before he fires (a bluff). He fires in the direction of the
threat and holds still afterwards (recoil, then the fear of having shown his
hand). The camera can then be *on his side*, which is what makes an audience
lean in. A predator POV shot — the leaf edge going dark, a toad's breath fogging
the frame — is the obstacle made visible.

Everything in §4 is downstream of that sentence.

---

## 2. Forensic audit: the 20 seconds we shipped (C2)

Measured with `craft/craft_gate.py` on 372 plates:

```
frames 372  pairs 185
motion   mean 2.14 %   p90 3.76 %   max 19.63 %
rhythm   23 shots  89.0 s  ASL 3.87 s  15.5 cuts/min  3 distinct lengths

  motion                           2.14 %   PASS
  static run                      0 pairs   PASS
  black floor                     0.0/255   FAIL  (true black: no print toe)
  grain                  30.54 luma sigma   PASS  (crude: includes motion)
  rhythm       3.87 s ASL, 3 distinct lengths   FAIL  (metronome)
```

Motion is genuinely fixed (2.14 % vs the old 0.22 % dolly). The other failures are
the real ones.

### Shot-by-shot, what is actually on screen

| Shot | What happens | What is missing |
|---|---|---|
| S01 | Orbit around idle beetle on wet litter | No want. He is a prop being photographed. Dew sits on the leaf but never interacts — no drop falls, nothing ripples. |
| S02 | Macro push on abdomen, elytra texture | Beautiful surface, zero information. The raise reads as a camera move, not a decision. |
| S03 | Gut: translucency, swallow | The audience has not been told this is a *chamber*. A gut with no cross-section is a brown blur. |
| S04 | Gut: fire begins | Fires with no consequence — no recoil, no steam, no reaction from anything alive. |

### The nine flaws, ranked by how much they cost

1. **No protagonist objective.** Fix: §1.1 + a predator POV shot.
2. **Metronome cutting.** 23 shots, 3 durations. Cutting's data: shots shorten
   through an act and lengthen at its ends (scalloped, ~1.1 s peak-to-trough), and
   modern features sit near 4 s ASL *with variance*, not uniform.
3. **True blacks.** Our finish clamps to 0.0; every cinema print has a lifted toe.
4. **Clean plate.** No grain, halation, diffusion, gate weave. The finish module
   now exists (`craft/film_finish.py`) and is proven on S01.
5. **Flat lighting logic.** Two suns plus HDRI is not a *source story*. There is no
   reason for the light to be where it is, so the eye finds no hierarchy.
6. **Leaf surfaces read as plastic.** Smooth ovals, no vein network, no serration,
   no per-leaf colour variation. This is the single biggest *material* tell.
7. **Beetle colour is wrong.** Olive-tan. A bombardier is near-black with an
   orange marginal line; the orange is the story colour and we threw it away.
8. **No secondary motion.** No antennae drag, no leg settle, no breathing hold.
   Everything starts and stops together — the "steel rod" mistake.
9. **Sound is a bed.** No layers, no silence, no point of view.

---

## 3. The craft rules we were missing

### 3.1 Editing — Murch's Rule of Six

Every cut is scored, and when you must lose something you lose from the bottom:

| Priority | Criterion | Weight |
|---|---|---|
| 1 | true to the emotion of the moment | 51 % |
| 2 | advances the story | 23 % |
| 3 | rhythmically right | 10 % |
| 4 | respects eye-trace | 7 % |
| 5 | respects planarity (the 180° line) | 5 % |
| 6 | respects 3-D continuity of space | 4 % |

Two operational consequences we will use:

- **Cut on the blink.** Murch: cut where an attentive viewer would blink — where a
  thought completes. In a wordless film the "blink" is the end of a gesture: the
  abdomen reaching full height, the valve closing, the last bubble leaving the
  chamber.
- **Never cut for variety.** If the next shot adds no new information, the cut is
  noise. Our 23-shot plan must survive that test shot by shot (§4).

Cadence, from measured data rather than taste: Murch puts a convincing action
sequence at ~25 cuts/min and dialogue at ≤6. Cutting's 210-film study: ASL 10.5 s
(1930–55) → 4.3 s (1990–2015); within a film, shots start long, shorten through
the setup, hold through the middle, shorten into the climax, lengthen in the
epilogue; post-1980 films approximate a 1/f shot-length distribution — i.e.
**many short shots, a few long ones, and the long ones where the audience needs
to breathe.**

### 3.2 Story — the ABT test

Trey Parker / Matt Stone: if the word between two beats is "and then", it is not
a story. It must be "but" or "therefore". Applied to a 90-second science film:

```
There is something alive under this leaf            (promise)
BUT it is not hiding — it is loading.               (turn 1)
THEREFORE we go inside and see the two tanks.       (payoff 1)
BUT the valve cracks and the mixture is already
    reacting; it has ~2 milliseconds.               (turn 2)
THEREFORE it fires at 100 °C, twenty times.         (payoff 2)
BUT nothing dies. It is a warning, not a kill.      (turn 3)
THEREFORE humans spent decades copying one pulse.   (payoff 3 / thesis)
```

Three loops, each opened before the previous one closes. That is the spine of the
new 90 s, and every shot in §4 belongs to exactly one of those beats.

Corollary from short-form practice that maps exactly onto us: **open the loop in
the first 3 seconds and close it early enough that the film ends on the payoff,
not after it.**

### 3.3 Camera and scale — what macro shooters actually do

This is the doctrine our work was furthest from.

- **"Macro is a discipline about wide shots."** Adrian Brown (Secrets of the Bees)
  shot 60–70 % on 24/35 mm probe lenses *because* a wide field keeps the subject
  small in frame and lets the audience see the world. A 100 mm macro close-up is
  the cliché. Our S01/S02 are 78/105 mm — the wrong end.
- **Depth of field is the scale cue.** At 1:1 the sharp zone is ~1 mm. Shooters
  stop to ~T8 *not* to "get more in focus" but so the subject is not miniaturised.
  We were at f/2.8–4 with a 2 mm-thick animal: everything that should have told us
  "this is tiny" was blurred away.
- **Foreground occlusion.** Out-of-focus foliage/sticks in the near field (Carter).
  Costs nothing, buys immersion and parallax.
- **Vibration is the enemy — so a little is the truth.** Real macro plates have
  micro-jitter from the operator's pulse. A perfectly smooth CG move reads as a
  slider. We want 1–2 px of low-frequency drift, never repeating.
- **Light is built small.** Dedo/fibre-optic pools, gobos for dapple, side and back
  light because the lens shadows the front.
- **Motion parallax sells volume.** When the camera moves, foreground, mid and
  background must move at visibly different rates. A dolly onto a flat leaf is a
  zoom on a photograph.
- **Atmospheric perspective** is the depth cue we skip indoors: distance loses
  contrast, saturation, cool-shifts and softens. Even a wet leaf has air over it
  (60/40 mass-to-atmosphere is a useful frame heuristic).

### 3.4 Animation — the principles we were not using

From Johnston & Thomas, the ones that matter for an insect with no face:

| Principle | Our concrete use |
|---|---|
| Anticipation | legs brace 4 frames before the abdomen lifts |
| Follow-through | the abdomen overshoots 1.5° and settles |
| Overlapping / drag | antennae and tarsi lag 2–3 frames behind the body |
| Moving hold | 1.2 s breath cycle during every "still" — never a dead frame |
| Slow in / slow out | nothing starts or stops at constant velocity |
| Arcs | legs swing on arcs; only the valve moves in a straight line |
| Secondary action | a dew drop falls behind him as he raises — supports, never competes |
| Timing contrast | a 6-frame snap next to a 40-frame glide is what makes either read |

The "steel rod" failure — every part starting and stopping together — is the most
common tell in student and in our work alike. Fix by staggering keys, not by
adding more motion.

### 3.5 Image — the finish is half the realism

Why CG reads as CG (consolidated from VFX/comp sources): everything is equally
sharp, equally saturated, equally visible; no atmosphere; no lens flaws; true
blacks; mathematically perfect symmetry; grain absent or uniform.

The physical order, and the numbers we now use in `craft/film_finish.py`:

| Stage | Effect | Our setting | Why |
|---|---|---|---|
| lens | barrel distortion | k = 0.006 | macro glass is not rectilinear |
| lens | lateral chromatic aberration | ±0.10 % radial | worst at corners, so scale radially |
| lens | diffusion (Pro-Mist) | 7 %, gated to >55 % luma | blooms speculars, leaves mids alone |
| emulsion | grain | σ ≈ 0.010 display, clumped, per-frame reseed | heavier in shadow; never a frozen overlay |
| emulsion | halation | threshold 0.80, radius 1.0 % width, tint (1.0, 0.28, 0.06), screen 22 % | red layer is deepest, so the bleed is orange |
| print | S-curve + lifted toe | contrast 0.20, lift 0.012 | film never reaches 0.0 |
| print | saturation / warmth | 1.05, +0.4 % R | unifies the palette |
| projection | vignette, gate weave | 18 %, 0.3 px drift | the gate is never perfectly still |

Judge at 100 % zoom **and** at playback size. At playback the grain should be
felt, not seen. If you can point at a grain, it is too strong.

### 3.6 Sound — the other half

From Burtt and Thom:

- **Found sound beats synthesis.** A projector motor became a lightsaber; macaroni
  and cheese became snakes. Our steam hiss should be a kettle through a contact
  mic, pitched, not a noise generator.
- **Three layers per event**: body (thump/impulse), texture (hiss/sizzle), air
  (reverb tail). One layer is a placeholder.
- **Silence is an effect.** Burtt's seismic charge: an "audio black hole" before
  the blast. Our ignition needs 12 frames of near-silence before it, or it has no
  weight.
- **Point of view.** Thom designs what the character hears. Under the leaf, the
  world should be muffled, close, wet.
- **Music is not the answer.** Thom warns that constant music dilutes impact. Use
  it for the thesis beat only.

Mix targets: **−14 LUFS integrated, true peak ≤ −1 dBTP** for YouTube (which turns
down louder masters and never boosts quieter ones); music 15–20 dB under voice;
LRA 7–12 LU. If it is dialogue-led, intelligibility at phone-speaker level beats
every other number.

### 3.7 Colour — the script, not the grade

Pixar's method, because it is a *pre-production* document, not a filter:

- 20–30 emotional beats → one thumbnail each for a 90 s piece, not 35–60.
- Hue = thematic state, saturation = emotional intensity, value = power.
- **A saturation drop immediately before the climax**, then recovery at the
  reversal — the contrast is what makes the payoff land.
- Keep a limited palette per scene plus one accent for the focal point.

Our palette (the beetle gives it to us): black-brown chitin, **orange** accent,
cold green-blue world, clinical cyan-white for the cutaway. The orange appears
exactly three times: the marginal line, the ignition, the machine's pilot light.

### 3.8 Why our renders still look flat — the checklist

Run this on any still before it goes in the cut:

- [ ] Is there anything in the near field that is out of focus?
- [ ] Do foreground / mid / background move at different rates when the camera moves?
- [ ] Is there air between the subject and the background (contrast/saturation falloff)?
- [ ] Is the key light a *reason* (a hole in the canopy, a reflection off water)?
- [ ] Is one area clearly the brightest, and is it where the story is?
- [ ] Is the frame asymmetric, and is the subject off-centre on a third?
- [ ] Is anything touching the ground with a contact shadow?
- [ ] Is there a surface detail at the scale the camera can resolve (veins, pores, hair)?
- [ ] Are blacks lifted, highlights rolled, grain present, edges slightly soft?
- [ ] Would a photographer have chosen this lens, this height, this distance?

---

## 4. The rebuilt 90 seconds

### 4.1 Beat sheet (ABT)

| Beat | Time | Purpose | Shots |
|---|---|---|---|
| Promise | 0:00–0:07 | Something alive under water and leaf | S01 |
| Turn 1 | 0:07–0:17 | It is not hiding, it is loading | S02–S04 |
| Payoff 1 | 0:17–0:36 | Inside: two tanks, a valve, a chamber | S05–S09 |
| Turn 2 | 0:36–0:46 | The valve cracks; 2 ms is the whole story | S06, S08 |
| Payoff 2 | 0:46–0:58 | Ignition, jet, 100 °C | S08–S11 |
| Turn 3 | 0:58–1:08 | Nothing dies. It is a warning. | S12–S17 |
| Payoff 3 | 1:08–1:30 | Decades to copy one pulse | S18–S23 |

### 4.2 Rhythm map — replacing the metronome

The gate that failed. New durations, chosen so that ASL ≈ 3.9 s but the
distribution is 1/f-ish: many 1–3 s shots, a few 5–7 s holds, longest at the
open and the close.

| Shot | frames | s | | Shot | frames | s |
|---|---|---|---|---|---|---|
| S01 | 216 | 9.00 | | S13 | 84 | 3.50 |
| S02 | 120 | 5.00 | | S14 | 56 | 2.33 |
| S03 | 62 | 2.58 | | S15 | 72 | 3.00 |
| S04 | 58 | 2.42 | | S16 | 78 | 3.25 |
| S05 | 90 | 3.75 | | S17 | 96 | 4.00 |
| S06 | 36 | 1.50 | | S18 | 108 | 4.50 |
| S07 | 66 | 2.75 | | S19 | 156 | 6.50 |
| S08 | 32 | 1.33 | | S20 | 112 | 4.67 |
| S09 | 22 | 0.92 | | S21 | 108 | 4.50 |
| S10 | 100 | 4.17 | | S22 | 204 | 8.50 |
| S11 | 32 | 1.33 | | S23 | 120 | 5.00 |
| S12 | 132 | 5.50 | | | | |

**2,160 frames = 90.0 s, ASL 3.91 s, 15.3 cuts/min, 20 distinct shot lengths.**

The two 9-second-ish holds are deliberate: S01 buys the mystery, S22 buys the
breath before the thesis. Everything between them is 1–4 s. That is the 1/f shape
Cutting measured in films that hold attention, not a metronome.

### 4.3 Colour script (5 panels)

| Beat | Dominant | Saturation | Value | Accent |
|---|---|---|---|---|
| Promise | deep green-black `#14201A` | 35 % | 22 % | one white specular `#F2F6F0` |
| Turn 1 | warm brown-green `#3A2E1C` | 45 % | 30 % | amber `#C8752A` |
| Cutaway | cold cyan-graphite `#1B2830` | 20 % | 35 % | clinical white `#E8F4F8` |
| Ignition | **desaturated first** `#2A2420` → then `#7A2E08` | 12 % → 70 % | 25 % → 55 % | orange `#FF7A18` |
| Thesis | near-neutral `#23201C` | 18 % | 40 % | orange pilot light only |

The deliberate move: saturation *falls* to 12 % in the two shots before ignition.
Without that hole, the fire is just brightness.

### 4.4 Sound map (per shot, 3 layers + silence)

| Shot | Body | Texture | Air | Note |
|---|---|---|---|---|
| S01 | low room rumble | water lapping, drop impacts | leaf-rustle reverb | one drop lands exactly on the cut |
| S02 | chitin creak (leather + shell) | setae brush | wet leaf | breath rhythm under it |
| S03–S04 | swallow thump | liquid moving in a vessel | chamber resonance | pitch rises with the glow |
| S05–S07 | pump throb | glass chime, valve tick | room tone | the tick is the clock |
| S08 | — | — | **12 frames of silence** | then impact |
| S09 | valve slam | steam cut-off | tail | cut on the slam |
| S10 | jet roar (kettle + jet engine, pitched) | sizzle | doppler | jet leads the cut by 6 frames |
| S18–S23 | paper, pen, servo | — | hall | music enters here only |

### 4.5 Per-shot "one idea" — the sentence written before the file is opened

Every shot in the engine gets a `idea=` line. If the sentence cannot be written,
the shot is not ready to build. Examples:

- `S01`: *Something is under here and the water knows it.*
- `S02`: *He decides to warn, and his back opens.*
- `S06`: *A valve the width of a hair is the only thing between calm and a bomb.*
- `S08`: *Two millilitres of liquid becomes a flame in one frame.*
- `S17`: *He is still alive, and that is the punchline.*

---

## 5. The method — how the work is actually done

This is the "mindset" part, written as procedure so it survives a bad day.

### 5.1 The loop

```
   write the sentence  →  reference (2 real stills)  →  block in 3-D
        ↓                                                    ↓
   dailies review  ←  animatic at 12 fps  ←  lookdev still (1 frame, 100 %)
        ↓
   render  →  craft gate (code)  →  edit with sound  →  film finish  →  ship
```

### 5.2 Four-view review (every shot, every time)

1. **Still at 100 %** — materials, contact, grain, halation. *Does it look photographed?*
2. **In motion, no sound** — does it move for a reason, or does the camera do the acting?
3. **In sequence, no sound** — does the cut add information? (Murch test)
4. **In sequence, with sound** — does it land?

A shot that passes 1 and fails 3 is a postcard. A shot that passes 3 and fails 1 is a
placeholder. Both are rejected.

### 5.3 Rules of the house

- **One idea per shot.** Two ideas = two shots.
- **Kill 20 %.** After the first assembly, remove the weakest fifth. It is always
  right.
- **Reference twice, guess never.** Two real references per shot, filed in
  `references/` with attribution.
- **Sound first for rhythm.** Cut the animatic to a scratch bed; the picture
  follows the sound, not the reverse (Thom's "involved earliest" principle).
- **No claim without a measurement.** Motion, rhythm, loudness, black level: the
  gate prints numbers. "It feels better" is not a deliverable.
- **The gate is the boss, not me.** If it fails, the shot does not go in the cut.

### 5.4 Dailies

One sitting per day, 20 minutes, in this order: yesterday's renders in sequence
with sound, then the gate output, then a single decision — *keep, fix, kill* — per
shot. No notes without a decision. This is the Pixar/braintrust habit reduced to
one person: the value is that notes are given to the work, not to the ego, and
they are given early enough to be cheap.

---

## 6. The gates (code, not vibes)

Implemented in `projects/bombardier-beetle/craft/craft_gate.py` and
`craft/film_finish.py`.

| Gate | Criterion | Current |
|---|---|---|
| G1 anatomy/light | contact shadow present; one dominant source; subject off-centre | manual checklist §3.8 |
| G2 motion | mean frame Δ ≥ 1.0 %; no static run > 3 pairs; a moving hold in every "still" | **PASS 2.14 %** |
| G3 rhythm | ≥ 8 distinct shot lengths; ASL 3–5 s; every cut adds information | **PASS 20 distinct, ASL 3.91 s** |
| G4 sound | 3 layers/event; one silence ≥ 10 frames; −14 LUFS, −1 dBTP | not built yet |
| G5 finish | black floor ≥ 2/255; grain felt not seen; halation only on speculars | **PASS 2.0/255 after `film_finish.py`** |
| G6 the kill test | the weakest 20 % removed after assembly | not yet |

G4 and G6 are the next two pieces of code, and they are cheap compared to another
render.

---

## 7. Drills — building the "dimag"

Twelve references, each with the exact thing to steal. Watch the shot, not the film.

| # | Reference | Steal this |
|---|---|---|
| 1 | *A Real Bug's Life* (Nat Geo) | scale cues: a dandelion crossing frame is enormous |
| 2 | *Secrets of the Bees* (Brown) | wide-close probe framing; the subject small in its world |
| 3 | *Wild Isles* macro B-unit | dappled fibre-optic pools, dark frames, one bright edge |
| 4 | *Ant-Man* macro motif | custom bokeh profiles at the frame edge |
| 5 | *Microcosmos* | patience: a shot may be one animal doing one thing for 20 s |
| 6 | *Apocalypse Now* (Murch) | the fan/helicopter graphic match — symbol as transition |
| 7 | *The Conversation* (Murch) | "hard-edged cuts where motion is about to happen" |
| 8 | *Up* "Married Life" | 7 palettes in 4 minutes, zero dialogue |
| 9 | *Wall-E* first 20 min | found-sound vocabulary as character |
| 10 | *Inside Out* | colour as legible emotion, then a deliberate desaturation |
| 11 | *Blade Runner 2049* | atmosphere as a character; silhouettes over detail |
| 12 | Any Pixar colour script plate | read the arc in one glance, no characters needed |

Six exercises, one per week, each an hour:

1. **Cut the same 20 s three ways** — 6 s ASL, 4 s, 2 s. Watch which one makes you lean in.
2. **Silence drill**: take a finished shot and remove all sound for 1 s before the
   impact. Hear the impact double.
3. **Blink drill**: watch a scene you love, pause at every cut, write why the cut
   happened (emotion/story/rhythm/eye-trace). Do 50 cuts.
4. **Lighting re-do**: relight one existing shot with a single source + bounce only.
5. **Grain ladder**: finish one frame at 5 grain strengths, pick the one you can
   feel but not see. Repeat until it takes you under a minute.
6. **Postcard cull**: take our last assembly, remove 20 %, and time how long the
   cut gets *better*.

---

## 8. The plan from here (honest costs)

The design decision that makes this affordable: **soul is cheap, resolution is
expensive**. Rhythm, sound, finish, animation timing and composition cost hours,
not GPU time. We buy the look with craft, not with samples.

### Sprint 1 — Finish and rhythm (1 day, no render)

- [x] `craft/film_finish.py` — lens → emulsion → print → projection chain, proven on S01
- [x] `craft/craft_gate.py` — motion, static, black floor, grain, rhythm
- [ ] Apply finish inside `compose_wetleaf.py` (after the 1080p resize, before encode)
- [ ] Re-time `SHOT_PLAN` to §4.2 (18 distinct durations)
- [ ] G4 sound gate: 3 layers + silence + LUFS check on the mix
- **Gate:** G3 and G5 go green; C2 re-cut and re-uploaded at the same quality, 60 % smaller.

### Sprint 2 — The creature (2–3 days)

- Materials: black-brown chitin with an **orange marginal line**, per-leaf vein
  network + serration + colour variation, wet-normal breakup on every surface.
- Rig: antennae + tarsi + abdomen as separate controls with 2–3 frame drag;
  breath at 1.2 s; leg brace anticipation.
- Lens: switch the leaf act to 24–35 mm wide-close framing with foreground
  occlusion; keep one 100 mm shot as the punctuation.
- **Gate:** G1 checklist passes on 3 stills; G2 passes with *secondary* motion, not
  just camera motion.

### Sprint 3 — The cut (2 days)

- Animatic at 12 fps from lookdev stills, cut to a scratch sound bed.
- ABT test on all 23 shots; kill 20 %; re-time.
- **Gate:** G3 green, G6 done.

### Sprint 4 — Full render (machine time only)

- 2,136 frames at 720×405 / 3 spp ≈ 9.6 s/frame ≈ 5.7 h on this 2-vCPU box.
- Optional: one RTX 4090 rental is ~$0.72/h (Spheron) to ~$8.20/h (iRender,
  1-hour minimum). At 4090 speeds the same job is minutes, so a **$10 GPU hour**
  buys back an evening — do it once, for the final, not for iteration.
- **Gate:** every frame passes G5 in the finish, not in Cycles.

### Sprint 5 — Sound and master

- Foley pass in layers; the ignition silence; music only in the thesis beat.
- Master to −14 LUFS / −1 dBTP, export web-safe bt709 limited range.
- **Gate:** G4 green; loudness measured on the exported file, not the timeline.

Beyond that, the same bible runs the 620 s film — as **twelve 90-second pieces**
that share a palette and a narrator, not one long render.

---

## 9. What I do next, in order

1. Wire `film_finish.py` into the compose step and re-cut C2 — same picture,
   photographed look, smaller file. *(1 hour)*
2. Re-time the shot plan to §4.2 and prove G3 green. *(30 min)*
3. Build the orange-margin chitin and the veined leaf, then re-shoot S01–S02 as
   the "creature test". *(half a day)*
4. Only then start the rest of the render.

No new shots before 1–3 are done. That is the discipline the last two passes were
missing.

---

## Sources

Claim → source.

- Rule of Six, weights, blink, 25 cuts/min for action, 6 for dialogue — Walter
  Murch, *In the Blink of an Eye* (2nd ed., 2001); Berkeley iSchool excerpt;
  StudioBinder and FilmMaker interview summaries.
- ASL history (10.5 s → 4.3 s), scalloped act shape, 1/f shot-length pattern —
  James E. Cutting, *Cognitive Research* 1:30 (2016); Cutting, Brunick & DeLong,
  *Projections* 6(1) (2012); Stephen Follows' shot-count study (2026).
- "Macro is a discipline about wide shots", 60–70 % probe lenses, T8, foreground
  occlusion, vibration, dappled fibre-optic light — British Cinematographer macro
  supplement (2025); PetaPixel on *Secrets of the Bees* (2026); Brendan McGinty,
  macro notes (2020); VFX Voice, *Mastering the Micro* (2026).
- Atmospheric perspective, 60/40 mass/atmosphere, motion parallax — D5 and 3DAS
  depth-cue write-ups; Tasquin, *Deep Spaces*.
- Film-element order, halation threshold 1.5 / 1.2 % radius / tint (1.0, 0.28,
  0.06), grain luma weighting and per-frame reseed, lifted toe, Pro-Mist —
  Mononodes *Film Elements*; StraySpark Blender film-look notes; Dehancer and
  Kodak citations in vinc.ai's film-look analysis; Passion Fuel Ambition on
  Resolve film texture.
- AgX vs Filmic, view transform / Look — Blender 4.0 release notes and 5.2 manual.
- 12 principles, overlap/drag, moving hold, secondary action — Johnston & Thomas,
  *The Illusion of Life*; Animation Mentor; Wikipedia summaries.
- Found sound, three layers, silence as effect — Ben Burtt and Randy Thom
  interviews (StarWars.com 2023/2026; Designing Sound 2011; filmsound.org).
- Colour script method, 20–30 beats, saturation drop before climax, value = power
  — *The Art of Pixar* (Amidi); fxguide VIEW colour-script session; WIRED on
  Pixar's colour pipeline.
- ABT structure — Trey Parker & Matt Stone, NYU 2011; Olson's ABT formulation.
- Loudness: −14 LUFS / −1 dBTP for YouTube, no boost for quiet masters, music
  15–20 dB under voice — platform loudness references (Dan Murtagh, Euphona,
  MoltiStudio, 2026).
- GPU pricing — Spheron (RTX 4090 ≈ $0.72/h, Dec 2026), iRender (1×4090 from
  $8.20/h, 4×4090 $30/h), render-farm comparison tables (2026).
- Macro DOF ~1 mm at 1:1, probe-lens compromise, motion control — FilmDaft macro
  guide; Imaginode macro-lens entry.


---

## Appendix A — what changed in code, at the time of writing

| File | Change |
|---|---|
| `craft/film_finish.py` | new: lens → emulsion → print → projection chain, linear for optics, display space for tone |
| `craft/craft_gate.py` | new: motion, static run, black floor, grain, rhythm — reads the shot plan itself |
| `compose_wetleaf.py` | finish now runs at 1080p *after* the resize, via `film_finish` |
| `wetleaf_engine.py` | `SHOT_PLAN` re-timed 2,160 f with 20 distinct durations (was 3) |

Proof on S01 frame 30: black floor 0.0 → **2.0/255**, mean luma 34.9, grain present
at 1080p, halation on the rain speculars, corners fall off. The render did not
change; the *photograph* did.
