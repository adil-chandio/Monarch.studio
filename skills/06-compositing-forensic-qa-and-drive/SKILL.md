---
name: 06-compositing-forensic-qa-and-drive
description: Upscale Cycles plates to 1080x1920, render Tofu-free Montserrat/JetBrainsMono documentary HUD & captions, mux float-safe -14 LUFS audio, verify via forensic gate, and publish to Google Drive. Use before publishing any cut to Drive.
---

# Skill 06 — 1080p Broadcast Compositing, Forensic Gate & Google Drive Delivery

## Core Finishing Pipeline (`sdk/monarch_blender_v16/imax_compositor.py`)
1. **2x Cinema Upscale + CAS + Film Grain:**
   - Upscale `540x960` Cycles PNGs to `1080x1920` using `upscale_and_grade_frame()` (`LANCZOS` + `UnsharpMask(radius=1.15, percent=65, threshold=2)` + `vignette` + `sigma=2.0` luma grain to eliminate 8-bit H.264 gradient banding).
   - Add `4–6` frame optical cross-dissolves (`Image.blend`) across match cuts (e.g., Swiss watch gears -> biological SEM gears).
2. **Minimalist Broadcast HUD & Subtitles (`Montserrat-VF` + `JetBrainsMono-VF`):**
   - Keep documentary overlays sleek and unobstructed:
     - Top safe-zone specimen/optics pill (`y = 82..174`)
     - Contextual scientific micro-badge (`y = 1470..1538`, right-aligned, e.g., `50 um SEM` scale bar or live `RANGE: 1.00 m (238x)` counter)
     - Centered 1–2 line broadcast captions (`y = 1585..1735`)
   - **Tofu Guard:** Pass every string through `sanitize_tofu_text()` — NEVER use `'µ'` (`U+00B5`/`U+03BC`) or `'•'` (`U+2022`); always write ASCII `'um'` and `'|'` or `'//'`.
3. **Float-Safe Audio Trim & Streaming H.264 Encode (`< 95 MiB`):**
   - Slice master WAV via `slice_master_audio_ffmpeg()` and encode via `encode_broadcast_mp4(..., crf=21, maxrate="10M", bufsize="20M")`.
   - Keeps a `20s` 1080p master around `~20–24 MiB` and an `80s` full film around `~75–88 MiB` — safely under Google Drive's `100 MB` `upload_file` limit and Arena's `128 MB` snapshot budget!
4. **Mandatory Pre-Delivery Forensic & Vision Verification:**
   - Run the automated gate:
     ```bash
     .venv/bin/python3 scripts/verify_v16_gate.py media/your-output.mp4 --scripts projects/your-project/*.py
     ```
   - Extract `5` decoded JPEG frames directly from the encoded `.mp4` via FFmpeg and inspect all `5` via `read_file` vision.
   - Present the finished video via `present_file`.
5. **Google Drive Delivery (`google_drive` connector):**
   - Always call `list_connector_tools(service="google_drive")` first, then `list_files` (never invent IDs).
   - Create a dedicated versioned folder (`create_file` with `mime_type="application/vnd.google-apps.folder"`, `id=None`, `copy_requires_writer_permission=None`), upload the `< 100 MB` MP4 via `upload_file`, and enable link sharing (`make_public`, `role="reader"`) on both the folder and the file.
