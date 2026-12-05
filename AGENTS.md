# Monarch Studio — V17 "Autonomous Ultra Monarch" Cinema Constitution (`AGENTS.md`)

> **MANDATORY ENTRY POINT FOR EVERY AGENT SESSION**
> Whenever a new chat session connects to `adil-chandio/Monarch.studio`, read this file FIRST before planning, coding, or rendering any video or 3D visual deliverable.
> **The V17 "Autonomous Ultra Monarch" Headless Blender 4.5 LTS (`CYCLES` + `OpenImageDenoise` + 3D Shutter Motion Blur + Linear Optical Halation + Binaural Pedalboard Audio) Benchmark is the non-negotiable quality floor.** Never regress below `benchmarks/v17_ultra_golden/` or `benchmarks/v16_golden/`.

---

## 1. Non-Negotiable Quality Floor & Hard Bans

1. **Engine Lock (`Headless Blender 4.5 LTS` + `CYCLES` + `OIDN` + `3D Shutter Motion Blur`):**
   - All 3D documentary, macro biology, mechanical cutaway, product, and sci-fi cinema renders MUST use native **Headless Blender 4.5 (`bpy==4.5.17`)** with **`CYCLES` path tracing + `OPENIMAGEDENOISE` (`RGB_ALBEDO` + `FAST`) + real 3D shutter motion blur (`0.20–0.28`) + Blender 4.5 linear `FOG_GLOW` optical halation**.
   - **STRICTLY BANNED:**
     - Assembling organic creatures or hero props out of hard-intersecting Three.js / WebGL CSG primitives (`SphereGeometry` + `CylinderGeometry` + `ConeGeometry`), rendering with `scene.environment = null`, or using flat hex colors without subsurface scattering, curvature variation, and micro-bump.
     - Static robotically interpolated cameras (`lerp`) or holding single cuts past `3.0 seconds` without a micro-cut, speed ramp, or Zack-D object pass-through.
     - Thin 1-layer synthetic sine-wave beeps or unmastered audio without Spotify `pedalboard` mastering (`-14.0 LUFS` integrated, `-1.0 dBTP` true-peak ceiling via `BrickwallLimiter`).
2. **Pilot-First Scope Gate (`~18–20s` Clean VO Cut):**
   - When starting a new script or multi-minute film, **build and present the first `~18–20 seconds` (ending on a clean sentence/beat boundary — never cutting mid-word)** unless the user explicitly instructs to render the full duration immediately. Once the user approves the visual benchmark (or asks to continue from an approved pilot), render the remaining beats on the exact same pipeline.
3. **Mandatory Look-Dev Visual Gate BEFORE Full Animation:**
   - Never launch a multi-hundred-frame sequence render blind.
   - First render **1 hero look-dev still per micro-shot** (`--mode lookdev`), inspect EVERY still via `read_file` vision alongside `benchmarks/v17_ultra_golden/*.jpg`, and fix any normal, ground-contact, framing, tracking lag, HDRI reflection tint, or bokeh flaw before starting batch rendering.
4. **Portfolio Protection (`index.html`):**
   - `index.html` and the 8 original portfolio `.mp4` files in `media/` power the live static portfolio site. Never modify `index.html` or delete existing portfolio films unless the user explicitly asks to update the website.

---

## 2. Immediate Session Bootstrap (Run in `< 45 Seconds`)

Every fresh sandbox starts without `.venv` or X11 shared libraries. Do NOT troubleshoot `libXrender.so.1` from scratch — run the 1-command bootstrapper immediately (installs `bpy==4.5.17`, `pedalboard`, `pyloudnorm`, `soundfile`, `scipy`, `trimesh`, `pillow`, `imageio-ffmpeg`, and compiles `/tmp/bpy_shims`):

```bash
bash scripts/bootstrap_v16_blender.sh
```

Always invoke Blender Python scripts with `LD_LIBRARY_PATH="/tmp/bpy_shims"`:

```bash
LD_LIBRARY_PATH="/tmp/bpy_shims" .venv/bin/python3 your_script.py
```

---

## 3. Repository Architecture, V17 SDK & Modular Skillset

Use the reusable V17 SDK (`17.0.0`) in `sdk/monarch_blender_v16/` and read the relevant playbook in `skills/` for each stage:

| Stage | Skill Playbook | Reusable SDK Module / Tool |
| :--- | :--- | :--- |
| **0. V17 Ultra Choreography, Physics & Binaural SFX** | `skills/07-autonomous-ultra-monarch/SKILL.md` | `cinema_camera_rig.py`, `biomech_physics.py`, `eargasm_sfx_engine.py`, `retention_compositor.py` |
| **1. Script, Beats & Voice Lock** | `skills/01-director-plan-and-voice-lock/SKILL.md` | `add_voice` -> `generate_speech` -> `eargasm_sfx_engine.py` (`-14 LUFS`, `-1.0 dBTP`) |
| **2. Organic SDF & glTF Prep** | `skills/02-organic-sdf-and-asset-prep/SKILL.md` | `sculpt_sdf.py` & `gltf_sanitizer.py` |
| **3. Cycles Shaders & Macro Optics** | `skills/03-cycles-shading-and-macro-optics/SKILL.md` | `cycles_materials.py` & `scene_and_optics.py` |
| **4. Look-Dev Visual Gate** | `skills/04-lookdev-visual-gate/SKILL.md` | Compare `--mode lookdev` stills vs `benchmarks/v17_ultra_golden/` via `read_file` |
| **5. Persistent-BVH Batch Render** | `skills/05-persistent-bvh-batch-render/SKILL.md` | Bake F-curves (`bake_kinetic_camera_and_scene_fcurves`) + render `540x960 @ 4 spp` w/ motion blur |
| **6. 1080p Finishing, QA & Drive** | `skills/06-compositing-forensic-qa-and-drive/SKILL.md` | `retention_compositor.py` + `imax_compositor.py` + `scripts/verify_v16_gate.py` |

