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
| **Full film** `planthopper-gears-v17-ultra-full-film.mp4` | `76.60s` | `2,298` | `59.68 MiB` | `-14.0 / -1.01` | `1HO8db6oOkBA9PtM249_d1PAbFAD98C1M` |
| **Pilot** `planthopper-gears-v17-ultra-pilot-20s.mp4` | `18.40s` | `552` | `19.13 MiB` | `-14.1 / -1.00` | `1nyRnk--3BJaqY03nf4Mo3Rdb8cC87HS8` |
| **V16 baseline** pilot | `18.40s` | `552` | `19.9 MiB` | `-14.0 / -1.02` | `1TJNxXKKw8f7y5ybNMj6Rgm32YZzxoGy2` |

Drive master folder: `Planthopper Gears — V17 Master (Monarch Cam)` — `1907JNcEs0joXGtaDo1NgupDoFB6u2Xrj`.

---

## 4. Quality Math (what "no regression" means numerically)

| Metric | Gate | Measured V17.1 |
| :--- | :--- | :--- |
| Integrated loudness (EBU R128) | `-16.5 .. -12.5 LUFS` | `-14.0 LUFS` |
| True peak | `<= -1.0 dBTP` | `-1.01 dBTP` |
| VO drift (dry phrase alignment) | `<= 1.0 ms` | `0.05 ms` |
| Harshness ratio (`3–7 kHz` vs `42–1,150 Hz` energy) | warmth must dominate | `+63.5 dB` warmth-over-harshness |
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
