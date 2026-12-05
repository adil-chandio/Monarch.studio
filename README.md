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

## V16 Blender 4.5 LTS Cinema Production Pipeline (AI Agent Benchmark)

All 3D documentary, macro biology, mechanical cutaway, and sci-fi cinema productions in this repository run on the **V16 Headless Blender 4.5 (`CYCLES` + `OpenImageDenoise`) Benchmark**:

- **Agent Production Constitution:** [`AGENTS.md`](./AGENTS.md)
- **1-Command Headless Bootstrap (`< 45s`):** `bash scripts/bootstrap_v16_blender.sh`
- **Reusable Python Cinema SDK:** [`sdk/monarch_blender_v16/`](./sdk/monarch_blender_v16/)
- **Stage-by-Stage Skill Playbooks (`01`–`06`):** [`skills/`](./skills/)
- **Visual Golden Reference Frames:** [`benchmarks/v16_golden/`](./benchmarks/v16_golden/)
- **Automated Forensic Deliverable Gate:** `.venv/bin/python3 scripts/verify_v16_gate.py <video.mp4>`
