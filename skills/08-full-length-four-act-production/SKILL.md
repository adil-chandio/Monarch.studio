---
name: 08-full-length-four-act-production
description: Take an approved ~18 s pilot to a 60-90 s four-act film without re-rendering the pilot or breaking continuity. Use when a pilot is signed off and the full length is next.
metadata:
  status: prose-only
---

# Stage 08 — Full-Length 4-Act Production (Pilot -> `2,298`-Frame Film) (`SKILL.md`)

> **Mission:** turn an approved `~18s` pilot into a complete `60–90s` multi-act film **without re-rendering the approved pilot, without breaking continuity, and without blowing the bash timeout**. This is the exact playbook used to take the V17 pilot (`0..551`) to the V17.1 `76.60s` full film (`0..2297`).

**Reference implementation (read the code, do not reinvent it):**
- `projects/planthopper-gears-v17-ultra-pilot/blender_v17_ultra_engine.py` — Act I, frames `0..551` (already-rendered pilot engine, **never re-run**).
- `projects/planthopper-gears-v17-ultra-pilot/blender_v17_acts2to4_engine.py` — Acts II–IV, frames `552..2297`, with `ACTS2TO4_SPECS` shot registry.
- `projects/planthopper-gears-v17-ultra-pilot/build_full_film_meshes_v17.py` — all new bespoke `*_v17.ply` hero meshes in one deterministic script.
- `projects/planthopper-gears-v17-ultra-pilot/compose_v17_full_master.py` — the full-length `1080p` compositor.
- `benchmarks/PRODUCTION_LEDGER.md` — measured `s/frame` so you can size batches correctly.

---

## 0. Describe The Film In One File (`film.json`) — do this first

1. Start from the template: `.venv/bin/python3 scripts/validate_film.py --new > films/<film>.json`.
2. Fill in: `fps`, `frames`, `duration_sec`, `resolution`, `acts` -> `shots` (each with `start`, `end`, `engine`, `scene`, `shutter`, `spp`), `audio` (VO lines, `master_ceiling_dbtp: -1.5`, `max_true_peak_dbtp: -1.0`), `typography`, `gates`, `deliverable`.
3. `build.frames_3d` may be a **list** of directories — split builds (pilot + continuation) are normal and the resume scanner unions them.
4. Validate until clean: `.venv/bin/python3 scripts/validate_film.py films/<film>.json`
5. From then on, never hardcode a frame range in a script: read it from the film file. `monarch status` gives rendered-vs-missing per shot with a measured ETA, and `monarch render --execute` renders only the gaps after a crash.

**Why this replaced duplicated constants:** the shot registry used to exist in three places (engine spec, compositor frame count, docs). One of them being stale is invisible until frames are missing at the end of a four-hour render.

---

## 1. Frame Math First (before a single line of shot code)

1. **Lock the act map as integer frame ranges at `30 fps`.** No floating seconds in shot code — seconds are for narration only.
   ```
   Act I    S01A..S04   0..551      0.00 – 18.40s   (approved pilot, untouched)
   Act II   S05..S08    552..1245   18.40 – 41.55s
   Act III  S09..S12    1246..1812  41.55 – 60.40s
   Act IV   S13..S16    1813..2297  60.40 – 76.60s
   ```
2. **Contiguity is a hard invariant:** shot `N` must start at exactly `prev_end + 1`. A single gap = a missing frame in the master MP4 = a visible stutter. Assert it in code:
   ```python
   prev = 551
   for shot, (s, e, *_rest) in ACTS2TO4_SPECS.items():
       assert s == prev + 1, (shot, s, prev)
       prev = e
   ```
3. **The last frame is the loop frame.** Reserve `S16` explicitly as the Mobius match (`f=2297` must reuse the exact `f=0000` camera pose, lens, exposure, and key light). Do not "tune it later" — build it as the shot's design brief.

---

## 2. Divide-and-Conquer Engine Architecture

1. **One scene-context builder per environment, not per shot.** `build_scene_neural_sem`, `build_scene_cambridge_lab`, `build_scene_molt_and_adult`, `build_scene_broken_tooth_and_pads`, `build_scene_fillet_and_history`, `build_scene_macro_leaf`. Shots that share an environment reuse the builder and only swap the camera/rig updater.
2. **Registry-driven, not script-per-shot:**
   ```python
   ACTS2TO4_SPECS = {
       "S05": (552,  713,  "neural_sem",   update_S05, 0.22, 2),
       "S06": (714,  843,  "neural_sem",   update_S06, 0.24, 2),
       ...
   }   # (start, end, context_kind, per-frame updater, motion_blur_shutter, spp)
   ```
   Then one runner serves `--mode lookdev|render --shot S11 --start 1393 --end 1634` and `--shots S10,S11`.
