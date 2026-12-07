# V19 build ledger — what is built, what is proven, what is not

Every line below is a command that was run in this repository, with its real output. If an
item could not be run in this environment, it says so instead of claiming a result.

| # | item | state | proof |
|---|---|---|---|
| 0 | retro-plan + film manifest | **done** | `verify_level_gate.py` 23/24, `validate_film.py` PASSED |
| 1 | shot-card schema + validator | **done** | 23 cards, 70 probes, gate rejects 43 real faults before going green |
| 2 | probe library | **done** | 70 probes, 3 evidence classes, delivered film fails 10 |
| 3 | scene trace (no Blender needed) | **done** | 1776 frames, 20/23 shots, S08 emission 16.6 |
| 3b | stage-1 probe pass (decode + judge) | **done** | 19 s, 43 pass / 10 fail / 17 skip |
| 4 | `agents/crew.py` (5 roles) | **done** | 3 bound to the compiler, 6 scene requests, 1 audio cue, 5 trim proposals; trace failures 3 → 0 |
| 5 | `craft/compile_card.py` | **done** | card → keyframes → standalone bpy script; 23 scripts, all compile |
| 6 | `craft/judge.py` (dual judge) | **done** | film 0.63, rubric coverage 49 %, variants compared on measured evidence |
| 7 | executable skills | **partial** | 3 skills runnable (04, 06, 11), 8 declared `status: prose-only` and counted |
| 8 | Flamenco split | **partial** | `craft/split_jobs.py`: contiguous, gapless, cost-balanced — 4 workers, 1.23× cost spread. No worker pool in this sandbox. |
| 9 | splat plates | **blocked** | needs photographed plates + COLMAP/GLOMAP; none in the repo, no GPU here |
| 10 | TRELLIS.2 assets | **blocked** | needs 24 GB GPU + weights; neither available in this environment |

## Commands

```bash
.venv/bin/python3 films/cards/wet-leaf/author.py                  # 23 cards, 70 probes
.venv/bin/python3 scripts/validate_cards.py films/cards/wet-leaf/cards.json \
    --film films/wet-leaf.json                                   # PASSED
.venv/bin/python3 scripts/calibrate_motion.py                    # 5 synthetic references
.venv/bin/python3 scripts/trace_engine.py --film films/wet-leaf.json \
    --engine projects/bombardier-beetle/wetleaf_engine.py \
    --also projects/bombardier-beetle/blender_bombardier_act2.py \
    --out films/cards/wet-leaf/trace.json                        # 20/23 traced
.venv/bin/python3 scripts/probe_pass.py --cards films/cards/wet-leaf/cards.json \
    --video media_tmp/wet-leaf-90s.mp4 --trace films/cards/wet-leaf/trace.json \
    --report films/cards/wet-leaf/probe-report.json              # exit 1: 10 fails
.venv/bin/python3 scripts/selftest.py                            # 21/21
```

## What the gate now says about the delivered film

Not "the pipeline works". This:

- 6 shots are below the motion floor — `S03 S04 S09 S20 S21 S22`, endpoint 0.0007–0.0060
  against a 6 % push measuring 0.0185. Two of them also fail the gap-ratio test, i.e. the
  change does not grow with time and is grain.
- `S05` promised a tank draining; the trace shows it filing from 0.62 to 0.92 — the shot
  argues the opposite of what the script claims.
- `S07` promised the mixture glowing to 6.0; it peaks at 2.5.
- `S10` promised a jet becoming a train; it oscillates 0.45–0.70 and never extends.
- `S08` promised silence before the ignition; the mix sits at −3.47 dBFS.
- 17 probes are still unmeasured (subject coverage needs a camera projection; two types
  need data this pass does not decode). They are printed as skips, never as passes.

## The audio record was wrong — measured, not argued

The delivery note says −14.5 LUFS and −2.3 dBTP. Re-measured on the delivered artefact
(`media_tmp/wet-leaf-90s-share.mp4`, sha256 `973f4ebe…`, the file behind the Drive link):

| measure | delivered file | target |
|---|---|---|
| integrated loudness | **−11.30 LUFS** | −14.0 ± 1.5 |
| true peak | **+1.67 dBTP** | ≤ −1.0 |
| loudness range | **13.30 LU** | ≤ 6 |
| max_volume (volumedetect) | **−0.0 dB** | headroom |

Three independent filters agree (`ebur128`, `loudnorm`, `volumedetect`). The delivered mix is
~3 dB hotter than broadcast target, its peaks are above full scale, and its loudness range
is more than twice the spec — i.e. the quiet parts are quieter and the loud parts are
clipped. The earlier numbers were recorded against an intermediate, not against the file
that was shipped. The probe pass was also re-run on the delivered file (43 pass / 10 fail /
17 skip, identical verdict) so every number in this ledger now refers to the same artefact.

## Honest limits of this environment

- **No Blender in this sandbox** (`command -v blender` → nothing). So the trace runs the
  engine's animation code under a stub, which is exact for keyframed properties and blind
  to anything a stub cannot know: drivers, modifiers, physics. The three compositing cards
  fall outside it and are declared untraced.
- `subject_coverage` and `silhouette_read` therefore cannot be verified here. A film can be
  *rejected* by this gate but still cannot be *certified* until the coverage probe reads a
  real projection.
- The 14 shots over the 3.0 s budget carry explicit waivers. They are counted and printed;
  the gate will not accept a new film written this way.

## Why this order

A card is worth nothing if nothing checks it, and a check is worth nothing if it cannot
fail. Phase 1–3 is the smallest chain that ends in a machine saying **no** to the film that
was already delivered — with numbers attached to each no. Everything after this (crew,
compiler, judge, skills) sits on top of that chain; none of it would have caught these ten
faults.
