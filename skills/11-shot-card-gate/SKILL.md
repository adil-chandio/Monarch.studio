---
name: 11-shot-card-gate
description: Refuse to render a shot that cannot state what changes in it. Writes shot cards, validates them, traces the scene without Blender, runs the probes and reports which shots fail. Use before any look-dev or render time is spent, and again on the delivered file.
metadata:
  version: 1.0.0
  owner: monarch-studio
  risk: low
license: MIT
compatibility: python3.11, ffmpeg (via imageio-ffmpeg), no Blender required
allowed-tools: Bash, Read, Write
---

# Shot card gate

A shot that cannot name an object, a channel, a from, a to and a frame is a still with a
budget. This skill makes that statement machine-checkable in about twenty seconds, before
any render time is spent.

## When to use

- Before look-dev on a new sequence.
- Whenever someone says "the film feels static" — this turns the feeling into numbers.
- On a delivered file, to find which promises the render did not keep.

## Run it

```bash
# 1. write cards (per film, hand-authored; see films/cards/wet-leaf/author.py)
# 2. reject malformed cards
python3 scripts/gate.py check films/cards/<film>/cards.json --film films/<film>.json

# 3. read the scene without Blender (needs the engine module names)
python3 scripts/gate.py trace films/<film>.json \
    --engine projects/<project>/<engine>.py --also projects/<project>/blender_bombardier_act2.py \
    --out films/cards/<film>/trace.json

# 4. judge a delivered file (pixels + audio) or a compiled trace
python3 scripts/gate.py probe films/cards/<film>/cards.json \
    --video media_tmp/<file>.mp4 --trace films/cards/<film>/trace.json
```

`gate.py probe` exits 1 when any probe fails, 2 when fewer than half the probes could be
measured. Exit 2 is not a pass: it means the film is uncertifiable, not good.

## Rules that matter

1. One `state_change` per card: object, channel, from, to, at_frame. `from == to` is rejected.
2. At least three probes, and one of them must prove the frame is not static.
3. A probe with no measurement returns **skip**, never pass. Skips are printed.
4. Shot length 72 frames (3.0 s at 24 fps) unless the card carries a waiver; waivers are
   counted and printed, never hidden.
5. `frame_delta` uses gap-invariance: grain's delta does not grow with time, motion's does.
   See `references/rubric.md` for the calibration and its known blind spot.

## Files

- `scripts/gate.py` — one entry point over `scripts/validate_cards.py`,
  `scripts/trace_engine.py` and `scripts/probe_pass.py`.
- `references/rubric.md` — the calibration table, thresholds and what the metric cannot see.
