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

## V17.1 "Autonomous Ultra Monarch" Blender 4.5 LTS Cinema Pipeline

All 3D documentary, macro biology, mechanical cutaway, and sci-fi cinema productions in this repository run on the **V17.1 Headless Blender 4.5 (`CYCLES` + `OpenImageDenoise` + 3D Shutter Motion Blur + Linear Optical Halation + Velvet ASMR `pedalboard` Binaural Audio + Clean-Screen Karaoke-Spring Kinetic Typography) Benchmark**:

- **Agent Production Constitution:** [`AGENTS.md`](./AGENTS.md)
- **1-Command Headless Bootstrap (`< 45s`):** `bash scripts/bootstrap_v16_blender.sh`
- **Reusable Python Cinema SDK (`17.1.0`):** [`sdk/monarch_blender_v16/`](./sdk/monarch_blender_v16/) (`cinema_camera_rig`, `biomech_physics`, `eargasm_sfx_engine`, `retention_compositor`, `sculpt_sdf`, `cycles_materials`, `scene_and_optics`, `imax_compositor`)
- **Stage-by-Stage Skill Playbooks (`01`–`07`):** [`skills/`](./skills/) (including [`skills/07-autonomous-ultra-monarch/SKILL.md`](./skills/07-autonomous-ultra-monarch/SKILL.md))
- **Visual Golden Reference Frames:** [`benchmarks/v17_ultra_golden/`](./benchmarks/v17_ultra_golden/) & [`benchmarks/v16_golden/`](./benchmarks/v16_golden/)
- **Full-Length `76.60s` (`2,298` Frames) Production & Pilot Projects:** [`projects/planthopper-gears-v17-ultra-pilot/`](./projects/planthopper-gears-v17-ultra-pilot/) & [`projects/planthopper-gears-v16-pilot/`](./projects/planthopper-gears-v16-pilot/)
- **Automated Forensic Deliverable Gate:** `.venv/bin/python3 scripts/verify_v16_gate.py <video.mp4>`
