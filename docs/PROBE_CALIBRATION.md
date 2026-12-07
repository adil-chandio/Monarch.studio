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

## 6. Result on the delivered film

70 probes on 23 cards: **36 pass, 7 fail, 27 skip** (verified 61.4 %).

Failing: `S03`, `S04`, `S09`, `S20`, `S21`, `S22` on the motion floor — measured endpoint
0.0029 / 0.0060 / 0.0007 / 0.0056 / 0.0053 / 0.0059, i.e. between a third and a seventh of a
6 % push — and `S08` on sound: the card asks for a hole of at most −12 dBFS before the
ignition and the delivered mix sits at **−3.47 dBFS**, which is not a hole at all.

The 27 skips are the scene-state probes (emission curve, tank fill, valve rotation, subject
coverage): the delivered frames were rendered before any trace existed, so those claims
were *never measured*. The film's most important promises — the ignition, the drain, the
valve — are in that skip list. That is the real finding, and it is why the next build item
is the trace, not another pass of look-dev.
