# Monarch Studio — V18.4 "Autonomous Ultra Monarch" Cinema Constitution (`AGENTS.md`)

> **MANDATORY ENTRY POINT FOR EVERY AGENT SESSION**
> Whenever a new chat session connects to `adil-chandio/Monarch.studio`, read this file FIRST — before planning, coding, or rendering any video or 3D visual deliverable.
> **The `V18.4` (`18.4.0`) Headless Blender `4.5 LTS` (`CYCLES` + `OpenImageDenoise` + 3D Shutter Motion Blur + Linear Optical Halation + Velvet ASMR Binaural Audio + Clean-Screen Karaoke-Spring Kinetic Typography) benchmark is the non-negotiable quality floor.**
> Never regress below `benchmarks/v17.1_full_film_golden/`, `benchmarks/v17_ultra_golden/`, or `benchmarks/v16_golden/`.

---

## 0. New-Session Read Order (do this in the first `2 minutes`)

| # | Read | Why |
| :--- | :--- | :--- |
| 0 | `docs/KICKOFF_PROMPT.md` | The first-message prompt that makes a fresh session start at this floor (paste it, or accept it if the user pasted it) |
| 0b | `docs/CREATIVE_ENGINE.md` + `docs/LEVEL_RUBRIC.md` | **The level itself, topic-agnostic** — six ladders, the 4-act skeleton, the 24-point rubric. This is what makes ANY topic come out at V17.1 level. |
| 1 | `AGENTS.md` (this file) | Hard bans, gates, delivery protocol |
| 2 | `benchmarks/PRODUCTION_LEDGER.md` | **Real measured `s/frame`, disk, and wall-clock budgets** — quote these, never guess |
| 3 | `benchmarks/v17.1_full_film_golden/BENCHMARK_MANIFEST.json` | The actual bar: shot registry, delivered masters, regression contract |
| 4 | `skills/07-autonomous-ultra-monarch/SKILL.md` -> `skills/08-full-length-four-act-production/SKILL.md` -> `skills/09-velvet-asmr-and-clean-screen-typography/SKILL.md` -> `skills/10-series-arc-and-season-planning/SKILL.md` | The playbooks for the exact work requested |
| 5 | `projects/planthopper-gears-v17-ultra-pilot/*.py` | Working end-to-end reference code (copy patterns, do not rewrite from zero) |
| 6 | `benchmarks/v17.1_full_film_golden/*.jpg` via `read_file` | Look at the floor with your own eyes before you plan anything |

**Do not ask the user to re-explain the benchmark.** Everything needed to hit V17.1 quality is in those six steps.

---

## 0b. The Level Contract (applies to ANY topic — read before planning a single shot)

The pipeline guarantees the *floor* of execution. **`docs/CREATIVE_ENGINE.md` + `docs/LEVEL_RUBRIC.md` guarantee the *level* of the idea**, for any subject the user brings.

1. **Write a plan JSON first** (template: `scripts/verify_level_gate.py --template`; worked example on an unrelated topic: `docs/examples/example_plan_spider_web.json`).
2. **Run the gate:** `.venv/bin/python3 scripts/verify_level_gate.py plan.json` must print `passed: true` (`>= 22/24`, all five killer criteria at `2/2`).
3. **A failed plan is not fixed by better pixels.** Do not render, do not storyboard, do not call `add_voice` until the plan scores.
4. **Five killers:** `physical_spine`, `stakes_anchor`, `one_image`, `truth_discipline`, `sound_identity`.
5. **The one-sentence test:** the film's idea must survive with the subject's name deleted. If it only works because the subject is interesting, the level is not there.
6. **Do not clone the last film.** `>= 65%` divergence from `tools/director-producer-os/catalog/production_fingerprints.json`; register the new fingerprint before rendering.

---

## 1. Non-Negotiable Quality Floor & Hard Bans

