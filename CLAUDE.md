# Monarch Studio Agent Instructions

Read and follow **[`AGENTS.md`](./AGENTS.md)** in full before taking any action on 3D animation, documentary video production, Blender Cycles rendering, binaural Pedalboard audio mastering, kinetic typography, or Google Drive delivery.

`AGENTS.md` defines the mandatory **V17.1 "Autonomous Ultra Monarch" Headless Blender 4.5 LTS (`CYCLES` + `OpenImageDenoise` + 3D Shutter Motion Blur + Linear Optical Halation + Velvet ASMR Binaural Audio + Clean-Screen Karaoke-Spring Kinetic Typography) Cinema Benchmark**, its new-session read order, the 1-command environment bootstrapper (`bash scripts/bootstrap_v16_blender.sh`), the reusable `sdk/monarch_blender_v16/` (`17.1.0`) library, the 9 stage playbooks in `skills/` (`01`–`09`), the measured budgets in `benchmarks/PRODUCTION_LEDGER.md`, and the visual golden gates in `benchmarks/v17.1_full_film_golden/`, `benchmarks/v17_ultra_golden/`, and `benchmarks/v16_golden/`.

## Minimum standard for any new request

- Score the idea before the pixels: `scripts/verify_level_gate.py plan.json` must pass (`>= 22/24`, killers at `2/2`) for ANY topic — see `docs/CREATIVE_ENGINE.md`.
- Start from `docs/KICKOFF_PROMPT.md` — it is the canonical first-message contract for a fresh session.
- Never answer "how long / how much will this render" from intuition — quote `benchmarks/PRODUCTION_LEDGER.md`.
- Never skip the look-dev visual gate or the forensic gate in `scripts/verify_v16_gate.py`.
- Never ship `3–7 kHz` harshness, HUD boxes, or subtitle pills over the 3D frame.
- Prove audio with `scripts/verify_audio_gate.py` (master and SFX-bus profiles), never by assertion.
- Never end a turn with a lesson learned but unwritten — record it in `benchmarks/PRODUCTION_LEDGER.md` or `AGENTS.md`.
