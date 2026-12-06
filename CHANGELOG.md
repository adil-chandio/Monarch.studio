# Changelog — Monarch Studio Cinema Stack

## 18.5.0 — Act II render, Act III engine, tier-B compose

- `blender_bombardier_act2.py`: 18 shots, ``show-stopper`` bugs fixed (`jet` mode was
  silently building the beetle scene; emission keyframed on the node instead of the
  socket; film-json slug/prefix resolution).
- `blender_bombardier_act3.py`: new engine, 20 argument shots over six archetypes.
- `compose_bombardier_master.py`: tier-B master — Lanczos upscale to 1920x1080 plus
  a 0.6-radius unsharp at 55 %, x264 CRF 16, AAC 320k, honest failure on missing plates.
- Look gate: Act I now passes (crush 33.5 % from 47.2 %, fill 0.24, exposure 0.42).
- Measured: 2.30 s/frame clean, 3.4 s/frame contended at 720x405 spp4.


All versions are the `sdk/monarch_blender_v16.__version__` value. Every entry below
changed how a *future session* behaves, not just what a video looked like.

## `18.4.0` — Season episode 2 (pilot): the trap-jaw latch

**Added**
- `films/plans/trapjaw-latch-plan.json` — level gate `24/24`, all five killers at `2/2`, series-aware anti-clone.
- `films/trapjaw-latch.json` — 14 shots, `1860` frames, `62 s`, 9:16, with a `biomech` block that pins the measured strike.
- `projects/trapjaw-latch-pilot/` — `trapjaw_scene.py` (mm-scale anatomy), `trapjaw_physics.py` (calibrated latch), `blender_trapjaw_engine.py`, `build_trapjaw_audio.py`, `compose_trapjaw_master.py`, `cards.json`.
- `scripts/verify_level_gate.py` — series siblings are held to `25%` divergence **and** must still clear `65%` against the nearest foreign film.
- `scripts/verify_anti_clone.py` — same series ⇒ `25%` bar, everything else `65%`.
- `sdk/monarch_blender_v16/series.py` — `realised_sec` ⇒ explicit PILOT warning.
- Audit grew to **`30` checks**.

**Measured**
- Latch calibrated to the published strike: `0.1298 ms`, tip `55.87 m/s` (published `35–64`), `85.0 µJ` (`-4.07 log10 J`), tip acceleration `2.84e5 g` — inside the "order of 10^5 g" envelope.
- Season escalation corrected from invented numbers to measured ones: ep1 `-5.27` (froghopper `5.3 µJ`), ep2 `-4.07` (`85 µJ`), step `1.20` orders.

**Findings this episode produced**
1. **The season's escalation numbers were invented.** Real energies differ by 1.2 orders, not the 1.0-order steps the file claimed, and only ep1/ep2 are measured. Axis `min_step` is now `0.5`, unmeasured episodes carry `estimated: true`, and the gate warns.
2. **A missing `fingerprint` block fakes divergence.** The pilot first scored `83%` against ep1 because its palette/instrument/sound lists were empty. With the real block it is `32%` — and honest.
3. **The first tip-acceleration metric was garbage**: differentiating the whole curve through the hard stop produced `9.3e10 rad/s²` (the stop is a discontinuity, not an acceleration). Excluding it gives `4.7e8 rad/s²`.
4. **18 glass dust motes cost more render time than the entire ant** (`25 s/frame` vs `7 s/frame` after making them emissive).
5. **Provenance graded a stale file.** Fixed temp filenames meant that when a seek ran past the end of a shorter master, ffmpeg wrote nothing and the check read the *previous film's* frame — `0.986` against the wrong film, passing. The decode now deletes the target first, and a past-EOF case is in the self-test.
6. **The package certified the plan, not the file.** Platform durations were checked against `film.json` (`62 s`) while the master was `12 s`. `media_info()` now probes the MP4 and the gate prints `PILOT master: 12.0s of 62.0s planned` — after which YouTube long-form (`min 33 s`) and Shorts (`min 15 s`) correctly **fail**.
7. **A still subject plus a locked camera is a static hold, even if the animation runs.** The trigger shot produced 119 pixel-identical frames; the camera now dollies on every shot (house rule), which is both better filmmaking and what the frame gate is measuring.

**Delivered (pilot, Act I)**
- `media/trapjaw-latch-pilot.mp4` — `12.0 s`, `1080x1920`, `360` frames, `4.7 MiB`, sha256 `4ba48053…`, AAC `-14.4 LUFS`
- Frame gate: contiguous, `0` static runs, `0` duplicate pairs, first frame in motion
- Shipped-audio gate: passed on the AAC, not the WAV
- Delivery kit: `media/deliverables-trapjaw-latch/`
- Upload package: built, and **correctly not publishable** at `12 s`

