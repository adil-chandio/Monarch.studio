# Probe calibration — how "this shot is alive" became a measurement

The film's own cards demand that every shot prove it is not a still. That demand is worth
nothing unless the measurement behind it has been tested against material whose motion we
know exactly. This document is that test, including the two versions of the metric that
were wrong first. Reproduce with:

```bash
.venv/bin/python3 scripts/calibrate_motion.py       # writes benchmarks/calibration/*
.venv/bin/python3 scripts/probe_pass.py --cards films/cards/wet-leaf/cards.json \
    --video media_tmp/wet-leaf-90s.mp4
```

## 1. The clips

`scripts/calibrate_motion.py` synthesises one textured frame from noise (no external
asset), then encodes five 3-second / 72-frame / 24 fps clips at 480×270:

| clip | what it contains | what it should be called |
|---|---|---|
| `static`       | the frame, held | no motion |
| `grain`        | the frame + `noise=alls=29:allf=t+u` | no motion — grain only |
| `brightness_flicker` | the frame, whole-image brightness ramp | no motion — value only |
| `push_6pct`    | 6 % push-in over 72 frames | motion |
| `pan_80px`     | 80 px lateral travel | motion |

## 2. Version 1 — a threshold nobody could meet

The first cards asked for `frame_delta >= 0.25` (25 % of full range mean absolute
difference). Every one of the 24 film probes failed, including shots that clearly move.
The threshold was invented, not calibrated: no shot of any kind reaches 0.25. That run is
in the failure ledger — a gate that fails everything is as useless as a gate that passes
everything, and worse, it makes the real failures unreadable.

## 3. Version 2 — a metric that preferred a dead frame to a moving one

Retested at 160×90, mean absolute difference between frames 1 apart:

| clip | mean frame delta (×10⁻³) |
|---|---|
| static | 0.005 |
| grain | **3.413** |
| push 6 % | **2.848** |

The grain-only still scores **higher** than the real push. At every resolution tried
(40×22, 64×36, 160×90, blurred and unblurred) the same inversion appears. The cause is
physical, not a bug: film grain is re-randomised every frame, so it produces a
frame-to-frame difference that is *independent of how far apart the frames are*, and it
sits on top of whatever the scene is doing. Any single-gap delta therefore measures grain
first and motion second.

## 4. Version 3 — the property that separates them

Measure the same delta at two time gaps. Grain does not care how much time passed; motion
does.

At 160×90, luma blurred with a 3 px Gaussian (grain σ at 1080p is ~0.11; after area-scale
to 160×90 and a 3 px blur it is below the quantisation step):

| clip | Δ(gap 1) ×10⁻³ | Δ(gap 8) ×10⁻³ | ratio | endpoint change |
|---|---|---|---|---|
| static | 0.000 | 0.000 | 0.00 | 0.0000 |
| grain | 1.607 | 1.608 | **1.00** | 0.0015 |
| brightness_flicker | 1.763 | 14.745 | 8.36 | 0.1233 |
| push_6pct | 1.045 | 3.915 | **3.75** | 0.0185 |
| pan_80px | 1.095 | 8.521 | **7.78** | 0.0628 |

Thresholds now sit between measured classes instead of in the air:

```
endpoint >= 0.008      (loudest still 0.0015 / 0.0018, quietest real move 0.0185)
gap ratio >= 1.6       (grain 1.00, static 0.00, slowest real move 3.75)
window gap  = 8 frames
```

`craft/probes.py::motion_stats` computes all four numbers; `p_frame_delta` fails a shot if
either condition is missed and prints which one.

## 5. What this metric cannot see — stated, not hidden

`brightness_flicker` scores ratio 8.36 and endpoint 0.1233: **it passes the motion test.**
A global exposure wobble is a change in value, not a change in the world, and the picture
alone cannot tell the difference. Two things keep that honest:

