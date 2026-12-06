# Monarch Studio — Measured Production Ledger (`V17.1`)

> **Why this file exists:** a brand-new chat session must be able to *plan* a V17.1-grade film with **real measured throughput numbers** instead of guessing. Every number below was measured in this repository on a **single sandbox CPU** (no GPU), Headless Blender `4.5.17`, Cycles path tracing + OIDN `RGB_ALBEDO`/`FAST` + native 3D shutter motion blur.
> If a new session quotes a budget, it should quote from here. If it measures something better, it must update this ledger.

---

## 1. Render Throughput (the hard truth)

| Stage | Frames | Resolution | spp | Avg / frame | Wall clock |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Act I** (`S01A..S04`, organic SSS macro) | `552` | `540x960` | `4` | `9.08s` | `83.6 min` |
| **Act II** (`S05..S08`, neural SEM + Cambridge lab) | `694` | `540x960` | `2` | `4.42s` avg of batches 1–2 | `57.1 min` |
| **Act III** (`S09..S12`, molt / shed gears / fracture / 700 G) | `567` | `540x960` | `2` | `4.24s` avg of batches 3–4 | `46.7 min` |
| **Act IV** (`S13..S16`, fillet / 1957 optics / Mobius) | `485` | `540x960` | `2` | `4.15s` | `21.0 min` |
| **Full film total** | `2,298` | `540x960` -> `1080x1920` | — | — | **`~208 min` (~`3.5 h`) render + `10.6 min` composite** |

Per-batch measurements (from `batch1..batch5` logs):

| Batch | Shots | Frames | Min / max per frame | Wall |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `S05,S06,S07` | `498` | `2.71s / 5.35s` | `33.9 min` |
| 2 | `S08,S09` | `272` | `2.30s / 7.75s` | `23.2 min` |
| 3 | `S10,S11` | `313` | `3.07s / 8.18s` | `21.8 min` |
| 4 | `S12,S13` | `360` | `2.31s / 8.52s` | `24.9 min` |
| 5 | `S14,S15,S16` | `303` | `2.37s / 6.16s` | `21.0 min` |
| **Acts II–IV** | `S05..S16` | **`1,746`** | `2.30s / 8.52s` | **`124.8 min`** |

**Planning rule extracted:**
- `540x960 @ spp=2 + OIDN` = **`~4.3 s/frame`** for mechanical/lab/fracture scenes.
- `540x960 @ spp=4` for heavy organic SSS macro = **`~9.1 s/frame`**.
- Estimate a `60s` film (`1,800` frames) at **`~2.2 h`** of render, a `76.6s` film (`2,298` frames) at **`~3.5 h`**.
- **Never** promise a full film in one bash call. Split into **persistent-BVH batches of `250–600` frames** (stay under the `1800 s` bash cap per command; each batch call should be sized `frames x avg_s < ~1500 s`).

---

## 2. Disk Footprint (plan `/tmp` explicitly)

| Artifact | Count | Size |
| :--- | :--- | :--- |
| `frames_3d/*.png` (`540x960`, clean Cycles) | `2,298` | `927 MiB` (full build) + `328 MiB` (pilot build) |
| `frames_1080p/*.jpg` (composited, typography burned) | `2,298` | `1.5 GiB` |
| `v17_full_asmr_master_76_6s.wav` (`48 kHz` stereo float) | `1` | `~29 MiB` |
| Final MP4 (`1080x1920`, H.264 + AAC) | `1` | `59.68 MiB` |

**Rule:** keep frames in `/tmp`, and keep the final MP4 **under `95 MiB`** so the Google Drive `upload_file` connector accepts it and the viewer streams instantly.

---

## 3. Delivered V17.1 Masters (canonical reference)

