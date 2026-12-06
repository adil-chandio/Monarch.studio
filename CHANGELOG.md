# Changelog — Monarch Studio Cinema Stack

All versions are the `sdk/monarch_blender_v16.__version__` value. Every entry below
changed how a *future session* behaves, not just what a video looked like.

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