## `18.3.0` — P7: distribution package

**Added**
- `sdk/monarch_blender_v16/distribution.py` — platform limits as **data** (`youtube_long`, `youtube_shorts`, `instagram_reels`, `tiktok`), `build_metadata`, `compliance`, `build_package`, `verify_package`, and `provenance`.
- `scripts/verify_distribution.py` — builds `dist/<film-id>/` (per-platform JSON, shorts cut commands, derived 16:9 thumbnail, CHECKSUMS) and fails on any published limit. `--self-test` has 11 negative/positive cases.
- `monarch package <film> --mp4 <master>`.
- `media/deliverables/thumbs.json` — thumbnail provenance record (frame, second, act).
- Audit grew to **`28` checks**.

**Measured — thumbnail provenance (the silent failure this closes)**
- own frames: `0.986 / 0.833 / 0.993` SSIM, colour delta `~2`
- a frame from `gecko.mp4` at the same timestamps: `0.074 / 0.288`, colour `88 / 37`
- 16:9 derive is a native crop contained on black (`scale 0.94`, no invented pixels)

**Honest limits**
- `film.json` carries no transcript, so **no SRT is generated**; the package warns every platform until captions are authored by hand.
- `dist/` is gitignored: the package is rebuilt and re-gated, never committed stale.

## `18.2.0` — P6: GPU readiness & parity

**Added**
- `sdk/monarch_blender_v16/render_backend.py` — `probe()` (what devices this build actually sees), `configure()` (deterministic Cycles: fixed seed, adaptive sampling off, persistent data), `readiness()` (blockers vs warnings), `parity()` (SSIM **+ tone + speed**), `tone_delta()`.
- `scripts/verify_gpu_parity.py` — `--probe` (honest `UNVERIFIED` without a GPU), `--film` (readiness), `--pair` (SSIM/tone/speed), `--real-check` (four real Cycles renders), `--self-test`.
- Audit grew to **`26` checks**.

**Measured (real Cycles+OIDN renders, CPU, `8 spp`, `320x568`)**
- same seed → SSIM `1.0000`, `mean_delta 0.00000`
- re-seeded → SSIM `0.9962`, `mean_delta 0.00130` → **passes** (legitimate noise floor)
- key light at `80%` → SSIM `0.9955` (**above** the `0.985` bar), `mean_delta 0.02068` → **fails on tone only**

The third row is the reason parity is not SSIM-only: a device that integrates light `20%` off would have passed a structure-only gate.

**Honest status:** this sandbox has **no GPU** (`devices: OPTIX [] / CUDA [] / HIP [] / ONEAPI [] / METAL []`). Readiness is verified; GPU parity is **unproven** until `--pair` is run on hardware.

## `18.1.0` — P5: series engine

**Added**
- `sdk/monarch_blender_v16/series.py` — season model: shared identity + one escalating quantity, per-episode `one_image` / `motif` / `new_cost` / `rhythm`.
- `films/season.json` — first real season, **Small Machines**, 6 episodes, escalation `5.0` orders of magnitude (`1 µJ → 100 mJ`), `457 s`, finale is the ep1 gear printed `200x` and turned by a human hand.
- `scripts/verify_series_gate.py` — 5 rule families, 9 negative self-tests (duplicate image, flat escalation, free escalation, no callback, re-skin, alien world, budget drift, too short) all caught.
- `monarch season films/season.json` — gate + production queue + `next to build`.
- `skills/10-series-arc-and-season-planning/SKILL.md`.
- Audit grew to **`24` checks**.

**Measured**
- Sibling divergence ep1→ep6: `30% / 41% / 47% / 52% / 53%` (bar `25%`); finale motif rhymes `33%` with ep1 (bar `30%`).

## `18.0.0` — P1–P4: contact, aspect, originality, delivery

**Added**
- `sdk/monarch_blender_v16/leg_ik.py` — analytic two-bone IK + world-locked plant contact. Gate: `0.000 mm` plant drift, `0` reach violations, `0` knee inversions, while the rig-locked bug produces a visible `1.193 mm` skate (so the metric is proven, not assumed).
- `sdk/monarch_blender_v16/multi_aspect.py` + `scripts/reframe_masters.py` — subject-aware reframing to `16:9` / `1:1` / `4:5` with an energy-retention score; refuses to upscale; tells you when a shot must be re-rendered wider. Control: aware crop retains `100%` of energy, blind crop `0%`.
- `scripts/verify_anti_clone.py` + `films/fingerprints.json` — derived fingerprint (world, palette, instruments, sound, rhythm, optics, delivery), `>= 65%` divergence to ship. Self-test: identical `0%`, unrelated `81%`.
- `scripts/make_deliverables.py` — thumbnails from the three highest-detail frames, metadata with act chapters, three `35 s` shorts specs, and a sha256 manifest.
- `monarch ship` — delivery kit + verify chain in one command.
- Audit grew to **`22` checks**.

