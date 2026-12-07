# Production status — 5 Animals Evolution Clearly Gave Up On

**Updated:** 2026-12-07 (UTC)
**Delivery lock:** 640 seconds · 15,360 frames · 24 fps · H.264 1920×1080 · audio target −14 LUFS / −1 dBTP. Scene, shot, caption, chapter, music, and impact timing remains fixed.

## Active picture render

- The user chose to **keep the current 4-sample production quality** after being advised of the long render; do not lower settings or restart.
- Background render `monarch-cam-picture-render-da520213` is still active. **Do not start a duplicate.** Latest check: S0 frame 366 was rendering, with 366 PNGs complete through frame 365 (about 2.4% of the whole film). The early frames are rendering at roughly 5.5–6 seconds per frame on this 2-CPU runner; at that observed rate the complete render is still a long-running job. The current 4-sample render is intentionally continuing unchanged.
- A low-CPU finalization watcher, `film-finalization-11410d48`, is active against the existing render PID. It will wait without restarting Blender, then validate all picture frames, run the final mux, and write `production_audio/final_mp4_qa.json`. It will **not** upload/share until QA is reviewed and the Google Drive connector is called.
- It renders 960×540 Cycles at 4 samples with OIDN, then Lanczos-upscales and encodes each scene to 1920×1080 H.264. This is not native 1080p rendering.
- Build/render root: `renders/build/` (ignored/ephemeral). Expected silent picture: `renders/build/video/MonarchCam_picture_only_1080p.mp4`. **No completed picture render or final film exists yet.**

## Voiceover and audio master

- The selected synthetic English voice is `voice-00`. All seven clips were freshly generated from the exact current approved text in `vo_script.md`; durable copies are in `production_audio/voiceover_clips/`.
- Final source-clip durations at 24 kHz mono: S0 44.32s, S1 63.12s, S2 67.08s, S3 64.28s, S4 77.00s, S5 47.84s, S6 44.84s.
- The full 101-word outro is retained verbatim. Its audio was time-compressed by 2% with pitch-preserving `atempo=1.02` to fit the existing 45-second S6 slot; no words were removed and no locked visual/audio cue moved.
- Exact 640-second assembly: `production_audio/voice_track_48k.flac`, 48 kHz mono, PCM24 FLAC, 15,360 video frames. `production_audio/voice_track_48k.report.json` confirms all seven clips fit their assigned scene slots; there is no overrun or other retiming.
- Completed lossless stereo master: `production_audio/evolution_master_audio.flac`, exactly 640 seconds, 48 kHz, PCM24. EBU R128 report: **−14.02 LUFS integrated**, **−1.00 dBTP**, LRA 5.0 LU. Per-scene levels are within about 0.06 LU of −14.00. Details are in `production_audio/audio_master_report.json`.
- The earlier whole-program in-memory audio build failed; the streaming scene-by-scene build now completes and its final FLAC is durable. `build_final_delivery.sh` reads this lossless FLAC directly.
- Script lineage is verified by regenerating every TTS clip from the exact current script text. A separate word-for-word acoustic/ASR audit is **not signed off**: local PocketSphinx transcription was too inaccurate to be reliable. Do not claim a human listening review.

## Visual and technical QA completed so far

- Previously rendered boundary probes: S4_01 frame 9539 has no ship; S6_02 frame 14880 has no prior lineup; S6_03 frame 15359 shows the beetle. These clear only those tested frames.
- Inspected early S0 frames 0, 72, and 146: the babirusa/caption sequence is visible and the lower-zone captions remain readable in the 960×540 render. This is not full-film QA.
- Project structure remains 7 scenes / 30 shots, 41 captions, and 27 impact beats, with contiguous frames 0–15359. Repository audit passed all 15 checks and the level gate passed at 22/24 with killer criteria 2/2 after the source updates.
- No picture-only movie, final mux, full-film continuity/caption review, or final MP4 QA is confirmed.

## Delivery steps still required

1. Monitor the existing render until it finishes; verify each scene segment's frame count and the full picture's 640-second / 15,360-frame duration.
2. Review representative frames across all scenes, especially transitions, captions, chapter cards, and the closing frame. Do not treat the boundary probes as full-film clearance.
3. Run `build_final_delivery.sh` with the durable FLAC master. Confirm 1920×1080, 24 fps, 640s, chapters, audio track, R128/true-peak target, and final MP4 under 95,000,000 bytes (the script retries at a lower video bitrate if necessary).
4. Only after final QA passes, upload that single MP4 to Google Drive, grant reader access by link, and return the share URL. The connected Drive app is available; Gofile/Catbox are outside this sandbox's allowed outbound hosts and cannot be used as fallbacks. **No Drive upload or share link exists yet. Do not upload stems or the picture-only render.**