| Deliverable | Duration | Frames | Size | LUFS / dBTP | Drive ID |
| :--- | :--- | :--- | :--- | :--- | :--- |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Full film** `planthopper-gears-v17-ultra-full-film.mp4` | `76.60s` | `2,298` | `59.68 MiB` | `-14.0 / -1.01` | `1HO8db6oOkBA9PtM249_d1PAbFAD98C1M` |
| **Pilot** `planthopper-gears-v17-ultra-pilot-20s.mp4` | `18.40s` | `552` | `19.13 MiB` | `-14.1 / -1.00` | `1nyRnk--3BJaqY03nf4Mo3Rdb8cC87HS8` |
| **V16 baseline** pilot | `18.40s` | `552` | `19.9 MiB` | `-14.0 / -1.02` | `1TJNxXKKw8f7y5ybNMj6Rgm32YZzxoGy2` |

Drive master folder: `Planthopper Gears — V17 Master (Monarch Cam)` — `1907JNcEs0joXGtaDo1NgupDoFB6u2Xrj`.

**Delivery fingerprint (verified by the gate, not asserted):**

```
sha256    230887e311b6b753e4b21660e878c48ba2d1631042439018c63e5fd4d81f7f1e
faststart true   (moov precedes mdat — instant Drive preview)
```

---

## 4. Quality Math (what "no regression" means numerically)

| Metric | Gate | Measured V17.1 |
| :--- | :--- | :--- |
| Integrated loudness (EBU R128) | `-16.5 .. -12.5 LUFS` | `-14.0 LUFS` |
| True peak | `<= -1.0 dBTP` | `-1.01 dBTP` |
| VO drift (dry phrase alignment) | `<= 1.0 ms` | `0.05 ms` |
| Warmth / harshness — **final master** (`42–1,150 Hz` vs `3–7 kHz`) | `>= +14 dB` | `+20.6 dB` |
| Warmth / harshness — **SFX bus** (`60–850 Hz` vs `2.5–6 kHz`, pre-VO) | `>= +30 dB` | `+63.5 dB` |
| True peak (4x oversampled) | `<= -1.0 dBTP` | `-0.99 dBTP` |
| Mono fold-down cancellation | `<= 3 dB` loss | `-8.65 dB` side/mid (healthy, no cancellation) |
| HUD boxes / subtitle pills over 3D | `0` | `0` |
| Kinetic cards vs narrated words | every word wired to a card | `76 cards / 210 words` |
| Loop seam (last frame vs first frame) | visually seamless | pixel-close Mobius match |
| Forensic gate | `passed: true`, `errors: []` | `passed: true`, `errors: []` |

---

## 5. Wall-Clock Cost of the Whole V17.1 Pipeline (for scoping)

| Phase | Measured |
| :--- | :--- |
| Env bootstrap (`scripts/bootstrap_v16_blender.sh`) | `< 45s` |
| Audio master build (`build_v17_full_asmr_audio.py`) | `~2 min` |
| Look-dev gate (12 stills, `--mode lookdev`) | `116.4s` + vision review |
| 3D render (`2,298` frames) | `~208 min` |
| Composite `1080p` + typography + encode | `638.3s` (`~10.6 min`) |
| Forensic gate + Drive upload | `~3 min` |
| **Total** | **`~4 h` of pure machine time** |

Use this table when the user asks "how long will this take" — quote the phase, not a vague answer.

---

## 6. Automated gates and their measured verdicts (proof they bite)

