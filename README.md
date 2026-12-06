# Monarch Studio

A static, single-page 3D studio and portfolio site. All HTML, CSS, JavaScript, fonts, poster images, and the decorative AI-assisted hero artwork are contained in `index.html`. The eight web-optimized MP4 films live in `media/`; they are separate files so visitors do not have to download every video to open the page. There is no build step or runtime dependency. Font copyright and SIL Open Font License notices are included in the HTML.

## Preview locally

From the repository root, run:

```sh
python3 -m http.server 8000
```

Open <http://localhost:8000/>. The page also works when opened directly as a local file. Videos use native controls and load when played; links beside the films open their individual originals on Google Drive.

## Customize

Edit `index.html` to change the copy, colors, sections, and links. When replacing a video, update its file in `media/`, its `<source>`, and its poster. The contact section intentionally says “Contact details coming soon” until a real contact method is supplied. The YouTube workflow ends with delivery to Google Drive; the client uploads the finished video to YouTube.

## V18.4 "Autonomous Ultra Monarch" Blender 4.5 LTS Cinema Pipeline

All 3D documentary, macro biology, mechanical cutaway, and sci-fi cinema productions in this repository run on the **V18.4 (`18.4.0`) Headless Blender 4.5 (`CYCLES` + `OpenImageDenoise` + 3D Shutter Motion Blur + Linear Optical Halation + Velvet ASMR `pedalboard` Binaural Audio + Clean-Screen Karaoke-Spring Kinetic Typography) Benchmark**:

