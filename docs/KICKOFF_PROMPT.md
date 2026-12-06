# Kickoff Prompt — How To Start A New Chat At The V17.1 Benchmark

> **Why this file exists:** a repository can hold the whole standard and still produce a mediocre first turn if the very first message is vague ("make me a video"). The first message is the single biggest lever on output quality. Paste the block below and a fresh session starts at the V17.1 floor instead of rediscovering it.

---

## 1. Copy-paste this as your FIRST message in the new chat

```text
Read the repo FIRST, in this exact order, before you reply or plan anything:
1. AGENTS.md  (constitution: hard bans, gates, delivery protocol, definition of done)
2. benchmarks/PRODUCTION_LEDGER.md  (measured s/frame, disk, wall-clock — quote these, never guess)
3. benchmarks/v17.1_full_film_golden/BENCHMARK_MANIFEST.json  (the bar + regression contract)
4. skills/07, skills/08, skills/09  (the playbooks for this exact kind of work)
5. Open benchmarks/v17.1_full_film_golden/*.jpg with read_file and LOOK at them.
6. docs/CREATIVE_ENGINE.md + docs/LEVEL_RUBRIC.md  (the level engine, topic-agnostic)

Then: write the plan JSON (scripts/verify_level_gate.py --template) for my topic,
and run scripts/verify_level_gate.py plan.json until it prints passed:true (>= 22/24,
all killer criteria 2/2). Show me the plan table and the one image nobody has seen.

Only after the plan passes, confirm in 5 lines: engine lock, spp/resolution,
batch size and ETA, audio standard, typography rule. Then start.

My brief: <describe your film here — subject, duration, tone, aspect, deadline>

Non-negotiable (from AGENTS.md):
- Headless Blender 4.5 CYCLES + OIDN (RGB_ALBEDO/FAST) + real 3D shutter motion blur.
- Look-dev still per shot, inspected with read_file, before ANY batch render.
- Audio: pedalboard BrickwallLimiter, -14.0 LUFS / <= -1.0 dBTP, no 3-7 kHz harshness.
- Typography: clean screen only, zero HUD boxes, zero subtitle pills.
- Before presenting or uploading: scripts/verify_v16_gate.py must print passed:true,
  and my eyes must see 6+ frames via read_file.
- Quote time/disk from benchmarks/PRODUCTION_LEDGER.md, not from intuition.
- Level is a gate, not a vibe: scripts/verify_level_gate.py must pass before render.
```

## 2. Short Urdu/Roman version (same effect)

```text
Pehle repo padho, phir baat karo: AGENTS.md -> benchmarks/PRODUCTION_LEDGER.md ->
benchmarks/v17.1_full_film_golden/BENCHMARK_MANIFEST.json -> skills/07,08,09 ->
golden frames read_file se dekho. Phir 5 lines me batao: engine lock, spp/resolution,
batch size + ETA, audio standard, typography rule. Uske baad hi shuru karo.

Brief: <yahan apni film likho>

Non-negotiable: Blender 4.5 CYCLES + OIDN + 3D motion blur | look-dev gate har shot ka |
-14 LUFS, no 3-7 kHz harshness | clean screen only (no HUD/pills) |
verify_v16_gate.py passed:true + 6 frames apni aankh se dekhe bagair kuch present/upload na karo.
Time/disk ledger se quote karo, andaze se nahi.
```

---

## 3. What "same level" actually depends on

| Factor | In the repo? | Consequence |
| :--- | :--- | :--- |
| Engine, spp, shutter, batch sizing, budget numbers | **Yes** (`AGENTS.md`, `PRODUCTION_LEDGER.md`) | Reproducible floor, no guessing |
| Hard bans (CSG anatomy, static holds, harshness, HUD boxes) | **Yes** | The failure modes of the past cannot return silently |
| Working reference code (5 scripts, 9 SDK modules) | **Yes** | No from-scratch derivation |
| Vision reference (12 approved stills + manifest) | **Yes** | Visual bar is inspectable, not described |
| Automated gates (video gate + audio gate) | **Yes** | Quality is provable, not asserted |
| Taste: which 8 micro-shots, which metaphor, the one surprising idea | **No** | This is where a new session can land *below* the V17.1 film even with a passing gate |
| Rendered frames in `/tmp` | **No** (ephemeral) | Re-render costs `~3.5 h` for `2,298` frames |
| Half-finished production state | **No** (until V18 `production_state.json`) | A chat that dies mid-render cannot resume cheaply |

**Practical reading:** the *floor* is guaranteed, the *ceiling* is not. A new session with the kickoff prompt will produce something that passes every gate and looks of a piece with V17.1. Whether it finds a better idea than the Mobius loop is craft, and craft has to be asked for — see below.

## 4. Two sentences that lift the ceiling (optional, add to the brief)

- "Give me **one visual idea I have not seen before** — a metaphor carried by the camera or the physics, not by a caption."
- "Before you render, show me the **shot list as a table** (shot, seconds, lens, movement, metaphor, sound) and the one cut that will make people rewatch."