1. **Engine Lock (`Headless Blender 4.5 LTS` + `CYCLES` + `OIDN` + `3D Shutter Motion Blur`):**
   - All 3D documentary, macro biology, mechanical cutaway, product, and sci-fi cinema renders MUST use native **Headless Blender 4.5 (`bpy==4.5.17`)** with **`CYCLES` path tracing + `OPENIMAGEDENOISE` (`RGB_ALBEDO` + `FAST`) + real 3D shutter motion blur (`0.20–0.28`) + Blender 4.5 linear `FOG_GLOW` optical halation**.
   - **STRICTLY BANNED:**
     - Assembling organic creatures or hero props out of hard-intersecting Three.js / WebGL CSG primitives (`SphereGeometry` + `CylinderGeometry` + `ConeGeometry`), rendering with `scene.environment = null`, or using flat hex colors without subsurface scattering, curvature variation, and micro-bump.
     - Static robotically interpolated cameras (`lerp`) or holding single cuts past `3.0 seconds` without a micro-cut, speed ramp, or Zack-D object pass-through.
     - Thin 1-layer synthetic sine-wave beeps or unmastered audio without Spotify `pedalboard` mastering (`-14.0 LUFS` integrated, `-1.0 dBTP` true-peak ceiling via `BrickwallLimiter`).
2. **Velvet ASMR Audio Lock (`skills/09`, Part A) — machine-verified, not asserted:**
   - No ear-piercing energy in **`3–7 kHz`**. Every metallic layer gets the notch + the master gets the `7.8 kHz` low-pass.
   - **Two different warmth metrics exist; do not confuse them** (`scripts/verify_audio_gate.py` enforces both profiles):
     - **SFX bus** (`60–850 Hz` vs `2,500–6,000 Hz`, pre-master): must be `>= +30 dB`. V17.1 measured `+63.5 dB`.
     - **Final master** (`42–1,150 Hz` vs `3–7 kHz`, VO present, so 2–5 kHz speech energy is legitimate): must be `>= +14 dB`. V17.1 measured `+20.6 dB`; the older V17.0 pilot measured only `+11.5 dB` and is therefore **below today's floor**.
   - Gate command: `.venv/bin/python3 scripts/verify_audio_gate.py <wav> [--profile master|sfx]`.
   - Organic textures only: rosewood marimba clicks, walnut ratchet locks, silk-leather friction, water bloops, `44 Hz` sub-heartbeats, D-Dorian warm pad. VO drift `<= 1.0 ms`.
3. **Clean-Screen Typography Lock (`skills/09`, Part B):**
   - **Zero HUD telemetry boxes, zero dark subtitle pills, zero opaque panels over the 3D frame.** Words render as word-synced Karaoke-Spring micro-cards with gradient fill, glow, `5 px` obsidian contour, and a glowing underline bar.
   - Cards are driven by **absolute frame windows from the audio-aligned word timings** — every narrated word belongs to exactly one card window.
4. **Pilot-First Scope Gate (`~18–20s` Clean VO Cut):**
   - When starting a new script or multi-minute film, **build and present the first `~18–20 seconds`** (ending on a clean sentence/beat boundary — never cutting mid-word) unless the user explicitly instructs to render the full duration immediately. Once approved (or when continuing an approved pilot), extend on the exact same pipeline via `skills/08`.
5. **Mandatory Look-Dev Visual Gate BEFORE any batch render:**
   - Never launch a multi-hundred-frame sequence blind.
   - Render **1 hero look-dev still per micro-shot** (`--mode lookdev`), inspect **every** still via `read_file` against the benchmark frames, and fix normals, ground contact, framing, tracking lag, HDRI reflection tint, scale, or bokeh before batch rendering. Re-inspect after every fix.
6. **Portfolio Protection (`index.html`):**
   - `index.html` and the 8 original portfolio `.mp4` files in `media/` power the live static portfolio site. Never modify `index.html` or delete existing portfolio films unless the user explicitly asks to update the website.

---

## 2. Immediate Session Bootstrap (Run in `< 45 Seconds`)