Working end-to-end reference projects:
- **V17 Ultra Director's Cut Pilot (`8` micro-shots, 3D motion blur, binaural Pedalboard audio):** `projects/planthopper-gears-v17-ultra-pilot/` (Google Drive Master: `1nyRnk--3BJaqY03nf4Mo3Rdb8cC87HS8`)
- **V16 Baseline Cinema Pilot:** `projects/planthopper-gears-v16-pilot/` (Google Drive Master: `1TJNxXKKw8f7y5ybNMj6Rgm32YZzxoGy2`)

---

## 4. Battle-Tested V16 + V17 Hardware, Optics, Motion-Blur & Audio Laws (Never Violate)

1. **Cycles 3D Motion Blur + OIDN Pass Rule (`RGB_ALBEDO` + `FAST`):**
   - When `scene.render.use_motion_blur = True` (`motion_blur_shutter = 0.20..0.28`), NEVER use `RGB_ALBEDO_NORMAL` at `4–6 spp` — sharp instantaneous normal passes conflict with motion-blurred RGB silhouettes and cause stippled edges. Always pair shutter motion blur with `denoising_input_passes = "RGB_ALBEDO"`, `denoising_prefilter = "FAST"`, and continuous unwrapped Euler F-curves (`prev_euler.make_compatible` via `cinema_camera_rig.bake_kinetic_camera_and_scene_fcurves`).
2. **Ballistic Liftoff Camera Lock-On (`<= 0.20s` Window):**
   - For high-G ballistic launches (`jump_u = raw_u**0.74`), interpolate the camera's look-at target onto the moving projectile over `<= 0.20s` from `t_launch` (never slowly across the full shot duration), otherwise the hero rockets above the top edge of the frame during early liftoff.
3. **NEVER Put `ShaderNodeAmbientOcclusion` Inside Cycles Surface Shaders:**
   - Inside SSS/multi-bounce Cycles materials, `ShaderNodeAmbientOcclusion` multiplies rays per bounce and explodes render times (`6s -> 49s/frame`). Always use zero-ray **`ShaderNodeNewGeometry -> Pointiness`** + **`ShaderNodeLayerWeight`** + Cycles native GI.
4. **Macro Scene Scale vs Blender Camera `aperture_fstop` (Millimeter vs Meter Scenes):**
   - Blender's camera DOF assumes `1 BU = 1 meter`.
   - In **millimeter scenes** (`1 BU = 1 mm`, cam dist `10–13 mm`, `75–100mm` lens): lock `aperture_fstop` to **`0.48 – 0.65`**.
   - In **meter-scale street scenes** (`1 BU = 1 m`) when pushing the camera within `1–2 cm` of a `4 mm` macro hero: compute exact Euclidean `focus_distance` to the hero and raise `aperture_fstop` to **`8.5 – 11.0`** so the hero stays tack-sharp while `0.5 m` street backgrounds melt into creamy bokeh.
   - Check HDRI rotation on metallic studio cutaways (`ferndale_studio_04_1k.hdr` at `rot_z = 2.75`, `strength <= 0.65`) so foliage trees never cast green reflections onto rhodium/steel bridges.
5. **Spotify `pedalboard.BrickwallLimiter` vs `Limiter` & 24-Bit WAV Safety:**
   - `pedalboard.Limiter(threshold_db=-1.0)` applies automatic makeup gain up to `0.0 dBFS`, pushing integrated loudness past `-14 LUFS`. Always use **`pedalboard.BrickwallLimiter(ceiling_db=-1.0, release_ms=65.0, lookahead_ms=5.0, true_peak=True)`** (`eargasm_sfx_engine.master_broadcast_mix`) and clamp `uniform_filter1d(x*x)` with `np.maximum(0.0, ...)` before `np.sqrt`.
   - Never use `'µ'` (`U+00B5`/`U+03BC`) or `'•'` (`U+2022`) in HUD overlays; use ASCII `'um'` and `'|' / '//'`.
6. **glTF Hygiene, Sandbox Network & Forensic Verification Gate:**
   - Strip `KHR_texture_basisu` and delete helper meshes (`"shadowquad"`, `"icosphere"`, `"firefly"`) BEFORE computing `min_z` ground contact (`Z = 0.000`).
   - Fetch GitHub raw assets via `https://api.github.com/repos/{owner}/{repo}/contents/{path}` (`Accept: application/vnd.github.raw`).
   - Keep intermediate frame sequences in `/tmp/` and always run `.venv/bin/python3 scripts/verify_v16_gate.py <output.mp4> --scripts <compositor.py>` AND inspect decoded MP4 frames via `read_file` before calling `present_file` or uploading to Google Drive.