## `17.5.0` — Simulated Biomechanics

**Added**
- `sdk/monarch_blender_v16/latch_spring.py` — the jump is now integrated, not keyframed: latch + torsional spring + leg inertia + body reaction. Measured `418 G` peak, `0.556 ms` stroke, `1.458 m/s` takeoff, `25.3%` energy transfer, zero latch leak.
- Trochanteral-gear yaw model: `3.58 deg` yaw with gears (`30 us` jitter) vs `35.77 deg` without (`300 us`) — the S04 misfire is now a simulation result.
- `scripts/verify_physics_gate.py` — bands + latch-leak check + `bake_curves()` sanity; `--self-test` proves a `100x` stiffer spring is rejected.
- `film.json` gained a `biomech` block (params, targets, measured) that the validator checks for consistency.
- Audit grew to `18` checks.

## `17.4.0` — Film Compiler Foundations

**Added**
- `films/<film>.json` — one file per film (shot registry, frame math, VO lines, gates, deliverable hash). Validated by `scripts/validate_film.py`; template with `--new`.
- `scripts/monarch.py` — `validate`, `status` (rendered vs missing per shot + measured ETA), `render --execute` (**resumable**: scans split `build.frames_3d` directories, renders only contiguous gaps), `verify` (deliverable + shipped AAC + motion in one call), `gates` (all self-tests), `doctor`.
- `scripts/verify_visual_gate.py` — SSIM against approved golden frames, with a self-test that proves it separates a good render (`1.000`) from a broken one (`0.574`).
- Audit grew to `17` checks (film validation + visual-gate self-test added).

## `17.3.0` — Fine-Grained Reproducibility

**Fixed**
- `ASSET_DIR` no longer points at `/tmp`: HDRIs, tiling textures and locked narration stems are vendored in `assets/` (CC0 + session VO) and resolved by `sdk/monarch_blender_v16/asset_paths.py`.
- `setup_hdri_ibl` **raises** on a missing HDRI instead of silently rendering a flat grey world.
- `bootstrap_v16_blender.sh` no longer aborts under `set -e` when a fallback download fails, and skips the network entirely when the vendored assets are present.
- Requirements are **fully pinned** (`pillow`, `imageio`, `imageio-ffmpeg`, `soundfile` were floating).
- Level-gate loophole closed: killer criteria can no longer pass on eloquent filler — `>= 3` of the 5 must carry a number, unit or measurement.

**Added**
- `scripts/verify_frames.py` — frame-sequence gate: contiguity, static-hold limit (`3.0 s`), exact-duplicate detection, cut density, first-frame motion. Measured on the V17.1 master: `2,298` frames, longest hold **`0.00 s`**, `0` duplicates, `53.3` cuts/min.
- `scripts/verify_audio_gate.py --from-mp4` — verifies the **shipped** AAC, not just the WAV.
- `scripts/audit_repo.py` — `16` checks, including forcing every gate to fail.
- `.github/workflows/quality-gates.yml` — CI for the audit and all gates.
- `docs/AUDIT_V17.2.md` — the reproducibility audit, with open gaps and severity.

## `17.2.0` — The Level Engine

**Added**
- `docs/CREATIVE_ENGINE.md` (six ladders, 4-act skeleton, idea generator, `EV0/EV1/EV2` truth discipline).
- `docs/LEVEL_RUBRIC.md` (`24` points, five killers) and `scripts/verify_level_gate.py`.
- `tools/director-producer-os/` un-ignored and tracked (dramaturgy, Murch, Bruce Block, anti-clone registry).

## `17.1.0` — Velvet ASMR + Clean Screen

**Added**
- Full-length `76.60s` / `2,298`-frame 4-act film, seamless Mobius loop.
- Anti-harshness audio suite (`3–7 kHz` notch, `7.8 kHz` LPF, warmth-over-harshness gate).
- Clean-screen word-synced Karaoke-Spring typography (`76` cards / `210` words), zero HUD boxes.
- `scripts/verify_audio_gate.py`, `benchmarks/PRODUCTION_LEDGER.md`, `skills/08`, `skills/09`.

## `17.0.0` — Autonomous Ultra Monarch

- Headless Blender 4.5 Cycles + OIDN + real 3D shutter motion blur, binaural Pedalboard SFX, `552`-frame pilot.