Every fresh sandbox starts without `.venv` or X11 shared libraries. Do NOT troubleshoot `libXrender.so.1` from scratch — run the 1-command bootstrapper immediately (installs `bpy==4.5.17`, `pedalboard`, `pyloudnorm`, `soundfile`, `scipy`, `trimesh`, `pillow`, `imageio-ffmpeg`, and compiles `/tmp/bpy_shims`):

```bash
bash scripts/bootstrap_v16_blender.sh
```

Always invoke Blender Python scripts with `LD_LIBRARY_PATH="/tmp/bpy_shims"`:

```bash
LD_LIBRARY_PATH="/tmp/bpy_shims" .venv/bin/python3 your_script.py --mode lookdev
```

Sanity check before planning any render (must print a version string, not an import error):

```bash
LD_LIBRARY_PATH="/tmp/bpy_shims" .venv/bin/python3 -c "import bpy; print(bpy.app.version_string)"
```

Then run the **repository self-audit** — `12` checks that catch a silently degraded pipeline (missing assets, dead doc links, a gate that stopped biting). If this is not `12/12` green, **stop and fix it** before rendering anything:

```bash
.venv/bin/python3 scripts/audit_repo.py
```

---

## 3. Repository Architecture, V17.1 SDK & Modular Skillset

Use the reusable V18.4 SDK (`18.4.0`) in `sdk/monarch_blender_v16/` and read the relevant playbook in `skills/` for each stage:

**Every film is described by one file: `films/<film>.json`.** Shot registry, frame math, VO lines, gates and the deliverable hash all live there — never duplicated across scripts. Start with `scripts/validate_film.py --new`.

| Stage | Skill Playbook | Reusable SDK Module / Tool |
| :--- | :--- | :--- |
| **0. V17 Ultra Choreography, Physics & Binaural SFX** | `skills/07-autonomous-ultra-monarch/SKILL.md` | `cinema_camera_rig.py`, `biomech_physics.py`, `eargasm_sfx_engine.py`, `retention_compositor.py` |
| **0c. Delivery kit (thumbnails, metadata, shorts, manifest)** | `skills/06-compositing-forensic-qa-and-drive/SKILL.md` | `scripts/make_deliverables.py` · `monarch ship` |
| **0d. Anti-clone** | `skills/10-series-arc-and-season-planning/SKILL.md` | `scripts/verify_anti_clone.py` + `films/fingerprints.json` |
| **0f. GPU parity & readiness** | `skills/08-full-length-four-act-production/SKILL.md` | `render_backend.py` + `scripts/verify_gpu_parity.py` |
| **0g. Upload package (per-platform)** | `skills/06-compositing-forensic-qa-and-drive/SKILL.md` | `distribution.py` + `scripts/verify_distribution.py` · `monarch package` |
| **0e. Season arc (multi-film)** | `skills/10-series-arc-and-season-planning/SKILL.md` | `films/season.json` + `scripts/verify_series_gate.py` · `monarch season` |
| **1. Script, Beats & Voice Lock** | `skills/01-director-plan-and-voice-lock/SKILL.md` | `add_voice` -> `generate_speech` -> `eargasm_sfx_engine.py` (`-14 LUFS`, `-1.0 dBTP`) |
| **2. Organic SDF & glTF Prep** | `skills/02-organic-sdf-and-asset-prep/SKILL.md` | `sculpt_sdf.py` & `gltf_sanitizer.py` |
| **3. Cycles Shaders & Macro Optics** | `skills/03-cycles-shading-and-macro-optics/SKILL.md` | `cycles_materials.py` & `scene_and_optics.py` |
| **4. Look-Dev Visual Gate** | `skills/04-lookdev-visual-gate/SKILL.md` | Compare `--mode lookdev` stills vs `benchmarks/v17.1_full_film_golden/` via `read_file` |
| **5. Persistent-BVH Batch Render** | `skills/05-persistent-bvh-batch-render/SKILL.md` | Bake F-curves (`bake_kinetic_camera_and_scene_fcurves`) + render `540x960 @ spp=2` w/ motion blur |
| **6b. Frame-Sequence Truth** | `skills/05` + `scripts/verify_frames.py` | Contiguity, `<= 3.0 s` static hold, duplicate frames, cut density |
| **6. 1080p Finishing, QA & Drive** | `skills/06-compositing-forensic-qa-and-drive/SKILL.md` | `retention_compositor.py` + `imax_compositor.py` + `scripts/verify_v16_gate.py` |
| **7. Pilot -> Full 4-Act Film (`60–90s`)** | `skills/08-full-length-four-act-production/SKILL.md` | `blender_v17_acts2to4_engine.py`, `build_full_film_meshes_v17.py`, `compose_v17_full_master.py` |
| **8. Velvet ASMR + Clean-Screen Typography** | `skills/09-velvet-asmr-and-clean-screen-typography/SKILL.md` | `build_v17_full_asmr_audio.py` + `build_viral_kinetic_cards` |

