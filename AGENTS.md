# Monarch Studio — V16 Cinema Production Constitution (`AGENTS.md`)

> **MANDATORY ENTRY POINT FOR EVERY AGENT SESSION**
> Whenever a new chat session connects to `adil-chandio/Monarch.studio`, read this file FIRST before planning, coding, or rendering any video or 3D visual deliverable.
> **The V16 Headless Blender 4.5 LTS (`CYCLES` + `OpenImageDenoise`) Benchmark is the non-negotiable quality floor.** Never regress below `benchmarks/v16_golden/`.

---

## 1. Non-Negotiable Quality Floor & Hard Bans

1. **Engine Lock (`Headless Blender 4.5 LTS` + `CYCLES` + `OIDN`):**
   - All 3D documentary, macro biology, mechanical cutaway, product, and sci-fi cinema renders MUST use native **Headless Blender 4.5 (`bpy==4.5.17`)** with **`CYCLES` path tracing + `OPENIMAGEDENOISE`**.
   - **STRICTLY BANNED:** Assembling organic creatures or hero props out of hard-intersecting Three.js / WebGL CSG primitives (`SphereGeometry` + `CylinderGeometry` + `ConeGeometry`), rendering with `scene.environment = null`, or using flat hex colors without subsurface scattering, curvature variation, and micro-bump. That produces a "toy-like" look and was explicitly rejected.
2. **Pilot-First Scope Gate (`~18–20s` Clean VO Cut):**
   - When starting a new script or multi-minute film, **build and present the first `~18–20 seconds` (ending on a clean sentence/beat boundary — never cutting mid-word)** unless the user explicitly instructs to render the full duration immediately. Once the user approves the visual benchmark (or asks to continue from an approved pilot), render the remaining beats on the exact same pipeline.
3. **Mandatory Look-Dev Visual Gate BEFORE Full Animation:**
   - Never launch a multi-hundred-frame sequence render blind.
   - First render **1 hero look-dev still per shot** (`--mode lookdev`), inspect EVERY still via `read_file` vision alongside `benchmarks/v16_golden/*.jpg`, and fix any normal, ground-contact, framing, bokeh, or exposure flaw before starting batch rendering.
4. **Portfolio Protection (`index.html`):**
   - `index.html` and the 8 original portfolio `.mp4` files in `media/` power the live static portfolio site. Never modify `index.html` or delete existing portfolio films unless the user explicitly asks to update the website.

---

## 2. Immediate Session Bootstrap (Run in `< 45 Seconds`)

Every fresh sandbox starts without `.venv` or X11 shared libraries. Do NOT troubleshoot `libXrender.so.1` from scratch — run the 1-command bootstrapper immediately:

```bash
bash scripts/bootstrap_v16_blender.sh
```

Always invoke Blender Python scripts with `LD_LIBRARY_PATH="/tmp/bpy_shims"`:

```bash
LD_LIBRARY_PATH="/tmp/bpy_shims" .venv/bin/python3 your_script.py
```

---

## 3. Repository Architecture, SDK & Modular Skillset

Use the reusable SDK in `sdk/monarch_blender_v16/` and read the relevant playbook in `skills/` for each stage:

| Stage | Skill Playbook | Reusable SDK Module / Tool |
| :--- | :--- | :--- |
| **1. Script, Beats & Voice Lock** | `skills/01-director-plan-and-voice-lock/SKILL.md` | `add_voice` -> `generate_speech` -> `-14 LUFS` master WAV |
| **2. Organic SDF & glTF Prep** | `skills/02-organic-sdf-and-asset-prep/SKILL.md` | `sdk/monarch_blender_v16/sculpt_sdf.py` & `gltf_sanitizer.py` |
| **3. Cycles Shaders & Macro Optics** | `skills/03-cycles-shading-and-macro-optics/SKILL.md` | `sdk/monarch_blender_v16/cycles_materials.py` & `scene_and_optics.py` |
| **4. Look-Dev Visual Gate** | `skills/04-lookdev-visual-gate/SKILL.md` | Compare `--mode lookdev` stills vs `benchmarks/v16_golden/` via `read_file` |
| **5. Persistent-BVH Batch Render** | `skills/05-persistent-bvh-batch-render/SKILL.md` | Idempotent shot batches (`540x960 @ 3-4 spp` + OIDN -> `~6-8s/frame`) |
| **6. 1080p Finishing, QA & Drive** | `skills/06-compositing-forensic-qa-and-drive/SKILL.md` | `sdk/monarch_blender_v16/imax_compositor.py` + `scripts/verify_v16_gate.py` |

