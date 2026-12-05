---
name: 04-lookdev-visual-gate
description: Mandatory multi-shot still look-dev render and side-by-side vision inspection against V16 Golden Reference frames before launching any sequence render.
---

# Skill 04 — Mandatory Look-Dev Visual Gate (`benchmarks/v16_golden/`)

## Golden Rule
**NEVER launch a full animation render (`--mode render`) until `--mode lookdev` stills for EVERY shot have been inspected with `read_file` vision and compared against `benchmarks/v16_golden/*.jpg`.**

## Step-by-Step Gate Protocol
1. **Render 1 Hero Still Per Shot (`~50–65s` total for 5–6 stills):**
   ```bash
   LD_LIBRARY_PATH="/tmp/bpy_shims" .venv/bin/python3 your_engine.py --mode lookdev
   ```
2. **Open BOTH Your Look-Dev Stills AND `benchmarks/v16_golden/*.jpg` via `read_file`:**
   - Inspect every image critically across this **8-Point Cinema Checklist**:
     1. **Silhouette & Framing:** Is the entire hero subject (e.g., snout to tail, both meshing gears, full trajectory arc) comfortably inside the 9:16 safe zone (`x in [60..1020]`, `y in [200..1500]`)?
     2. **Focus & Bokeh:** Are the hero's eyes/teeth tack-sharp while the background melts into smooth optical bokeh (no razor-sharp flat wallpaper behind macro subjects)?
     3. **Normals & Shading:** Zero inverted-normal blue/teal metallic tints, zero radial triangle-fan streaks on gear faces, zero jagged boolean lips?
     4. **Ground Contact:** Are tires, paws, tarsi, and pots physically planted on `Z = 0.000` with real contact shadows/reflections (zero floating props from hidden `Icosphere`/`ShadowQuad` helpers)?
     5. **Material Richness:** Visible mottling, ridge darkening, specular clearcoat highlights, and micro-bump (never flat plastic)?
     6. **Cutaway Visibility:** In anatomical/mechanical cutaways, are internal muscles/springs/jewels lit and un-occluded by outer shells?
     7. **Noise Cleanliness:** Does `4 spp` + `OPENIMAGEDENOISE` (`RGB_ALBEDO_NORMAL`) produce clean, firefly-free surfaces?
     8. **Frame Speed:** Did each look-dev still complete in `<= 14s` cold (`<= 8s/frame` warm)? If `> 20s`, check immediately for forbidden `ShaderNodeAmbientOcclusion` or excessive bounces!
3. **Iterate Stills First (`< 60s` per iteration):**
   - Fix any defect in geometry/shaders/camera and re-run `--mode lookdev` until every shot matches or exceeds `benchmarks/v16_golden/`. Only then proceed to Skill 05.