Working end-to-end reference projects:
- **V17.1 Full Film (`76.60s`, `2,298` frames, 4 acts):** `projects/planthopper-gears-v17-ultra-pilot/` (Drive master: `1HO8db6oOkBA9PtM249_d1PAbFAD98C1M`)
- **V17 Ultra Director's Cut Pilot (`552` frames):** same project folder (Drive master: `1nyRnk--3BJaqY03nf4Mo3Rdb8cC87HS8`)
- **V16 Baseline Cinema Pilot:** `projects/planthopper-gears-v16-pilot/` (Drive master: `1TJNxXKKw8f7y5ybNMj6Rgm32YZzxoGy2`)

---

## 3b. V18 Production Laws (contact, aspect, originality, series, GPU)

These are the rules that turned "looks great" into "provable". Each one has a gate; every
gate has a negative control that has been seen to fail.

1. **Feet are planted in the world (`leg_ik.py`, `18.0.0`):**
   - Any weight-bearing shot is solved with `bake_leg_curves(mode="world_locked")`: the plant is frozen in **world** space and the body moves over it.
   - `scripts/verify_ik_gate.py` enforces plant drift `< 0.05 mm`, zero reach violations, zero knee inversions — and asserts the classic bug (`mode="rig_locked"`) still skates a **visible** `1.193 mm`. Measured: `0.000 mm` drift, `0` violations, `0` inversions.
   - A knee that bends backwards is a hard fail; the pole vector rules it out by construction.

2. **One render, every platform (`multi_aspect.py`, `18.0.0`):**
   - Derived masters come from `reframe_image()` with the subject found by detail energy — never a blind centre crop. Gate: exact aspect (one even-pixel step), subject inside the safe area, **zero upscaling**.
   - `grade_aspect_fit()` says "render this shot wider instead" when retention is `< 50%`. Control: subject-aware crop keeps `100%` of energy, blind crop `0%`.

3. **Films must not clone each other (`verify_anti_clone.py`, `18.0.0`):**
   - Fingerprint from `film.json` (world, palette, instruments, sound, rhythm, optics, delivery) vs `films/fingerprints.json`; ship at `>= 65%` divergence. Self-test: identical `0%` (must fail), unrelated `81%` (must pass).

4. **A season is an argument, not a franchise (`series.py`, `18.1.0`):**
   - Multi-film work is planned in `films/season.json`: one shared identity and **one** escalating quantity, `>= min_step` per episode, every episode paying a **new** cost.
   - `scripts/verify_series_gate.py` also enforces distinct `one_image`s (`> 45%` word overlap fails), a motif that mutates every episode **and returns in the finale**, and `>= 25%` sibling divergence. `9/9` negative cases must be caught.
   - `monarch season films/season.json` prints the queue and the next episode to build. Build that one, in order.