| Gate | Command | Verdict |
| :--- | :--- | :--- |
| Video/deliverable | `scripts/verify_v16_gate.py <mp4> --scripts <compositor>` | V17.1 full film: `passed: true`, `errors: []` |
| Audio | `scripts/verify_audio_gate.py <wav> --profile master` | V17.1 full master: `passed: true` (`-14.0 LUFS`, `-0.99 dBTP`, `+20.6 dB` warmth) |
| Audio (negative control) | same, on a deliberately re-harshened master (`+9 dB @ 3–7 kHz`) | `passed: false` (`+11.6 dB` warmth, `-16.1 LUFS`, `>8.5 kHz` leakage) |
| Leg IK (contact) | `scripts/verify_ik_gate.py` | plant drift `0.000 mm`, `0` reach violations, `0` knee inversions; rig-locked control skates `1.193 mm` |
| Aspect honesty | `scripts/verify_multi_aspect_gate.py` | `16:9` / `1:1` exact within one even-pixel step; subject-aware crop retains `100%` of detail energy vs `0%` blind |
| Trap-jaw latch | `projects/trapjaw-latch-pilot/trapjaw_physics.py` | stroke `0.1298 ms`, tip `55.87 m/s`, `85.0 µJ`, tip accel `2.84e5 g` (solved k = `1.723e-5` N·m/rad) |
| Macro DOF trap | `blender_trapjaw_engine.py` | at a `2 mm` working distance the `0.48–0.65` mm-scene f-stop law is a `~0.1 mm` focal slice (everything is mush, `f/11` did not save it). Fix the framing, not the f-stop |
| 2 workers on 2 vCPUs | `scripts/render_parallel.py` | **slower**: 6.0 f/min vs 7.7 f/min single (Cycles already saturates both cores; 3 GB RAM thrashes). Sharding is for real core counts, not this box |
| Render tier economics | `bombardier_engine` | 960x540/spp6 = `7.8 s/frame`; 720x405/spp4 = `2.3 s`; 640x360/spp4 = `1.5 s`. Pixels x samples is the only order-of-magnitude lever (see docs/FASTLANE_PLAN.md) |
| Bombardier engine optics | `blender_bombardier_engine.py` | at 1 BU = 1 mm this subject sits 150-220 mm from the lens, so `AREA` lights need six-figure watts — the first lookdev frame was pure black. `SUN` lamps carry no distance term and fixed it in one pass |
| Trap-jaw render cost | `blender_trapjaw_engine.py` | `7 s/frame` at `540x960` `spp 6` + motion blur; **`25 s/frame` when 18 refractive dust motes were in shot** — emissive motes fixed it |
| Trap-jaw pilot master | `media/trapjaw-latch-pilot.mp4` | `12.0 s`, `360` frames, `1080x1920`, `4.7 MiB`, `8.2 s/frame` render, frame gate clean |
| Trap-jaw audio | `build_trapjaw_audio.py` | `-14.36 LUFS`, peak `-1.50 dBFS` with `BrickwallLimiter(ceiling_db=...)`; a tanh "limiter" measured `-20.9 LUFS` and was replaced |
| Thumbnail provenance | `scripts/verify_distribution.py --self-test` | own frames `0.833–0.993` ssim / colour `~2`; another film `0.074–0.288` / colour `37–88` (bars `0.70` and `12`) |
| GPU parity bars | `scripts/verify_gpu_parity.py --real-check` | same seed `1.0000`; re-seed `0.9962` (passes); light `80%` → SSIM `0.9955` passes structure but `mean_delta 0.0207` fails tone |
| Season arc | `scripts/verify_series_gate.py` | 6 episodes, `+5.0` orders of consequence, siblings diverge `30–53%`, finale callback `33%`; 9/9 negative cases caught |
| Originality | `scripts/verify_anti_clone.py` | identical film `0%`, unrelated film `81%` (threshold `65%`) |
| Biomechanics (catapult) | `scripts/verify_physics_gate.py` | `418.08 G` peak, `0.556 ms` stroke, `1.458 m/s`, `25.3%` energy transfer, `0` latch leak; yaw `3.58 deg` geared vs `35.77 deg` gearless (`10x`) |
| Frame sequence | `scripts/verify_frames.py <frames>` | V17.1 master: `2,298` frames, longest hold **`0.00 s`**, `0` duplicate pairs, `53.3` cut/motion spikes per min, first-frame motion `3.14` |
| Audio (shipped AAC) | `scripts/verify_audio_gate.py --from-mp4 <mp4>` | `-14.01 LUFS`, `-1.00 dBTP`, `+20.59 dB` warmth — passes, but the peak sits **exactly** on the ceiling |
| Repo self-audit | `scripts/audit_repo.py` | `12/12` green (assets, doc links, compiles, both gates forced to fail) |
| Level (creative plan) | `scripts/verify_level_gate.py plan.json` | Worked example on a *different* topic (spider web): `24/24 passed`; a lazy "epic cinematic web" plan: `11/24 failed` |
| Audio (historic regression) | same, on the V17.0 pilot master | `passed: false` (`+11.5 dB` warmth, `-0.84 dBTP`) — V17.1 genuinely raised the floor |

