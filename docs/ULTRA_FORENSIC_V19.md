# The Autopsy, and the Road to Autonomous Ultra Monarch

> **Seedhi baat, pehle:** jo 90 s film bani, wo *bani nahi* — wo **print hui**. Ek hi look, ek hi light, ek hi camera orbit, 23 baar. Gate 8/8 pass tha, phir bhi film dead tha, kyunki hamare gates *picture* judge karte hain, **intention** nahi. Aur intention ka pura system is repo me pehle se maujood tha — `films/*.json`, `scripts/script_to_film.py`, `scripts/verify_level_gate.py`, `skills/07-10` — **aur is session ne usse bypass kar diya.** Ye document us galti ka post-mortem hai, phir duniya bhar ka research, phir wo architecture jo isse god-mode tak le jaata hai.
>
> Date: 2026-12-04 · Repo: `adil-chandio/Monarch.studio` @ `arena/eea029c2-monarch-studio` · Scope: research + plan. **Is document me koi video nahi bani.**

---

# PART A — AUTOPSY: why 90 seconds looked like one still

## A1. What was actually built

Wet Leaf ka poora "direction" ye tha:

```
projects/bombardier-beetle/wetleaf_engine.py
  SHOT_PLAN: 23 dicts  →  start, end, lens, radius, az, el, fstop, action, optics
  leaf_world()      ┐
  gut_world()       ├─ 4 world builders, reused across 23 shots
  cutaway_world()   │
  card_world()      ┘
  light_creature()  →  1 sun key + 1 sun rim          (every creature shot)
  light_bench()     →  1 area key + 1 sun rim         (every instrument shot)
  animate_subject() →  4 branches: creature / section / card / default
  animate_camera()  →  kinetic_camera + 6-sine jitter (same move, different numbers)
compose_wetleaf.py  →  finish() → 1080p
craft/craft_gate.py →  8 numeric gates
```

Measured: 2,160 frames, 90.00 s, 5.9 s/frame, 2.9 h wall, motion 0.78 % → 1.28 % after
re-render, 8/8 gates green.

**And the film still does not work.** That is the whole lesson: *every gate was a
pixel gate.* None of them asked "what does the audience learn at second 41?"

## A2. The five things that were missing (each with its symptom)

| Missing layer | What it means concretely | What it produced on screen |
|---|---|---|
| **Intent** | No sentence anywhere saying *"at 0:06 the viewer must believe the tanks are pressurising"* | 23 shots of the same bench, no shot with a job |
| **Grammar** | A shot was a tuple of camera numbers + an `action` string, not a *beat* | The `action` names (`tanks_fill`, `valve_crack`) mapped to one generic animation branch; nothing changed state on screen |
| **Reveal discipline** | No shot ever *withholds* then *shows*; no prop is used twice with new meaning | No reason to keep watching; no rewatch engine |
| **Critique** | `craft_gate.py` measures flicker/grain/loudness — statistics, not cinema | A plate can be 8/8 and still be boring; nothing detects "this is the same frame as 12 s ago" |
| **Memory** | Nothing records "this look was already used" or "this attempt failed for reason X" | Every new film re-derives shots by hand; when that isn't done, the old look comes back |

**The single sentence version:** the pipeline is *parametric*, the film needed to be
*intentional*. Parameters vary; intentions argue.

## A3. What V17 (the planthopper film you keep pointing at) actually had

This matters, because "V17 kaisi bani thi" has a factual answer in this repo:

```
docs/SCRIPT_FORMAT.md          →  .mst script: beats, FACT rows, sources
projects/.../director-plan.json →  prose plan (ladders, evidence tags)
scripts/script_to_film.py      →  .mst → plan.json + film.json  (shots tiled to frames)
scripts/verify_level_gate.py   →  24-point rubric, 5 killers, "PASSED — allowed to spend render time"
films/planthopper-gears-v17.json → 20 shots, 4 acts, per-shot engine+scene+shutter+spp
skills/07-autonomous-ultra-monarch/SKILL.md → camera-as-narrator laws, physics gate, halation, sound
projects/planthopper-gears-v17-ultra-pilot/*.py → the hand-written engines per act
```

