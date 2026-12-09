# Writing a script for Monarch (`.mst`)

You write **one text file**. The compiler turns it into the two files the rest of
the pipeline runs on — a `plan.json` (creative level, scored before any render)
and a `film.json` (shots, frames, audio, gates) — and it **refuses** the script
when the script is not yet a script.

```bash
# lint only — safe, reads the registry, writes nothing outside /tmp
.venv/bin/python3 scripts/monarch.py script my-film.mst

# compile for real
.venv/bin/python3 scripts/monarch.py script my-film.mst --write --out-dir films
```

Copy `projects/script-compiler/example-vft.mst` and overwrite it. Every line is
`KEY: value`. Order does not matter except that `BEAT` lines belong to the
`## ACT:` header above them.

---

## 1. The header — what the film is

```
TITLE: The Leaf That Counts to Two
TOPIC: Why a Venus flytrap refuses to close on one touch
SERIES: small-machines-notes        # optional; same series => 25% divergence bar
EPISODE: 3                          # optional, only with SERIES
ASPECT: 9:16                        # 9:16 | 16:9 | 1:1 | 4:5
FPS: 30
DURATION: 62                        # seconds, total
LANGUAGE: en
LOGLINE: A plant that measures two touches before it spends a week of digestion.
ENGINE: act1                        # key for the shot renderer you will build
ENGINE_PATH: projects/venus-trap/blender_engine.py
ANSWER_AT: 47                       # second at which the opening question is answered
QUESTION: Why does the leaf refuse to close when a finger pushes the hair?
PREMISE: The trap looks slow, so the leaf must be weak.
SAME_PROP: yes                      # the same object must disprove the premise
SILENCE_AT: 38                      # the deliberate silence, in seconds
```

`ANSWER_AT` must land in the **last 25 %** of the runtime (the level gate checks
this — an answer in the middle is a lecture, not a film).

## 2. The twelve criteria — what makes it level, not just content

Each one is a paragraph of **evidence**, not an adjective. A criterion scores 2
only if it is at least 80 characters **and** carries a quantity or a hard
comparison (`than`, `versus`, `instead of`, `identical to`, `same … as`).
Generic words — *epic, amazing, cool, cinematic, beautiful, stunning, gorgeous,
viral, insane, next level* — score **0** and the compiler names them.

```
SPINE: …where the energy is stored, what releases it, in what time…
STAKES: …the viewer's own object that runs the same mechanism, and the number that separates them…
SCALE: …the inversion: the tiny thing moves faster than the big hand…
IMAGE: …the one image the film never leaves…
REVERSAL: …the premise the film itself disproves, using the same prop…
INSTRUMENT: …the measuring device the viewer already owns…
TRUTH: …which numbers are measured and which are still contested…
SOUND: …the sound identity, and where the silence goes…
RESTRAINT: …what you deliberately left out…
LOOP: …the first frame and the last frame, and why the seam is invisible…
CLONE: …how this film is a different world from the season's other episodes…
DENSITY: …why every beat earns its seconds…
```

Five of these are **killers** (`SPINE`, `STAKES`, `IMAGE`, `TRUTH`, `SOUND`):
if one of them is not specific, the film does not get to spend render time.

## 3. Facts — the truth rule

```
FACT: 0.1 s | the lobes snap shut in about a tenth of a second | EV0 | SOURCE: Forterre et al., Nature 435, 2005
FACT: 20 s  | a hair must be pushed again inside this window      | EV0 | SOURCE: Darwin 1875
FACT: 1 leaf| the trap is a modified leaf blade                   | EV0 | SOURCE: Juniper et al., 1989
```

- `EV0` = measured / published, `EV1` = inferred from those, `EV2` = contested.
  The gate requires **at least three EV0** rows.
- **Every number anywhere in the script** (beats and sections) must appear in a
  `FACT` row, or the compiler blocks the film: *"numbers in the script with no
  FACT row: 3 mm"*. This is deliberate — an unsourced number on screen is an
  invented number.
- What the compiler **cannot** do: verify that the citation says what you claim.
  It proves a source exists and that every number is covered. Reading the source
  is still a human's job, and `EV2` exists so you can be honest about it.

## 4. Sound and the fingerprint

```
SOUND_CHOSEN: wet_click, fibrous_snap, string_detune, water_drip
SOUND_BANNED: orchestral_swell, whoosh_transition, drone_bed
LOOP_OBJECT: the same closed trap at the same angle, now open and waiting

WORLD: greenhouse_wet_glass__overcast_daylight__handheld_macro
PALETTE: greenhouse_green, wet_glass_cyan, leaf_lime, soil_umber, sky_white, hair_amber
INSTRUMENTS: ten_x_hand_loupe, greenhouse_mister, human_fingertip, stopwatch, rain_gauge
MATERIALS: wet_click, fibrous_snap, string_detune, water_drip, leaf_rustle, glass_room_tone
```

`SOUND_BANNED` is not decoration: a film that bans nothing has not decided
anything. The `WORLD / PALETTE / INSTRUMENTS / MATERIALS` block is the
fingerprint the **anti-clone gate** measures against every registered film — the
compiler runs that gate live and prints the number (e.g. `72.7% vs nearest
'trapjaw-latch'`). No fingerprint, no film.

## 5. Beats — the shots

```
## ACT: I  | Hook — nothing happened
BEAT: cold_open   | 4.0 | trap_closed_dark | A closed trap fills the frame, seam tight, nothing moves.
BEAT: fingertip   | 3.2 | hair_bend        | A fingertip pushes one trigger hair; the lobes stay shut.
```

`name | seconds | scene_slug | what we see`

- Exactly **4 acts** (the level gate's structure), and the beats must add up to
  `DURATION` within half a second, or the compiler blocks with the exact delta.
  `--fit` rescales them instead of failing.
- Beats become shots, numbered in order, tiled end to end — no gaps, no
  overlaps, no rounding drift (the last shot absorbs any single-frame error).

---

## What the compiler lints before you spend a single render hour

| Check | Why |
|---|---|
| cuts/min against the 24–30 retention band | 12 cuts/min passes every gate and still loses the viewer |
| any beat over 3.0 s | the static-hold law: a locked camera is a static hold, and the frame gate measures frames |
| narration words vs runtime at 150 wpm | a 62 s film with 400 words is a rushed read |
| unsourced numbers, missing EV0 claims | a film with no sources is a guess with a shutter |
| measured anti-clone divergence | self-reported divergence is the number this repo refuses to ship |
| render bill (`frames × s/frame`) | you see the cost of the cut before you commit the machine |

## Exit codes

`0` = compiles and the level gate passes → safe to build the scene and render.
`1` = blocked, with the specific problems listed. It is not a suggestion.
