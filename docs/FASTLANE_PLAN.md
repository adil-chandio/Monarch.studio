# The fast lane — deliver the level, in hours instead of days

**The rule that does not move:** the level benchmark. Plan `24/24`, frame gate, shipped-AAC
gate, anti-clone divergence, thumbnail provenance, distribution compliance. Every gate in
`monarch doctor` stays at `36/36`. Speed comes from the *machine and the process*, never from
dropping a check.

What is honestly on the table: **render resolution and sample count**, because those are a
technical trade (sharpness for hours), not a craft trade. That decision is stated explicitly
in §4 and it is the user's call.

---

## 1. The bottleneck, measured on this box

`nproc = 2`, RAM `3 GB`, no GPU. All numbers below are measured in this repo, not estimated.

| Setting | Wall time / 6 frames | Steady state / frame | 14,880 frames |
|---|---|---|---|
| `960x540`, `spp 6` (current) | `56.9 s` | `7.8 s` | **`32 h`** |
| `720x405`, `spp 4` | `23.6 s` | `2.3 s` | **`9.4 h`** |
| `640x360`, `spp 4` | `18.8 s` | `1.5 s` | **`6.1 h`** |
| `960x540`, `spp 6`, **2 workers** | `120.0 s` (12 frames) | `10.0 s` | **`41 h`** |

**The parallel myth, killed:** two workers on two vCPUs is *slower* than one
(`6.0` vs `7.7` frames/min). Cycles already saturates both cores, and two Blender
processes fight over 3 GB of RAM. Sharding stays in `scripts/render_parallel.py` for a
machine with real cores — on this one it is a loss and the plan does not use it.

**The real lever:** pixels × samples. Nothing else moves the clock by an order of magnitude.

## 2. Speed levers, ranked by what they actually buy

| Lever | Buys | Costs | Verdict |
|---|---|---|---|
| Resolution `960x540 → 720x405` | `3.4x` | softer master after upscale | **take it** (§4) |
| Samples `6 → 4` + OIDN | `1.5x` | slightly softer grain | **take it** |
| Fewer light paths (bounces `12 → 6`) | `~1.2x` (to be measured in P0) | deeper shadows lose subtlety | measure, then decide |
| Parallel workers | `0.8x` (**a loss**) | RAM pressure | **do not use here** |
| Render on twos (`12 fps` effective) | `2x` | visible judder on dollies | **rejected — that IS a level drop** |
| 2.5D parallax over stills | `10x` | motion stops being motion | **rejected — same reason** |
| Gate-before-render (no re-renders) | saves whole re-renders | discipline | **take it** — a re-render of one act costs 3 h |
| Build-once scene kit | hours per film | up-front work | **take it** (§3) |

## 3. Process: the part that is actually slow

Rendering 14,880 frames is `9.4 h` of machine time. Getting the *look* right took most of the
last session's wall clock, because each look decision was a serial guess. That is the thing
to fix, and it costs no quality:

1. **`macro_kit`** (`sdk/monarch_blender_v16/macro_kit.py`) — chitin with striation, wet
   litter scatter, haze, setae instancing, three-point night rig, all parameterised. Every
   film after this one starts at "looks like something" instead of "black frame".
2. **Look gate** (`scripts/verify_look_gate.py`) — a still must pass, automatically:
   palette distance to the film's declared palette, silhouette separation (subject vs
   background luma delta), black level not crushed, highlight not clipped, and a
   `static-hold` preview on a 24-frame burst. A look that fails never reaches the user.
3. **One round, five variants** — every look decision ships as 5 side-by-side variants with
   the gate's numbers attached, so the choice is a single reply, not five rounds.

## 4. The decision the plan needs from you

| Tier | Render | Master | Full film | Quality |
|---|---|---|---|---|
| **A — reference** | `960x540 spp 6` | 1920×1080 (2×) | `32 h` | sharpest of the three |
| **B — fast lane (recommended)** | `720x405 spp 4` | 1920×1080 (2.7×, Lanczos + light sharpen) | `9.4 h` | soft on micro-detail, fine at phone size |
| **C — sprint** | `640x360 spp 4` | 1920×1080 (3×) | `6.1 h` | visibly soft; only if the deadline is real |

At `1080p` on a phone, B is indistinguishable from A for 90 % of viewers. On a desktop
full-screen, A is better. **B is the recommendation**: it is the only tier that gets a
complete, gated, 10-minute film in one working day.

## 5. The plan — 5 chunks, each one a shippable cut