So V17's "brain" was **three things**: a script with sourced facts, a 24-point
gate that *refused to render* until the idea scored, and a hand-authored engine
per act. The level came from **the refusal**, not from the renderer.

Two honest caveats — both are the reason the level does not transfer:

1. **`film.json` still does not say what to show.** Its shot entries are
   `{start, end, engine, scene, shutter, spp}`. The intent lived in prose (`.mst`,
   `director-plan.json`) and in the *human-written* engine. There is **no compiler
   from intent to shot**.
2. **There is no critic.** Once rendered, nothing checks that the shot did its job.
   V17 passed because a human (you, and a careful session) wrote 20 shots by hand
   and looked at the stills.

Wet Leaf skipped (1) entirely — no `.mst`, no `plan.json`, no `film.json`, no
`verify_level_gate` run, `SHOT_PLAN` typed straight into the engine — and it paid
exactly the price the repo's own `AGENTS.md` predicted.

> `AGENTS.md` §0b already says: *"A failed plan is not fixed by better pixels. Do
> not render … until the plan scores."* We rendered 2,160 frames of an unscored plan.

---

# PART B — RESEARCH: what the field figured out (and what to steal)

Twelve sources, each with the one thing worth taking and the trap.

## B1. Story/film automation is a *multi-agent* problem, not a prompt problem