- **Agent Production Constitution:** [`AGENTS.md`](./AGENTS.md) — read order, hard bans, delivery protocol, definition of done
- **Agent Entry Stub:** [`CLAUDE.md`](./CLAUDE.md)
- **Measured Production Ledger (real `s/frame`, disk, wall-clock):** [`benchmarks/PRODUCTION_LEDGER.md`](./benchmarks/PRODUCTION_LEDGER.md)
- **1-Command Headless Bootstrap (`< 45s`):** `bash scripts/bootstrap_v16_blender.sh`
- **Reusable Python Cinema SDK (`18.4.0`):** [`sdk/monarch_blender_v16/`](./sdk/monarch_blender_v16/) (`cinema_camera_rig`, `biomech_physics`, `eargasm_sfx_engine`, `retention_compositor`, `sculpt_sdf`, `cycles_materials`, `scene_and_optics`, `imax_compositor`)
- **Stage-by-Stage Skill Playbooks (`01`–`09`):** [`skills/`](./skills/) — including [`07` autonomous ultra monarch](./skills/07-autonomous-ultra-monarch/SKILL.md), [`08` full-length 4-act production](./skills/08-full-length-four-act-production/SKILL.md), and [`09` Velvet ASMR + clean-screen typography](./skills/09-velvet-asmr-and-clean-screen-typography/SKILL.md)
- **Visual Golden Reference Frames:** [`benchmarks/v17.1_full_film_golden/`](./benchmarks/v17.1_full_film_golden/) (12 shots, `S05..S16`), [`benchmarks/v17_ultra_golden/`](./benchmarks/v17_ultra_golden/), [`benchmarks/v16_golden/`](./benchmarks/v16_golden/)
- **Production Project (`76.60s` full film + `18.40s` pilot):** [`projects/planthopper-gears-v17-ultra-pilot/`](./projects/planthopper-gears-v17-ultra-pilot/)
- **New-Chat Kickoff Prompt (how to start a session at this floor):** [`docs/KICKOFF_PROMPT.md`](./docs/KICKOFF_PROMPT.md)
- **The Level Engine (any topic -> V17.1-level ideas):** [`docs/CREATIVE_ENGINE.md`](./docs/CREATIVE_ENGINE.md) + [`docs/LEVEL_RUBRIC.md`](./docs/LEVEL_RUBRIC.md)
- **Creative OS / dramaturgy library (tracked):** [`tools/director-producer-os/`](./tools/director-producer-os/)
- **Level Gate (plan must score `>= 22/24` before render):** `.venv/bin/python3 scripts/verify_level_gate.py plan.json`
- **Repository Self-Audit (fresh-clone sanity):** `.venv/bin/python3 scripts/audit_repo.py` (`12` checks)
- **Vendored Render Assets (CC0 HDRIs, textures, locked VO stems):** [`assets/`](./assets/)
- **CI Quality Gates:** [`.github/workflows/quality-gates.yml`](./.github/workflows/quality-gates.yml)
- **Reproducibility Audit Report:** [`docs/AUDIT_V17.2.md`](./docs/AUDIT_V17.2.md)
- **Automated Deliverable Gate (video):** `.venv/bin/python3 scripts/verify_v16_gate.py <video.mp4> --scripts <compositor.py>`
- **Master Plan (V18 → V19, phase by phase):** [`docs/MASTER_PLAN.md`](./docs/MASTER_PLAN.md)
- **Leg IK & Plant Contact:** [`sdk/monarch_blender_v16/leg_ik.py`](./sdk/monarch_blender_v16/leg_ik.py) · `scripts/verify_ik_gate.py --self-test`
- **Multi-Aspect Masters:** [`sdk/monarch_blender_v16/multi_aspect.py`](./sdk/monarch_blender_v16/multi_aspect.py) · `scripts/verify_multi_aspect_gate.py`
- **Anti-Clone Gate + Fingerprint Registry:** `scripts/verify_anti_clone.py` · [`films/fingerprints.json`](./films/fingerprints.json)
- **Upload Package (per-platform, gated):** [`sdk/monarch_blender_v16/distribution.py`](./sdk/monarch_blender_v16/distribution.py) · `scripts/verify_distribution.py` · `monarch package`
- **GPU Parity (honest, not assumed):** [`sdk/monarch_blender_v16/render_backend.py`](./sdk/monarch_blender_v16/render_backend.py) · `scripts/verify_gpu_parity.py --probe | --film | --real-check`
- **Season episode 2 — *The Mandible That Is a Held Breath* (pilot):** plan [`films/plans/trapjaw-latch-plan.json`](./films/plans/trapjaw-latch-plan.json) · film [`films/trapjaw-latch.json`](./films/trapjaw-latch.json) · engine [`projects/trapjaw-latch-pilot/`](./projects/trapjaw-latch-pilot/) · physics `trapjaw_physics.py`
- **Script compiler:** write one `.mst` text file → `monarch script my-film.mst --write` gives you `plan.json` + `film.json`, or blocks with the exact reasons ([docs/SCRIPT_FORMAT.md](./docs/SCRIPT_FORMAT.md))
- **Pilot master (ep2, Act I):** [`media/trapjaw-latch-pilot.mp4`](./media/trapjaw-latch-pilot.mp4) — `12.0 s`, `1080x1920`, frame + shipped-AAC gates passed
- **Season Engine (multi-film series):** [`films/season.json`](./films/season.json) · [`sdk/monarch_blender_v16/series.py`](./sdk/monarch_blender_v16/series.py) · `scripts/verify_series_gate.py` · `monarch season`
- **Delivery Kit (thumbnails, metadata, shorts, manifest):** [`media/deliverables/`](./media/deliverables/) · `monarch ship`
- **Simulated Biomechanics (latch-spring, `418 G` verified):** [`sdk/monarch_blender_v16/latch_spring.py`](./sdk/monarch_blender_v16/latch_spring.py) · `.venv/bin/python3 scripts/verify_physics_gate.py --self-test`
- **One File Per Film (`film.json`) + Resumable CLI:** [`films/planthopper-gears-v17.json`](./films/planthopper-gears-v17.json) · `.venv/bin/python3 scripts/monarch.py {status,render --execute,verify,gates}`
- **Visual Similarity Gate (SSIM vs golden):** `.venv/bin/python3 scripts/verify_visual_gate.py --self-test`
- **Frame-Sequence Gate (contiguity, static holds, duplicates):** `.venv/bin/python3 scripts/verify_frames.py <frames_dir>`
- **Changelog (what each version changed for future sessions):** [`CHANGELOG.md`](./CHANGELOG.md)
- **Automated Audio Gate (Velvet ASMR):** `.venv/bin/python3 scripts/verify_audio_gate.py <master.wav> --profile master|sfx`
- **Next Level Roadmap (`V18`):** [`docs/NEXT_LEVEL_V18.md`](./docs/NEXT_LEVEL_V18.md)

### Delivered V17.1 masters

| Master | Duration | Frames | Size | Loudness | Link |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Planthopper Gears — Full Film (4 acts, Mobius loop) | `76.60s` | `2,298` | `59.68 MiB` | `-14.0 LUFS / -1.01 dBTP` | [Google Drive](https://drive.google.com/file/d/1HO8db6oOkBA9PtM249_d1PAbFAD98C1M/view?usp=sharing) |
| Planthopper Gears — Director's Cut Pilot | `18.40s` | `552` | `19.13 MiB` | `-14.1 LUFS / -1.00 dBTP` | [Google Drive](https://drive.google.com/file/d/1nyRnk--3BJaqY03nf4Mo3Rdb8cC87HS8/view?usp=sharing) |
| V16 Baseline Pilot | `18.40s` | `552` | `19.9 MiB` | `-14.0 LUFS / -1.02 dBTP` | [Google Drive](https://drive.google.com/file/d/1TJNxXKKw8f7y5ybNMj6Rgm32YZzxoGy2/view?usp=sharing) |