**Lesson recorded here on purpose:** a gate nobody has seen fail is not a gate. Both audio thresholds were validated by forcing a failure before trusting the pass.

---

## 7. Reproducibility Matrix (what a fresh clone can and cannot rebuild)

| Artifact | Rebuildable from the repo alone? | Notes |
| :--- | :--- | :--- |
| Pipeline code, shot registries, compositors | **Yes** | All tracked |
| Lighting & materials (HDRI + tiling textures) | **Yes** | Vendored in `assets/` (`7.3 MB`, Poly Haven CC0) |
| Reference narration stems + ASMR master | **Yes** | `assets/vo/v17/`; rebuild measured at **`7 s`**, identical `-14.0 LUFS / -1.01 dBTP / +63.5 dB / 76.6 s` |
| Hero meshes (`*_v17.ply`) | **Yes** | Deterministic `build_full_film_meshes_v17.py` |
| Reference film GLB props (`20 MB`, Act I) | **No** | Deliberately not vendored; Poly Haven CC0, download on demand |
| Rendered PNG/JPG frames | **No — re-render** | `~3.5 h` for `2,298` frames; masters live on Drive |
| Mid-render resume | **No** | No `production_state.json` yet (V18 Tier 1); batches bounded to `~20–25 min` |
| Voice timbre for a **new** script | **No** | `add_voice` is per-session; register once, reuse the `voice_id` within the session |
| Bit-identical pixels | **No** | OIDN/bpy micro-variance; equality is perceptual. Pins: `bpy==4.5.17`, `numpy==1.26.4`, `scipy==1.17.1` |

**Rule:** if a future artifact becomes essential to hitting the benchmark, vendor it in `assets/` and add it to the audit — or delete the dependency.

---

## 8. Encoder Headroom (fine-grained lesson)

| Stage | Integrated | True peak |
| :--- | :--- | :--- |
| WAV master | `-14.00 LUFS` | `-0.99 dBTP` |
| Shipped AAC (`256k`, 48 kHz) | `-14.01 LUFS` | **`-1.00 dBTP`** |

AAC is lossy and re-shapes peaks: a master cut at `-1.0` can ship **at** the ceiling or `0.1 dB` over it on a different encoder build. Master to **`-1.5 dBTP`** so every codec downstream lands at or below `-1.0`. Verify with `--from-mp4`, never on the WAV alone.

## 2026-12-04 — tier B measured on the real engines (not a benchmark scene)

The `2.3 s/frame` tier-B figure held, but only when nothing else is running on the
box. Measured on the Act II section engine at `720x405 / spp 4`: **2.30 s/frame**
with a clean CPU. The same shot measured **3.4 s/frame** while a second Blender
process was doing lookdev on the other core — i.e. contention costs ~50 %, which
is why the plan's "two workers" result was never a speed-up.

| config | measured | 14,880 frames |
|---|---|---|
| 720x405 spp4, clean | 2.30 s/f | **9.5 h** |
| 720x405 spp4, contended | 3.4 s/f | 14.1 h |
| 640x360 spp4 | 1.5 s/f | 6.2 h (rejected: tier C) |

Volume step rate, bounce caps and OIDN prefilter were all A/B tested and changed
nothing (18 s vs 18 s for four frames); the cost is path tracing at 291k pixels
on two cores, not the haze. The smaller haze box (`120x120x70` instead of
`400x400x220`) is kept anyway because it is free.

**Act III** is now an engine (`projects/bombardier-beetle/blender_bombardier_act3.py`):
five archetypes (`card`, `explode`, `lab`, `macro`, `foam`, `duel`) cover the
twenty argument shots, with the same night-bench light language as Act II.