Working end-to-end reference project: **`projects/planthopper-gears-v16-pilot/`** (Google Drive Master: `1TJNxXKKw8f7y5ybNMj6Rgm32YZzxoGy2`).

---

## 4. Battle-Tested Hardware, Speed & Shader Laws (Never Violate)

1. **NEVER Put `ShaderNodeAmbientOcclusion` Inside Cycles Surface Shaders:**
   - Inside SSS/multi-bounce Cycles materials, `ShaderNodeAmbientOcclusion` multiplies rays per bounce and explodes render times from `6s/frame` to `49s/frame`. Always use zero-ray **`ShaderNodeNewGeometry -> Pointiness`** + **`ShaderNodeLayerWeight`** + Cycles native GI.
2. **Macro Scene Scale vs Blender Camera `aperture_fstop`:**
   - Blender's camera DOF assumes `1 unit = 1 meter`. When modeling a macro scene in millimeters (`1 unit = 1 mm`), `f/3.4` produces infinite depth of field (sharp background clutter), while `f/0.08` blurs the hero's face. For a `4 mm` subject at `10–13 mm` distance (`75mm` lens), lock **`aperture_fstop` to `0.48 – 0.65`** (`sdk.monarch_blender_v16.scene_and_optics.macro_fstop_for_unit_scale`).
3. **glTF Import Hygiene (`CarbonFrameBike`, `DiffuseTransmissionPlant`, etc.):**
   - Strip `KHR_texture_basisu` before `bpy.ops.import_scene.gltf`.
   - Delete ALL helper/AR meshes recursively (`"shadowquad"`, `"icosphere"`, `"firefly"`) BEFORE computing `min_z` bounding boxes so tires/feet sit at exact `Z = 0.000` with real contact shadows/reflections.
4. **Watertight SDF & Curved Gear Topology:**
   - Use polynomial smooth union (`smin`) + Marching Cubes for organic anatomy (`Subsurface Scale ~ 0.014`, `BURLEY` SSS — never `RANDOM_WALK` on 2 vCPUs).
   - Never cap curved gear condyles with a single-vertex triangle fan (causes radial shading streaks); use concentric domed rings + Taubin smoothing.
   - Fix face winding (`trimesh.repair.fix_winding` + `volume > 0`) on every sub-part *before* `trimesh.util.concatenate`.
5. **24-Bit WAV Audio Safety & Tofu Typography Guard:**
   - Slice and fade master `.wav` files exclusively via **FFmpeg float audio filters** (never `wave` + `np.int16`, which corrupts 24-bit PCM audio by `1.5x` duration!).
   - Never use `'µ'` (`U+00B5`/`U+03BC`) or `'•'` (`U+2022`) in HUD overlays; use ASCII `'um'` and `'|' / '//'` with `sdk/monarch_blender_v16/fonts/Montserrat-VF.ttf` and `JetBrainsMono-VF.ttf`.
6. **Sandbox Network & Snapshot Discipline:**
   - Fetch GitHub raw assets via `https://api.github.com/repos/{owner}/{repo}/contents/{path}` with header `Accept: application/vnd.github.raw` (`raw.githubusercontent.com` fails with TLS EOF).
   - Keep heavy intermediate PNG/JPG frame sequences in `/tmp/` and keep final MP4 deliverables around `10–15 Mbps` (`< 95 MiB`) so Google Drive `upload_file` (`< 100 MB` limit) and workspace snapshots (`< 128 MB` cap) succeed effortlessly.
   - Always run `.venv/bin/python3 scripts/verify_v16_gate.py <output.mp4> --scripts <compositor.py>` AND inspect 5 decoded MP4 frames via `read_file` before calling `present_file` or uploading to Google Drive.
