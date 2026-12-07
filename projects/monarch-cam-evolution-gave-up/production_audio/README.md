# Durable production audio assets

Generated audio is kept here rather than in `.arena/`, `renders/build/`, or `/tmp`.

- `voiceover_clips/S0.wav`–`S6.wav`: selected synthetic English narrator `voice-00`, 24 kHz mono. All seven were freshly generated from the current approved wording in `../vo_script.md`.
- `voice_track_48k.flac`: lossless 24-bit, 48 kHz mono assembly, exactly 640 seconds / 15,360 frames at 24 fps. S6's 0.12-second source overrun is verified trailing silence and trimmed; no other scene is retimed.
- `evolution_master_audio.flac`: lossless 24-bit, 48 kHz stereo final audio master.
- `voice_track_48k.report.json`: scene-slot conformance and assembly report.
- `audio_master_report.json`: per-scene and whole-program EBU R128 measurements.

The master measures **−14.02 LUFS integrated** and **−1.00 dBTP true peak** (target −14 LUFS / −1 dBTP). The master FLAC is lossless PCM24. The full approved 101-word outro is retained; its audio was time-compressed by 2% (pitch-preserving `atempo=1.02`) to fit the existing 45-second S6 slot, with no words removed. Scene-slot timing is verified and no other material was retimed. A trustworthy acoustic transcript audit remains open because local ASR was too inaccurate for sign-off.

Narration source: `../vo_script.md`; assembly: `../assemble_voiceover.py`; audio mix builder: `../build_audio_assets.py`. Audio levels and slot timing have been measured. A reliable speech-recognition transcript audit was not available in this environment, so do not treat acoustic word-for-word review as complete.