3. **`--shots` multi-shot batches with persistent BVH** is the throughput unlock: one `bpy` process, one scene build per shot, all frames of those shots back-to-back. Do **not** spawn a fresh process per shot (that re-pays `~20–40s` of scene build + BVH bake every time).
4. **Per-frame sourcing in look-dev:** always render look-dev stills at the *hero frame of the shot*, never frame 0, and name them `NN_Sxx_descriptor_fNNNN.png` so the vision review maps 1:1 to the shot registry.

---

## 3. Denoiser Parity Gate (the trap that eats an hour)

Before committing to a lower sample count for the long tail of frames:

1. Render **the same frame** at `spp=4` with `RGB_ALBEDO_NORMAL` and at `spp=2` with `RGB_ALBEDO` + `FAST` prefilter + same shutter.
2. Inspect both via `read_file`. Accept `spp=2` **only if** motion-blurred silhouette edges show no stipple, SSS retains gradient, and specular pinpoints survive.
3. Measured V17.1 result: `spp=2 + RGB_ALBEDO/FAST` is visually indistinguishable from `spp=4` at `540x960` and **~2.1x faster** (`4.3 s` vs `9.1 s` per frame). Record the verdict in the project README.

---

## 4. Batch Sizing Rule (never get killed by the timeout)

```
target_seconds_per_bash_call = 1,200 .. 1,500      (bash cap is 1,800)
frames_per_batch            = target / avg_s_per_frame
```

- Mechanical / lab / fracture scenes at `spp=2`: `~4.3 s/frame` -> **`300–350` frames per batch**.
- Organic SSS macro at `spp=4`: `~9.1 s/frame` -> **`130–160` frames per batch**.
- Run batches **sequentially** (each logs to `/tmp/<build>/batchN_<shots>.log`), then verify the PNG count == expected count before moving on.
- **Verification snippet** (run after every batch):
  ```bash
  ls /tmp/<build>/frames_3d/frame_*.png | wc -l
  ```

---

## 5. Act-Level Visual QA (not just per-shot)

The look-dev gate (Stage 04) proves each shot *can* look right. Full-film QA proves the acts *flow*:

1. After rendering a batch, decode and inspect **the first frame, the last frame, and one mid frame** of each shot via `read_file` (`frame_0555`, `frame_0640`, `frame_0970` pattern).
2. Check the three continuity sins explicitly:
   - **Ground contact pop** between shots (`Z=0.000` drift).
   - **Lighting/exposure jump** between scenes built by different context builders (`exposure 0.20 vs 0.22` mismatch is instantly visible).
   - **Scale lie** between hero props (a gear that reads `1 cm` in `S10` must not read `5 cm` in `S11`).
3. Only after all act boundaries pass, run the full-length compositor.

---

## 6. Full-Length Compositor Rules (`compose_v17_full_master.py`)

1. **One pass, streaming, no giant lists in RAM:** iterate `frame_0000..frame_2297`, burn typography card for that frame, write `frames_1080p/frame_NNNN.jpg`, then encode.
2. **Typography must be driven by absolute frame windows**, extracted from the audio-aligned word timings — not by "one card per shot".
3. **Encoder settings that passed the gate:** H.264 High@L4.2, `yuv420p`, `bt709`, `-crf 18..20`, `+faststart`, AAC `48 kHz` stereo `256k`, `-shortest`. Keep the file under `95 MiB`.
4. **Live progress logging every `~120` frames** so a `10 min` composite never looks hung.
5. **Mobius loop check:** composite the last frame and the first frame, then read both images side by side and confirm the eye cannot find the seam.
6. **Never present or upload before** `.venv/bin/python3 scripts/verify_v16_gate.py <mp4> --scripts <compositor>` returns `passed: true` **and** you have personally inspected `6` decoded frames via `read_file`.

---

## 7. Definition of Done (Stage 08)

- [ ] `ACTS2TO4_SPECS` contiguity assertion passes; `0..2297` with no gaps/overlaps.
- [ ] Every shot has a vision-approved look-dev still (and it is copied into `benchmarks/`).
- [ ] PNG count on disk == `2,298`.
- [ ] Composited JPG count == `2,298`.
- [ ] Forensic gate `passed: true`, `errors: []`.
- [ ] `6` frames read via `read_file` across all four acts + the loop boundary.
- [ ] `benchmarks/PRODUCTION_LEDGER.md` updated with the new measured `s/frame`.
- [ ] Google Drive upload succeeded **and** the file was made public `anyone`/`reader`.
- [ ] PR description updated with the new Drive link and the act map.