5. **A GPU must prove it renders the same picture (`render_backend.py`, `18.2.0`):**
   - `gpu readiness` (runs anywhere) and `gpu parity` (needs a GPU) are different questions. No GPU in the room → the tool prints `UNVERIFIED` and exits `0`; it never claims a pass.
   - **Measured at `8 spp`:** a render with the key light at `80%` scores SSIM `0.9955` — above the `0.985` bar. SSIM alone would ship it; the tone bars (`mean_delta <= 0.010`) catch it at `0.0207`. Never gate device parity on SSIM alone.
   - Re-seeded renders legitimately score `~0.996` and must pass. `--real-check` renders all three cases and asserts both directions.

6. **The upload package is gated, and the thumbnails are proven (`distribution.py`, `18.3.0`):**
   - `monarch package <film> --mp4 <master>` writes `dist/<film-id>/` with per-platform metadata, shorts cut commands, a derived 16:9 thumbnail, and checksums — then fails that package on any published limit (duration, aspect, title `<= 100`, chapters `>= 3` starting `00:00` with `>= 10 s` each, thumbnail size).
   - **Provenance is the point:** every thumbnail is decoded back out of the shipped master and matched (`ssim >= 0.70`, colour delta `<= 12` at `96 px`, ±0.5 s window). Measured: own frames `0.833–0.993`; a frame from another film `0.074–0.288`. A stale `/tmp` frame dir can no longer ship a beautiful thumbnail for the wrong film.
   - Warnings (thumbnail below YouTube's recommended `1280x720`, missing transcript) do not fail the build — advice that fails gates gets ignored.

6b. **A pilot is declared as a pilot, and a sibling is not a clone (`18.4.0`):**
   - `films/season.json` marks a partial render with `realised_sec`; the series gate then prints `ep2 is a PILOT: 12.0s shot of 62.0s planned`. Never let a 12 s pilot read as a finished 62 s episode.
   - `verify_anti_clone.py` applies `25%` to films sharing a `series` and `65%` to everything else. **Measured:** the trap-jaw pilot diverges `32%` from the gear film with `world 0.0` — the shared world is deliberate, the rest is a different film.
   - A film with no `fingerprint` block scores a **fake** divergence: the trap-jaw first measured `83%` against ep1 purely because its palette, instrument and sound lists were empty. Empty is not different. If a divergence number looks too good, print the components before believing it.

7. **Resumable by construction (`monarch`):**
   - `monarch render <film>` scans every build dir, computes contiguous gaps per shot, and renders only those (dry-run unless `--execute`). `monarch status` reports `rendered/total` and ETA from the measured `s/frame`.

---

## 4. Battle-Tested Hardware, Optics, Motion-Blur & Audio Laws (Never Violate)

1. **Cycles 3D Motion Blur + OIDN Pass Rule (`RGB_ALBEDO` + `FAST`):**
   - When `scene.render.use_motion_blur = True` (`motion_blur_shutter = 0.20..0.28`), NEVER use `RGB_ALBEDO_NORMAL` at `4–6 spp` — sharp instantaneous normal passes conflict with motion-blurred RGB silhouettes and cause stippled edges. Always pair shutter motion blur with `denoising_input_passes = "RGB_ALBEDO"`, `denoising_prefilter = "FAST"`, and continuous unwrapped Euler F-curves (`prev_euler.make_compatible` via `cinema_camera_rig.bake_kinetic_camera_and_scene_fcurves`).
   - **`spp=2` is production-proven** for `540x960` mechanical/lab/fracture scenes (`~4.3 s/frame`); keep `spp=4` for heavy organic SSS macro (`~9.1 s/frame`). Run the parity test in `skills/08` §3 before switching.
2. **Ballistic Liftoff Camera Lock-On (`<= 0.20s` Window):**
   - For high-G ballistic launches (`jump_u = raw_u**0.74`), interpolate the camera's look-at target onto the moving projectile over `<= 0.20s` from `t_launch` (never slowly across the full shot duration), otherwise the hero rockets above the top edge of the frame during early liftoff.
3. **NEVER Put `ShaderNodeAmbientOcclusion` Inside Cycles Surface Shaders:**
   - Inside SSS/multi-bounce Cycles materials, `ShaderNodeAmbientOcclusion` multiplies rays per bounce and explodes render times (`6s -> 49s/frame`). Always use zero-ray **`ShaderNodeNewGeometry -> Pointiness`** + **`ShaderNodeLayerWeight`** + Cycles native GI.
4. **Macro Scene Scale vs Blender Camera `aperture_fstop` (Millimeter vs Meter Scenes):**
   - Blender's camera DOF assumes `1 BU = 1 meter`.
   - **Millimeter scenes** (`1 BU = 1 mm`, cam dist `10–13 mm`, `75–100mm` lens): lock `aperture_fstop` to **`0.48 – 0.65`**.
   - **Meter-scale street scenes** (`1 BU = 1 m`) pushing within `1–2 cm` of a `4 mm` macro hero: compute exact Euclidean `focus_distance` and raise `aperture_fstop` to **`8.5 – 11.0`** so the hero stays tack-sharp while `0.5 m` backgrounds melt.
   - Check HDRI rotation on metallic studio cutaways (`ferndale_studio_04_1k.hdr` at `rot_z = 2.75`, `strength <= 0.65`) so foliage trees never cast green reflections onto rhodium/steel bridges.
   - **Thick-lens hero optics:** vintage brass magnifier lenses read correctly at `IOR ≈ 1.02` with real thickness; `1.45` bends the frame into a fisheye cartoon.
5. **Spotify `pedalboard.BrickwallLimiter` vs `Limiter` & Float WAV Safety:**
   - `pedalboard.Limiter(threshold_db=-1.0)` applies automatic makeup gain up to `0.0 dBFS`, pushing integrated loudness past `-14 LUFS`. Always use **`pedalboard.BrickwallLimiter(ceiling_db=-1.0, release_ms=65.0, lookahead_ms=5.0, true_peak=True)`** (`eargasm_sfx_engine.master_broadcast_mix`) and clamp `uniform_filter1d(x*x)` with `np.maximum(0.0, ...)` before `np.sqrt`.
   - Never use `'µ'` (`U+00B5`/`U+03BC`) or `'•'` (`U+2022`) in overlays; use ASCII `'um'` and `'|' / '//'`.
6. **glTF Hygiene, Sandbox Network & Forensic Verification Gate:**
   - Strip `KHR_texture_basisu` and delete helper meshes (`"shadowquad"`, `"icosphere"`, `"firefly"`) BEFORE computing `min_z` ground contact (`Z = 0.000`).
   - Fetch GitHub raw assets via `https://api.github.com/repos/{owner}/{repo}/contents/{path}` (`Accept: application/vnd.github.raw`).
   - Keep intermediate frame sequences in `/tmp/` and always run `.venv/bin/python3 scripts/verify_v16_gate.py <output.mp4> --scripts <compositor.py>` AND inspect decoded MP4 frames via `read_file` before calling `present_file` or uploading to Google Drive.
7. **Batch Sizing (never get killed by the bash timeout):**
   - Size each render call so `frames x avg_s_per_frame <= ~1,500 s`, keep the BVH alive across shots with `--shots S10,S11`, and verify the PNG count after every batch. Full numbers: `benchmarks/PRODUCTION_LEDGER.md`.
8. **Assets live in the repository, never in `/tmp` (`assets/`, `asset_paths.py`):**
   - HDRIs, tiling textures, and locked narration stems are vendored in `assets/` (Poly Haven **CC0** + session VO). `ASSET_DIR` resolves through `monarch_blender_v16.asset_paths` (`$MONARCH_ASSETS` -> `<repo>/assets` -> legacy `/tmp/v16_assets`).
   - `setup_hdri_ibl` now **raises** on a missing HDRI (`allow_missing=False`). A silent fallback renders a flat grey world — the most expensive bug in this repo, because the frames look merely "cheap" and nothing reports an error.
   - Never commit code that points at `/tmp` for an **asset** (build/frame caches in `/tmp` are correct and expected). `scripts/audit_repo.py` fails the build if you do.

9. **Shot-Registry Contiguity:**
   - `ACTS2TO4_SPECS` frame ranges must be exactly contiguous (`start == prev_end + 1`). One gap = one dropped frame = a visible stutter in the master.

---

## 5. Delivery Protocol (Drive + Git)

1. **Encode limits:** portrait `1080x1920`, `30.00 fps`, H.264 High@L4.2 `yuv420p` `bt709`, `+faststart`, AAC `48 kHz` stereo `256k`, final file **`<= 95 MiB`**.
2. **Forensic gate:** `.venv/bin/python3 scripts/verify_v16_gate.py <mp4> --scripts <compositor>` must print `passed: true` with `errors: []`.
2b. **Frame gate:** `.venv/bin/python3 scripts/verify_frames.py <frames_dir>` (or `--from-mp4 <mp4>`) — contiguity, `<= 3.0 s` static hold, zero duplicate frames.
2c. **Audio gate on the SHIPPED file:** `.venv/bin/python3 scripts/verify_audio_gate.py --from-mp4 <mp4>` — the AAC is what the client downloads, and it is not bit-identical to the WAV.
2d. **Ceiling headroom:** master the WAV to `-1.5 dBTP` so AAC/streaming encoding lands at `<= -1.0 dBTP` (V17.1 measured `-0.99` WAV -> `-1.00` AAC, i.e. exactly on the limit).
3. **Vision audit:** `read_file` at least `6` decoded frames spanning every act, plus the loop boundary pair (`frame_2297` vs `frame_0000`). Numeric companion: `verify_visual_gate.py --reference <golden> --candidate <new>` must score SSIM `>= 0.85` (self-test proves the gate separates good from broken: identical `1.000`, degraded `0.574`).
4. **Google Drive:** `list_connector_tools("google_drive")` -> `upload_file` into the master folder -> `make_public` with `role: reader`, `type: anyone`. Report the file id **and** the view URL.
4b. **Delivery kit:** `monarch ship <film> --mp4 <mp4>` builds thumbnails + metadata + shorts + manifest (with sha256 of every artifact) and then runs the full verify chain.
5. **Present in-chat:** `present_file` on the local MP4 so the user can watch inline, then give the Drive link in the reply.
6. **Git:** work only on the current session branch, `git push origin <current branch>`, and update the open PR body via `gh api -X PATCH repos/adil-chandio/Monarch.studio/pulls/<n>` (not `gh pr edit`).
7. **Ledger discipline:** if you measured a new `s/frame`, a new library behavior, or a new trap, update `benchmarks/PRODUCTION_LEDGER.md` (or this file) in the same turn. **A lesson that is not written down will be lost in the next chat.**

---

## 6. Definition of Done (apply to every deliverable)

- [ ] Env bootstrapped with `scripts/bootstrap_v16_blender.sh`.
- [ ] Look-dev still per shot rendered **and personally inspected** via `read_file`.
- [ ] `films/<film>.json` validates (`validate_film.py`) and its shot registry is contiguous; frame counts on disk match the plan.
- [ ] Audio mastered through `BrickwallLimiter` to `-14.0 LUFS` / `<= -1.0 dBTP`; `3–7 kHz` harshness notch applied; VO drift `<= 1.0 ms`.
- [ ] Zero HUD boxes / subtitle pills; typography is clean-screen word-synced.
- [ ] Loop boundary verified (if the piece loops).
- [ ] `scripts/verify_v16_gate.py` -> `passed: true`, `errors: []`.
- [ ] `6+` master frames vision-audited across acts.
- [ ] Uploaded to Drive, made public, `present_file` called, link in the reply.
- [ ] `scripts/audit_repo.py` is fully green in the same session that rendered.
- [ ] `scripts/verify_frames.py` passes (no static hold, no duplicate frames).
- [ ] Commit pushed to the current branch + PR description updated.
- [ ] `benchmarks/PRODUCTION_LEDGER.md` updated with any new measurement.
