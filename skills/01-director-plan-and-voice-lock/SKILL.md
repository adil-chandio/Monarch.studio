---
name: 01-director-plan-and-voice-lock
description: Lock voiceover audition, sentence-aligned beat timestamps, 18-20s pilot boundary, and -14 LUFS 48kHz broadcast audio master before 3D scene construction.
metadata:
  status: prose-only
---

# Skill 01 — Director Plan, Pilot Cut & Broadcast Voice Lock

## When to Use
Always execute Stage 01 first when starting a new documentary, science explainer, product film, or continuation segment.

## Core Workflow
1. **Voice Audition & Synthesis (`add_voice` -> `generate_speech`):**
   - If no voice has been registered in the current session (and no locked `.wav` already exists), call `add_voice` with ~35–45 words from the script (`use_case="narration"`).
   - Split script lines cleanly by narrative beat (`L01`, `L02`, ...) and synthesize `.wav` clips in parallel via `generate_speech`.
2. **Exact Duration Measurement & Pilot Cut Selection:**
   - Measure every clip's exact sample count / duration via `ffprobe` or `ffmpeg` (never guess speaking rate!).
   - **Pilot-First Rule:** For any new script > 25 seconds, lock the initial pilot cut at a **clean sentence boundary near `~18–20 seconds`** (e.g., `18.400s = 552 frames @ 30 fps`). Never cut mid-word or mid-clause.
3. **Master Audio Assembly (`48 kHz` Stereo, `-14.0 LUFS`):**
   - Mix VO + subtle procedural atmospheric bed + Foley accents (e.g., watch escapement ticks, high-G launch transient, micro-whooshes) at `48000 Hz` stereo and normalize integrated loudness to **`-14.0 LUFS` (`LRA <= 6 LU`, True Peak `<= -1.2 dBTP`)**.
4. **Shot-to-Frame Lock Table:**
   - Convert every shot start/end second into exact integer frame ranges at `30 fps` (`f_start .. f_end`, inclusive, zero gaps, zero overlaps):
     - Example (`552` frames = `0..551`): `S01: 0..120`, `S02A: 121..190`, `S02B: 191..263`, `S03: 264..451`, `S04: 452..551`.

## Dead Ends — Never Repeat
- **NEVER unpack `.wav` bytes manually via `wave` + `np.frombuffer(..., dtype=np.int16)`:** 24-bit PCM WAV files (`sampwidth=3`) silently Stretch duration by `1.5x` (`18.4s -> 27.6s`) and corrupt audio into static! Always slice/fade via `sdk.monarch_blender_v16.imax_compositor.slice_master_audio_ffmpeg`.