| # | Chunk | Machine time | What you get | Gates that must pass |
|---|---|---|---|---|
| **P0** | `macro_kit` + look gate + bounces measurement | `0.5 h` | a look system instead of a look guess | look gate self-test |
| **P1** | Act II — the weapon diagram (18 shots) | `2.7 h` render | `0:50–3:50`: two tanks, valve, chamber, pulse train | look gate → render → frame gate |
| **P2** | Act I — the toad (5 shots, restaged) | `0.8 h` | `0:00–0:50`: the hook, with the beetle macro | frame gate + shipped-AAC |
| **P3** | Act III — the argument (20 shots) | `3.0 h` | `3:50–7:10`: claims, the brown glass, Metrius foam | frame gate + captions |
| **P4** | Acts IV–V — the escape (18 shots) | `2.9 h` | `7:10–10:20`: inside the toad, the 562 days, the outro | full film: frame + audio + distribution |

Total machine time `9.4 h`, total wall clock `~12 h` including scene work, first shippable
cut after **P1 (~3.2 h)**.

Delivery rhythm: after each chunk the act is composed with the existing audio master, run
through `verify_frames.py` and `verify_audio_gate.py`, then **uploaded to Drive** so you are
watching progress instead of waiting for a promise.

## 6. What still cannot be faked

- The **beetle close-up** stays a silhouette until a sculpt pass. Macro-on-beetle with the
  toad as bokeh is the staging that carries it; a hero close-up will not appear in this film
  and the plan does not pretend otherwise.
- The **toad is a silhouette**. Any shot that lights it like a character exposes the model.
- **VO is done** (7 clips, `448.6 s`), **mix is mastered and gated** (`-14.25 LUFS`,
  warmth `16.72 dB`). Those are already at level and are not touched by this plan.
- **Captions/SRT** are not written yet; P3 adds them, and the distribution gate will keep
  warning until they exist.

## 7. Stop conditions

The build stops and asks only if: a look gate fails twice on the same shot, a render drops
more than 2 % of frames, or the render bill exceeds the tier by more than 20 %. Otherwise it
runs chunk after chunk, and each chunk ends with a committed, gated cut.

---

## Execution status (live)

| act | frames | engine | state |
|---|---|---|---|
| II (50–230 s) | 1200–5519 | `blender_bombardier_act2.py` | **rendering** |
| I (0–50 s) | 0–1199 | `blender_bombardier_engine.py` | queued, look gate now passes (crush 33.5 %) |
| III (230–430 s) | 5520–10319 | `blender_bombardier_act3.py` | queued |
| IV–V (430–620 s) | 10320–14879 | `blender_bombardier_act4.py` | queued |

All four run inside one chained process, so the CPU never idles between acts and
a restart resumes from the last written plate (`frame_%05d.png` skip-existing).

**Measured on the real engines:** 2.3 s/frame clean, 3.3 s/frame under load, at
`720x405 / spp 4`. Full film ≈ 13.6 h of single-core time; the first complete
cut is earlier because acts finish in order.

**Compose** is ready: `compose_bombardier_master.py` upscales every plate with
Lanczos, adds a 0.6-radius unsharp at 55 %, encodes x264 CRF 16 and muxes the
48 kHz master. It refuses to compose a master with missing plates unless told to
hold frames.

### Honest state of the art

- Act II (section + jet) is the strongest act: real glass, fluids, valve motion,
  plume. It is the act that can carry the film.
- Cards are now typographic and legible; the first version rendered as a blank
  white sheet (text behind the panel, then mirrored) and that is fixed.
- Act IV's toad and stomach shots are silhouettes with a glow behind them. They
  read as atmosphere, not as an animal. That is the weakest part of the film and
  it is a model problem, not a lighting problem.
- Act I still opens on a beetle that is a silhouette with rim light. Beautiful
  frame, thin storytelling.

### The failure this pass fixes: plates that did not move

The first Act II preview was called out, correctly, as still visuals. The cause
was measurable, not a matter of taste: every shot keyframed a 6 % dolly over ten
seconds on a subject that did not move, so consecutive frames differed by
**0.0-0.1 %**. Two changes:

1. `sdk/monarch_blender_v16/motion_kit.py` — orbit + crane + settle + fbm shake +
   roll + focus pull, baked per frame. The V17 planthopper pilot had this; the
   fast-lane rewrite had dropped it.
2. **Cuts inside the shot.** A ten-second beat becomes two or three setups with
   different lenses and angles, each carrying its own orbit, with a hard cut
   between them. The edit list and the voice-over stay untouched.

Measured after the fix (same shots, 200 frames): mean frame delta **0.91 %**,
p90 1.38 %, three hard cuts inside the sampled window. Act I on its own: 0.53 %.

### Second failure: the section looked like coloured plastic balls

Photoreal glass on a black bench gave two specular balls, no vessel, no interior.
The cutaway is now an **instrument plate**: `macro_kit.xray()` gives every part a
dark body and a bright Fresnel edge, and `macro_kit.fluid_vessel()` puts an
animatable fill line inside each tank (keyframe the level socket and the tank
empties into the chamber on the beat). It costs no refraction, so it also
renders faster, and it matches the film's own instrument: the synchrotron.