1. A pixel probe is only a *floor* — it can kill a still, it cannot certify a shot.
2. The load-bearing probe is `state_change` (a numeric read of the scene: emission,
   rotation, fill level, camera radius). A flicker moves no object, so a trace probe fails
   it. Where no trace exists — every render made before this tool — those probes report
   **skip**, and the report prints the skip share. Skips are never counted as green.

That is why a film without a scene trace can be *rejected* but never *certified*, and why
`scripts/probe_pass.py` exits 2 ("too little was measured to certify anything") when fewer
than half the probes were actually verified.

## 6. The scene trace, so the state probes stop skipping

Pixel probes can only say "something moved". They cannot say *what* moved, and they are
blind to a brightness flicker. The load-bearing probe reads the scene: the emission of
`ReactionCore`, the rotation of `Valve`, the fill of `tank_a_fluid`.

`craft/engine_trace.py` gets those numbers without Blender. The engine's animation is plain
Python assigning numbers and calling `keyframe_insert`, so the tracer hands it stand-in
objects that record what they are told and runs the **unmodified source** — the functions
are extracted with `ast` and compiled from the file, never copied. `animate_section` lives
in the Act II kit, so it is pulled from there too; `--also` names it explicitly.

```
.venv/bin/python3 scripts/trace_engine.py --film films/wet-leaf.json \
    --engine projects/bombardier-beetle/wetleaf_engine.py \
    --also projects/bombardier-beetle/blender_bombardier_act2.py \
    --out films/cards/wet-leaf/trace.json
```

1776 frames sampled, **20 of 23 shots traced**. The three untraced ones are `S18`, `S19`,
`S23` — card and blueprint screens that animate nothing in the scene because they are
compositing. They are reported as untraced rather than filled in.

What the trace found, against what the cards promised:

| shot | card promised | engine actually did | verdict |
|---|---|---|---|
| S02 abdomen | rises −34° | reaches −34°, settles to −29° | pass (excursion) |
| S05 tanks | tank A **drains** 0.92 → 0.35 | `0.62 → 0.92`, both tanks, same curve | **fail — it fills** |
| S06 valve | opens to 1.0 of a quarter turn | 1.0 after t = 0.35 | pass |
| S07 mix | chamber glows to 6.0 | `1.5 + sin` → peak **2.5** | **fail** |
| S08 ignition | 0.6 → 16.0 | 0.6 → **16.6** by frame 668 | pass |
| S09 slam | 0.94 | 0.944 | pass |
| S10 jet | trains to 1.0 | oscillates 0.45–0.70, never extends | **fail** |
| S11 explode | chamber steps 1.71 m | +1.71 m on x | pass |
| S21 walk-out | 3.2 m of travel | 3.2 m | pass |

## 7. Result on the delivered film

70 probes on 23 cards: **43 pass, 10 fail, 17 skip** (verified 75.7 %), measured on the
delivered artefact `media_tmp/wet-leaf-90s-share.mp4` (sha256 `973f4ebe…`).

Failing shots: `S03 S04 S09 S20 S21 S22` on the motion floor (endpoint 0.0007–0.0060, i.e.
a seventh of a 6 % push, and `S09`/`S22` also fail the gap ratio — the change does not grow
with time, so it is grain); `S05` because the tank fills when the shot needs it to drain;
`S07` because the mix peaks at 2.5 where the shot needs 4; `S10` because the jet pulses
between 0.45 and 0.70 and never becomes a train; `S08` because the promised silence
measures **−3.49 dBFS** instead of at most −12.

The 17 remaining skips are `subject_coverage` and two probe types with no measurement in
this pass. Coverage needs a camera projection of the subject's bounding box, which needs the
scene, not the file — `scripts/probe_pass.py` will not guess it.

`scripts/selftest.py`: **21/21 checks**, each asserting both directions — a card with
`from == to` is rejected, a push passes while grain does not, a rising channel passes while
a flat one fails, a trace-less state probe skips instead of passing.