**FilmAgent** (SIGGRAPH Asia '24, arXiv:2501.12909) — Director / Screenwriter /
Actor / Cinematographer agents over three stages (idea → script → cinematography),
with two collaboration algorithms:

- **Critique-Correct-Verify** (script stage): writer drafts → director critiques →
  writer revises → director verifies.
- **Debate-Judge** (camera stage): two cinematographers propose independently,
  debate, then director judges.

Numbers worth memorising: group **3.98/5** vs solo **3.04** vs single-agent CoT
**2.63**; and FilmAgent on GPT-4o **beats a single o1 agent**. Revisions were
preferred by humans in 66.7 % / 73.4 % (script) and 44 % (camera) of cases.
Their own stated limitation: *predefined 3D space, limited action space, preset
camera setups (272 configs, 15 locations, 21 actions).* **That is exactly our
situation** — so we must go one step further than FilmAgent: shots must be
*parametric but intentional*, not picked from a preset menu of 272.

**VideoClaw** (HITsz-TMG, 2026, MIT) — the productionised successor: idea → script
→ character/scene design → storyboard → reference images → video model calls →
edit, with **every intermediate asset reviewable/editable**, and model choice
per stage (Wan / Kling / Doubao-Seedance). Steal: *the stage graph is the product;
the model is a swappable input.*

## B2. The scene-building loop is: plan → code → render → look → repair

**SceneCraft** (ICML 2024, arXiv:2403.01248) — LLM writes Blender Python from a
**scene graph**, renders, a **VLM reviewer** critiques the render, script is
revised; an **outer loop distils reusable functions into a skill library**.
Results vs BlenderGPT: CLIP-SIM 69.8 vs 24.7, constraint score 88.9 vs 5.6.
Ablations: removing the inner visual loop drops constraint score 88.9 → 26.1;
removing the relation-graph drops it to 3.2.

**SceneAssistant** (arXiv:2603.12238) — ReAct over *action APIs* + rendered views +
**semantic labels and a coordinate HUD drawn into the view**, so the VLM can ground
objects; it also **deletes and regenerates bad assets** from a text-to-3D model.

Steal: the loop shape, and the trick of *annotating the render before asking a model
to judge it*. Trap: VLM reviewers hallucinate; they need programmatic checks beside them (B4).

## B3. Skill libraries compound — this is the actual "self-improving" part

**Voyager** (NeurIPS '23) — three components: automatic curriculum, **ever-growing
skill library of executable code indexed by description**, and iterative prompting
with environment feedback + self-verification. 3.3× more unique items, 15.3× faster
tech-tree progress; the library transfers to a fresh world.

Steal it literally: our `skills/01..10` are **prose only**. They should be
`SKILL.md` + `scripts/` (executable) + `references/`, per the **Agent Skills**
standard (agentskills.io; Anthropic, 2025-26) — `name`, `description`, progressive
disclosure, code runs without entering context. A skill that cannot be executed is
a wish.

## B4. Verification: programmatic checks beat VLM judges — measured

**MotionGraphicsBench** (Nov 2026) — for each task a **human-readable verification
program** checks the rendered frames. Agreement with humans: **93.3 %** vs the four
frontier VLM judges at **80.6–88.9 %**; VLM judges were "overly lenient" or had
<85 % rejection recall. Their failure taxonomy of models is also our failure list:
*pose not matched, trajectory not followed, related events not coordinated.*

**BlenderWorld** (Oct 2026) — benchmark for 3D-creation agents; uses a **dual-judge**:
**VLM-as-Judge** for appearance plus **Agent-as-Judge** that inspects the live scene
through Blender's Python API / MCP ("direct programmatic inspection … bypass visual
shortcuts"), scoring 8 dimensions (scene fidelity, physical plausibility, style &
color, realism, spatial layout, proportion & scale, lighting & materials, completeness).

**FrontierVideo** (Nov 2026) — benchmarks coding agents on professional video
production; key methodological point: **probes record object states, events and
trajectories from the running project without exporting a video**, while a VLM judge
only answers screenplay-derived questions about rendered clips. Their critique of
pixel metrics: *"frame metrics favor per-frame appearance over motion, and a single
similarity score cannot show which element failed."*

**CameraBench** (NeurIPS '25, arXiv:2504.15376) — a **50-primitive camera-motion
taxonomy** built with cinematographers: steadiness, translation (dolly/pedestal/
truck), rotation (pan/tilt/roll), intrinsic (zoom), object-centric (arc, lead/side/
tail-tracking), speed, dolly-zoom. And the finding that matters: **SfM misses
semantic motions, VLMs miss precise trajectories — neither alone can read camera
motion.** We are the exception: *we generate the camera path, so we know it exactly.*
Our probe layer should assert against the taxonomy, not ask a model to guess.

**Quality metrics** — **VBench** (CVPR '24): 16 dimensions; the important pair is
*subject/background consistency + temporal flickering* versus **Dynamic Degree**
(optical flow, RAFT) — because *static video games the consistency metrics*. Our
0.16 %-motion shots were "consistent" and dead. **VideoScore** (EMNLP '24):
Mantis-8B trained on 37.6 K human-scored videos, 5 sub-scores, Spearman 77.1 with
humans (≈50 points above prior metrics). **ImageReward / HPSv2 / PickScore** via
`imscore` for frame-level preference scoring. **DOVER / MUSIQ** for per-frame
imaging quality. Use them as *sensors*, never as the director.

## B5. Real sets beat fake sets — the cheapest big jump

- **Gaussian Splatting + camera solve in Blender**: `SplatTrack` (COLMAP/GLOMAP
  solve + Brush-trained splat + KIRI `3DGS Render` add-on) → animated camera with
  the real footage as a background plate, splat + point cloud aligned, CG placed
  into the shot. Honest limits: light is baked (no relighting), transparency is bad,
  Cycles support is via EEVEE compositing paths, Z-composite works but GI/reflections
  don't cross the boundary.
- **TRELLIS.2** (Microsoft, Dec 2025, **MIT**, 4 B params, 24 GB VRAM): image→3D
  with **PBR** (base colour, roughness, metallic, opacity) to 4096², ~3 s @512³ on
  an H100, exports GLB. This is how you get *sculpted, detailed* assets instead of
  metaballs-of-primitives — legally clean, self-hostable.
- **Veo 3.1** (Gemini API): 4/6/8 s clips, **three reference images ("ingredients")**
  for cross-shot consistency, **first+last frame** interpolation, **scene extension**
  past a minute, native audio, 1080p/4K. Constraint: ingredients mode is 8 s fixed
  and *cannot be combined* with first/last-frame mode. Price ≈ $0.40/s standard.
  Use it for *inserts and transitions*, not for the spine.

## B6. Throughput is a creative constraint, not an ops detail

**Flamenco 3.x** (Blender's own, GPL, Go+SQLite): Manager + Workers, splits jobs by
**frames**, needs identical paths/Blender on all nodes, shared storage (no Dropbox/
Syncthing). Manager on a private address, workers on GPU Compute presets. Caveat:
`--factory-startup` silently resets to CPU.

**Why this matters for autonomy:** our loop is currently ~6 s/frame on 2 cores; one
film = 3 h. An agent that can only afford 2–3 experiments per film cannot iterate.
Split frames across 4 rented 4090s (~$0.72/h each, from the earlier research) and a
90 s film is ~25 min — which changes the *design*, because now the agent can render
3 variants per shot and pick one.

## B7. The traps in the research (things that sound great and are not)

| Trap | Why it fails | Evidence |
|---|---|---|
| "VLM will judge the film" | Lenient, weak on motion/temporal order; 80–89 % agreement vs 93 % for code checks | MotionGraphicsBench; CameraBench (VLMs miss trajectories) |
| "One prompt → a film" | Consistency dies at cuts; no state, no continuity | FilmAgent's limitation; VBench subject-consistency numbers |
| "Text-to-video for the whole thing" | No real physics spine, no repeatable shots, no exact timing | our own brief; Veo's 8 s ceiling |
| "Preset shot menu" | FilmAgent's 272 presets produce competent, generic coverage — the exact sameness we are trying to escape | FilmAgent limitation, stated by its authors |
| "More resolution/spp" | Gate-passing pixels on an unscored idea = our last 3 hours | this document, Part A |
| "Skill = a markdown essay" | Not executable, cannot compound, cannot be verified | Voyager/SceneCraft (code as action space) |

---

# PART C — THE ARCHITECTURE: Monarch Ultra v19

Eight layers. Each layer has a **file contract**, so it can be built and tested
without the others.

```
                 ┌──────────────────────────────────────────────┐
  1  SOUL        │ film.brief.md + plan.json (24-pt gate)        │  why it exists
                 └───────────────────┬──────────────────────────┘
  2  BRAIN       ┌───────────────────▼──────────────────────────┐
     (agents)    │ Director ⇄ Screenwriter ⇄ Physicist ⇄        │  Critique-Correct-Verify
                 │ Cinematographer ×2 → Judge                    │  + Debate-Judge
                 └───────────────────┬──────────────────────────┘
  3  GRAMMAR     ┌───────────────────▼──────────────────────────┐
                 │ film.json  →  shot_card.json  (the missing     │  executable intent
                 │ file: beat, state_change, verbs, probes)      │
                 └───────────────────┬──────────────────────────┘
  4  HANDS       ┌───────────────────▼──────────────────────────┐
     (skills)    │ skills/*/SKILL.md + scripts/  (executable,    │  Voyager-style library
                 │ indexed, retrieved by description)            │
                 └───────────────────┬──────────────────────────┘
  5  STAGE       ┌───────────────────▼──────────────────────────┐
                 │ compiler: card → Blender scene + fcurves      │  deterministic
                 └───────────────────┬──────────────────────────┘
  6  EYES        ┌───────────────────▼──────────────────────────┐
     (critique)  │ PROBES (programmatic, exact) + VLM judge      │  dual-judge
                 │ (only for what code cannot see)               │
                 └───────────────────┬──────────────────────────┘
  7  MEMORY      ┌───────────────────▼──────────────────────────┐
                 │ production ledger · failure ledger ·          │  no repeated mistakes
                 │ skill library · look fingerprints             │
                 └───────────────────┬──────────────────────────┘
  8  GATES       ┌───────────────────▼──────────────────────────┐
                 │ level → grammar → look → motion → sound →     │  refuse to ship
                 │ craft → autonomy                              │
                 └──────────────────────────────────────────────┘
```

## C1. Layer 3 is the whole answer — the shot card

This is the file that did not exist. Everything else is infrastructure around it.

```jsonc
{
  "id": "S08",
  "frames": [648, 679],              // 32 f = 1.33 s
  "job": "prove the mixture ignites without a spark",   // one sentence, the reason the shot exists
  "beat": {
    "t_in":  "valve closes, sound drops out",
    "t_mid": "pressure trace on the gauge accelerates",
    "t_out": "the nozzle coughs a single hot slug"
  },
  "state_change": {                  // MUST exist, or the shot is a still
    "object": "chamber.fluid",
    "from": {"colour": "amber", "level": 0.62, "emission": 0.4},
    "to":   {"colour": "white-hot", "level": 0.18, "emission": 6.0},
    "at_frame": 660
  },
  "camera": {
    "verbs": ["dolly_in", "roll_ccw"],        // CameraBench taxonomy, not adjectives
    "from":  {"az": 112, "el": 10, "radius": 26, "lens": 52},
    "to":    {"az": 88, "el": 16, "radius": 19, "lens": 52},
    "focus_pull": [26.0, 19.0],
    "hold": false
  },
  "light": {"key": "practical_from_chamber", "change": "0 → 6 emission at f660, spill on bench"},
  "sound": {
    "layers": ["0.5 s hole", "transient 40 Hz", "noise body 600–9000", "room return"],
    "hole_at": "f644–f655"
  },
  "evidence": [{"tag": "EV0", "claim": "ignites on contact, no spark", "source": "doi/…"}],
  "probes": [
    {"id": "ignition_happens", "type": "emission_max", "target": "chamber.fluid", "min": 3.0, "within": [656, 668]},
    {"id": "no_earlier_flash", "type": "emission_max", "target": "chamber.fluid", "max": 1.2, "within": [648, 655]},
    {"id": "camera_travels", "type": "camera_distance", "min": 5.0},
    {"id": "no_static_hold", "type": "frame_delta", "min": 0.30},
    {"id": "sound_hole", "type": "rms_drop", "at": [644, 655], "min_db": -18}
  ],
  "kill_if": ["probe ignition_happens fails", "probe no_static_hold fails"]
}
```

**Why this fixes "ek hi still":** `state_change` is mandatory and `probes` assert it.
A shot with no state change cannot be written down. A shot whose state change does
not happen on screen fails its own probe and never reaches the render queue.

**Why this fixes "kis time kya dikhana hai":** `beat.t_in / t_mid / t_out` are three
timed obligations, and `probes` carry frame windows. Intent becomes a time-indexed
assertion, not prose.

## C2. The probe library (build this before anything else)

Twenty checks, all cheap, all exact, most of them readable straight out of the
Blender scene graph and the audio buffer — no model needed:

| Probe type | Reads | Catches |
|---|---|---|
| `state_reached` | object property at frame | "the tank never emptied" |
| `emission_curve` | material socket over time | "no ignition", "flash too early" |
| `camera_distance` / `camera_arc` / `lens_delta` | camera fcurves | "camera didn't move", "zoom vs dolly confusion" |
| `frame_delta` (downsampled luma) | rendered plates | static runs, dead holds |
| `subject_coverage` | mask/silhouette % | "animal fills frame", "subject lost in dark" |
| `silhouette_read` | edge energy on subject bbox | "shape is mush" |
| `colour_key` | mean hue/sat in 3 regions | colour-script violation |
| `focus_plane_hits` | DOF distance vs subject depth | focus on the wrong thing |
| `continuity` | last frame vs first frame (SSIM) | jump cuts inside a shot |
| `evidence_visible` | required prop in frame (bbox overlap) | claim without the object that proves it |
| `cut_frames` | scene frame map | shots > 3.0 s, cuts not on action |
| `sound_hole`, `rms_drop`, `lufs`, `true_peak` | audio | no silence before impact, loudness drift |
| `lipsync_null` (for narrated cuts) | VO alignment | text/picture drift |

Rule from the literature: **if a probe can be code, it must not be a VLM.** Use the
VLM only for: is this *beautiful*, is this *the same animal*, does this frame *read*
as a bombardier beetle.

## C3. The loop, with money attached

```
plan  ─► level gate (24/24)            refuse, free
  │
  ├─► shot cards (23 × JSON)           free — this is thinking, not rendering
  │
  ├─► PROBE PASS  (1 frame per beat, 480×270, spp 2, 1 card per second)   
  │       ~ 70 frames × 1.2 s = 1.5 min.  ← the step we never did
  │
  ├─► lookdev pass (1 still per shot, 640×360, spp 8)  ~ 23 × 25 s = 10 min
  │       VLM judge + probes; auto-repair; max 3 rounds
  │
  ├─► motion pass (start/mid/end per shot, 720×405, spp 2)  ~ 69 × 4 s = 5 min
  │       probes: state_reached, camera_distance, frame_delta
  │
  ├─► full render (2,160 f)            2.9 h local  /  ~25 min on 4×4090
  │
  └─► judge: probes on final plates + VLM on 8 key frames + audio gates → ship
```

The insight: **the probe pass costs 1.5 minutes and would have caught every flaw
that made the last film unacceptable** (no state change, no reveal, same look).
We spent 3 hours instead. That is a 100× ratio, and it is entirely a design choice.

## C4. The agent crew (concrete, not metaphorical)

| Agent | Input → output | Model need | Failure it prevents |
|---|---|---|---|
| **Director** | brief + level gate → `film.json` (acts, jobs, reversals) | strong reasoning | a film with no argument |
| **Physicist** | job → the law, the number, the part that fails | strong + retrieval | mechanism that is decoration |
| **Screenwriter** | job → 3 timed beats + state change | mid | shots that are "a look" |
| **Cinematographer ×2** | beat → camera verbs | mid, two temps | one repeated move |
| **Judge** | 2 cards + probes → ruling | mid | debate noise without decision |
| **Critic (vision)** | lookdev still + card | VLM | beautiful but irrelevant |
| **Editor** | 23 cards + audio → cut rhythm, truths | mid | pacing collapse |

Collaboration protocol: **Critique-Correct-Verify** for writing, **Debate-Judge**
for camera (both from FilmAgent, measured to beat a stronger single model). Cap at
3 rounds — FilmAgent's own setting.

## C5. Memory (the part that makes it compound)

Four files, all append-only, all committed:

1. `memory/production_ledger.json` — measured s/frame, per-shot real cost, failures.
2. `memory/failure_ledger.json` — *"foreground blade < 5 mm blocks frame"*, *"ring
   inside orbit radius lands in front of lens"*, *"suppressed CA at 8-bit"*. Every
   one of these was learned the hard way in this repo; none was written down in a
   machine-readable place until now.
3. `skills/` — executable skill library (Voyager), indexed by description.
4. `films/fingerprints.json` — anti-clone: world, palette, instrument, sound, rhythm.

An agent that cannot read its own past mistakes will re-learn them at 6 s/frame.

---

# PART D — BUILD PLAN (in order, with acceptance tests)

Effort is machine-hours of agent work, not calendar days.

| # | Build | Files | Acceptance test | Est. |
|---|---|---|---|---|
| **0** | **Stop the bleeding**: Wet Leaf gets the plan it never had — `wetleaf.mst` → `plan.json` → `verify_level_gate` (must score ≥ 22/24 or the film is declared a demo, not a deliverable) | `films/plans/wet-leaf-plan.json`, `films/wet-leaf.json` | gate prints `PASSED` | 2 h |
| **1** | **Shot-card schema + validator** — the JSON above; `validate_cards.py` enforces: `job` is one sentence, `state_change` present, every beat timed, ≥ 3 probes, frame windows inside the shot | `schemas/shot_card.schema.json`, `scripts/validate_cards.py`, `docs/SHOT_GRAMMAR.md` | a 23-card file validates; a card without `state_change` is *rejected* | 3 h |
| **2** | **Probe library** — 20 checks, scene-side + plate-side + audio-side; emits `probes.json` with pass/fail per window | `craft/probes.py`, `craft/probe_gate.py` | run on the *shipped* Wet Leaf: it must FAIL ≥ 6 probes (proof the gate works) | 5 h |
| **3** | **Probe-pass renderer** — 1 frame per beat at 480×270 spp 2; contact sheet per film; auto-repair hook | `scripts/probe_pass.py` | 90 s film → ≤ 2 min, 70 frames, one HTML sheet | 3 h |
| **4** | **Authoring agents** — Director/Screenwriter/Cinematographer×2/Judge with the two collaboration algorithms; output only `shot_card.json` | `agents/crew.py`, `agents/prompts/*.md` | 3 blind briefs → cards that pass layer-1 validator ≥ 90 % | 8 h |
| **5** | **Compiler** — card → scene module: camera verbs → fcurves (CameraBench names), state_change → keyframes, light change → sockets | `craft/compile_card.py` | one card renders a 3 s shot with its probes green | 6 h |
| **6** | **Dual judge** — probes first, VLM second, with *annotated* renders (SceneAssistant trick: labels + axis HUD burned into the review frame) | `craft/judge.py` | on 20 known-good / 20 known-bad plates: ≥ 90 % agreement with a human list | 6 h |
| **7** | **Skills become executable** — rewrite `skills/01-10` as `SKILL.md` + `scripts/` + `references/`, descriptions written for retrieval | `skills/*/` | `skills-ref validate` passes; Voyager-style retrieval returns the right skill for 10/10 queries | 6 h |
| **8** | **Throughput** — Flamenco (or split-frame) over 2–4 GPU nodes; probe pass parallelised | `ops/flamenco/*.yaml` | 2,160 frames in ≤ 30 min at 720×405 spp 3 | 4 h |
| **9** | **Real-plate hybrid** (biggest visual jump per hour) — SplatTrack/COLMAP + 3DGS background, CG creature composited with Z; HDRI probed on set | `craft/splat_plate.py`, docs | a real leaf close-up with our beetle sitting in it, correct occlusion | 10 h |
| **10** | **Asset generator** — TRELLIS.2 (MIT) image→PBR meshes for props/insects; a "reference image" prompt library per asset | `craft/gen_asset.py` | mesh with PBR maps imports to Blender, < 60 s on rented GPU | 6 h |

**Total ≈ 59 machine-hours to a system that cannot ship the last film again.**
That is about four of the sessions we just spent rendering one.

---

# PART E — What "invincible" has to mean, measurably

Autonomy is not a feeling; it is a **pass rate with zero interventions**:

| Level | Definition | Today |
|---|---|---|
| **L0 Pipeline** | renders what it is told, gates on pixels | ✅ achieved |
| **L1 Planned** | every film has `plan.json` + `film.json`, level gate ≥ 22/24 before render | ❌ (Wet Leaf: none) |
| **L2 Intentional** | every shot has a card with a job + state change + probes; probe pass runs before lookdev | ❌ |
| **L3 Self-correcting** | agent repairs its own failures up to 3 rounds; ≥ 90 % of probe failures auto-fixed | ❌ |
| **L4 Compounding** | skill library + failure ledger: the *same* failure never recurs twice across films | ❌ |
| **L5 Autonomy** | one brief in → shipped film out, 0 human edits, 100 % of probes+cards+gates green, reproducible from `film.json` alone | ❌ |
| **L6 God mode** | L5 + **3 variants per shot**, chosen by the dual judge, with the choice logged and defensible; and the film passes a *blind* human preference test against the previous film ≥ 70 % | ❌ |

**L6 is the honest ceiling of "ultra god mode":** not "AI makes films", but *an
agent that can afford to try three times per shot and knows which one is better.*

---

# PART F — The six moves, ranked by (level gained ÷ hour)

1. **Mandatory shot card with `state_change`** (3 h) — kills "one still × 23" permanently.
2. **Probe gate before lookdev** (5 h) — the 1.5-minute pass that replaces 3 hours of regret.
3. **Level gate actually run** (2 h) — the repo's own refusal mechanism, restored.
4. **Executable skills + failure ledger** (10 h) — stops re-learning at 6 s/frame.
5. **Dual judge (code first, VLM second)** (6 h) — replaces "looks fine to me".
6. **Real plates via splat + TRELLIS assets** (16 h) — the only move that changes *what the frame contains*, not how it is judged.

Everything else (more spp, more shots, faster cards, a better grade) is optimisation
of a system that was already fast enough and still wrong.

---

# PART G — Sources

| # | Source | URL |
|---|---|---|
| 1 | FilmAgent (arXiv 2501.12909; SIGGRAPH Asia '24) | https://arxiv.org/abs/2501.12909 · https://github.com/HITsz-TMG/FilmAgent |
| 2 | VideoClaw (HITsz-TMG, 2026) | https://github.com/HITsz-TMG/VideoClaw |
| 3 | SceneCraft (ICML 2024) | https://arxiv.org/abs/2403.01248 |
| 4 | SceneAssistant (visual-feedback agent) | https://arxiv.org/html/2603.12238v1 |
| 5 | BlenderWorld (dual-judge benchmark) | https://arxiv.org/html/2610.23986v1 |
| 6 | MotionGraphicsBench (programmatic verification vs VLM judges) | https://arxiv.org/pdf/2611.10592 |
| 7 | FrontierVideo (probes for coding agents) | https://arxiv.org/pdf/2611.39988 |
| 8 | CameraBench (camera-motion taxonomy) | https://arxiv.org/abs/2504.15376 · https://linzhiqiu.github.io/papers/camerabench/ |
| 9 | VBench / VBench++ | https://arxiv.org/abs/2311.17982 |
| 10 | VideoScore (EMNLP 2024) | https://arxiv.org/abs/2406.15252 · https://github.com/TIGER-AI-Lab/VideoScore |
| 11 | ImageReward / imscore (frame preference reward) | https://github.com/zai-org/ImageReward · https://github.com/RE-N-Y/imscore |
| 12 | Voyager (skill library) | https://voyager.minedojo.org/ · https://github.com/MineDojo/Voyager |
| 13 | Agent Skills standard | https://agentskills.io/specification |
| 14 | Blender MCP (mcp-for-blender / official Lab extension) | https://github.com/ahujasid/mcp-for-blender |
| 15 | Flamenco (render manager) | https://flamenco.blender.org/usage/quickstart/ |
| 16 | TRELLIS.2 (MIT image→PBR 3D) | https://github.com/microsoft/TRELLIS |
| 17 | SplatTrack (COLMAP + splat + Blender camera) | https://github.com/adithyasridhar1211-lang/splatTrack |
| 18 | 3DGS Render by KIRI (splats in Blender) | https://github.com/Kiri-Innovation/3dgs-render-blender-addon |
| 19 | Veo 3.1 (ingredients / first-last frame / extension) | https://developers.googleblog.com/introducing-veo-3-1-and-new-creative-capabilities-in-the-gemini-api/ |
| 20 | Repo's own level engine & gates (this document's counter-evidence) | `docs/CREATIVE_ENGINE.md`, `scripts/verify_level_gate.py`, `films/planthopper-gears-v17.json`, `skills/07-autonomous-ultra-monarch/SKILL.md` |

---

## One paragraph to keep

The last film failed because **we measured the picture and never wrote down the
intention**. Every serious system in the research agrees on the fix, and they agree
on the order: **write the intent as data (shot cards), prove it with code (probes),
argue with agents (critique/debate), and only then spend render time.** The repo
already contained a refusal mechanism for the *idea* (`verify_level_gate`) — it just
had no equivalent for the *shot*. Build layer 3, and the same pipeline that produced
one still 23 times becomes incapable of producing it.
